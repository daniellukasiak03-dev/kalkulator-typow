"""Terminarz: kto gra dzień po dniu. Jedyny czynnik terminarza, który obronił się na danych (NBA, NHL).

Różnica dni odpoczynku i liczba meczów w 4 dni niosą tę samą informację: liczone razem z „dzień po dniu"
nie dodają nic (sprawdzone na sezonie 2024/25), więc do modelu wchodzi tylko jeden z nich.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def dzien_po_dniu(mecze: pd.DataFrame) -> pd.DataFrame:
    """Dla każdego meczu: czy gospodarz (b2b_g) i gość (b2b_a) grali poprzedniego dnia.

    `mecze` muszą zawierać WSZYSTKIE mecze ligi (także play-off), kolumny: id, data, gospodarz, gosc.
    """
    dlugi = pd.concat([mecze[["id", "data", "gospodarz"]].rename(columns={"gospodarz": "druzyna"}).assign(s="g"),
                       mecze[["id", "data", "gosc"]].rename(columns={"gosc": "druzyna"}).assign(s="a")])
    dlugi["dzien"] = pd.to_datetime(dlugi["data"])
    dlugi = dlugi.sort_values(["druzyna", "dzien"], kind="stable")
    przerwa = dlugi.groupby("druzyna")["dzien"].diff().dt.days
    dlugi["b2b"] = (przerwa == 1).astype(float)
    szer = dlugi.pivot(index="id", columns="s", values="b2b")
    return pd.DataFrame({"id": szer.index, "b2b_g": szer["g"].to_numpy(), "b2b_a": szer["a"].to_numpy()})


def gral_wczoraj(mecze: pd.DataFrame, druzyna: str, dzien: str) -> bool:
    wczoraj = (date.fromisoformat(dzien) - timedelta(days=1)).isoformat()
    m = mecze[mecze["data"] == wczoraj]
    return bool(((m["gospodarz"] == druzyna) | (m["gosc"] == druzyna)).any())
