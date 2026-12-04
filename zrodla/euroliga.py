"""Euroliga: oficjalne publiczne API (api-live.euroleague.net).

Lista meczów sezonu to jedno zapytanie (wyniki z kwartami i terminarz). Statystyki drużyn i zawodników:
jedno zapytanie na mecz, pobierane raz.
"""
from __future__ import annotations

import json
import time
from datetime import date

from dane import baza
from zrodla.wspolne import BladZrodla, pobierz

ZRODLO = "euroleague.net"
LIGA = "Euroliga"
MINUTY = 40


def parsuj_sezon(j: dict, dzis: str, liga: str = LIGA) -> tuple[list[dict], list[dict]]:
    """Zwraca (mecze rozegrane, mecze przyszłe)."""
    rozegrane, przyszle = [], []
    for g in j.get("data", []):
        try:
            dom, wyj = g["local"], g["road"]
            wspolne = dict(
                id=f"el:{g['identifier']}", dyscyplina="koszykowka", liga=liga, sezon=int(g["season"]["year"]),
                data=(g.get("localDate") or g["date"])[:10], start_utc=g.get("utcDate"),
                gospodarz=dom["club"]["code"], gosc=wyj["club"]["code"],
                neutralny=int(g["phaseType"]["code"] == "FF"), zrodlo=ZRODLO)
        except (KeyError, TypeError):
            continue
        if not g.get("played"):
            if wspolne["data"] >= dzis and not dom["club"].get("isVirtual") and not wyj["club"].get("isVirtual"):
                przyszle.append(wspolne)
            continue
        try:
            kw_g = [int(dom["partials"][f"partials{k}"]) for k in range(1, 5)]
            kw_a = [int(wyj["partials"][f"partials{k}"]) for k in range(1, 5)]
            dg = [int(v) for v in (dom["partials"].get("extraPeriods") or {}).values()]
            da = [int(v) for v in (wyj["partials"].get("extraPeriods") or {}).values()]
            pg, pa = int(dom["score"]), int(wyj["score"])
        except (KeyError, TypeError, ValueError):
            continue
        if sum(kw_g) + sum(dg) != pg or sum(kw_a) + sum(da) != pa or (not dg and pg == pa):
            continue      # niespójny zapis: nie zgadujemy
        rozegrane.append(dict(
            wspolne, pkt_g=pg, pkt_a=pa, reg_g=sum(kw_g), reg_a=sum(kw_a), okresy_g=kw_g, okresy_a=kw_a,
            zakonczenie="OT" if dg else "REG", typ="zasadniczy" if g["phaseType"]["code"] == "RS" else "playoff",
            staty={"dogrywki": len(dg), "minuty": MINUTY}))
    return rozegrane, przyszle


def parsuj_statystyki(j: dict, pkt_g: int, pkt_a: int) -> tuple[dict, list]:
    """Statystyki drużyn (te same nazwy pól co w NBA) i lista zawodników z oficjalnego API.

    Suma punktów w statystykach musi zgadzać się z wynikiem meczu; inaczej statystyki są odrzucane.
    """
    staty, zawodnicy = {}, []
    for strona, s, pkt in (("local", "g", pkt_g), ("road", "a", pkt_a)):
        r = j[strona]["total"]
        if int(r["points"]) != pkt:
            raise ValueError(f"statystyki nie zgadzają się z wynikiem ({int(r['points'])} zamiast {pkt})")
        staty.update({f"fgm_{s}": int(r["fieldGoalsMadeTotal"]), f"fga_{s}": int(r["fieldGoalsAttemptedTotal"]),
                      f"t3m_{s}": int(r["fieldGoalsMade3"]), f"t3a_{s}": int(r["fieldGoalsAttempted3"]),
                      f"ftm_{s}": int(r["freeThrowsMade"]), f"fta_{s}": int(r["freeThrowsAttempted"]),
                      f"oreb_{s}": int(r["offensiveRebounds"]), f"dreb_{s}": int(r["defensiveRebounds"]),
                      f"straty_{s}": int(r["turnovers"]), f"faule_{s}": int(r["foulsCommited"])})
        for p in j[strona].get("players", []):
            st, osoba = p.get("stats") or {}, ((p.get("player") or {}).get("person") or {})
            if st.get("timePlayed"):
                zawodnicy.append({"strona": s, "id": osoba.get("code"), "nazwisko": osoba.get("name", "?"),
                                  "pierwsza_piatka": bool(st.get("startFive")),
                                  "MIN": round(float(st["timePlayed"]) / 60, 1), "PTS": int(st.get("points", 0))})
    return staty, zawodnicy


def odswiez(con=None, dzis: date | None = None, przerwa: float = 1.0) -> dict:
    """API ma limit zapytań (odpowiada 429 przy ok. 4 zapytaniach na sekundę), stąd jedno zapytanie na sekundę.

    Pierwsze pobranie wszystkich sezonów trwa ok. 20-25 minut; potem dochodzi kilka meczów na kolejkę.
    """
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    rozgrywki = cfg.get("euroliga", {}).get("ligi") or {cfg.get("euroliga", {}).get("kod", "E"): LIGA}
    biezacy = dzis.year if dzis.month >= 8 else dzis.year - 1
    bledy, raport = [], {}
    for kod, liga in rozgrywki.items():       # E = Euroliga, U = EuroCup: to samo API
        n, przyszle, blad_biezacego = 0, [], False
        for sezon in range(cfg["ogolne"]["pierwszy_sezon"], biezacy + 1):
            klucz = f"sezon:{sezon}" if kod == "E" else f"{kod}:sezon:{sezon}"
            if sezon < biezacy and klucz in baza.pobrane_klucze(con, ZRODLO):
                continue
            try:
                j = pobierz(f"https://api-live.euroleague.net/v2/competitions/{kod}/seasons/{kod}{sezon}/games?limit=1000").json()
                rozegrane, p = parsuj_sezon(j, dzis.isoformat(), liga)
            except (BladZrodla, ValueError, KeyError) as e:
                bledy.append(f"{liga} {sezon}: {e}")
                blad_biezacego = blad_biezacego or sezon == biezacy
                continue
            for m in rozegrane:     # nie kasujemy statystyk meczów, które już je mają
                stary = con.execute("SELECT staty FROM mecze WHERE id=?", (m["id"],)).fetchone()
                if stary and stary["staty"] and "fga_g" in stary["staty"]:
                    m["staty"] = stary["staty"]
            n += baza.zapisz_mecze(con, rozegrane)
            if sezon == biezacy:
                przyszle = p
            baza.oznacz_pobranie(con, ZRODLO, klucz)
        raport[liga] = n
        if not blad_biezacego:
            raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, przyszle, dzis.isoformat())
    boxy = 0
    odrzucone = {r[0] for r in con.execute("SELECT klucz FROM pobrania WHERE zrodlo=? AND status='odrzucone'", (ZRODLO,))}
    for r in con.execute("SELECT id, gospodarz, gosc, pkt_g, pkt_a FROM mecze WHERE zrodlo=? AND staty NOT LIKE '%fga_g%' "
                         "ORDER BY data", (ZRODLO,)).fetchall():
        if r["id"] in odrzucone:
            continue        # statystyki tego meczu nie zgadzały się z wynikiem: nie pytamy codziennie od nowa
        sezon_kod, nr = r["id"].split(":")[1].split("_")
        kod = sezon_kod[0]
        try:
            j = pobierz(f"https://api-live.euroleague.net/v2/competitions/{kod}/seasons/{sezon_kod}/games/{nr}/stats").json()
            staty, zawodnicy = parsuj_statystyki(j, r["pkt_g"], r["pkt_a"])
        except (BladZrodla, ValueError, KeyError, TypeError) as e:
            bledy.append(f"{r['id']}: {e}")
            if not isinstance(e, BladZrodla):
                baza.oznacz_pobranie(con, ZRODLO, r["id"], "odrzucone")
            if len(bledy) >= 40:
                break
            continue
        for z in zawodnicy:
            z["druzyna"] = r["gospodarz"] if z.pop("strona") == "g" else r["gosc"]
        stare = json.loads(con.execute("SELECT staty FROM mecze WHERE id=?", (r["id"],)).fetchone()[0] or "{}")
        stare.update(staty)
        con.execute("UPDATE mecze SET staty=? WHERE id=?", (json.dumps(stare), r["id"]))
        con.execute("INSERT OR REPLACE INTO boxy VALUES (?,?,?)",
                    (r["id"], json.dumps(zawodnicy, ensure_ascii=False), baza.teraz()))
        boxy += 1
        if boxy % 25 == 0:
            con.commit()
        time.sleep(przerwa)
    con.commit()
    raport.update({"statystyki": boxy, "bledy": bledy[:10], "liczba_bledow": len(bledy)})
    return raport


if __name__ == "__main__":
    print(odswiez())
