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
CREATE TABLE IF NOT EXISTS terminarz (      -- mecze jeszcze nierozegrane
    id TEXT PRIMARY KEY, dyscyplina TEXT NOT NULL, liga TEXT NOT NULL, sezon INTEGER NOT NULL,
    data TEXT NOT NULL, start_utc TEXT, gospodarz TEXT NOT NULL, gosc TEXT NOT NULL,
    neutralny INTEGER DEFAULT 0, zrodlo TEXT NOT NULL, pobrano TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS terminarz_liga_data ON terminarz (liga, data);
CREATE TABLE IF NOT EXISTS braki (          -- kontuzje i zawieszenia; każdy dzień pobrania zostaje w historii
    liga TEXT NOT NULL, dzien TEXT NOT NULL, druzyna TEXT NOT NULL, zawodnik_id TEXT NOT NULL,
    zawodnik TEXT NOT NULL, pozycja TEXT, status TEXT NOT NULL, uraz TEXT, powrot TEXT, opis TEXT,
    zgloszono TEXT, zrodlo TEXT NOT NULL, pobrano TEXT NOT NULL,
    PRIMARY KEY (liga, dzien, zawodnik_id)
);
CREATE TABLE IF NOT EXISTS mecze_dawne (     -- sezony sprzed `pierwszy_sezon`: tylko do zakładki z historią i H2H, model ich nie czyta
    id TEXT PRIMARY KEY, dyscyplina TEXT NOT NULL, liga TEXT NOT NULL, sezon INTEGER NOT NULL, data TEXT NOT NULL,
    start_utc TEXT, gospodarz TEXT NOT NULL, gosc TEXT NOT NULL, pkt_g INTEGER, pkt_a INTEGER, reg_g INTEGER, reg_a INTEGER,
    okresy_g TEXT, okresy_a TEXT, zakonczenie TEXT, typ TEXT, neutralny INTEGER DEFAULT 0, staty TEXT, kursy TEXT,
    zrodlo TEXT NOT NULL, pobrano TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS mecze_dawne_gosp ON mecze_dawne (gospodarz);
CREATE INDEX IF NOT EXISTS mecze_dawne_gosc ON mecze_dawne (gosc);
CREATE TABLE IF NOT EXISTS braki_pokrycie (  -- drużyny, które były na pobranej liście (także te bez żadnego braku)
    liga TEXT NOT NULL, dzien TEXT NOT NULL, druzyna TEXT NOT NULL, PRIMARY KEY (liga, dzien, druzyna)
);
CREATE TABLE IF NOT EXISTS kursy (          -- każde pobranie to nowy wiersz: ostatni przed meczem = zamknięcie
    mecz_id TEXT NOT NULL, bukmacher TEXT NOT NULL, rynek TEXT NOT NULL,   -- 1x2 / zwyciezca / handicap / suma
    strona TEXT NOT NULL,                   -- 1 / X / 2 / powyzej / ponizej
    linia REAL, kurs REAL NOT NULL, zrodlo TEXT NOT NULL, pobrano TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS kursy_mecz ON kursy (mecz_id, pobrano);
CREATE TABLE IF NOT EXISTS reczne (         -- ręczne poprawki: zawsze wygrywają z wartością pobraną
    rodzaj TEXT NOT NULL, klucz TEXT NOT NULL, wartosc TEXT NOT NULL, zapisano TEXT NOT NULL,
    PRIMARY KEY (rodzaj, klucz)
);
CREATE TABLE IF NOT EXISTS tabele_startowe (   -- liga bez listy meczów: tabela u siebie / na wyjeździe z dnia `stan`
    liga TEXT NOT NULL, dyscyplina TEXT NOT NULL, sezon INTEGER NOT NULL, stan TEXT NOT NULL, druzyna TEXT NOT NULL,
    m_dom INTEGER, z_dom INTEGER, r_dom INTEGER, p_dom INTEGER, gz_dom INTEGER, gs_dom INTEGER,
    m_wyj INTEGER, z_wyj INTEGER, r_wyj INTEGER, p_wyj INTEGER, gz_wyj INTEGER, gs_wyj INTEGER,
    pobrano TEXT NOT NULL, PRIMARY KEY (liga, druzyna)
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


def parametry_modelu(cfg: dict, dyscyplina: str, liga: str) -> dict:
    """Ustawienia modelu dla ligi: wspólne dla dyscypliny, nadpisane przez [model.liga."nazwa ligi"]."""
    par = dict(cfg["model"][dyscyplina])
    wlasne = cfg["model"].get("liga", {}).get(liga, {})
    par.update(wlasne)
    if liga not in ("NBA", "NHL") and "poprawki" not in wlasne:
        par["poprawki"] = []      # czynniki mierzone tylko w NBA i NHL; inna liga musi je włączyć jawnie
    return par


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
    # hokej: zwycięstwa i porażki po dogrywce lub karnych w tabeli startowej (starsze bazy nie mają tych kolumn)
    kolumny = {r[1] for r in con.execute("PRAGMA table_info(tabele_startowe)")}
    for k in ("zd_dom", "pd_dom", "zd_wyj", "pd_wyj"):
        if k not in kolumny:
            con.execute(f"ALTER TABLE tabele_startowe ADD COLUMN {k} INTEGER")
    return con


def zapisz_mecze(con: sqlite3.Connection, mecze: list[dict], tabela: str = "mecze") -> int:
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
        f"INSERT OR REPLACE INTO {tabela} ({','.join(KOLUMNY)}) VALUES ({','.join('?' * len(KOLUMNY))})",
        wiersze)
    con.commit()
    return len(wiersze)


def oznacz_pobranie(con, zrodlo: str, klucz: str, status: str = "ok") -> None:
    con.execute("INSERT OR REPLACE INTO pobrania VALUES (?,?,?,?)", (zrodlo, klucz, teraz(), status))
    con.commit()


def pobrane_klucze(con, zrodlo: str) -> set[str]:
    return {r[0] for r in con.execute(
        "SELECT klucz FROM pobrania WHERE zrodlo=? AND status='ok'", (zrodlo,))}


KOL_TERMINARZ = ["id", "dyscyplina", "liga", "sezon", "data", "start_utc", "gospodarz", "gosc",
                 "neutralny", "zrodlo", "pobrano"]


def zapisz_terminarz(con: sqlite3.Connection, liga: str, mecze: list[dict], od_dnia: str) -> int:
    """Zastępuje terminarz ligi od dnia `od_dnia` (przełożone mecze znikają, zamiast zostać z błędną datą).
    Mecze, których pary liga jeszcze nie podała („TBD"), są pomijane: pojawią się, gdy źródło poda drużyny."""
    mecze = [m for m in mecze if m["gospodarz"] != m["gosc"] and not {m["gospodarz"], m["gosc"]} & {"TBD", "TBA"}]
    con.execute("DELETE FROM terminarz WHERE liga=? AND data>=?", (liga, od_dnia))
    con.execute("DELETE FROM terminarz WHERE liga=? AND id IN (SELECT id FROM mecze)", (liga,))
    wiersze = [[{"neutralny": 0, "pobrano": teraz(), **m}.get(k) for k in KOL_TERMINARZ] for m in mecze]
    con.executemany(f"INSERT OR REPLACE INTO terminarz VALUES ({','.join('?' * len(KOL_TERMINARZ))})", wiersze)
    con.commit()
    return len(wiersze)


def zapisz_kursy(con: sqlite3.Connection, kursy: list[dict]) -> int:
    """Dopisuje kursy tylko wtedy, gdy różnią się od ostatnio zapisanych (historia zmian bez powtórek)."""
    n, t = 0, teraz()
    for k in kursy:
        ost = con.execute("SELECT kurs, linia FROM kursy WHERE mecz_id=? AND bukmacher=? AND rynek=? AND strona=? "
                          "ORDER BY pobrano DESC LIMIT 1",
                          (k["mecz_id"], k["bukmacher"], k["rynek"], k["strona"])).fetchone()
        if ost and ost["kurs"] == k["kurs"] and ost["linia"] == k.get("linia"):
            continue
        con.execute("INSERT INTO kursy VALUES (?,?,?,?,?,?,?,?)",
                    (k["mecz_id"], k["bukmacher"], k["rynek"], k["strona"], k.get("linia"), k["kurs"], k["zrodlo"], t))
        n += 1
    con.commit()
    return n
