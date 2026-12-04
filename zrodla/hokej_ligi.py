"""Hokej poza NHL: ligi z publicznych (nieudokumentowanych) API stron ligowych.

- HockeyTech (AHL, ECHL, OHL, WHL, QMJHL, PWHL): jedno zapytanie na sezon; wynik końcowy i sposób zakończenia,
  BEZ goli w tercjach i bez strzałów. Klucze w config.toml to publiczne klucze stron lig (są w kodzie tych stron).
- Liiga (Finlandia): jedno zapytanie na sezon; wynik, zakończenie i gole w tercjach.
- SHL (Szwecja): jedno zapytanie na sezon; wynik i zakończenie, bez tercji.

Mecz po dogrywce lub karnych: wynik regulaminowy to remis na poziomie przegranego (zwycięzca ma w wyniku końcowym
jednego gola więcej). Terminarz: mecze nierozegrane z najbliższych 14 dni.

    python -m zrodla.hokej_ligi            (wszystkie ligi z config.toml)
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from dane import baza
from zrodla.wspolne import BladZrodla, pobierz

ZRODLO = "hokej-ligi"
DNI_TERMINARZA = 14


def _mecz(mid, liga, sezon, dzien, start, gosp, gosc, g, a, koniec, okresy=None) -> dict | None:
    if koniec == "REG":
        rg, ra = g, a
    else:
        if abs(g - a) != 1:
            return None           # po dogrywce różnica musi wynosić 1: niespójny zapis pomijamy
        rg = ra = min(g, a)
    okr_g = okr_a = None
    if okresy and (sum(okresy[0]), sum(okresy[1])) == (rg, ra):
        okr_g, okr_a = okresy
    return dict(id=mid, dyscyplina="hokej", liga=liga, sezon=sezon, data=dzien, start_utc=start, gospodarz=gosp, gosc=gosc,
                pkt_g=g, pkt_a=a, reg_g=rg, reg_a=ra, okresy_g=okr_g, okresy_a=okr_a, zakonczenie=koniec, typ="zasadniczy",
                neutralny=0, zrodlo=ZRODLO)


def _plan(mid, liga, sezon, dzien, start, gosp, gosc) -> dict:
    return dict(id=mid, dyscyplina="hokej", liga=liga, sezon=sezon, data=dzien, start_utc=start, gospodarz=gosp, gosc=gosc,
                neutralny=0, zrodlo=ZRODLO)


def _utc(iso: str | None) -> str | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    except ValueError:
        return None


# ---------------------------------------------------------------- HockeyTech

def sezony_hockeytech(j: dict, pierwszy: int) -> list[tuple[str, int]]:
    """Sezony zasadnicze od `pierwszy`: [(id sezonu w źródle, rok rozpoczęcia)]."""
    wynik = []
    for s in j["SiteKit"]["Seasons"]:
        nazwa = s.get("season_name", "").lower()
        if s.get("playoff") != "0" or "regular" not in nazwa or not s.get("start_date"):
            continue
        rok = int(s["start_date"][:4]) - (1 if int(s["start_date"][5:7]) < 7 else 0)
        if rok >= pierwszy:
            wynik.append((s["season_id"], rok))
    return wynik


def parsuj_hockeytech(j: dict, liga: str, kod: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    ile = Counter(k for x in j["SiteKit"]["Schedule"] for k in (x.get("home_team_code"), x.get("visiting_team_code")))
    for x in j["SiteKit"]["Schedule"]:
        if min(ile[x.get("home_team_code")], ile[x.get("visiting_team_code")]) < 10:
            continue              # pojedynczy mecz z drużyną spoza ligi (pokazowy, międzyligowy)
        dzien, gosp, gosc = x.get("date_played"), x.get("home_team_code"), x.get("visiting_team_code")
        if not dzien or not gosp or not gosc:
            continue
        mid, start = f"ht:{kod}:{x['game_id']}", _utc(x.get("GameDateISO8601"))
        if x.get("final") == "1":
            stan = x.get("game_status", "")
            koniec = "SO" if "SO" in stan or x.get("shootout") == "1" else "OT" if "OT" in stan or x.get("overtime") not in ("0", "", None) else "REG"
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(x["home_goal_count"]), int(x["visiting_goal_count"]), koniec)
            if m:
                mecze.append(m)
        elif x.get("started") != "1" and x.get("date_tbd") != "1" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _hockeytech(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    adres = "https://lscluster.hockeytech.com/feed/"
    wspolne = {"feed": "modulekit", "key": ust["klucz"], "client_code": ust["kod"], "fmt": "json"}
    sezony = sezony_hockeytech(pobierz(adres, params={**wspolne, "view": "seasons"}).json(), pierwszy)
    biezacy = max(r for _, r in sezony)
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for sid, rok in sezony:
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        j = pobierz(adres, params={**wspolne, "view": "schedule", "season_id": sid}).json()
        mecze, p = parsuj_hockeytech(j, liga, ust["kod"], rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- Liiga

KONIEC_LIIGA = {"ENDED_DURING_REGULAR_GAME_TIME": "REG", "ENDED_DURING_EXTENDED_GAME_TIME": "OT",
                "ENDED_DURING_WINNING_SHOT_COMPETITION": "SO"}


def parsuj_liiga(j: list, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in j:
        dom, wyj = x["homeTeam"], x["awayTeam"]
        gosp, gosc, start = dom.get("teamName"), wyj.get("teamName"), _utc(x.get("start"))
        if not gosp or not gosc or not start:
            continue
        dzien = (dom.get("gameStartDateTime") or x["start"])[:10]       # dzień według czasu fińskiego
        mid = f"liiga:{sezon}:{x['id']}"       # numery meczów powtarzają się co sezon
        if x.get("ended"):
            koniec = KONIEC_LIIGA.get(x.get("finishedType"))
            if koniec is None:
                continue
            okresy = [[0, 0, 0], [0, 0, 0]]
            for nr, strona in enumerate((dom, wyj)):
                for gol in strona.get("goalEvents") or []:
                    if 1 <= (gol.get("period") or 0) <= 3 and "VT0" not in (gol.get("goalTypes") or []):
                        okresy[nr][gol["period"] - 1] += 1
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(dom["goals"]), int(wyj["goals"]), koniec, okresy)
            if m:
                mecze.append(m)
        elif not x.get("started") and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _liiga(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for rok in range(pierwszy, biezacy + 1):
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        j = pobierz(f"https://liiga.fi/api/v2/games?tournament=runkosarja&season={rok + 1}").json()
        mecze, p = parsuj_liiga(j, liga, rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- SHL

def parsuj_shl(j: dict, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in j.get("gameInfo", []):
        dom, wyj = x["homeTeamInfo"], x["awayTeamInfo"]
        gosp, gosc = (dom.get("names") or {}).get("short", "").strip(), (wyj.get("names") or {}).get("short", "").strip()
        dzien, start = (x.get("startDateTime") or "")[:10], _utc(x.get("rawStartDateTime"))      # dzień według czasu szwedzkiego
        if not gosp or not gosc or not dzien:
            continue
        mid = f"shl:{x['uuid']}"
        if x.get("state") == "post-game":
            koniec = "SO" if x.get("shootout") else "OT" if x.get("overtime") else "REG"
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(dom["score"]), int(wyj["score"]), koniec)
            if m:
                mecze.append(m)
        elif x.get("state") == "pre-game" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _shl(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    adres = "https://www.shl.se/api/sports-v2"
    filtr = pobierz(f"{adres}/season-series-game-types-filter").json()
    seria = next(s["uuid"] for s in filtr["series"] if s["code"] == ust.get("seria", "SHL"))
    rodzaj = next(g["uuid"] for g in filtr["gameType"] if g["code"] == "regular")
    sezony = {int(s["code"]): s["uuid"] for s in filtr["season"] if s["code"].isdigit() and int(s["code"]) >= pierwszy}
    biezacy = max(sezony)
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for rok, uuid in sorted(sezony.items()):
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        j = pobierz(f"{adres}/game-schedule", params={"seasonUuid": uuid, "seriesUuid": seria, "gameTypeUuid": rodzaj,
                                                       "gamePlace": "all", "played": "all"}).json()
        mecze, p = parsuj_shl(j, liga, rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


RODZAJE = {"hockeytech": _hockeytech, "liiga": _liiga, "shl": _shl}


def odswiez(con=None, dzis: date | None = None) -> dict:
    """Wyniki i terminarz każdej ligi z config.toml [hokej.ligi]. Błąd jednej ligi nie zatrzymuje pozostałych."""
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    raport = {}
    for liga, ust in cfg.get("hokej", {}).get("ligi", {}).items():
        try:
            n, plan = RODZAJE[ust["rodzaj"]](con, liga, ust, cfg["ogolne"]["pierwszy_sezon"], dzis)
            raport[liga] = n
            raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, plan, dzis.isoformat())
        except (BladZrodla, ValueError, KeyError, StopIteration, TypeError) as e:
            raport[liga] = f"BŁĄD: {e} (zostają dane z poprzedniego pobrania)"
    return raport


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for k, v in odswiez().items():
        print(f"{k}: {v}")
