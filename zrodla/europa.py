"""Ligi europejskie z oficjalnych stron: Polska (plk.pl) i Włochy (legabasket.it). Wspólny zapis jak w zrodla/azja.py.

Nazwy drużyn zmieniają się ze sponsorem, więc drużynę rozpoznajemy po numerze klubu i nosi nazwę z ostatniego meczu.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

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


# ------------------------------------------------------------------ Liga Adriatycka (aba-liga.com)

def _tekst(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&nbsp;", " ").strip()


class ABA:
    kod, minuty, NAZWY, ujednolic = "aba", 40, {}, True     # drużynę rozpoznajemy po trzyliterowym skrócie (nazwa zmienia się ze sponsorem)
    strefa = ZoneInfo("Europe/Belgrade")
    ADRES, NUMER = "https://www.aba-liga.com", 1

    @classmethod
    def parsuj_kalendarz(cls, html: str, sezon: int) -> list[dict]:
        wynik = []
        for czesc in html.split('<div class="panel-heading"')[1:]:
            faza = _tekst(czesc.split("</h4>")[0].split("<h4", 1)[-1].split(">", 1)[-1]).upper()
            typ = "zasadniczy" if faza.startswith(("ROUND", "TOP", "PLAY-OUT")) else "playoff"
            for w in re.findall(r"<tr>\s*<td>\s*<p class=\"visible-xs\">.*?</tr>", czesc, re.S):
                k = re.search(r'<p class="visible-xs">\s*<a [^>]*>(.*?)<span>:</span>(.*?)</a>', w, re.S)
                m = re.search(r'<p class="hidden-xs">\s*<a href="[^"]*/match/(\d+)/(\d+)/(\d+)/Overview/[^"]*"[^>]*>(.*?)<span>:</span>(.*?)</a>', w, re.S)
                d = re.search(r'class="locationtable">\s*\w+, (\d\d)\.(\d\d)\.(\d{4})(?: (\d\d):(\d\d))?\s*(?:CES?T)?\s*(?:\([^)]*\))?\s*</td>', w)
                if not m or not d or not k:
                    continue                            # mecz bez drużyn (przyszły play-off) albo z samym zakresem dat
                g, a, nazwa_g, nazwa_a = _tekst(k.group(1)), _tekst(k.group(2)), _tekst(m.group(4)), _tekst(m.group(5))
                if not g or not a or not nazwa_g or not nazwa_a:
                    continue
                start = datetime(int(d.group(3)), int(d.group(2)), int(d.group(1)), int(d.group(4) or 12), int(d.group(5) or 0), tzinfo=cls.strefa)
                p = re.search(r'class="scoretable">\s*(?:<[^>]+>\s*)*(\d+)\s*:\s*(\d+)', w)
                wynik.append(_mecz(f"{sezon}:{m.group(1)}", start, g, a, int(p.group(1)) if p else None, int(p.group(2)) if p else None,
                                   bool(p), typ, nazwa_g=nazwa_g, nazwa_a=nazwa_a))
        return wynik

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        return cls.parsuj_kalendarz(pobierz(f"{cls.ADRES}/calendar/{sezon % 100}/{cls.NUMER}/").text, sezon)

    @staticmethod
    def parsuj_mecz(html: str):
        """Tabela kwart ze strony meczu: nagłówki Q1..Q4 i ewentualne dogrywki, pod nimi „28:20"."""
        t = re.search(r'id="match_cetrtine_rezultat".*?</table>', html, re.S)
        wiersze = re.findall(r"<tr>(.*?)</tr>", t.group(0), re.S) if t else []
        if len(wiersze) < 2:
            return None
        g, a = _pary([_tekst(x).replace(" ", "") for x in re.findall(r"<td>(.*?)</td>", wiersze[1], re.S)])
        if len(g) < 4:
            return None
        return g[:4], a[:4], sum(x or 0 for x in g[4:]), sum(x or 0 for x in a[4:]), len(g) - 4

    @classmethod
    def szczegoly(cls, m: dict):
        sezon, nr = m["nr"].split(":")
        return cls.parsuj_mecz(pobierz(f"{cls.ADRES}/match/{nr}/{int(sezon) % 100}/{cls.NUMER}/Overview/").text)


# ------------------------------------------------------------------ Grecja, GBL (esake.gr)

class GBL:
    kod, minuty, ujednolic = "gbl", 40, True
    strefa = ZoneInfo("Europe/Athens")
    ADRES = "https://www.esake.gr/el/action/EsakeResults?idchampionship={}&idteam=&idseason={}&series={}"
    SEZONY = {2023: "C1AF5EF5", 2024: "4820C134", 2025: "44B80BEB", 2026: "184645B9"}     # numer rozgrywek na stronie; nowy sezon dopisuje się ręcznie
    PLAYOFF = [*range(201, 204), *range(301, 311), *range(401, 406)]
    MIESIACE = {"Ιαν": 1, "Φεβ": 2, "Μαρ": 3, "Απρ": 4, "Μαϊ": 5, "Μαΐ": 5, "Μάι": 5, "Ιουν": 6, "Ιούν": 6, "Ιουλ": 7, "Ιούλ": 7, "Αυγ": 8,
                "Σεπ": 9, "Οκτ": 10, "Νοε": 11, "Δεκ": 12}
    NAZWY = {}

    @classmethod
    def parsuj_kolejke(cls, html: str, sezon: int, typ: str) -> list[dict]:
        wynik = []
        for g in html.split('<div class="esake-program-game">')[1:]:
            d = re.search(r'clock\.svg"[^>]*>\s*\S+ (\d+) (\S+) - (\d+):(\d+)', g)
            kluby = re.findall(r'/dat/esaketeam/([0-9A-F]+)/', g.split("esake-program-game-final-score-wrapper")[-1].split("esake-program-game-hidden-row")[0])
            blok = g.split("esake-program-game-final-score-wrapper")[-1].split("esake-program-game-hidden-row")[0]
            nazwy = [cls.latynka(_tekst(x)) for x in re.findall(r"<span>((?:(?!</span>).)*)</span>", blok, re.S) if not re.match(r"\s*\d+(&nbsp;|\s|-)", x)]
            nr = re.search(r"idgame=([0-9A-F]+)", g)
            if not d or len(kluby) != 2 or d.group(2) not in cls.MIESIACE or not nr:
                continue
            mies = cls.MIESIACE[d.group(2)]
            start = datetime(sezon if mies >= 8 else sezon + 1, mies, int(d.group(1)), int(d.group(3)), int(d.group(4)), tzinfo=cls.strefa)
            p = re.search(r"<span>(\d+)(?:&nbsp;|\s)*-(?:&nbsp;|\s)*(\d+)</span>", g)
            m = _mecz(nr.group(1), start, kluby[0], kluby[1], int(p.group(1)) if p else None, int(p.group(2)) if p else None, bool(p), typ,
                      nazwa_g=(nazwy[0] or None) if len(nazwy) == 2 else None, nazwa_a=(nazwy[1] or None) if len(nazwy) == 2 else None)
            kw = re.findall(r"<tr><td>(\d+)</td><td>(Q\d|[OΟ][TΤ]\d?)</td><td>(\d+)</td></tr>", g)
            if p and len(kw) >= 4:
                m["szcz"] = ([int(x[0]) for x in kw[:4]], [int(x[2]) for x in kw[:4]], sum(int(x[0]) for x in kw[4:]), sum(int(x[2]) for x in kw[4:]), len(kw) - 4)
            elif p:
                m["koniec"] = False                     # wynik bez kwart: nie wiemy, czy była dogrywka, mecz poczeka
            wynik.append(m)
        return wynik

    GRECKIE = dict(zip("ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ", ("A", "V", "G", "D", "E", "Z", "I", "TH", "I", "K", "L", "M", "N", "X", "O", "P", "R", "S", "T", "Y", "F",
                                                       "CH", "PS", "O")))
    AKCENTY = str.maketrans("ΆΈΉΊΌΎΏΪΫ", "ΑΕΗΙΟΥΩΙΥ")

    @classmethod
    def latynka(cls, nazwa: str) -> str:
        """Grecka nazwa drużyny zapisana alfabetem łacińskim, litera po literze (ΠΑΟΚ -> PAOK)."""
        return " ".join("".join(cls.GRECKIE.get(z, z) for z in nazwa.upper().translate(cls.AKCENTY)).split())

    @classmethod
    def _strona(cls, sezon: int, faza: str, seria: int) -> str:
        return pobierz(cls.ADRES.format(cls.SEZONY[sezon], faza, seria)).content.decode("utf-8", "replace")

    @classmethod
    def lista(cls, sezon: int) -> list[dict]:
        if sezon not in cls.SEZONY:
            raise BladZrodla(f"brak numeru rozgrywek sezonu {sezon} w GBL.SEZONY (zrodla/europa.py)")
        wynik = {}
        for seria in range(1, 40):                      # sezon zasadniczy: kolejki aż do pierwszej pustej
            mecze = cls.parsuj_kolejke(cls._strona(sezon, "00000001", seria), sezon, "zasadniczy")
            if not mecze:
                break
            wynik.update({m["nr"]: m for m in mecze})
        for seria in cls.PLAYOFF:
            wynik.update({m["nr"]: m for m in cls.parsuj_kolejke(cls._strona(sezon, "00000002", seria), sezon, "playoff")})
        nazwy = {}                                      # mecz nierozegrany ma na stronie tylko herby: nazwa z ostatniego rozegranego
        for m in sorted(wynik.values(), key=lambda m: m["start"]):
            nazwy.update({m[s]: m[n] for s, n in (("g", "nazwa_g"), ("a", "nazwa_a")) if m[n]})
        for m in wynik.values():
            m["nazwa_g"], m["nazwa_a"] = m["nazwa_g"] or nazwy.get(m["g"]), m["nazwa_a"] or nazwy.get(m["a"])
        return list(wynik.values())

    @staticmethod
    def szczegoly(m: dict):
        return m.get("szcz")


LIGI = {x.kod: x for x in (PLK, LBA, ABA, GBL)}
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
