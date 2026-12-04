"""Własne ligi: wyniki z pliku CSV albo wklejone w terminalu. Na razie piłka i hokej.

    python -m zrodla.wlasne wyniki.csv --liga "II liga" --dyscyplina pilka
    python -m zrodla.wlasne --wklej --liga "II liga" --dyscyplina pilka      (wklej wiersze, zakończ Ctrl+Z i Enter)

Kolumny (nagłówek obowiązkowy; przecinek, średnik albo tabulator):
    data, gospodarz, gosc, wynik            np. 2026-11-28;Legia II;Unia;2:1
    polowa (opcjonalnie)                    np. 1:0  (piłka: wynik do przerwy)
    zakonczenie (opcjonalnie, hokej)        REG / OT / SO; wynik to wtedy wynik końcowy
Zamiast „wynik" mogą być dwie kolumny: gole_g, gole_a. Data: RRRR-MM-DD albo DD.MM.RRRR.

Koszykówka wymaga statystyk meczu (rzuty, zbiórki, straty), których w takim pliku nie ma, więc nie jest obsługiwana.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from datetime import datetime

from dane import baza

ZRODLO = "wlasne"


def _data(t: str) -> str:
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(t.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"nieczytelna data „{t}\"")


def _para(t: str) -> tuple[int, int]:
    a, b = t.replace("-", ":").split(":")
    return int(a), int(b)


def parsuj(tekst: str, liga: str, dyscyplina: str) -> tuple[list[dict], list[str]]:
    """Zwraca (mecze, błędy z numerem wiersza). Wiersz z błędem jest pomijany, reszta wchodzi."""
    if dyscyplina not in ("pilka", "hokej"):
        raise ValueError("obsługiwane dyscypliny: pilka, hokej")
    tekst = tekst.lstrip("\ufeff")
    pierwszy = tekst.splitlines()[0] if tekst.strip() else ""
    sep = max(";\t,", key=pierwszy.count)
    mecze, bledy = [], []
    for nr, w in enumerate(csv.DictReader(io.StringIO(tekst), delimiter=sep), start=2):
        w = {(k or "").strip().lower(): (v or "").strip() for k, v in w.items()}
        try:
            d = _data(w["data"])
            gosp, gosc = w["gospodarz"], w["gosc"]
            if not gosp or not gosc or gosp == gosc:
                raise ValueError("brak nazwy drużyny albo ta sama drużyna dwa razy")
            g, a = _para(w["wynik"]) if w.get("wynik") else (int(w["gole_g"]), int(w["gole_a"]))
            koniec = (w.get("zakonczenie") or "REG").upper()
            if koniec not in ("REG", "OT", "SO") or (koniec != "REG" and dyscyplina != "hokej"):
                raise ValueError(f"nieznane zakończenie „{koniec}\"")
            if koniec != "REG" and abs(g - a) != 1:
                raise ValueError("po dogrywce lub karnych różnica musi wynosić 1")
            if koniec == "REG" and dyscyplina == "hokej" and g == a:
                raise ValueError("remis w hokeju bez dogrywki: podaj zakończenie OT lub SO i wynik końcowy")
            rg, ra = (g, a) if koniec == "REG" else (min(g, a), min(g, a))
            okr_g = okr_a = None
            if w.get("polowa") and dyscyplina == "pilka":
                hg, ha = _para(w["polowa"])
                if hg > g or ha > a:
                    raise ValueError("wynik do przerwy większy niż końcowy")
                okr_g, okr_a = [hg, g - hg], [ha, a - ha]
            mecze.append(dict(
                id=f"wlasne:{liga}:{d}:{gosp}:{gosc}", dyscyplina=dyscyplina, liga=liga,
                sezon=int(d[:4]) if int(d[5:7]) >= 7 else int(d[:4]) - 1, data=d, gospodarz=gosp, gosc=gosc,
                pkt_g=g, pkt_a=a, reg_g=rg, reg_a=ra, okresy_g=okr_g, okresy_a=okr_a, zakonczenie=koniec,
                typ="zasadniczy", neutralny=0, zrodlo=ZRODLO))
        except (KeyError, ValueError) as e:
            bledy.append(f"wiersz {nr}: {e if isinstance(e, ValueError) else f'brak kolumny {e}'}")
    return mecze, bledy


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Import wyników własnej ligi")
    ap.add_argument("plik", nargs="?")
    ap.add_argument("--wklej", action="store_true")
    ap.add_argument("--liga", required=True)
    ap.add_argument("--dyscyplina", required=True, choices=["pilka", "hokej"])
    a = ap.parse_args(argv)
    if a.wklej:
        tekst = sys.stdin.read()
    elif a.plik:
        with open(a.plik, encoding="utf-8-sig") as f:
            tekst = f.read()
    else:
        ap.error("podaj plik albo --wklej")
    con = baza.polacz()
    inna = con.execute("SELECT DISTINCT dyscyplina, zrodlo FROM mecze WHERE liga=?", (a.liga,)).fetchall()
    if any(r[1] != ZRODLO or r[0] != a.dyscyplina for r in inna):
        print(f"Liga „{a.liga}\" już istnieje z innego źródła lub w innej dyscyplinie. Wybierz inną nazwę.")
        return 1
    mecze, bledy = parsuj(tekst, a.liga, a.dyscyplina)
    n = baza.zapisz_mecze(con, mecze)
    print(f"Zapisano meczów: {n}. Pominięto wierszy: {len(bledy)}.")
    for b in bledy:
        print(f"  ! {b}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
