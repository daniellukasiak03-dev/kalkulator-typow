"""Kopia bazy jednym poleceniem:  python -m dane.kopia   (plik w dane/kopie/ z datą w nazwie)."""
from __future__ import annotations

import sqlite3
from datetime import datetime

from dane import baza


def zrob_kopie() -> str:
    zrodlo = baza.KATALOG / baza.konfiguracja()["ogolne"]["baza"]
    katalog = baza.KATALOG / "dane" / "kopie"
    katalog.mkdir(parents=True, exist_ok=True)
    cel = katalog / f"baza_{datetime.now():%Y-%m-%d_%H%M%S}.sqlite"
    with sqlite3.connect(zrodlo) as a, sqlite3.connect(cel) as b:
        a.backup(b)   # bezpieczne także wtedy, gdy aplikacja właśnie pisze do bazy
    return str(cel)


if __name__ == "__main__":
    print("Kopia zapisana:", zrob_kopie())
