"""Hiszpania, Liga ACB (Liga Endesa): strona kalendarza acb.com.

Jedno zapytanie na sezon: wszystkie mecze z wynikiem końcowym, liczbą dogrywek i terminarzem. Wyników kwart tam nie ma,
więc typy na kwarty i połowy nie są liczone, a w meczu z dogrywką wynik po 4 kwartach zostaje pusty (wiadomo tylko,
że był remis). Nazwy drużyn zmieniają się ze sponsorem: drużynę rozpoznajemy po numerze klubu i nosi ostatnią nazwę.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dane import baza
from zrodla.wspolne import BladZrodla, pobierz

ZRODLO = "acb.com"
ADRES = "https://acb.com/es/liga/calendario?temporada={}"
MINUTY = 40
MADRYT, UTC = ZoneInfo("Europe/Madrid"), ZoneInfo("UTC")


def id_sezonu(rok: int) -> int:
    """Numer sezonu na stronie ACB: 2026/27 = 91, 2025/26 = 90, ... (1983/84 = 48)."""
    return rok - 1935


def _tablica(tekst: str, klucz: str, przed: int | None = None):
    """Tablica JSON spod klucza: pierwsza w tekście albo ostatnia przed pozycją `przed`. Zwraca (tablica, pozycja)."""
    znak = f'"{klucz}":['
    i = tekst.index(znak) if przed is None else tekst.rindex(znak, 0, przed)
    return json.JSONDecoder().raw_decode(tekst, i + len(znak) - 1)[0], i


def parsuj_sezon(html: str, sezon: int, liga: str, dzis: str) -> tuple[list[dict], list[dict]]:
    """Zwraca (mecze rozegrane, mecze przyszłe) ze strony kalendarza jednego sezonu."""
    p = html.replace('\\"', '"')
    try:
        kolejki, i = _tablica(p, "rounds")
        druzyny = _tablica(p, "teams", i)[0]
    except ValueError as e:
        raise BladZrodla(f"strona kalendarza ACB ma inną budowę niż dotąd ({e})")

    def druzyna(x):
        if isinstance(x, str):      # odwołanie do pozycji na liście drużyn, np. "$4f:props:data:teams:7"
            x = druzyny[int(re.search(r"teams:(\d+)$", x).group(1))]
        return x["fullName"].strip(), int(x["clubId"])

    rozegrane, przyszle = [], []
    for k in kolejki:
        for m in k.get("matches") or []:
            try:
                (gosp, kg), (gosc, ka) = druzyna(m["homeTeam"]), druzyna(m["awayTeam"])
                start = datetime.fromisoformat(m["startDateTime"].replace("Z", "+00:00"))
                wspolne = dict(id=f"acb:{m['id']}", dyscyplina="koszykowka", liga=liga, sezon=sezon,
                               data=start.astimezone(MADRYT).date().isoformat(),
                               start_utc=start.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"),
                               gospodarz=gosp, gosc=gosc, neutralny=0, zrodlo=ZRODLO)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                continue
            if m.get("matchStatus") != "FINALIZED":
                if wspolne["data"] >= dzis:
                    przyszle.append(wspolne)
                continue
            pg, pa, dogr = m.get("homeTeamScore"), m.get("awayTeamScore"), max(int(m.get("currentQuarter") or 4) - 4, 0)
            if pg is None or pa is None or pg == pa:
                continue        # niespójny zapis: nie zgadujemy
            rozegrane.append(dict(
                wspolne, pkt_g=int(pg), pkt_a=int(pa), reg_g=None if dogr else int(pg), reg_a=None if dogr else int(pa),
                okresy_g=None, okresy_a=None, zakonczenie="OT" if dogr else "REG",
                typ="zasadniczy" if k.get("subphase") is None else "playoff",
                staty={"dogrywki": dogr, "minuty": MINUTY, "klub_g": kg, "klub_a": ka}))
    return rozegrane, przyszle


def ujednolic_nazwy(con, liga: str, tabele: tuple = ("mecze", "mecze_dawne")) -> int:
    """Drużyna nosi nazwę z ostatniego meczu klubu o tym samym numerze (sponsor w nazwie zmienia się co sezon)."""
    ostatnia: dict = {}
    for t in tabele:
        for r in con.execute(f"SELECT data, gospodarz, gosc, staty FROM {t} WHERE liga=? ORDER BY data", (liga,)):
            s = json.loads(r["staty"] or "{}")
            for nazwa, klub in ((r["gospodarz"], s.get("klub_g")), (r["gosc"], s.get("klub_a"))):
                if klub is not None and r["data"] >= ostatnia.get(klub, ("", ""))[0]:
                    ostatnia[klub] = (r["data"], nazwa)
    n = 0
    for t in tabele:
        for klub, (_, nazwa) in ostatnia.items():
            for kol, pole in (("gospodarz", "klub_g"), ("gosc", "klub_a")):
                n += con.execute(f"UPDATE {t} SET {kol}=? WHERE liga=? AND {kol}<>? AND json_extract(staty, '$.{pole}')=?",
                                 (nazwa, liga, nazwa, klub)).rowcount
    con.commit()
    return n


def nazwa_ligi() -> str | None:
    return baza.konfiguracja().get("acb", {}).get("liga")


def odswiez(con=None, dzis: date | None = None) -> dict:
    liga = nazwa_ligi()
    if not liga:
        return {}
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    biezacy = dzis.year if dzis.month >= 8 else dzis.year - 1
    n, bledy, raport = 0, [], {}
    for sezon in range(cfg["ogolne"]["pierwszy_sezon"], biezacy + 1):
        klucz = f"sezon:{sezon}"
        if sezon < biezacy and klucz in baza.pobrane_klucze(con, ZRODLO):
            continue
        try:
            rozegrane, przyszle = parsuj_sezon(pobierz(ADRES.format(id_sezonu(sezon))).text, sezon, liga, dzis.isoformat())
        except (BladZrodla, ValueError, KeyError) as e:
            bledy.append(f"{liga} {sezon}: {e}")
            continue
        n += baza.zapisz_mecze(con, rozegrane)
        baza.oznacz_pobranie(con, ZRODLO, klucz)
        if sezon == biezacy:
            raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, przyszle, dzis.isoformat())
    ujednolic_nazwy(con, liga)
    raport.update({liga: n, "bledy": bledy})
    return raport


if __name__ == "__main__":
    print(odswiez())
