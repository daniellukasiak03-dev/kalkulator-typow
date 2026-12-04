"""Archiwum prognoz: przed każdym meczem z terminarza zapisuje szanse wszystkich typów, po meczu je rozlicza.

To sprawdzian kalibracji na żywo: prognozy powstają przed meczem i nie zależą od tego, które typy wybierasz.
Uruchamiane przy każdym odświeżaniu danych (krok „prognozy").

    python -m dziennik.archiwum
"""
from __future__ import annotations

import json
import sys
import zlib
from datetime import datetime, timedelta, timezone

from dane import baza
from dziennik import wpisy
from model import rynki

SCHEMAT = """
CREATE TABLE IF NOT EXISTS prognozy (
    mecz_id TEXT PRIMARY KEY, liga TEXT NOT NULL, dyscyplina TEXT NOT NULL, data TEXT NOT NULL, start_utc TEXT,
    policzono TEXT NOT NULL,      -- ostatnie liczenie przed meczem
    dane_do TEXT,
    typy BLOB NOT NULL,           -- zlib(JSON): {kod: szansa}
    rozliczono TEXT,
    kosze TEXT                    -- JSON po rozliczeniu: {grupa: [[liczba typów, suma szans, trafione] x 10 koszyków]}
);
"""
GODZIN_NAPRZOD = 36


def polacz():
    con = wpisy.polacz()
    con.executescript(SCHEMAT)
    return con


def zapisz_prognozy(con, teraz: datetime | None = None, licz_mecz=None) -> dict:
    """Liczy i zapisuje prognozy meczów, które zaczną się w ciągu 36 godzin. Mecz już rozpoczęty jest pomijany."""
    if licz_mecz is None:
        from aplikacja import obliczenia
        licz_mecz = obliczenia.mecz
    teraz = teraz or datetime.now(timezone.utc)
    od, do = teraz.strftime("%Y-%m-%dT%H:%M:%SZ"), (teraz + timedelta(hours=GODZIN_NAPRZOD)).strftime("%Y-%m-%dT%H:%M:%SZ")
    zapisane, bledy = 0, []      # mecz bez godziny bierzemy także z dzisiejszą datą: model nie zna przebiegu gry
    plan = con.execute("SELECT * FROM terminarz WHERE (start_utc IS NOT NULL AND start_utc > ? AND start_utc <= ?) "
                       "OR (start_utc IS NULL AND data >= ? AND data <= ?) ORDER BY liga, data",
                       (od, do, od[:10], do[:10])).fetchall()
    for m in plan:
        try:
            w = licz_mecz(m["liga"], m["gospodarz"], m["gosc"], m["data"], bool(m["neutralny"]))
        except Exception as e:          # np. beniaminek bez żadnego meczu w bazie: nie ma na czym liczyć
            bledy.append(f"{m['liga']} {m['gospodarz']}-{m['gosc']}: {e}"[:160])
            continue
        typy = {t["kod"]: round(t["p"], 5) for t in w["typy"] if t["p"] is not None}
        con.execute("INSERT OR REPLACE INTO prognozy (mecz_id, liga, dyscyplina, data, start_utc, policzono, dane_do, typy) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (m["id"], m["liga"], m["dyscyplina"], m["data"], m["start_utc"], baza.teraz(), w["dane_do"],
                     zlib.compress(json.dumps(typy).encode())))
        zapisane += 1
    con.commit()
    return {"prognozy zapisane": zapisane, "prognozy pominięte": bledy}


def rozlicz_prognozy(con) -> dict:
    """Rozlicza zapisane prognozy meczów, które mają już wynik. Zwroty nie liczą się do kalibracji."""
    rozliczone = 0
    for p in con.execute("SELECT * FROM prognozy WHERE rozliczono IS NULL").fetchall():
        r = con.execute("SELECT * FROM mecze WHERE id=?", (p["mecz_id"],)).fetchone()
        if r is None or r["pkt_g"] is None:
            continue
        try:
            sym = wpisy.symulacja_meczu(r)
        except ValueError:
            continue
        kosze: dict = {}
        for kod, szansa in json.loads(zlib.decompress(p["typy"])).items():
            try:
                t = rynki.typ_z_kodu(sym, kod)
            except ValueError:
                continue
            if t.zwrot is not None and bool(t.zwrot[0]):
                continue
            k = kosze.setdefault(t.grupa, [[0, 0.0, 0] for _ in range(10)])[min(int(szansa * 10), 9)]
            k[0] += 1
            k[1] += szansa
            k[2] += int(bool(t.wygrana[0]))
        con.execute("UPDATE prognozy SET rozliczono=?, kosze=? WHERE mecz_id=?", (baza.teraz(), json.dumps(kosze), p["mecz_id"]))
        rozliczone += 1
    con.commit()
    return {"prognozy rozliczone": rozliczone}


def kalibracja(con) -> dict:
    """Kalibracja z archiwum: razem i dla każdej dyscypliny. Typy z jednego meczu zależą od siebie,
    dlatego obok liczby typów jest liczba meczów."""
    stan = con.execute("SELECT COUNT(*), SUM(rozliczono IS NOT NULL), MIN(policzono) FROM prognozy").fetchone()
    sumy: dict = {}
    mecze: dict = {}
    for p in con.execute("SELECT dyscyplina, kosze FROM prognozy WHERE rozliczono IS NOT NULL"):
        for klucz in ("razem", p["dyscyplina"]):
            mecze[klucz] = mecze.get(klucz, 0) + 1
            cel = sumy.setdefault(klucz, [[0, 0.0, 0] for _ in range(10)])
            for lista in json.loads(p["kosze"]).values():
                for i, (n, s, t) in enumerate(lista):
                    cel[i][0] += n
                    cel[i][1] += s
                    cel[i][2] += t
    tabele = [{"nazwa": k, "mecze": mecze[k],
               "kosze": [wpisy.wiersz_kalibracji(i / 10, (i + 1) / 10, n, s, t) for i, (n, s, t) in enumerate(v) if n]}
              for k, v in sorted(sumy.items(), key=lambda kv: (kv[0] != "razem", kv[0]))]
    return {"zapisane": stan[0], "rozliczone": stan[1] or 0, "od": stan[2], "tabele": tabele}


def odswiez() -> dict:
    """Krok odświeżania: rozlicza dziennik i archiwum, potem zapisuje prognozy najbliższych meczów."""
    con = polacz()
    raport = {f"dziennik: {k}": v for k, v in wpisy.rozlicz(con).items()}
    raport.update(rozlicz_prognozy(con))
    raport.update(zapisz_prognozy(con))
    return raport


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(odswiez())
