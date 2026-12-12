"""Ligi azjatyckie z publicznych JSON-ów: Korea KBL, Japonia W League (kobiety), Chiny CBA, Tajwan TPBL.

Każda liga ma dwie funkcje: `lista` (wszystkie mecze sezonu: numer, czas, drużyny, wynik, stan, liczba dogrywek)
i `szczegoly` (kwarty jednego meczu; TPBL ich nie pobiera, bo statystyki meczu ważą tam 600 kB).
Nazwy drużyn w źródłach są po koreańsku, japońsku i chińsku, więc drużynę rozpoznajemy po numerze w źródle,
a angielską nazwę bierzemy z tabel niżej (nieznany numer: nazwa ze źródła).
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from dane import baza
from zrodla.wspolne import NAGLOWKI, BladZrodla, pobierz

ZRODLO = "azja"
DNI_NAPRZOD = 10
UTC = ZoneInfo("UTC")


def _json(url: str, **naglowki):
    try:
        if naglowki:        # KBL wymaga własnych nagłówków
            r = requests.get(url, headers={**NAGLOWKI, **naglowki}, timeout=30)
            if r.status_code != 200:
                raise BladZrodla(f"{url}: HTTP {r.status_code}")
            return r.json()
        return pobierz(url).json()
    except (requests.RequestException, ValueError) as e:
        raise BladZrodla(f"{url}: {e}")


def _mecz(nr, start: datetime, g, a, pkt_g, pkt_a, koniec: bool, typ: str, dogr=None, nazwa_g=None, nazwa_a=None) -> dict:
    return dict(nr=str(nr), start=start, g=str(g), a=str(a), pkt_g=pkt_g, pkt_a=pkt_a, koniec=koniec, typ=typ, dogr=dogr,
                nazwa_g=nazwa_g, nazwa_a=nazwa_a)


def _liczba(x) -> int | None:
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ Korea, KBL (api.kbl.or.kr)

class KBL:
    kod, minuty, strefa = "kbl", 40, ZoneInfo("Asia/Seoul")
    ADRES, NAGL = "https://api.kbl.or.kr", {"Channel": "WEB", "TeamCode": "XX"}
    TYPY = {"01": "zasadniczy", "03": "playoff", "04": "playoff"}       # 13 = puchar, 10 = Mecz Gwiazd, 07 = EASL
    NAZWY = {"66": "Goyang Sono Skygunners", "50": "Changwon LG Sakers", "35": "Seoul Samsung Thunders",
             "64": "Daegu KOGAS Pegasus", "60": "Busan KCC Egis", "55": "Seoul SK Knights", "10": "Ulsan Hyundai Mobis Phoebus",
             "70": "Anyang Jung Kwan Jang Red Boosters", "16": "Wonju DB Promy", "06": "Suwon KT Sonicboom"}

    @classmethod
    def parsuj_liste(cls, j: list) -> list[dict]:
        wynik = []
        for x in j:
            if x.get("seasonGrade") != 1 or x.get("gameCode") not in cls.TYPY:      # 2 = liga rezerw
                continue
            try:
                start = datetime.strptime(x["gameDate"] + (x.get("gameStart") or "0000"), "%Y%m%d%H%M").replace(tzinfo=cls.strefa)
            except (KeyError, ValueError):
                continue
            wynik.append(_mecz(x["gmkey"], start, x["tcodeH"], x["tcodeA"], _liczba(x.get("scoreH")), _liczba(x.get("scoreA")),
                               x.get("isEnded") == 1, cls.TYPY[x["gameCode"]], nazwa_g=x.get("tnameFH"), nazwa_a=x.get("tnameFA")))
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        return cls.parsuj_liste(_json(f"{cls.ADRES}/match/list?fromDate={sezon}0801&toDate={sezon + 1}0731", **cls.NAGL))

    @staticmethod
    def parsuj_szczegoly(j: dict):
        r = j["teamrecords"]
        kw = [[_liczba(r[s].get(f"scoreq{n}")) for n in range(1, 5)] for s in ("home", "away")]
        ot = [[_liczba(x) or 0 for x in (r[s].get("scoreeq") or [])] for s in ("home", "away")]
        return kw[0], kw[1], sum(ot[0]), sum(ot[1]), max(len(ot[0]), len(ot[1]))

    @classmethod
    def szczegoly(cls, m: dict):
        return cls.parsuj_szczegoly(_json(f"{cls.ADRES}/match/{m['nr']}", **cls.NAGL))


# ------------------------------------------------------------------ Japonia, W League kobiet (api.wjbl.01core.app)

class WJBL:
    kod, minuty, strefa = "wjbl", 40, ZoneInfo("Asia/Tokyo")
    ADRES = "https://api.wjbl.01core.app/api"
    NAZWY = {"8": "ENEOS Sunflowers", "10": "Aisin Wings", "11": "Chanson V-Magic", "12": "Denso Iris", "13": "Toyota Antelopes",
             "14": "Tokyo Haneda Vickies", "16": "Yamanashi Queenbees", "18": "Mitsubishi Electric Koalas",
             "26": "Hitachi High-Tech Cougars", "30": "Fujitsu Red Wave", "31": "Toyota Boshoku Sunshine Rabbits",
             "36": "Niigata Albirex BB Rabbits", "204": "Prestige International Aranmare", "232": "Himeji Egrets"}

    @staticmethod
    def typ_etapu(nazwa: str) -> str | None:
        """Najwyższa dywizja: sezon zasadniczy (od 2024/25 „Premia") i play-off. Druga dywizja i baraże odpadają."""
        if "フューチャー" in nazwa or "入替" in nazwa or "オールスター" in nazwa:
            return None
        if "レギュラーシーズン" in nazwa:
            return "zasadniczy"
        return "playoff" if "プレーオフ" in nazwa else None

    @classmethod
    def parsuj_miesiac(cls, j: dict) -> list[dict]:
        wynik = []
        for etap in (j.get("seasons") or {}).values():
            typ = cls.typ_etapu(etap.get("season_full_name") or "")
            if typ is None:
                continue
            for x in etap.get("play_schedules") or []:
                try:
                    start = datetime.strptime(f"{x['game_year']}.{x['game_date']} {x.get('game_start_time') or '00:00'}",
                                              "%Y.%m.%d %H:%M").replace(tzinfo=cls.strefa)
                except (KeyError, ValueError):
                    continue
                if x.get("cancel_flg"):
                    continue
                wynik.append(_mecz(x["play_schedule_id"], start, x["home_team_id"], x["away_team_id"],
                                   _liczba(x.get("home_team_score")), _liczba(x.get("away_team_score")),
                                   x.get("game_status") == "fixed", typ,
                                   nazwa_g=x.get("home_season_team_name"), nazwa_a=x.get("away_season_team_name")))
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        znak = f"{sezon % 100:02d}-{(sezon + 1) % 100:02d}"
        ligi = [x["league_id"] for x in _json(f"{cls.ADRES}/leagues?target=play_schedule")
                if str(x.get("league_title", "")).startswith(znak) and "オールスター" not in x["league_title"]]
        wynik = []
        for lid in ligi:
            for mies in _json(f"{cls.ADRES}/play-schedule-months?league_id={lid}").get("game_months") or []:
                wynik += cls.parsuj_miesiac(_json(f"{cls.ADRES}/play-schedules?league_id={lid}&game_month={mies['game_month']}"))
        return list({m["nr"]: m for m in wynik}.values())

    @staticmethod
    def parsuj_szczegoly(j: dict):
        kw = [[_liczba(j[s].get(f"score_p{n}")) for n in range(1, 5)] for s in ("home", "away")]
        ot = [[_liczba(j[s].get(f"score_ot{n}")) for n in range(1, 5)] for s in ("home", "away")]
        ile = sum(1 for a, b in zip(*ot) if a is not None or b is not None)
        return kw[0], kw[1], sum(x or 0 for x in ot[0]), sum(x or 0 for x in ot[1]), ile

    @classmethod
    def szczegoly(cls, m: dict):
        return cls.parsuj_szczegoly(_json(f"{cls.ADRES}/play-schedule/detail?play_schedule_id={m['nr']}"))


# ------------------------------------------------------------------ Chiny, CBA (JSON serwisu sportowego Tencent)

class CBA:
    kod, minuty, strefa = "cba", 40, ZoneInfo("Asia/Shanghai")
    # Od 2025/26 CBA gra kwarty po 10 minut zamiast 12 (średnia suma punktów spadła z 208 do 179). Starsze sezony to inna gra:
    # model ich nie czyta, leżą w archiwum do historii spotkań.
    pierwszy_sezon = 2025
    LISTA = "https://matchweb.sports.qq.com/matchUnion/list?startTime={}-09-01&endTime={}-07-31&columnId=100008"
    MECZ = "https://app.sports.qq.com/match/statDetail?mid={}"
    NAZWY = {"40304": "Sichuan Blue Whales", "40305": "Zhejiang Guangsha Lions", "40307": "Fujian Sturgeons",
             "40308": "Liaoning Flying Leopards", "40309": "Shanghai Sharks", "40310": "Xinjiang Flying Tigers",
             "40311": "Jilin Northeast Tigers", "40312": "Zhejiang Golden Bulls", "40313": "Guangdong Southern Tigers",
             "40314": "Shenzhen Leopards", "40315": "Guangzhou Loong Lions", "40316": "Tianjin Pioneers", "40317": "Shanxi Loongs",
             "40318": "Shandong Heroes", "40319": "Beijing Ducks", "40320": "Qingdao Eagles", "40321": "Jiangsu Dragons",
             "40322": "Nanjing Monkey Kings", "40323": "Beijing Royal Fighters", "61596": "Ningbo Rockets"}

    @classmethod
    def parsuj_liste(cls, j: dict) -> list[dict]:
        wynik = []
        for dzien in (j.get("data") or {}).values():
            for x in dzien:
                opis = x.get("matchDesc") or ""
                typ = "zasadniczy" if opis.startswith("CBA常规赛") else "playoff" if opis.startswith("CBA季后赛") else None
                if typ is None:         # mecze przedsezonowe, Mecz Gwiazd, liga letnia
                    continue
                try:
                    start = datetime.strptime(x["startTime"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=cls.strefa)
                except (KeyError, ValueError):
                    continue
                dogr = re.search(r"加时(\d)", x.get("quarter") or "")
                # w terminarzu gospodarz stoi po lewej; dla meczu rozegranego potwierdza to strona meczu (pole isHomeTeam)
                wynik.append(_mecz(x["mid"], start, x["leftId"], x["rightId"], _liczba(x.get("leftGoal")), _liczba(x.get("rightGoal")),
                                   x.get("matchPeriod") == "2", typ, int(dogr.group(1)) if dogr else 0,
                                   nazwa_g=x.get("leftName"), nazwa_a=x.get("rightName")))
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        return cls.parsuj_liste(_json(cls.LISTA.format(sezon, sezon + 1)))

    @staticmethod
    def parsuj_szczegoly(j: dict):
        d = j["data"]
        tab = next(s["goals"][0] for s in d["stats"] if s.get("type") == "12")
        glowa, (lewy, prawy) = tab["head"], tab["rows"]
        kw = [[_liczba(w[glowa.index(f"Q{n}")]) for n in range(1, 5)] for w in (lewy, prawy)]
        ot = [i for i, h in enumerate(glowa) if h.upper().startswith("OT")]
        wynik = (kw[0], kw[1], sum(_liczba(lewy[i]) or 0 for i in ot), sum(_liczba(prawy[i]) or 0 for i in ot), len(ot))
        return wynik + ((d.get("teamInfo") or {}).get("isHomeTeam") == "right",)      # ostatnie pole: gospodarz stoi po prawej

    @classmethod
    def szczegoly(cls, m: dict):
        return cls.parsuj_szczegoly(_json(cls.MECZ.format(m["nr"])))


# ------------------------------------------------------------------ Tajwan, TPBL (api.tpbl.basketball)

class TPBL:
    kod, minuty, strefa = "tpbl", 48, ZoneInfo("Asia/Taipei")
    ADRES = "https://api.tpbl.basketball/api"
    ETAPY = {"例行賽": "zasadniczy", "季後挑戰賽": "playoff", "季後賽": "playoff", "冠軍賽": "playoff"}     # 熱身賽 = przedsezonowe
    NAZWY = {"2": "Kaohsiung Aquas", "3": "Formosa Dreamers", "4": "Hsinchu Toplus Lioneers", "5": "Taoyuan Taiwan Beer Leopards",
             "6": "New Taipei CTBC DEA", "7": "New Taipei Kings", "8": "Taipei Taishin Mars"}
    szczegoly = None        # kwarty są tylko w pełnych statystykach meczu (600 kB na mecz): nie pobieramy

    @classmethod
    def parsuj_liste(cls, j: list, etapy: dict) -> list[dict]:
        wynik = []
        for x in j:
            typ = etapy.get(x.get("division_id"))
            if typ is None:
                continue
            try:
                start = datetime.strptime(f"{x['game_date']} {x.get('game_time') or '00:00:00'}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=cls.strefa)
                g, a = x["home_team"], x["away_team"]
            except (KeyError, ValueError):
                continue
            koniec = x.get("status") == "COMPLETED"
            wynik.append(_mecz(x["id"], start, g["id"], a["id"], _liczba(g.get("won_score")), _liczba(a.get("won_score")), koniec,
                               typ, max((_liczba(x.get("round")) or 4) - 4, 0) if koniec else None,
                               nazwa_g=g.get("name"), nazwa_a=a.get("name")))
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        nr = next((s["id"] for s in _json(f"{cls.ADRES}/seasons") if str(s.get("started_at", "")).startswith(str(sezon))), None)
        if nr is None:
            return []           # liga gra od 2024/25
        etapy = {d["id"]: cls.ETAPY[d["name"]] for d in _json(f"{cls.ADRES}/events/{nr}/divisions") if d.get("name") in cls.ETAPY}
        return cls.parsuj_liste(_json(f"{cls.ADRES}/seasons/{nr}/games"), etapy)


LIGI = {x.kod: x for x in (KBL, WJBL, CBA, TPBL)}


# ------------------------------------------------------------------ wspólne: zapis do bazy

def zbuduj(L, liga: str, sezon: int, m: dict, szcz=None) -> dict | None:
    """Wiersz tabeli `mecze` z meczu z listy i (jeśli są) kwart. None, gdy zapis jest niespójny: nie zgadujemy."""
    pg, pa, dogr, g, a = m["pkt_g"], m["pkt_a"], m["dogr"], m["g"], m["a"]
    nazwa_g, nazwa_a = m["nazwa_g"], m["nazwa_a"]
    if pg is None or pa is None or pg == pa:
        return None
    kw_g = kw_a = None
    if szcz:
        kw_g, kw_a, ot_g, ot_a, ile = szcz[:5]
        if len(szcz) > 5 and szcz[5]:                   # gospodarz po prawej stronie listy: zamieniamy strony
            g, a, pg, pa, nazwa_g, nazwa_a = a, g, pa, pg, nazwa_a, nazwa_g
            kw_g, kw_a, ot_g, ot_a = kw_a, kw_g, ot_a, ot_g
        dobre = all(isinstance(x, int) for x in kw_g + kw_a) and sum(kw_g) + ot_g == pg and sum(kw_a) + ot_a == pa \
            and (ile == 0 or sum(kw_g) == sum(kw_a))
        if dobre:
            dogr = ile
        else:
            kw_g = kw_a = None                          # kwarty nie zgadzają się z wynikiem: zostaje sam wynik końcowy
            dogr = ile if dogr is None else dogr
    if dogr is None:
        return None
    start = m["start"]
    return dict(
        id=f"{L.kod}:{m['nr']}", dyscyplina="koszykowka", liga=liga, sezon=sezon, data=start.date().isoformat(),
        start_utc=start.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"),
        gospodarz=L.NAZWY.get(g) or nazwa_g or g, gosc=L.NAZWY.get(a) or nazwa_a or a, neutralny=0, zrodlo=ZRODLO,
        pkt_g=pg, pkt_a=pa, reg_g=sum(kw_g) if kw_g else (None if dogr else pg), reg_a=sum(kw_a) if kw_a else (None if dogr else pa),
        okresy_g=kw_g, okresy_a=kw_a, zakonczenie="OT" if dogr else "REG", typ=m["typ"],
        staty={"dogrywki": dogr, "minuty": L.minuty, **({"klub_g": g, "klub_a": a} if getattr(L, "ujednolic", False) else {})})


def odswiez_lige(con, kod: str, liga: str, dzis: date | None = None, watki: int = 4) -> dict:
    L, cfg = LIGI[kod], baza.konfiguracja()
    dzis = dzis or date.today()
    biezacy = dzis.year if dzis.month >= 8 else dzis.year - 1
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    w_bazie = {r[0] for r in con.execute("SELECT id FROM mecze WHERE liga=?", (liga,))}
    n, bledy, bez_zapisu, raport = 0, [], 0, {}

    def jeden(m):
        try:
            return m, L.szczegoly(m) if L.szczegoly else None, None
        except (BladZrodla, KeyError, ValueError, TypeError, StopIteration, IndexError) as e:
            return m, None, str(e)

    for sezon in range(max(cfg["ogolne"]["pierwszy_sezon"], getattr(L, "pierwszy_sezon", 0)), biezacy + 1):
        klucz = f"{kod}:sezon:{sezon}"
        if sezon < biezacy and klucz in gotowe:
            continue
        try:
            lista = L.lista(sezon)
        except (BladZrodla, KeyError, ValueError, TypeError) as e:
            bledy.append(f"{liga} {sezon}: {e}")
            continue
        nowe, caly = [], True
        with ThreadPoolExecutor(watki) as pula:
            for m, szcz, blad in pula.map(jeden, [m for m in lista if m["koniec"] and f"{kod}:{m['nr']}" not in w_bazie]):
                if blad:
                    bledy.append(f"{liga} mecz {m['nr']}: {blad}")
                    caly = False
                    continue
                wiersz = zbuduj(L, liga, sezon, m, szcz)
                if wiersz is None:
                    bez_zapisu += 1
                else:
                    nowe.append(wiersz)
        n += baza.zapisz_mecze(con, nowe)
        if caly:
            baza.oznacz_pobranie(con, ZRODLO, klucz)
        if sezon == biezacy:
            koniec = dzis + timedelta(days=DNI_NAPRZOD)
            przyszle = [dict(id=f"{kod}:{m['nr']}", dyscyplina="koszykowka", liga=liga, sezon=sezon, data=m["start"].date().isoformat(),
                             start_utc=m["start"].astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"),
                             gospodarz=L.NAZWY.get(m["g"]) or m["nazwa_g"] or m["g"], gosc=L.NAZWY.get(m["a"]) or m["nazwa_a"] or m["a"],
                             neutralny=0, zrodlo=ZRODLO)
                        for m in lista if not m["koniec"] and dzis <= m["start"].date() <= koniec]
            raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, przyszle, dzis.isoformat())
    return {liga: n, **raport, f"{liga} mecze bez czytelnego zapisu": bez_zapisu, "bledy": bledy}


def odswiez(con=None, dzis: date | None = None) -> dict:
    """Wszystkie ligi z config.toml, [azja.ligi]. Błąd jednej nie zatrzymuje pozostałych."""
    con = con or baza.polacz()
    raport, bledy = {}, []
    for kod, liga in baza.konfiguracja().get("azja", {}).get("ligi", {}).items():
        if kod not in LIGI:
            bledy.append(f"nieznany kod ligi „{kod}” w [azja.ligi]")
            continue
        try:
            w = odswiez_lige(con, kod, liga, dzis)
            bledy += w.pop("bledy")
            raport.update(w)
        except Exception as e:
            raport[liga] = f"BŁĄD: {e} (zostają dane z poprzedniego pobrania)"
    return {**raport, "bledy": bledy[:20]}


if __name__ == "__main__":
    print(odswiez())
