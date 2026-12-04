"""Kontuzje i zawieszenia NBA i NHL: nieoficjalne JSON ESPN (jedna lista na ligę).

To lista ogłoszonych braków, a nie potwierdzony skład. „Day-To-Day" znaczy: nie wiadomo, czy zagra.
"""
from __future__ import annotations

import re
from datetime import date

from dane import baza
from zrodla.wspolne import pobierz

ZRODLO = "espn-kontuzje"
ADRESY = {"NBA": "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries",
          "NHL": "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries"}
# ESPN i NHL używają różnych skrótów dla czterech drużyn
SKROTY = {"NHL": {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}, "NBA": {}}


def parsuj(j: dict, liga: str, dzien: str) -> list[dict]:
    wynik = []
    for t in j.get("injuries", []):
        for i in t.get("injuries", []):
            a = i.get("athlete") or {}
            skrot = (a.get("team") or {}).get("abbreviation")
            if not skrot or not a.get("displayName") or not i.get("status"):
                continue
            adres = next((l.get("href", "") for l in a.get("links", []) if "/id/" in l.get("href", "")), "")
            znal = re.search(r"/id/(\d+)", adres)
            szczegoly = i.get("details") or {}
            wynik.append(dict(
                liga=liga, dzien=dzien, druzyna=SKROTY.get(liga, {}).get(skrot, skrot),
                zawodnik_id=znal.group(1) if znal else a["displayName"], zawodnik=a["displayName"],
                pozycja=(a.get("position") or {}).get("abbreviation"), status=i["status"],
                uraz=szczegoly.get("type"), powrot=szczegoly.get("returnDate"),
                opis=i.get("shortComment"), zgloszono=i.get("date"), zrodlo=ZRODLO))
    return wynik


def odswiez(con=None, dzis: date | None = None) -> dict:
    con = con or baza.polacz()
    dzien = (dzis or date.today()).isoformat()
    raport = {}
    for liga, adres in ADRESY.items():
        try:
            wiersze = parsuj(pobierz(adres).json(), liga, dzien)
        except Exception as e:      # jedna liga nie blokuje drugiej
            raport[f"{liga} braki"] = f"BŁĄD: {e}"
            continue
        if not wiersze:
            raport[f"{liga} braki"] = "BŁĄD: pusta lista (zostają poprzednie dane)"
            continue
        con.execute("DELETE FROM braki WHERE liga=? AND dzien=?", (liga, dzien))
        t = baza.teraz()
        con.executemany("INSERT OR REPLACE INTO braki VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [(w["liga"], w["dzien"], w["druzyna"], w["zawodnik_id"], w["zawodnik"], w["pozycja"],
                          w["status"], w["uraz"], w["powrot"], w["opis"], w["zgloszono"], w["zrodlo"], t)
                         for w in wiersze])
        con.commit()
        raport[f"{liga} braki"] = len(wiersze)
    return raport


if __name__ == "__main__":
    print(odswiez())
