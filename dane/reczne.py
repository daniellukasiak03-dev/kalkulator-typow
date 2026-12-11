"""Ręczne poprawki. Zawsze wygrywają z wartością pobraną i zostają do odwołania.

    python -m dane.reczne brak NBA BOS "Jayson Tatum" "nie gra"      (statusy: nie gra / niepewny / gra)
    python -m dane.reczne kurs <id meczu> suma powyzej 2.5 1.85       (rynki: 1x2, zwyciezca, handicap, suma)
    python -m dane.reczne kurs <id meczu> 1x2 1 - 2.10                (rynek bez linii: myślnik)
    python -m dane.reczne nazwa "Premier League" "Nazwa ESPN" "Nazwa w bazie"
    python -m dane.reczne lista
    python -m dane.reczne usun brak "NBA|BOS|Jayson Tatum"
"""
from __future__ import annotations

import json
import sys

from dane import baza

STATUSY = ("nie gra", "niepewny", "gra")
# statusy ESPN przełożone na trzy proste; czego nie znamy, zostaje „niepewny"
STATUS_ESPN = {"Out": "nie gra", "Injured Reserve": "nie gra", "Suspension": "nie gra", "Day-To-Day": "niepewny"}


def ustaw(con, rodzaj: str, klucz: str, wartosc) -> None:
    con.execute("INSERT OR REPLACE INTO reczne VALUES (?,?,?,?)",
                (rodzaj, klucz, json.dumps(wartosc, ensure_ascii=False), baza.teraz()))
    con.commit()


def usun(con, rodzaj: str, klucz: str) -> int:
    n = con.execute("DELETE FROM reczne WHERE rodzaj=? AND klucz=?", (rodzaj, klucz)).rowcount
    con.commit()
    return n


def wszystkie(con, rodzaj: str) -> dict:
    return {r[0]: json.loads(r[1]) for r in con.execute("SELECT klucz, wartosc FROM reczne WHERE rodzaj=?", (rodzaj,))}


def braki_druzyny(con, liga: str, druzyna: str) -> tuple[list[dict], str | None]:
    """Braki drużyny z ostatniego pobrania, z nałożonymi ręcznymi poprawkami. Zwraca (lista, dzień pobrania).

    Dzień None = dla tej ligi nigdy nie pobrano braków (to nie to samo co „nikt nie jest kontuzjowany").
    """
    dzien = con.execute("SELECT MAX(dzien) FROM braki WHERE liga=?", (liga,)).fetchone()[0]
    lista = {}
    pokryte = {r[0] for r in con.execute("SELECT druzyna FROM braki_pokrycie WHERE liga=? AND dzien=?", (liga, dzien))} if dzien else set()
    if pokryte and druzyna not in pokryte:      # lista ligi jest, ale tej drużyny na niej nie było: to nie znaczy „wszyscy zdrowi"
        dzien = None
    if dzien:
        for r in con.execute("SELECT * FROM braki WHERE liga=? AND dzien=? AND druzyna=?", (liga, dzien, druzyna)):
            lista[r["zawodnik"]] = dict(zawodnik=r["zawodnik"], zawodnik_id=r["zawodnik_id"], pozycja=r["pozycja"],
                                        status=STATUS_ESPN.get(r["status"], "niepewny"), status_zrodla=r["status"],
                                        uraz=r["uraz"], powrot=r["powrot"], reczne=False,
                                        opis=r["opis"] if r["zrodlo"] == "sportsgambler" else None)
    for klucz, w in wszystkie(con, "brak").items():
        l, d, zawodnik = klucz.split("|", 2)
        if (l, d) == (liga, druzyna):
            lista[zawodnik] = {**lista.get(zawodnik, dict(zawodnik=zawodnik, pozycja=None, uraz=None, powrot=None)),
                               "status": w["status"], "reczne": True}
    return [b for b in lista.values() if b["status"] != "gra"], dzien


def kursy_meczu(con, mecz_id: str) -> list[dict]:
    """Ostatnie kursy każdego bukmachera; kurs wpisany ręcznie zastępuje pobrane dla tego samego typu."""
    ostatnie = {}
    for r in con.execute("SELECT * FROM kursy WHERE mecz_id=? ORDER BY pobrano", (mecz_id,)):
        ostatnie[(r["bukmacher"], r["rynek"], r["strona"])] = dict(r)
    wynik = list(ostatnie.values())
    for klucz, w in wszystkie(con, "kurs").items():
        mid, rynek, strona, linia = klucz.split("|")
        if mid != mecz_id:
            continue
        linia = None if linia == "-" else float(linia)
        wynik = [k for k in wynik if (k["rynek"], k["strona"], k["linia"]) != (rynek, strona, linia)]
        wynik.append(dict(mecz_id=mid, bukmacher="ręcznie", rynek=rynek, strona=strona, linia=linia,
                          kurs=float(w["kurs"]), zrodlo="ręcznie", pobrano=w.get("zapisano")))
    return wynik


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    con = baza.polacz()
    if not argv or argv[0] == "lista":
        for r in con.execute("SELECT rodzaj, klucz, wartosc, zapisano FROM reczne ORDER BY rodzaj, klucz"):
            print(f"{r[0]:6s} {r[1]}  ->  {r[2]}   ({r[3]})")
        return 0
    try:
        if argv[0] == "brak":
            liga, druzyna, zawodnik, status = argv[1:5]
            if status not in STATUSY:
                raise ValueError(f"status musi być jednym z: {', '.join(STATUSY)}")
            ustaw(con, "brak", f"{liga}|{druzyna}|{zawodnik}", {"status": status})
        elif argv[0] == "kurs":
            mid, rynek, strona, linia, kurs = argv[1:6]
            if float(kurs.replace(",", ".")) <= 1:
                raise ValueError("kurs musi być większy od 1")
            linia = "-" if linia == "-" else str(float(linia.replace(",", ".")))
            ustaw(con, "kurs", f"{mid}|{rynek}|{strona}|{linia}",
                  {"kurs": float(kurs.replace(",", ".")), "zapisano": baza.teraz()})
        elif argv[0] == "nazwa":
            liga, obca, nasza = argv[1:4]
            ustaw(con, "nazwa", f"{liga}|{obca}", nasza)
        elif argv[0] == "usun":
            print(f"Usunięto: {usun(con, argv[1], argv[2])}")
            return 0
        else:
            raise ValueError(f"nieznane polecenie: {argv[0]}")
    except (ValueError, IndexError) as e:
        print(f"Błąd: {e}\n{__doc__}")
        return 1
    print("Zapisano.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
