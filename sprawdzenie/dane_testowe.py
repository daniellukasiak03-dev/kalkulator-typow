"""Wczytywanie meczów z bazy do ramek danych używanych przez model i testy."""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd

from dane import baza
from model.sila import posiadania
from model.terminarz import dzien_po_dniu


# Koszykówka z samych wyników (liga bez statystyk meczowych). Liczby posiadań nie znamy, więc przyjmujemy stałą:
# średnia punktów drużyny w lidze podzielona przez EFF0. Udziały trójek i wolnych w punktach służą tylko do kształtu
# rozrzutu w symulacji. Wartości to średnie z lig, które statystyki mają (NBA, Euroliga, EuroCup, WNBA).
EFF0, UDZIAL_3, UDZIAL_1 = 1.12, 0.33, 0.16
SAME_WYNIKI: set = set()    # ligi liczone tym wariantem mimo statystyk w bazie (tylko do sprawdzianu)
BEZ_KWART: set = set()      # jak wyżej: dodatkowo bez wyników kwart


def z_samych_wynikow(df: pd.DataFrame) -> pd.DataFrame:
    """Uzupełnia kolumny pos, tempo48, t3m, ftm z samego wyniku. Tempo wszystkich drużyn jest wtedy równe."""
    minuty = df["minuty"].to_numpy(dtype=float)
    dogr = np.array([int(s.get("dogrywki") or 0) for s in df["staty_d"]])
    dogr = np.where((dogr == 0) & (df["zakonczenie"] != "REG").to_numpy(), 1, dogr)
    t0 = float((df["reg_g"] + df["reg_a"]).mean()) / 2.0 / EFF0
    df["pos"] = t0 * (minuty + 5.0 * dogr) / minuty
    df["tempo48"] = t0
    for s in "ga":
        df[f"t3m_{s}"] = UDZIAL_3 * df[f"pkt_{s}"] / 3.0
        df[f"ftm_{s}"] = UDZIAL_1 * df[f"pkt_{s}"]
    return df


def tabela_startowa(liga: str, con=None):
    """Tabela, z której liga wystartowała: (ramka, dzień stanu, dyscyplina) albo None, gdy liga ma zwykłą listę meczów."""
    con = con or baza.polacz()
    t = pd.read_sql_query("SELECT * FROM tabele_startowe WHERE liga=? ORDER BY druzyna", con, params=(liga,))
    return (t, t["stan"].iloc[0], t["dyscyplina"].iloc[0]) if len(t) else None


def nazwy_na_espn(con) -> dict[str, str]:
    """Nazwa drużyny w lidze krajowej -> jej nazwa w ESPN (taką ma w europejskich pucharach). Tylko pary jednoznaczne."""
    try:
        pary = con.execute("SELECT nasza, obca FROM nazwy WHERE zrodlo='espn-pilka'").fetchall()
    except Exception:       # baza bez słownika nazw: zostają nazwy krajowe
        pary = []
    na_espn: dict = {}
    for nasza, obca in pary:
        na_espn.setdefault(nasza, set()).add(obca)
    ile_naszych = Counter(o for _, o in set(map(tuple, pary)))      # ta sama nazwa ESPN dla dwóch różnych drużyn: nie łączymy
    na_espn = {n: next(iter(o)) for n, o in na_espn.items() if len(o) == 1 and ile_naszych[next(iter(o))] == 1}
    na_espn.update({nasza: obca for obca, nasza in baza.konfiguracja()["pilka"].get("puchary_nazwy", {}).items()})
    return na_espn


def _z_ligami_krajowymi(liga: str, con) -> pd.DataFrame:
    """Europejski puchar: mecze wszystkich pucharów i lig krajowych razem, na jednej skali siły.

    Sam puchar to 8-15 meczów drużyny w sezonie, więc siłę bierzemy głównie z ligi krajowej, a mecze pucharowe
    wiążą ligi między sobą (drużyna, która w pucharze ogrywa rywali z mocniejszej ligi, podnosi ocenę swojej ligi).
    Nazwy z lig krajowych są zamieniane na nazwy ESPN (takie ma puchar) słownikiem `nazwy`, który aplikacja buduje
    z rozegranych meczów. Kolumna `liga` zostaje prawdziwa; wiersze spoza pytanej ligi służą tylko do oceny siły.
    """
    from zrodla import wlasne
    df = pd.read_sql_query("SELECT * FROM mecze WHERE dyscyplina='pilka' AND zrodlo!=? ORDER BY data, id", con, params=(wlasne.ZRODLO,))
    na_espn = nazwy_na_espn(con)
    krajowe = (df["zrodlo"] != "espn-puchar").to_numpy()
    for kol in ("gospodarz", "gosc"):
        df.loc[krajowe, kol] = df.loc[krajowe, kol].map(lambda n: na_espn.get(n, n))
    df["w_lidze"] = df["liga"] == liga
    df["puchar"] = ~krajowe           # mecze wszystkich pucharów: z nich liczona jest poprawka na remisy
    return df


def wczytaj(liga: str, con=None, tylko_zasadniczy: bool = True) -> pd.DataFrame:
    con = con or baza.polacz()
    if liga in baza.konfiguracja()["pilka"].get("puchary", {}):
        df = _z_ligami_krajowymi(liga, con)
    else:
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
        if liga in BEZ_KWART:
            df["kw_g"] = df["kw_a"] = None
        if liga in SAME_WYNIKI or liga in BEZ_KWART or df["pos"].notna().sum() == 0:
            df = z_samych_wynikow(df)
    return df
