"""Piłka nożna: pliki CSV z football-data.co.uk (wyniki, połowy, strzały, rożne, kartki, kursy)."""
from __future__ import annotations

import io
import math
from datetime import date, datetime

import pandas as pd

from dane import baza
from zrodla.wspolne import BladZrodla, pobierz

ZRODLO = "football-data.co.uk"
STATY = {"HS": "strzaly_g", "AS": "strzaly_a", "HST": "celne_g", "AST": "celne_a",
         "HC": "rozne_g", "AC": "rozne_a", "HY": "zolte_g", "AY": "zolte_a",
         "HR": "czerwone_g", "AR": "czerwone_a", "HF": "faule_g", "AF": "faule_a"}
KURSY = ["PSCH", "PSCD", "PSCA", "AvgCH", "AvgCD", "AvgCA", "AvgH", "AvgD", "AvgA",
         "AvgC>2.5", "AvgC<2.5", "Avg>2.5", "Avg<2.5", "AHCh", "AvgCAHH", "AvgCAHA"]


def _data(tekst: str) -> str:
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(tekst.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(tekst)


def _liczba(x):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _wczytaj(tresc: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(tresc), encoding="utf-8-sig", on_bad_lines="skip")


def _sezon_z_daty(d: str) -> int:
    r, m = int(d[:4]), int(d[5:7])
    return r if m >= 7 else r - 1


def parsuj_glowna(tresc: bytes, kod: str, liga: str, sezon: int) -> list[dict]:
    df = _wczytaj(tresc)
    wynik = []
    for w in df.to_dict("records"):
        if _liczba(w.get("FTHG")) is None or not isinstance(w.get("HomeTeam"), str):
            continue
        d = _data(str(w["Date"]))
        g, a = int(w["FTHG"]), int(w["FTAG"])
        okr_g = okr_a = None
        if _liczba(w.get("HTHG")) is not None:
            hg, ha = int(w["HTHG"]), int(w["HTAG"])
            okr_g, okr_a = [hg, g - hg], [ha, a - ha]
        staty = {n: int(v) for k, n in STATY.items() if (v := _liczba(w.get(k))) is not None}
        if isinstance(w.get("Referee"), str):
            staty["sedzia"] = w["Referee"].strip()
        kursy = {k: v for k in KURSY if (v := _liczba(w.get(k))) is not None}
        wynik.append(dict(
            id=f"fd:{kod}:{d}:{w['HomeTeam']}:{w['AwayTeam']}", dyscyplina="pilka", liga=liga,
            sezon=sezon, data=d, gospodarz=w["HomeTeam"].strip(), gosc=w["AwayTeam"].strip(),
            pkt_g=g, pkt_a=a, reg_g=g, reg_a=a, okresy_g=okr_g, okresy_a=okr_a,
            zakonczenie="REG", typ="zasadniczy", neutralny=0, staty=staty or None,
            kursy=kursy or None, zrodlo=ZRODLO))
    return wynik


def parsuj_dodatkowa(tresc: bytes, kod: str, liga: str, pierwszy_sezon: int) -> list[dict]:
    """Plik „nowych lig" (np. POL.csv): tylko wynik końcowy i kursy zamknięcia."""
    df = _wczytaj(tresc)
    wynik = []
    for w in df.to_dict("records"):
        if _liczba(w.get("HG")) is None or not isinstance(w.get("Home"), str):
            continue
        d = _data(str(w["Date"]))
        sezon = _sezon_z_daty(d)
        if sezon < pierwszy_sezon:
            continue
        g, a = int(w["HG"]), int(w["AG"])
        kursy = {k: v for k in KURSY if (v := _liczba(w.get(k))) is not None}
        wynik.append(dict(
            id=f"fd:{kod}:{d}:{w['Home']}:{w['Away']}", dyscyplina="pilka", liga=liga,
            sezon=sezon, data=d, gospodarz=w["Home"].strip(), gosc=w["Away"].strip(),
            pkt_g=g, pkt_a=a, reg_g=g, reg_a=a, zakonczenie="REG", typ="zasadniczy",
            neutralny=0, kursy=kursy or None, zrodlo=ZRODLO))
    return wynik


def odswiez(con=None, dzis: date | None = None) -> dict:
    """Pobiera wszystkie skonfigurowane ligi. Zwraca {liga: liczba meczów lub komunikat błędu}."""
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    raport = {}
    for kod, liga in cfg["pilka"]["ligi"].items():
        n = 0
        for sezon in range(cfg["ogolne"]["pierwszy_sezon"], biezacy + 1):
            klucz = f"{kod}:{sezon}"
            if sezon < biezacy and klucz in baza.pobrane_klucze(con, ZRODLO):
                continue
            kod_sezonu = f"{sezon % 100:02d}{(sezon + 1) % 100:02d}"
            try:
                r = pobierz(f"https://www.football-data.co.uk/mmz4281/{kod_sezonu}/{kod}.csv")
                n += baza.zapisz_mecze(con, parsuj_glowna(r.content, kod, liga, sezon))
                baza.oznacz_pobranie(con, ZRODLO, klucz)
            except (BladZrodla, ValueError, KeyError) as e:
                raport[f"{liga} {sezon}"] = f"BŁĄD: {e}"
        raport[liga] = n
    for kod, liga in cfg["pilka"].get("dodatkowe", {}).items():
        try:
            r = pobierz(f"https://www.football-data.co.uk/new/{kod}.csv")
            raport[liga] = baza.zapisz_mecze(
                con, parsuj_dodatkowa(r.content, kod, liga, cfg["ogolne"]["pierwszy_sezon"]))
        except (BladZrodla, ValueError, KeyError) as e:
            raport[liga] = f"BŁĄD: {e}"
    return raport


if __name__ == "__main__":
    for k, v in odswiez().items():
        print(f"{k}: {v}")
