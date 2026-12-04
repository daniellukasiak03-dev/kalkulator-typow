"""Wczytywanie meczów z bazy do ramek danych używanych przez model i testy."""
from __future__ import annotations

import json

import pandas as pd

from dane import baza
from model.sila import posiadania
from model.terminarz import dzien_po_dniu


def tabela_startowa(liga: str, con=None):
    """Tabela, z której liga wystartowała: (ramka, dzień stanu, dyscyplina) albo None, gdy liga ma zwykłą listę meczów."""
    con = con or baza.polacz()
    t = pd.read_sql_query("SELECT * FROM tabele_startowe WHERE liga=? ORDER BY druzyna", con, params=(liga,))
    return (t, t["stan"].iloc[0], t["dyscyplina"].iloc[0]) if len(t) else None


def wczytaj(liga: str, con=None, tylko_zasadniczy: bool = True) -> pd.DataFrame:
    con = con or baza.polacz()
    df = pd.read_sql_query("SELECT * FROM mecze WHERE liga=? ORDER BY data, id", con, params=(liga,))
    if len(df):   # z całego terminarza (z play-off), przed odcięciem
        b = dzien_po_dniu(df)
        df = df.merge(b, on="id", how="left")
        df["b2b_r"] = df["b2b_a"] - df["b2b_g"]      # > 0: zmęczony gość, czyli korzyść gospodarza
    if tylko_zasadniczy:
        df = df[df["typ"] == "zasadniczy"].reset_index(drop=True)
    df["staty_d"] = [json.loads(s) if isinstance(s, str) else {} for s in df["staty"]]
    df["kursy_d"] = [json.loads(s) if isinstance(s, str) else {} for s in df["kursy"]]
    if len(df) and df["dyscyplina"].iloc[0] in ("pilka", "hokej"):
        klucz = "celne" if df["dyscyplina"].iloc[0] == "pilka" else "strzaly"
        for s in "ga":
            df[f"strz_{s}"] = pd.to_numeric(pd.Series([d.get(f"{klucz}_{s}") for d in df["staty_d"]]), errors="coerce")
    if len(df) and df["dyscyplina"].iloc[0] == "koszykowka":
        pos = [posiadania(s, s.get("dogrywki", 0)) for s in df["staty_d"]]
        df["minuty"] = [float(s.get("minuty", 48)) for s in df["staty_d"]]
        df["pos"] = [p[0] if p else None for p in pos]
        df["tempo48"] = [p[1] if p else None for p in pos]
        df["kw_g"] = [json.loads(x) if isinstance(x, str) else None for x in df["okresy_g"]]
        df["kw_a"] = [json.loads(x) if isinstance(x, str) else None for x in df["okresy_a"]]
        for k in ("t3m", "t3a", "ftm", "fta"):
            for s in "ga":
                df[f"{k}_{s}"] = [d.get(f"{k}_{s}") for d in df["staty_d"]]
    return df
