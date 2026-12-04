"""Wczytywanie meczów z bazy do ramek danych używanych przez model i testy."""
from __future__ import annotations

import json

import pandas as pd

from dane import baza
from model.sila import posiadania


def wczytaj(liga: str, con=None, tylko_zasadniczy: bool = True) -> pd.DataFrame:
    con = con or baza.polacz()
    df = pd.read_sql_query("SELECT * FROM mecze WHERE liga=? ORDER BY data, id", con, params=(liga,))
    if tylko_zasadniczy:
        df = df[df["typ"] == "zasadniczy"].reset_index(drop=True)
    df["staty_d"] = [json.loads(s) if isinstance(s, str) else {} for s in df["staty"]]
    df["kursy_d"] = [json.loads(s) if isinstance(s, str) else {} for s in df["kursy"]]
    if len(df) and df["dyscyplina"].iloc[0] == "koszykowka":
        pos = [posiadania(s, s.get("dogrywki", 0)) for s in df["staty_d"]]
        df["pos"] = [p[0] if p else None for p in pos]
        df["tempo48"] = [p[1] if p else None for p in pos]
        for k in ("t3m", "t3a", "ftm", "fta"):
            for s in "ga":
                df[f"{k}_{s}"] = [d.get(f"{k}_{s}") for d in df["staty_d"]]
    return df
