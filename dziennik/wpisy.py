"""Dziennik typów: zapis typu z szansą modelu z chwili zapisu, rozliczenie z wyniku, bilans po podatku, kalibracja.

Rozliczenie liczy ten sam kod, który liczy szansę typu (model/rynki.py). Wynik wpisany ręcznie zawsze wygrywa.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from dane import baza
from model import rynki

SCHEMAT = """
CREATE TABLE IF NOT EXISTS dziennik (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zapisano TEXT NOT NULL,
    mecz_id TEXT,                 -- z terminarza; NULL = mecz wpisany ręcznie
    liga TEXT NOT NULL, dyscyplina TEXT NOT NULL, gospodarz TEXT NOT NULL, gosc TEXT NOT NULL,
    data TEXT NOT NULL, start_utc TEXT,
    kod TEXT NOT NULL, nazwa TEXT NOT NULL, grupa TEXT NOT NULL,
    p REAL NOT NULL, dol REAL, gora REAL,     -- szansa modelu w chwili zapisu
    dane_do TEXT,                 -- do kiedy sięgały wyniki, na których liczono szansę
    kurs REAL, stawka REAL, bukmacher TEXT, notatka TEXT,
    wynik TEXT,                   -- wygrany / przegrany / zwrot; NULL = nierozliczony
    wynik_reczny INTEGER NOT NULL DEFAULT 0,
    wynik_meczu TEXT, rozliczono TEXT
);
"""
WYNIKI = ("wygrany", "przegrany", "zwrot")
KOSZE = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def polacz():
    con = baza.polacz()
    con.executescript(SCHEMAT)
    return con


def dodaj(con, mecz: dict, typ: dict, kurs: float | None = None, stawka: float | None = None,
          bukmacher: str | None = None, notatka: str | None = None) -> int:
    """`mecz` i `typ` pochodzą z modelu (aplikacja.obliczenia), nie z przeglądarki: szansy nie da się podać samemu."""
    if kurs is not None and kurs <= 1:
        raise ValueError("Kurs musi być większy od 1.")
    if stawka is not None and stawka <= 0:
        raise ValueError("Stawka musi być większa od zera.")
    if typ["p"] is None:
        raise ValueError("Model nie umie policzyć szansy tego typu.")
    kur = con.execute(
        "INSERT INTO dziennik (zapisano, mecz_id, liga, dyscyplina, gospodarz, gosc, data, start_utc, kod, nazwa, grupa, "
        "p, dol, gora, dane_do, kurs, stawka, bukmacher, notatka) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (baza.teraz(), mecz["mecz_id"], mecz["liga"], mecz["dyscyplina"], mecz["gospodarz"], mecz["gosc"], mecz["data"],
         mecz["start_utc"], typ["kod"], typ["nazwa"], typ["grupa"], typ["p"], typ["dol"], typ["gora"], mecz["dane_do"],
         kurs, stawka, (bukmacher or "").strip() or None, (notatka or "").strip() or None))
    con.commit()
    return kur.lastrowid


def zmien(con, wpis_id: int, **pola) -> None:
    """Zmienia kurs, stawkę, bukmachera, notatkę. Szansy modelu zmienić się nie da."""
    dozwolone = {k: v for k, v in pola.items() if k in ("kurs", "stawka", "bukmacher", "notatka")}
    if dozwolone.get("kurs") is not None and dozwolone["kurs"] <= 1:
        raise ValueError("Kurs musi być większy od 1.")
    if dozwolone.get("stawka") is not None and dozwolone["stawka"] <= 0:
        raise ValueError("Stawka musi być większa od zera.")
    for k, v in dozwolone.items():
        con.execute(f"UPDATE dziennik SET {k}=? WHERE id=?", (v, wpis_id))
    con.commit()


def usun(con, wpis_id: int) -> int:
    n = con.execute("DELETE FROM dziennik WHERE id=?", (wpis_id,)).rowcount
    con.commit()
    return n


def ustaw_wynik(con, wpis_id: int, wynik: str | None) -> None:
    """Ręczny wynik (wygrywa z automatycznym). None = cofnij ręczny wpis i rozlicz z wyniku meczu."""
    if wynik is not None and wynik not in WYNIKI:
        raise ValueError(f"Wynik musi być jednym z: {', '.join(WYNIKI)}.")
    if wynik is None:
        con.execute("UPDATE dziennik SET wynik=NULL, wynik_reczny=0, rozliczono=NULL, wynik_meczu=NULL WHERE id=?", (wpis_id,))
    else:
        con.execute("UPDATE dziennik SET wynik=?, wynik_reczny=1, rozliczono=? WHERE id=?", (wynik, baza.teraz(), wpis_id))
    con.commit()
    if wynik is None:
        rozlicz(con)


def znajdz_wynik(con, mecz_id: str | None, liga: str, gosp: str, gosc: str, data: str):
    """Rozegrany mecz dla wpisu: po identyfikatorze, a gdy go nie ma, jedyny mecz tych drużyn w odstępie dnia."""
    if mecz_id:
        r = con.execute("SELECT * FROM mecze WHERE id=?", (mecz_id,)).fetchone()
        if r:
            return r
    d = date.fromisoformat(data)
    kandydaci = con.execute("SELECT * FROM mecze WHERE liga=? AND gospodarz=? AND gosc=? AND data BETWEEN ? AND ?",
                            (liga, gosp, gosc, (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat())).fetchall()
    return kandydaci[0] if len(kandydaci) == 1 else None


def symulacja_meczu(r) -> rynki.Symulacja:
    return rynki.symulacja_z_wyniku(r["dyscyplina"], r["pkt_g"], r["pkt_a"], r["reg_g"], r["reg_a"],
                                    json.loads(r["okresy_g"]) if r["okresy_g"] else None,
                                    json.loads(r["okresy_a"]) if r["okresy_a"] else None)


def opis_wyniku(r) -> str:
    dop = {"OT": " po dogrywce", "SO": " po karnych"}.get(r["zakonczenie"], "")
    reg = f" (w czasie regulaminowym {r['reg_g']}:{r['reg_a']})" if dop else ""
    return f"{r['pkt_g']}:{r['pkt_a']}{dop}{reg}"


def rozlicz(con) -> dict:
    """Rozlicza nierozliczone wpisy, których mecz ma już wynik w bazie. Ręcznych wyników nie rusza."""
    rozliczone, bez_wyniku, nie_umiem = 0, 0, 0
    for w in con.execute("SELECT * FROM dziennik WHERE wynik IS NULL").fetchall():
        r = znajdz_wynik(con, w["mecz_id"], w["liga"], w["gospodarz"], w["gosc"], w["data"])
        if r is None or r["pkt_g"] is None:
            bez_wyniku += 1
            continue
        try:
            wynik = rynki.rozstrzygnij(symulacja_meczu(r), w["kod"])
        except ValueError:          # np. typ na połowę, a źródło nie podało wyniku połowy: zostaje do ręcznego rozliczenia
            nie_umiem += 1
            con.execute("UPDATE dziennik SET wynik_meczu=? WHERE id=?", (opis_wyniku(r), w["id"]))
            continue
        con.execute("UPDATE dziennik SET wynik=?, wynik_meczu=?, rozliczono=? WHERE id=?",
                    (wynik, opis_wyniku(r), baza.teraz(), w["id"]))
        rozliczone += 1
    con.commit()
    return {"rozliczone": rozliczone, "czeka na wynik": bez_wyniku, "do ręcznego rozliczenia": nie_umiem}


def zysk(w: dict, podatek: float = rynki.PODATEK) -> float | None:
    """Zysk z wpisu po podatku od stawki. None, gdy brak kursu lub stawki albo typ jest nierozliczony."""
    if w["wynik"] is None or w["kurs"] is None or w["stawka"] is None:
        return None
    if w["wynik"] == "wygrany":
        return w["stawka"] * (1 - podatek) * w["kurs"] - w["stawka"]
    return -w["stawka"] if w["wynik"] == "przegrany" else 0.0


def kalibracja(pary: list[tuple[float, bool]]) -> list[dict]:
    """Koszyki co 10 pp: ile typów, średnia szansa modelu i ile naprawdę weszło. Puste koszyki pominięte."""
    wiersze = []
    for lo, hi in zip(KOSZE, KOSZE[1:]):
        k = [(p, t) for p, t in pary if lo <= p < hi or (hi == 1.0 and p == 1.0)]
        if k:
            wiersze.append(wiersz_kalibracji(lo, hi, len(k), sum(p for p, _ in k), sum(1 for _, t in k if t)))
    return wiersze


def wiersz_kalibracji(lo: float, hi: float, n: int, suma_p: float, trafione: int) -> dict:
    return {"od": lo, "do": hi, "n": n, "model": suma_p / n, "weszlo": trafione / n, "trafione": trafione}


def podsumowanie(wpisy: list[dict]) -> dict:
    roz = [w for w in wpisy if w["wynik"] in ("wygrany", "przegrany")]
    z_kasa = [w for w in wpisy if zysk(w) is not None]
    obrot = sum(w["stawka"] for w in z_kasa)
    bilans = sum(zysk(w) for w in z_kasa)
    return {"wszystkie": len(wpisy), "otwarte": sum(1 for w in wpisy if w["wynik"] is None),
            "zwroty": sum(1 for w in wpisy if w["wynik"] == "zwrot"),
            "rozstrzygniete": len(roz), "trafione": sum(1 for w in roz if w["wynik"] == "wygrany"),
            "oczekiwane_trafienia": sum(w["p"] for w in roz),      # tyle powinno wejść, gdyby procenty były dokładne
            "z_kursem_i_stawka": len(z_kasa), "obrot": obrot, "bilans": bilans,
            "zwrot_z_obrotu": bilans / obrot if obrot else None}


def wszystko(con) -> dict:
    """Wpisy od najnowszego, podsumowanie i kalibracja: razem oraz osobno dla dyscyplin i rynków."""
    wpisy = [dict(r) for r in con.execute("SELECT * FROM dziennik ORDER BY COALESCE(start_utc, data) DESC, id DESC")]
    for w in wpisy:
        w["zysk"] = zysk(w)
    roz = [w for w in wpisy if w["wynik"] in ("wygrany", "przegrany")]
    grupy = {}
    for nazwa, klucz in (("dyscyplina", "dyscyplina"), ("rynek", "grupa"), ("liga", "liga")):
        for w in wpisy:
            grupy.setdefault((nazwa, w[klucz]), []).append(w)
    return {"wpisy": wpisy, "podsumowanie": podsumowanie(wpisy),
            "kalibracja": kalibracja([(w["p"], w["wynik"] == "wygrany") for w in roz]),
            "podzial": [{"wedlug": n, "nazwa": k, **podsumowanie(lista)} for (n, k), lista in sorted(grupy.items())],
            "podatek": rynki.PODATEK}
