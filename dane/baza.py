"""Baza SQLite: jedno miejsce na schemat i połączenie."""
from __future__ import annotations

import json
import sqlite3
import tomllib
from datetime import datetime, timezone
from pathlib import Path

KATALOG = Path(__file__).resolve().parent.parent

SCHEMAT = """
CREATE TABLE IF NOT EXISTS mecze (
    id TEXT PRIMARY KEY,          -- zrodlo:identyfikator
    dyscyplina TEXT NOT NULL,     -- pilka / hokej / koszykowka
    liga TEXT NOT NULL,
    sezon INTEGER NOT NULL,       -- rok rozpoczęcia sezonu
    data TEXT NOT NULL,           -- RRRR-MM-DD
    start_utc TEXT,
    gospodarz TEXT NOT NULL,
    gosc TEXT NOT NULL,
    pkt_g INTEGER, pkt_a INTEGER, -- wynik końcowy (z dogrywką / karnymi)
    reg_g INTEGER, reg_a INTEGER, -- wynik po czasie regulaminowym
    okresy_g TEXT, okresy_a TEXT, -- JSON: punkty w okresach czasu regulaminowego
    zakonczenie TEXT,             -- REG / OT / SO
    typ TEXT,                     -- zasadniczy / playoff
    neutralny INTEGER DEFAULT 0,
    staty TEXT,                   -- JSON ze statystykami drużyn
    kursy TEXT,                   -- JSON z kursami (także zamknięcia)
    zrodlo TEXT NOT NULL,
    pobrano TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS mecze_liga_data ON mecze (liga, data);
CREATE TABLE IF NOT EXISTS boxy (
    mecz_id TEXT PRIMARY KEY, json TEXT NOT NULL, pobrano TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pobrania (
    zrodlo TEXT NOT NULL, klucz TEXT NOT NULL, pobrano TEXT NOT NULL, status TEXT NOT NULL,
    PRIMARY KEY (zrodlo, klucz)
);
"""

KOLUMNY = ["id", "dyscyplina", "liga", "sezon", "data", "start_utc", "gospodarz", "gosc",
           "pkt_g", "pkt_a", "reg_g", "reg_a", "okresy_g", "okresy_a", "zakonczenie", "typ",
           "neutralny", "staty", "kursy", "zrodlo", "pobrano"]


def konfiguracja() -> dict:
    with open(KATALOG / "config.toml", "rb") as f:
        return tomllib.load(f)


def teraz() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def polacz(sciezka: str | Path | None = None) -> sqlite3.Connection:
    if sciezka is None:
        sciezka = KATALOG / konfiguracja()["ogolne"]["baza"]
    Path(sciezka).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(sciezka, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMAT)
    return con


def zapisz_mecze(con: sqlite3.Connection, mecze: list[dict]) -> int:
    """Wstawia lub nadpisuje mecze. Pola JSON można podać jako słowniki / listy."""
    wiersze = []
    for m in mecze:
        m = dict(m)
        m.setdefault("pobrano", teraz())
        for k in ("okresy_g", "okresy_a", "staty", "kursy"):
            if m.get(k) is not None and not isinstance(m[k], str):
                m[k] = json.dumps(m[k], ensure_ascii=False)
        wiersze.append([m.get(k) for k in KOLUMNY])
    con.executemany(
        f"INSERT OR REPLACE INTO mecze ({','.join(KOLUMNY)}) VALUES ({','.join('?' * len(KOLUMNY))})",
        wiersze)
    con.commit()
    return len(wiersze)


def oznacz_pobranie(con, zrodlo: str, klucz: str, status: str = "ok") -> None:
    con.execute("INSERT OR REPLACE INTO pobrania VALUES (?,?,?,?)", (zrodlo, klucz, teraz(), status))
    con.commit()


def pobrane_klucze(con, zrodlo: str) -> set[str]:
    return {r[0] for r in con.execute(
        "SELECT klucz FROM pobrania WHERE zrodlo=? AND status='ok'", (zrodlo,))}
