"""Japonia, B.League: oficjalna strona bleague.jp. Najwyższa liga (B1, od 2026/27 B.PREMIER) i druga (B2, od 2026/27 B.ONE).

Terminarz dnia daje listę meczów (numer meczu, stan, skrócone nazwy japońskie), strona meczu daje wynik z kwartami,
angielskie nazwy i numery klubów. Drużynę rozpoznajemy po numerze klubu; nosi nazwę z ostatniego meczu.
Dogrywka: wynik po 4 kwartach to suma kwart, wynik końcowy zawiera dogrywki.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from dane import baza
from zrodla import acb
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "bleague.jp"
DZIEN = "https://www.bleague.jp/schedule/?tab={}&year={}&mon={:02d}&day={:02d}"
MECZ = "https://www.bleague.jp/game_detail/?ScheduleKey={}&tab=4"
MINUTY = 40
MIESIACE = (9, 10, 11, 12, 1, 2, 3, 4, 5)
DNI_NAPRZOD = 10
# zakładka terminarza -> fragmenty angielskiej nazwy rozgrywek, które liczymy (reszta to Mecze Gwiazd, pokazowe, młodzież)
ROZGRYWKI = {1: ("B1", "PREMIER", "CHAMPIONSHIP"), 2: ("B2", "B.LEAGUE ONE")}
TOKIO, UTC = ZoneInfo("Asia/Tokyo"), ZoneInfo("UTC")
# angielskie nazwy na stronie są pisane wielkimi literami; tu wyjątki, których zwykła zamiana na „Xxxx Yyyy" nie poprawia
NAZWY = {"CHIBAJETS": "Chiba Jets", "SAN-EN NEOPHOENIX": "San-en NeoPhoenix", "SUNROCKERS SHIBUYA": "Sun Rockers Shibuya",
         "YOKOHAMA B-CORSAIRS": "Yokohama B-Corsairs", "FIGHTING EAGLES NAGOYA": "Fighting Eagles Nagoya"}


def nazwa_druzyny(ang: str) -> str:
    ang = " ".join(ang.split())
    return NAZWY.get(ang.upper()) or " ".join(s if s.isupper() and len(s) <= 2 else s.capitalize() for s in ang.split(" "))


def sezon_dnia(d: date) -> int:
    return d.year if d.month >= 8 else d.year - 1


def parsuj_dzien(html: str, dzien: str | None = None) -> tuple[list[dict], dict]:
    """Zwraca (mecze z terminarza dnia, skrócona nazwa japońska -> numer klubu).

    Mecz: numer, data, godzina (czas japoński), skrócone nazwy, czy zakończony. Strona jednego dnia nie ma nagłówka
    z datą (wtedy data = `dzien`); ma go lista całego miesiąca.
    """
    lista = re.search(r'name="club".*?</select>', html, re.S)
    kluby = {n.strip(): int(i) for i, n in re.findall(r'<option value="(\d+)"\s*>([^<]+)', lista.group(0) if lista else "")}
    mecze = []
    for m in re.finditer(r'<span class="title">\s*(\d{4})\.(\d\d)\.(\d\d)|<li class="list-item" id="(\d+)">(.*?)</li>', html, re.S):
        if m.group(1):
            dzien = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            continue
        blok = m.group(5)
        gosp = re.search(r'class="team home">.*?class="team-name">([^<]+)<', blok, re.S)
        gosc = re.search(r'class="team away">.*?class="team-name">([^<]+)<', blok, re.S)
        godz = re.search(r"<span>(\d\d:\d\d)</span>", blok)
        if not (dzien and gosp and gosc):
            continue
        mecze.append(dict(klucz=int(m.group(4)), data=dzien, godzina=godz.group(1) if godz else None,
                          gospodarz=gosp.group(1).strip(), gosc=gosc.group(1).strip(),
                          koniec="FINAL" in blok and "home-score" in blok))
    return mecze, kluby


def parsuj_mecz(html: str, liga: str, zakladka: int = 1) -> dict | None:
    """Mecz ze strony meczu albo None, gdy nie jest zakończony lub zapis jest niespójny (nie zgadujemy)."""
    i = html.find('"HomeTeamNameE"')
    if i < 0:
        return None
    try:
        g = json.JSONDecoder().raw_decode(html, html.rindex("{", 0, i))[0]
        if not (g.get("GameEndedFlg") and g.get("RecordFixedFlg")):
            return None
        start = datetime.fromtimestamp(int(g["GameDateTime"]), UTC)
        pg, pa = int(g["HomeTeamScore"]), int(g["AwayTeamScore"])
        kg = [g.get(f"HomeTeamScore{n:02d}") for n in range(1, 5)]
        ka = [g.get(f"AwayTeamScore{n:02d}") for n in range(1, 5)]
        rozgrywki = (g.get("ConventionNameE") or "").upper()
        if not any(s in rozgrywki for s in ROZGRYWKI[zakladka]):
            return None                                  # Mecz Gwiazd, mecze pokazowe, młodzież
        # dogrywki: numer ostatniej części gry (MaxPeriod zostaje równe 4 także po dogrywce)
        dogr = max(int(g.get("GameCurrentPeriod") or 4), int(g.get("MaxPeriod") or 4)) - 4
        kwarty = all(isinstance(x, int) for x in kg + ka)
        if pg == pa:
            return None
        if kwarty and not dogr and (sum(kg) != pg or sum(ka) != pa):
            kwarty = False                               # kwarty nie sumują się do wyniku: zostaje sam wynik końcowy
        if kwarty and dogr and sum(kg) != sum(ka):
            kwarty = False                               # dogrywka bez remisu po 4 kwartach: zapis kwart jest błędny
        return dict(
            id=f"bleague:{g['ScheduleKey']}", dyscyplina="koszykowka", liga=liga, sezon=int(g["Year"]),
            data=start.astimezone(TOKIO).date().isoformat(), start_utc=start.strftime("%Y-%m-%dT%H:%MZ"),
            gospodarz=nazwa_druzyny(g["HomeTeamNameE"]), gosc=nazwa_druzyny(g["AwayTeamNameE"]), neutralny=0, zrodlo=ZRODLO,
            pkt_g=pg, pkt_a=pa,
            reg_g=sum(kg) if kwarty else (None if dogr else pg), reg_a=sum(ka) if kwarty else (None if dogr else pa),
            okresy_g=kg if kwarty else None, okresy_a=ka if kwarty else None, zakonczenie="OT" if dogr else "REG",
            typ="playoff" if "CHAMPIONSHIP" in rozgrywki or "PLAYOFF" in rozgrywki else "zasadniczy",
            staty={"dogrywki": dogr, "minuty": MINUTY, "klub_g": int(g["HomeTeamID"]), "klub_a": int(g["AwayTeamID"])})
    except (KeyError, TypeError, ValueError):
        return None


def ligi() -> dict:
    """Zakładka terminarza na stronie (1 = najwyższa liga, 2 = druga) -> nazwa ligi w aplikacji."""
    return {int(k): v for k, v in baza.konfiguracja().get("bleague", {}).get("ligi", {}).items() if int(k) in ROZGRYWKI}


def _nazwy_klubow(con, liga: str) -> dict:
    """Numer klubu -> nazwa w bazie (po ujednoliceniu każda drużyna ma jedną)."""
    wynik = {}
    for r in con.execute("SELECT gospodarz, gosc, staty FROM mecze WHERE liga=? ORDER BY data", (liga,)):
        s = json.loads(r["staty"] or "{}")
        wynik[s.get("klub_g")], wynik[s.get("klub_a")] = r["gospodarz"], r["gosc"]
    return wynik


def odswiez(con=None, dzis: date | None = None, watki: int = 4) -> dict:
    """Wszystkie ligi z config.toml, [bleague.ligi]. Błąd jednej nie zatrzymuje pozostałych."""
    con = con or baza.polacz()
    raport, bledy = {}, []
    for zakladka, liga in ligi().items():
        try:
            w = odswiez_lige(con, zakladka, liga, dzis, watki)
            bledy += w.pop("bledy")
            raport.update(w)
        except Exception as e:
            raport[liga] = f"BŁĄD: {e} (zostają dane z poprzedniego pobrania)"
    return {**raport, "bledy": bledy[:20]}


def odswiez_lige(con, zakladka: int, liga: str, dzis: date | None = None, watki: int = 4) -> dict:
    cfg = baza.konfiguracja()
    dzis = dzis or date.today()
    znak = "dzien" if zakladka == 1 else f"dzien{zakladka}"       # klucz pobranego dnia
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    w_bazie = {r[0] for r in con.execute("SELECT id FROM mecze WHERE liga=?", (liga,))}
    lista = [d for d in dni(date(cfg["ogolne"]["pierwszy_sezon"], 9, 1), dzis + timedelta(days=DNI_NAPRZOD))
             if d.month in MIESIACE and not (f"{znak}:{d}" in gotowe and d < dzis - timedelta(days=3))]

    def strona_dnia(d):
        try:
            return d, parsuj_dzien(pobierz(DZIEN.format(zakladka, sezon_dnia(d), d.month, d.day)).text, d.isoformat()), None
        except BladZrodla as e:
            return d, None, str(e)

    def strona_meczu(klucz):
        try:
            return klucz, parsuj_mecz(pobierz(MECZ.format(klucz)).text, liga, zakladka), None
        except BladZrodla as e:
            return klucz, None, str(e)

    n, bledy, bez_zapisu, przyszle, kluby = 0, [], 0, [], {}
    with ThreadPoolExecutor(watki) as pula:
        dni_strony = list(pula.map(strona_dnia, lista))
        for d, wynik, blad in dni_strony:
            if blad:
                bledy.append(f"{d}: {blad}")
                continue
            mecze, k = wynik
            kluby.update(k)
            mecze = [m for m in mecze if m["data"] == d.isoformat()]
            przyszle += [m for m in mecze if not m["koniec"] and d >= dzis]
            nowe, caly = [], True
            for klucz, mecz, blad in pula.map(strona_meczu, [m["klucz"] for m in mecze if m["koniec"] and f"bleague:{m['klucz']}" not in w_bazie]):
                if blad:
                    bledy.append(f"mecz {klucz}: {blad}")
                    caly = False
                elif mecz is None:
                    bez_zapisu += 1
                else:
                    nowe.append(mecz)
            n += baza.zapisz_mecze(con, nowe)
            if caly and d < dzis:
                baza.oznacz_pobranie(con, ZRODLO, f"{znak}:{d}")
    acb.ujednolic_nazwy(con, liga, ("mecze",))
    nazwy, terminarz = _nazwy_klubow(con, liga), []
    for m in przyszle:
        gosp, gosc = nazwy.get(kluby.get(m["gospodarz"])), nazwy.get(kluby.get(m["gosc"]))
        if not (gosp and gosc and m["godzina"]):
            continue                                     # klub bez meczu w bazie (nowy w lidze): model go nie zna
        start = datetime.fromisoformat(f"{m['data']}T{m['godzina']}").replace(tzinfo=TOKIO)
        terminarz.append(dict(id=f"bleague:{m['klucz']}", dyscyplina="koszykowka", liga=liga, sezon=sezon_dnia(dzis),
                              data=m["data"], start_utc=start.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"),
                              gospodarz=gosp, gosc=gosc, neutralny=0, zrodlo=ZRODLO))
    return {liga: n, f"{liga} terminarz": baza.zapisz_terminarz(con, liga, terminarz, dzis.isoformat()),
            f"{liga} mecze bez czytelnego zapisu": bez_zapisu, "bledy": bledy[:20]}


if __name__ == "__main__":
    print(odswiez())
