"""Hokej poza NHL: ligi z publicznych (nieudokumentowanych) API stron ligowych.

- HockeyTech (AHL, ECHL, OHL, WHL, QMJHL, PWHL): jedno zapytanie na sezon; wynik końcowy i sposób zakończenia,
  bez strzałów. Gole w tercjach podaje dopiero podsumowanie meczu (jedno zapytanie na mecz): pobierane raz,
  tylko w ligach z `tercje = true` w config.toml. Klucze w config.toml to publiczne klucze stron lig (są w kodzie tych stron).
- Liiga (Finlandia): jedno zapytanie na sezon; wynik, zakończenie i gole w tercjach.
- SHL (Szwecja): jedno zapytanie na sezon; wynik i zakończenie, bez tercji.

Mecz po dogrywce lub karnych: wynik regulaminowy to remis na poziomie przegranego (zwycięzca ma w wyniku końcowym
jednego gola więcej). Terminarz: mecze nierozegrane z najbliższych 14 dni.

    python -m zrodla.hokej_ligi            (wszystkie ligi z config.toml)
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from dane import baza
from zrodla.wspolne import NAGLOWKI, BladZrodla, pobierz

ZRODLO = "hokej-ligi"
ZRODLO_TERCJI = "hokej-ligi-tercje"      # w tabeli pobrania: mecze, których tercji źródło nie podaje zgodnie z wynikiem
DNI_NA_TERCJE = 14                       # tak długo ponawiamy mecz, którego podsumowanie nie jest jeszcze gotowe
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

def sezony_hockeytech(j: dict, pierwszy: int, wzor: str = "regular") -> list[tuple[str, int]]:
    """Sezony zasadnicze od `pierwszy`: [(id sezonu w źródle, rok rozpoczęcia)]. `wzor`: po czym poznać sezon zasadniczy
    w nazwie (USHL nazywa go samym „2026-27")."""
    wynik = []
    for s in j["SiteKit"]["Seasons"]:
        nazwa = s.get("season_name", "").lower()
        if s.get("playoff") != "0" or not re.search(wzor, nazwa) or not s.get("start_date"):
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
    sezony = sezony_hockeytech(pobierz(adres, params={**wspolne, "view": "seasons"}).json(), pierwszy, ust.get("sezon", "regular"))
    biezacy = max(r for _, r in sezony)
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for sid, rok in sezony:
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        j = pobierz(adres, params={**wspolne, "view": "schedule", "season_id": sid}).json()
        mecze, p = parsuj_hockeytech(j, liga, ust["kod"], rok, dzis.isoformat())
        zachowaj_tercje(con, mecze)
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    if ust.get("tercje"):
        pobierz_tercje(con, liga, ust, dzis)
    return n, plan


def zachowaj_tercje(con, mecze: list[dict]) -> None:
    """Lista sezonu nie ma tercji: przenosi do nowych wierszy tercje pobrane wcześniej (o ile wynik się nie zmienił)."""
    stare = {r["id"]: r for r in con.execute("SELECT id, reg_g, reg_a, okresy_g, okresy_a FROM mecze WHERE liga=? AND okresy_g IS NOT NULL",
                                             (mecze[0]["liga"],))} if mecze else {}
    for m in mecze:
        s = stare.get(m["id"])
        if s and (s["reg_g"], s["reg_a"]) == (m["reg_g"], m["reg_a"]):
            m["okresy_g"], m["okresy_a"] = s["okresy_g"], s["okresy_a"]


def parsuj_tercje(j: dict) -> tuple[list[int], list[int]] | None:
    """Gole w trzech tercjach (gospodarz, gość) z podsumowania meczu; None, gdy źródło ich nie podaje."""
    try:
        g = j["GC"]["Gamesummary"]["goalsByPeriod"]
        return [int(g["home"][k]) for k in "123"], [int(g["visitor"][k]) for k in "123"]
    except (KeyError, TypeError, ValueError):
        return None


def pobierz_tercje(con, liga: str, ust: dict, dzis: date, watki: int = 4) -> int:
    """Uzupełnia gole w tercjach meczów, które ich nie mają. Tercje niezgodne z wynikiem regulaminowym są pomijane:
    świeży mecz czeka na następne odświeżenie, starszy jest oznaczany i nie jest pobierany ponownie."""
    pominiete = {r[0] for r in con.execute("SELECT klucz FROM pobrania WHERE zrodlo=?", (ZRODLO_TERCJI,))}
    wiersze = [r for r in con.execute("SELECT id, data, reg_g, reg_a FROM mecze WHERE liga=? AND okresy_g IS NULL ORDER BY data DESC", (liga,))
               if r["id"] not in pominiete]
    swieze = (dzis - timedelta(days=DNI_NA_TERCJE)).isoformat()

    def jeden(r):
        try:
            return r, parsuj_tercje(pobierz("https://lscluster.hockeytech.com/feed/", params={
                "feed": "gc", "tab": "gamesummary", "game_id": r["id"].rsplit(":", 1)[1],
                "key": ust["klucz"], "client_code": ust["kod"], "fmt": "json"}).json()), False
        except (BladZrodla, ValueError):
            return r, None, True

    n = 0
    with ThreadPoolExecutor(watki) as pula:
        for r, okr, blad in pula.map(jeden, wiersze):
            if blad:
                continue            # błąd połączenia: spróbujemy przy następnym odświeżeniu
            if okr and (sum(okr[0]), sum(okr[1])) == (r["reg_g"], r["reg_a"]):
                con.execute("UPDATE mecze SET okresy_g=?, okresy_a=? WHERE id=?", (json.dumps(okr[0]), json.dumps(okr[1]), r["id"]))
                n += 1
            elif r["data"] < swieze:
                baza.oznacz_pobranie(con, ZRODLO_TERCJI, r["id"], "bez-tercji")
    con.commit()
    return n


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

def parsuj_shl(j: dict, liga: str, sezon: int, dzis: str, prefiks: str = "shl") -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in j.get("gameInfo", []):
        dom, wyj = x["homeTeamInfo"], x["awayTeamInfo"]
        gosp, gosc = (dom.get("names") or {}).get("short", "").strip(), (wyj.get("names") or {}).get("short", "").strip()
        dzien, start = (x.get("startDateTime") or "")[:10], _utc(x.get("rawStartDateTime"))      # dzień według czasu szwedzkiego
        if not gosp or not gosc or not dzien:
            continue
        mid = f"{prefiks}:{x['uuid']}"
        if x.get("state") == "post-game":
            koniec = "SO" if x.get("shootout") else "OT" if x.get("overtime") else "REG"
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(dom["score"]), int(wyj["score"]), koniec)
            if m:
                mecze.append(m)
        elif x.get("state") == "pre-game" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _shl(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    adres = f"https://{ust.get('strona', 'www.shl.se')}/api/sports-v2"        # SDHL: to samo API na stronie www.sdhl.se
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
        mecze, p = parsuj_shl(j, liga, rok, dzis.isoformat(), ust.get("prefiks", "shl"))
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- pliki „hokejovyzapis" (Czechy, DEL, ICE, EIHL, Dania)

FAZY_POZA_SEZONEM = ("play-off", "playoff", "předkolo", "o udržení", "baráž", "pre-season", "příprav")


def _lokalny(tekst: str, strefa: str) -> tuple[str, str]:
    """„2026-09-16 18:00:00" w czasie ligi -> (dzień, początek w UTC)."""
    t = datetime.strptime(tekst[:16], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(strefa))
    return t.date().isoformat(), t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def parsuj_zapis(j: dict, liga: str, prefiks: str, sezon: int, dzis: str, strefa: str, nazwy: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Jeden plik = cały sezon. `nazwy`: numer drużyny -> nazwa z najnowszego sezonu (sponsor w nazwie się zmienia)."""
    mecze, plan, nazwy = [], [], nazwy or {}
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in j.get("matches") or []:
        if any(f in (x.get("league_part_name") or "").lower() for f in FAZY_POZA_SEZONEM):
            continue
        try:
            dzien, start = _lokalny(x["start_date"], strefa)
            gosp, gosc = nazwy.get(x["home"]["id"]) or x["home"]["name"], nazwy.get(x["guest"]["id"]) or x["guest"]["name"]
        except (KeyError, TypeError, ValueError):
            continue
        mid = f"{prefiks}:{x['id']}"
        if x.get("status") == "AFTER_MATCH":
            w = x.get("results") or {}
            if w.get("contumacy"):
                continue                                # walkower
            try:
                s = w["score"]
                okresy = [[int(s[k][strona]) for k in ("first_period", "second_period", "third_period")] for strona in ("score_home", "score_guest")]
                koniec = "SO" if w.get("shooting") else "OT" if w.get("extra_time") else "REG"
                m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(s["final"]["score_home"]), int(s["final"]["score_guest"]), koniec, okresy)
            except (KeyError, TypeError, ValueError):
                continue
            if m:
                mecze.append(m)
        elif x.get("status") == "BEFORE_MATCH" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _zapis(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    pliki = {}
    for rok in range(pierwszy, biezacy + 1):            # jeden mały plik na sezon: pobieramy zawsze wszystkie
        try:
            pliki[rok] = pobierz(f"https://s3-eu-west-1.amazonaws.com/{ust['zasob']}/league-matches/{rok}/{ust['numer']}.json").json()
        except BladZrodla:
            if rok == biezacy:
                raise                                   # starszego sezonu może w źródle nie być (Dania), bieżący musi być
    nazwy = {}
    for rok in sorted(pliki):                           # nazwa z najnowszego sezonu wygrywa
        for x in pliki[rok].get("matches") or []:
            for strona in ("home", "guest"):
                if (x.get(strona) or {}).get("id") is not None and x[strona].get("name"):
                    nazwy[x[strona]["id"]] = " ".join(x[strona]["name"].replace(", a.s.", "").split())
    n, plan = 0, []
    for rok, j in sorted(pliki.items()):
        mecze, p = parsuj_zapis(j, liga, ust["prefiks"], rok, dzis.isoformat(), ust.get("strefa", "Europe/Prague"), nazwy)
        n += baza.zapisz_mecze(con, mecze)
        plan += p
    return n, plan


# ---------------------------------------------------------------- KHL (API aplikacji mobilnej ligi)

KHL_NAZWY = {34: "Avangard Omsk", 190: "Avtomobilist Yekaterinburg", 418: "Admiral Vladivostok", 53: "Ak Bars Kazan", 54: "Amur Khabarovsk",
             198: "Barys Astana", 719: "Dynamo Moscow", 207: "Dinamo Minsk", 568: "Shanghai Dragons", 66: "Lada Togliatti",
             1: "Lokomotiv Yaroslavl", 37: "Metallurg Magnitogorsk", 71: "Neftekhimik Nizhnekamsk", 38: "Salavat Yulaev Ufa",
             56: "Severstal Cherepovets", 29: "Sibir Novosibirsk", 24: "SKA St. Petersburg", 7: "Spartak Moscow", 26: "Torpedo Nizhny Novgorod",
             25: "Traktor Chelyabinsk", 451: "HC Sochi", 2: "CSKA Moscow"}
KHL_NAZWY_PO_NAZWIE = {"Витязь": "Vityaz", "Куньлунь РС": "Shanghai Dragons", "Куньлунь": "Shanghai Dragons"}


def _para(tekst) -> tuple[int, int] | None:
    try:
        a, b = str(tekst).split(":")
        return int(a), int(b)
    except (TypeError, ValueError):
        return None


def parsuj_khl(j: list, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for e in j:
        x = e.get("event") or {}
        try:
            t = datetime.fromtimestamp(x["start_at"] / 1000, timezone.utc)
            nazwa = lambda d: KHL_NAZWY.get(d.get("khl_id")) or KHL_NAZWY_PO_NAZWIE.get(d["name"]) or d["name"]
            gosp, gosc = nazwa(x["team_a"]), nazwa(x["team_b"])
        except (KeyError, TypeError, ValueError):
            continue
        dzien, start = t.astimezone(ZoneInfo("Europe/Moscow")).date().isoformat(), t.strftime("%Y-%m-%dT%H:%MZ")
        mid = f"khl:{x.get('khl_id') or x.get('id')}"
        if x.get("game_state_key") == "finished":
            if re.search(r"Див\.|Stars|Зв[её]зд", gosp + gosc):
                continue                                # Mecz Gwiazd
            wynik, s = _para(x.get("score")), x.get("scores") or {}
            tercje = [_para(s.get(k)) for k in ("first_period", "second_period", "third_period")]
            if not wynik:
                continue
            okresy = [[p[0] for p in tercje], [p[1] for p in tercje]] if all(tercje) else None
            koniec = "SO" if s.get("bullitt") else "OT" if s.get("overtime") else "REG"
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, wynik[0], wynik[1], koniec, okresy)
            if m:
                mecze.append(m)
        elif x.get("game_state_key") == "not_yet_started" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _khl(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    adres = "https://khl.api.webcaster.pro/api/khl_mobile"
    etapy = {int(s["season"][:4]): s["id"] for s in pobierz(f"{adres}/data").json()["stages_v2"]
             if s.get("type") == "regular" and str(s.get("season", ""))[:4].isdigit() and int(s["season"][:4]) >= pierwszy}
    biezacy = max(etapy)
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for rok, etap in sorted(etapy.items()):
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        okno = ""
        ostatni = con.execute("SELECT MAX(data) FROM mecze WHERE liga=? AND sezon=?", (liga, rok)).fetchone()[0]
        if rok == biezacy and ostatni:                  # sezon już w bazie: tylko mecze od tygodnia przed ostatnim zapisanym
            od = datetime.fromisoformat(ostatni).replace(tzinfo=timezone.utc) - timedelta(days=7)
            do = datetime(dzis.year, dzis.month, dzis.day, tzinfo=timezone.utc) + timedelta(days=DNI_TERMINARZA + 2)
            okno = f"&q[start_at_gt_time_from_unixtime]={int(od.timestamp())}&q[start_at_lt_time_from_unixtime]={int(do.timestamp())}"
        wszystko = []
        for strona in range(1, 120):                    # 16 meczów na stronę, pusta strona kończy
            j = pobierz(f"{adres}/events_v2?stage_id={etap}&order_direction=asc&page={strona}{okno}").json()
            if not j:
                break
            wszystko += j
        mecze, p = parsuj_khl(wszystko, liga, rok, dzis.isoformat())
        zachowaj_tercje(con, mecze)
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- Szwajcaria, National League (nationalleague.ch)

def parsuj_nl(j: list, liga: str, sezon: int, dzis: str, ile_zasadniczych: int | None = None) -> tuple[list[dict], list[dict]]:
    """Źródło nie oznacza play-off: sezon zasadniczy to pierwsze `ile_zasadniczych` meczów ligowych według daty."""
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    ligowe = sorted((x for x in j if not x.get("isExhibition") and str(x.get("gameId", ""))[4:8] == "1105" and x.get("date")
                     and x.get("status") != "canceled"), key=lambda x: x["date"])
    u_siebie = Counter(x.get("homeTeamId") for x in ligowe)
    druzyny = {d for d, n in u_siebie.items() if n >= 10}                  # bez drużyny z niższej ligi, która grała tylko baraż
    if ile_zasadniczych is None:
        ile_zasadniczych = len(druzyny) * (len(druzyny) - 1) * 2            # każdy z każdym cztery razy
    for x in ligowe[:ile_zasadniczych]:
        t = datetime.fromisoformat(x["date"]).astimezone(timezone.utc)
        dzien, start = t.astimezone(ZoneInfo("Europe/Zurich")).date().isoformat(), t.strftime("%Y-%m-%dT%H:%MZ")
        gosp, gosc, mid = x.get("homeTeamName"), x.get("awayTeamName"), f"nlch:{x['gameId']}"
        if not gosp or not gosc:
            continue
        if x.get("status") in ("finished", "end") and x.get("homeTeamResult") is not None:
            koniec = "SO" if x.get("isShootout") else "OT" if x.get("isOvertime") else "REG"
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(x["homeTeamResult"]), int(x["awayTeamResult"]), koniec)
            if m:
                mecze.append(m)
        elif x.get("status") == "beforeStartOfPlay" and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _nl(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for rok in range(pierwszy, biezacy + 1):
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        mecze, p = parsuj_nl(pobierz(f"https://www.nationalleague.ch/api/games?season={rok + 1}").json(), liga, rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- Szwecja, HockeyAllsvenskan

def parsuj_allsvenskan(j: dict, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in j.get("results") or []:
        try:
            dzien, start = _lokalny(f"{x['Date']} {x.get('Time') or '19:00'}", "Europe/Stockholm")
            gosp, gosc, mid = x["HomeTeam"], x["AwayTeam"], f"ha:{x['GameStatnetId']}"
        except (KeyError, TypeError, ValueError):
            continue
        wynik, koniec = x.get("GameResult") or {}, {"FT": "REG", "OT": "OT", "SO": "SO"}.get(x.get("decided_in"))
        if koniec and isinstance(wynik.get("Home"), int) and isinstance(wynik.get("Away"), int):
            t = (x.get("PeriodScores") or [])[:3]
            okresy = [[p.get("Home") for p in t], [p.get("Away") for p in t]] if len(t) == 3 and all(isinstance(v, int) for p in t for v in (p.get("Home"), p.get("Away"))) else None
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, wynik["Home"], wynik["Away"], koniec, okresy)
            if m:
                mecze.append(m)
        elif not x.get("decided_in") and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _wyslij(url: str, tresc: dict, proby: int = 3):
    """Zapytanie POST z JSON-em; serwer bywa wolny, więc długi czas oczekiwania i powtórki."""
    for i in range(proby):
        try:
            return requests.post(url, headers=NAGLOWKI, timeout=90, json=tresc).json()
        except (requests.RequestException, ValueError):
            if i == proby - 1:
                raise


def _allsvenskan(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, plan = 0, []
    for rok in range(pierwszy, biezacy + 1):
        if rok < biezacy and f"{liga}:{rok}" in gotowe:
            continue
        try:
            j = _wyslij("https://hockeyallsvenskan.se/api/game-calendar-list",
                        {"season": str(rok), "league": "HA", "phase": "HA", "page": 1, "page_size": 500})
        except (requests.RequestException, ValueError) as e:
            raise BladZrodla(f"HockeyAllsvenskan {rok}: {e}")
        lata = {str(x.get("Date", ""))[:4] for x in j.get("results") or []}
        if not lata or not lata <= {str(rok), str(rok + 1)}:
            raise BladZrodla(f"HockeyAllsvenskan {rok}: źródło zwróciło inny sezon ({sorted(lata)})")     # nieznany sezon = po cichu bieżący
        mecze, p = parsuj_allsvenskan(j, liga, rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- strony HTML: DEL2, Słowacja, Mestis

def _czysty(html_: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", html_)).split())


def parsuj_del2(strona: str, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for w in strona.split('<div class="games-row ')[1:]:
        m = re.search(r'href="/spiel/[^"]*_(\d+)"[^>]*aria-label="Spielpaarung: (.*?) gegen (.*?) am (\d\d)\.(\d\d)\.(\d{4})(?:, Ergebnis: (\d+) zu (\d+))?"(?: title="Drittel: ([^"]*)")?', w)
        if not m:
            continue
        godz = re.search(r'games-meta-time">(\d\d:\d\d)<', w)
        dzien, start = _lokalny(f"{m.group(6)}-{m.group(5)}-{m.group(4)} {godz.group(1) if godz else '19:30'}", "Europe/Berlin")
        gosp, gosc, mid = html.unescape(m.group(2)), html.unescape(m.group(3)), f"del2:{m.group(1)}"
        if w.startswith("games-row-played") and m.group(7):
            dop = re.search(r'games-score-extra">([^<]*)<', w)
            koniec = {"OT": "OT", "SO": "SO"}.get(dop.group(1).strip()) if dop else "REG"
            if koniec is None:
                continue                                # inne oznaczenie (np. walkower): pomijamy
            tercje = [_para(x.strip()) for x in (m.group(9) or "").split(",")][:3]
            okresy = [[p[0] for p in tercje], [p[1] for p in tercje]] if len(tercje) == 3 and all(tercje) else None
            x = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(m.group(7)), int(m.group(8)), koniec, okresy)
            if x:
                mecze.append(x)
        elif w.startswith("games-row-upcoming") and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def parsuj_slowacja(strona: str, liga: str, sezon: int, dzis: str, nazwy: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Tylko część zasadnicza (nagłówek „Základná časť"); play-off ma na stronie własne nagłówki."""
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for czesc in re.split(r"<h2[^>]*>", strona)[1:]:
        if not _czysty(czesc.split("</h2>")[0]).lower().startswith("základná časť"):
            continue
        for w in re.findall(r'<tr class="fn-tap-row.*?</tr>', czesc, re.S):
            nr = re.search(r"/match/(\d+)", w)
            druzyny = re.findall(r'<span class="hidden-xs">\s*<img[^>]*title="([^"]*)"', w)
            skroty = re.findall(r'<span class="visible-xs competitor-img">\s*<img[^>]*>\s*([^<\s]+)\s*</span>', w)
            d = re.search(r"(\d\d)\.(\d\d)\.(\d{4})", w)
            godz = re.search(r'hover-hide ">\s*(\d\d:\d\d)\s*<', w)
            if not nr or len(druzyny) != 2 or not d:
                continue
            dzien, start = _lokalny(f"{d.group(3)}-{d.group(2)}-{d.group(1)} {godz.group(1) if godz else '18:00'}", "Europe/Bratislava")
            gosp, gosc, mid = " ".join(html.unescape(druzyny[0]).split()), " ".join(html.unescape(druzyny[1]).split()), f"svk:{nr.group(1)}"
            if nazwy is not None and len(skroty) == 2:     # drużyna = trzyliterowy skrót; nazwa ze sponsorem z najnowszego sezonu
                nazwy[skroty[0]], nazwy[skroty[1]] = gosp, gosc
                gosp, gosc = "\x00" + skroty[0], "\x00" + skroty[1]
            blok = w.split("game-clash-result", 2)[1] if w.count("game-clash-result") >= 2 else ""
            gole = re.findall(r'matchresult">(\d+)<', blok)
            if len(gole) == 2:
                dop = re.search(r'class="nopadding font-small">\s*([^<\s]+)\s*<', blok)
                koniec = {"pp": "OT", "sn": "SO"}.get(dop.group(1)) if dop else "REG"
                if koniec is None:
                    continue                            # kont. = walkower
                x = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(gole[0]), int(gole[1]), koniec)
                if x:
                    mecze.append(x)
            elif dzis <= dzien <= do:
                plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def parsuj_mestis(strona: str, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for d, w in re.findall(r'<tr data-time="(\d{8})">(.*?)</tr>', strona, re.S):
        pola = re.findall(r"<td[^>]*>(.*?)</td>", w, re.S)
        nr = re.search(r'href="[^"]*/(\d+)/"', w)
        if len(pola) < 7 or not nr:
            continue
        para = _czysty(pola[3]).split(" - ")
        godz = re.search(r"\d\d?:\d\d", _czysty(pola[2]))
        if len(para) != 2:
            continue
        dzien, start = _lokalny(f"{d[:4]}-{d[4:6]}-{d[6:]} {(godz.group(0) if godz else '18:30').zfill(5)}", "Europe/Helsinki")
        gosp, gosc, mid = para[0].strip(), para[1].strip(), f"mestis:{sezon}:{nr.group(1)}"       # numery meczów powtarzają się co sezon
        wynik = re.match(r"(\d+) — (\d+)$", _czysty(pola[5]))
        if wynik:
            koniec = {"": "REG", "JA": "OT", "VL": "SO"}.get(_czysty(pola[6]))
            if koniec is None:
                continue
            x = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, int(wynik.group(1)), int(wynik.group(2)), koniec)
            if x:
                mecze.append(x)
        elif dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


PARSERY_STRON = {"del2": parsuj_del2, "slowacja": parsuj_slowacja, "mestis": parsuj_mestis}


def _strona(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    """Jedna strona HTML na sezon. Adres z `adres` w config.toml: {numer} bierze się z tabeli `sezony` (rok -> numer
    rozgrywek na stronie, nowy sezon dopisuje się ręcznie), {sezon} to np. 2026-2027."""
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    numery = {int(k): v for k, v in (ust.get("sezony") or {}).items()}
    if numery and biezacy not in numery:
        raise BladZrodla(f"brak numeru rozgrywek sezonu {biezacy} w config.toml ([hokej.ligi], sezony)")
    n, plan, zebrane = 0, [], []
    nazwy = {} if ust.get("po_skrocie") else None       # po_skrocie: zawsze wszystkie sezony, żeby drużyna miała jedną nazwę
    for rok in range(pierwszy, biezacy + 1):
        if (rok < biezacy and f"{liga}:{rok}" in gotowe and nazwy is None) or (numery and rok not in numery):
            continue
        tekst = pobierz(ust["adres"].format(numer=numery.get(rok), sezon=f"{rok}-{rok + 1}")).content.decode("utf-8", "replace")
        mecze, p = PARSERY_STRON[ust["parser"]](tekst, liga, rok, dzis.isoformat(), *([nazwy] if nazwy is not None else []))
        if not mecze and rok < biezacy:
            raise BladZrodla(f"{liga} {rok}: strona nie zawiera meczów (zmieniła się budowa strony?)")
        zebrane.append((rok, mecze))
        plan += p
    for rok, mecze in zebrane:
        for m in mecze + plan:
            for strona in ("gospodarz", "gosc"):
                if m[strona].startswith("\x00"):
                    m[strona] = nazwy[m[strona][1:]]
                m[strona] = (ust.get("nazwy") or {}).get(m[strona], m[strona])     # klub, który zmienił i nazwę, i skrót
        zachowaj_tercje(con, mecze)
        n += baza.zapisz_mecze(con, mecze)
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


# ---------------------------------------------------------------- Francja, Ligue Magnus

def parsuj_magnus(j: dict, liga: str, sezon: int, dzis: str) -> tuple[list[dict], list[dict]]:
    mecze, plan = [], []
    do = (date.fromisoformat(dzis) + timedelta(days=DNI_TERMINARZA)).isoformat()
    for x in (j.get("data") or {}).get("data") or []:
        try:
            dzien, start = _lokalny(x["date_rencontre"], "Europe/Paris")
            dom, wyj = x["receveur"], x["visiteur"]
            gosp, gosc, mid = dom["libelle_complet"], wyj["libelle_complet"], f"magnus:{x['id']}"
        except (KeyError, TypeError, ValueError):
            continue
        if x.get("etat") == "T":
            gole = {s.get("equipe_id"): s.get("score") for s in x.get("score") or []}
            koniec = {"S": "REG", "PRL": "OT", "TAB": "SO"}.get(x.get("victoire_par"))
            if koniec is None or not isinstance(gole.get(dom["id"]), int) or not isinstance(gole.get(wyj["id"]), int):
                continue
            m = _mecz(mid, liga, sezon, dzien, start, gosp, gosc, gole[dom["id"]], gole[wyj["id"]], koniec)
            if m:
                mecze.append(m)
        elif x.get("etat") is None and dzis <= dzien <= do:
            plan.append(_plan(mid, liga, sezon, dzien, start, gosp, gosc))
    return mecze, plan


def _magnus(con, liga: str, ust: dict, pierwszy: int, dzis: date) -> tuple[int, list[dict]]:
    adres = "https://liguemagnus.com/wp-admin/admin-ajax.php"
    biezacy = dzis.year if dzis.month >= 7 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    rozgrywki = {}
    for c in _lista(pobierz(f"{adres}?action=get_competition_by_type&id_type=1").json()):
        if isinstance(c.get("saison"), int):
            rozgrywki[c["saison"] - 1] = c["id"]
    n, plan = 0, []
    for rok in range(pierwszy, biezacy + 1):
        if (rok < biezacy and f"{liga}:{rok}" in gotowe) or rok not in rozgrywki:
            continue
        fazy = _lista(pobierz(f"{adres}?action=get_phases&competition_id={rozgrywki[rok]}").json())
        faza = next(f["id"] for f in fazy if "guli" in str(f.get("libelle", "")).lower())          # „Saison régulière"
        j = pobierz(f"{adres}?action=get_rencontres&competition_id={rozgrywki[rok]}&phase_id={faza}&par_page=1000").json()
        if not isinstance(j, dict) or not isinstance(j.get("data"), dict):      # np. „Aucune donnée disponible": archiwum bywa niedostępne
            odmowa = f"sezon {rok}: {str(j)[:120]}"
            if rok < biezacy:
                print(f"[hokej] {liga}, {odmowa}. Pomijam, ponowię przy następnym odświeżaniu.")
                continue                                # bez oznaczania jako pobrany; nowsze sezony idą dalej
            raise BladZrodla(odmowa)
        mecze, p = parsuj_magnus(j, liga, rok, dzis.isoformat())
        n += baza.zapisz_mecze(con, mecze)
        plan += p
        baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
    return n, plan


def _lista(j) -> list:
    """Odpowiedź WordPressa: lista albo {"data": lista} albo {"data": {"data": lista}}."""
    while isinstance(j, dict):
        j = j.get("data")
    if j and not isinstance(j, list):                  # odmowa przychodzi jako sam tekst zamiast listy
        raise BladZrodla(f"zamiast listy przyszło: {str(j)[:150]}")
    return j or []


RODZAJE = {"hockeytech": _hockeytech, "liiga": _liiga, "shl": _shl, "zapis": _zapis, "khl": _khl, "nl": _nl, "allsvenskan": _allsvenskan,
           "strona": _strona, "magnus": _magnus}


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
        except Exception as e:                         # także nieprzewidziany kształt odpowiedzi: pozostałe ligi idą dalej
            raport[liga] = f"BŁĄD: {type(e).__name__}: {e} (zostają dane z poprzedniego pobrania)"
    return raport


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for k, v in odswiez().items():
        print(f"{k}: {v}")
