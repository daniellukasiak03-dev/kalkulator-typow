"""Ligi europejskie z oficjalnych stron: Polska (plk.pl) i Włochy (legabasket.it). Wspólny zapis jak w zrodla/azja.py.

Nazwy drużyn zmieniają się ze sponsorem, więc drużynę rozpoznajemy po numerze klubu i nosi nazwę z ostatniego meczu.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime

from dane import baza
from zrodla import acb, azja
from zrodla.azja import UTC, _json, _liczba, _mecz
from zrodla.wspolne import BladZrodla, pobierz


def _pary(lista) -> tuple[list, list]:
    """["29:28", "24:11"] -> ([29, 24], [28, 11])."""
    g, a = [], []
    for x in lista or []:
        p, _, q = str(x).partition(":")
        g.append(_liczba(p))
        a.append(_liczba(q))
    return g, a


# ------------------------------------------------------------------ Polska, Orlen Basket Liga (plk.pl)

class PLK:
    kod, minuty, NAZWY, ujednolic = "plk", 40, {}, True
    LIGA = 2                                            # numer ligi na stronie (22 = Puchar Polski, 29 = Superpuchar)
    # klub, który dostał na stronie nowy numer (zmiana spółki): nowy numer -> dawny. Dopisywane ręcznie.
    TEN_SAM_KLUB = {"11309": "1492", "11265": "2310", "11257": "10398"}     # Stal Ostrów, GTK Gliwice, Dziki Warszawa

    @staticmethod
    def numer_sezonu(sezon: int) -> int:
        return sezon - 1997                             # 2023/24 = 26, 2026/27 = 29

    @classmethod
    def parsuj_strone(cls, html: str, sezon: int) -> list[dict]:
        """Mecze ligowe jednego sezonu z danych wszytych w stronę terminarza (wynik, kwarty i dogrywki w jednym zapytaniu)."""
        try:
            tekst = "".join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S))
        except ValueError as e:
            raise BladZrodla(f"strona terminarza PLK ma inną budowę niż dotąd ({e})")
        gry = {}
        for m in re.finditer(r'\{"id":"\d+","seasonId":"', tekst):
            try:
                g = json.JSONDecoder().raw_decode(tekst, m.start())[0]
            except ValueError:
                continue
            gry[g["id"]] = g
        wynik = []
        for g in gry.values():
            try:
                if g["seasonId"] != str(cls.numer_sezonu(sezon)) or g["league"]["id"] != cls.LIGA:
                    continue                            # strona archiwum zawiera też kilka meczów bieżącego sezonu i puchary
                start = datetime.fromisoformat(g["date"].replace("Z", "+00:00"))
                typ = "zasadniczy" if g["round"]["name"].strip() == "Runda Zasadnicza" else "playoff"
                kluby = [cls.TEN_SAM_KLUB.get(str(g[s]["id"]), g[s]["id"]) for s in ("homeTeam", "guestTeam")]
                m = _mecz(g["id"], start, kluby[0], kluby[1], _liczba(g.get("resultHome")), _liczba(g.get("resultGuest")),
                          bool(g.get("isFinished")), typ, nazwa_g=g["homeTeamName"], nazwa_a=g["guestTeamName"])
            except (KeyError, TypeError, ValueError):
                continue
            (kw_g, kw_a), (ot_g, ot_a) = _pary(g.get("quarters")), _pary(g.get("overtime"))
            if len(kw_g) == 4:
                m["szcz"] = (kw_g, kw_a, sum(x or 0 for x in ot_g), sum(x or 0 for x in ot_a), len(ot_g))
            elif m["koniec"]:
                m["dogr"] = len(ot_g)
            wynik.append(m)
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        dzis = date.today()
        biezacy = dzis.year if dzis.month >= 8 else dzis.year - 1
        adres = "https://plk.pl/terminarz" if sezon == biezacy else f"https://plk.pl/archiwum/{cls.numer_sezonu(sezon)}/terminarz"
        return cls.parsuj_strone(pobierz(adres).text, sezon)

    @staticmethod
    def szczegoly(m: dict):
        return m.get("szcz")


# ------------------------------------------------------------------ Włochy, Lega Basket Serie A (legabasket.it)

class LBA:
    kod, minuty, NAZWY, ujednolic = "lba", 40, {}, True
    ADRES = "https://www.legabasket.it/api/championships"
    FAZY = {"RS": (1, 2), "PO": (5, 6, 7)}              # części sezonu zasadniczego i rundy play-off w zapytaniu o kalendarz
    # Numer drużyny zmienia się co sezon, stały jest kod klubu; dwa kluby zmieniły kod: nowy -> dawny.
    TEN_SAM_KLUB = {"CNT": "CAN", "TS": "TRI"}          # Cantù, Trieste

    @staticmethod
    def _pobierz(url: str):
        try:
            return _json(url)
        except BladZrodla:                              # serwer bywa wolny i czasem zwraca nie-JSON: jedna powtórka
            return _json(url)

    @classmethod
    def parsuj_kalendarz(cls, j: dict, typ: str) -> list[dict]:
        wynik = []
        for x in j.get("matches") or []:
            try:
                start = datetime.fromisoformat(x["match_datetime"])
                koniec = str(x.get("game_status")) == "2"
                kluby = [cls.TEN_SAM_KLUB.get(k, k) for k in (x.get("h_club_code") or x["h_team_id"], x.get("v_club_code") or x["v_team_id"])]
                wynik.append(_mecz(x["id"], start, kluby[0], kluby[1], _liczba(x.get("home_final_score")),
                                   _liczba(x.get("visitor_final_score")), koniec, typ,
                                   _liczba(x.get("additional_time")) or 0 if koniec else None,
                                   nazwa_g=x.get("h_team_name"), nazwa_a=x.get("v_team_name")))
            except (KeyError, TypeError, ValueError):
                continue
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        rozgrywki = [c for c in cls._pobierz(f"{cls.ADRES}/get-championships?items=1000&cs_id=1").get("competitions") or []
                     if c.get("year") == sezon and c.get("ctype_code") in cls.FAZY]
        wynik = {}
        for c in rozgrywki:
            for faza in cls.FAZY[c["ctype_code"]]:
                j = cls._pobierz(f"{cls.ADRES}/get-championships-calendar-by-id?id={c['id']}&ph_id={faza}")
                for m in cls.parsuj_kalendarz(j, "zasadniczy" if c["ctype_code"] == "RS" else "playoff"):
                    wynik[m["nr"]] = m
        return list(wynik.values())

    @staticmethod
    def parsuj_szczegoly(j: dict):
        m = j["match"]
        kw_g, kw_a = [_liczba(m.get(f"q{n}_hs")) for n in range(1, 5)], [_liczba(m.get(f"q{n}_vs")) for n in range(1, 5)]
        return kw_g, kw_a, _liczba(m.get("ot_hs")) or 0, _liczba(m.get("ot_vs")) or 0, _liczba(m.get("additional_time")) or 0

    @classmethod
    def szczegoly(cls, m: dict):
        return cls.parsuj_szczegoly(cls._pobierz(f"{cls.ADRES}/get-championships-matches-by-id?id={m['nr']}"))


LIGI = {x.kod: x for x in (PLK, LBA)}
azja.LIGI.update(LIGI)


def odswiez(con=None, dzis: date | None = None) -> dict:
    """Wszystkie ligi z config.toml, [europa.ligi]. Błąd jednej nie zatrzymuje pozostałych."""
    con = con or baza.polacz()
    raport, bledy = {}, []
    for kod, liga in baza.konfiguracja().get("europa", {}).get("ligi", {}).items():
        if kod not in LIGI:
            bledy.append(f"nieznany kod ligi „{kod}” w [europa.ligi]")
            continue
        try:
            w = azja.odswiez_lige(con, kod, liga, dzis, watki=2 if kod == "lba" else 4)
            bledy += w.pop("bledy")
            raport.update(w)
            acb.ujednolic_nazwy(con, liga, ("mecze",))
        except Exception as e:
            raport[liga] = f"BŁĄD: {e} (zostają dane z poprzedniego pobrania)"
    return {**raport, "bledy": bledy[:20]}


if __name__ == "__main__":
    print(odswiez())
