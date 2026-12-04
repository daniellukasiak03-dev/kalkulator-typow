"""Koszykówka NBA: nieoficjalne JSON ESPN. Terminarz dnia daje kwarty, podsumowanie meczu statystyki."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from dane import baza
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "espn-nba"
ADRES = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"


def parsuj_dzien(j: dict, dzien: str) -> list[dict]:
    wynik = []
    for e in j.get("events", []):
        c = e["competitions"][0]
        typ = e.get("season", {}).get("type")
        if typ not in (2, 3, 5) or c["status"]["type"]["name"] != "STATUS_FINAL":
            continue
        dr = {t["homeAway"]: t for t in c["competitors"]}
        if "home" not in dr or "away" not in dr:
            continue
        try:
            if int(dr["home"]["team"]["id"]) > 30 or int(dr["away"]["team"]["id"]) > 30:
                continue  # Mecz Gwiazd itp.
        except (ValueError, KeyError):
            continue
        lg = [int(float(x["value"])) for x in dr["home"].get("linescores", [])]
        la = [int(float(x["value"])) for x in dr["away"].get("linescores", [])]
        if len(lg) < 4 or len(la) < 4:
            continue
        pg, pa = int(dr["home"]["score"]), int(dr["away"]["score"])
        if sum(lg) != pg or sum(la) != pa:
            continue
        sezon = int(e["season"]["year"]) - 1
        wynik.append(dict(
            id=f"espn-nba:{e['id']}", dyscyplina="koszykowka", liga="NBA", sezon=sezon,
            data=dzien, start_utc=e.get("date"),
            gospodarz=dr["home"]["team"]["abbreviation"], gosc=dr["away"]["team"]["abbreviation"],
            pkt_g=pg, pkt_a=pa, reg_g=sum(lg[:4]), reg_a=sum(la[:4]),
            okresy_g=lg[:4], okresy_a=la[:4], zakonczenie="OT" if len(lg) > 4 else "REG",
            typ="zasadniczy" if typ == 2 else "playoff",
            neutralny=int(bool(c.get("neutralSite"))),
            staty={"dogrywki": len(lg) - 4}, zrodlo=ZRODLO))
    return wynik


def _para(tekst: str) -> tuple[int, int]:
    a, b = tekst.split("-")
    return int(a), int(b)


def parsuj_box(j: dict) -> tuple[dict, list]:
    """Zwraca (statystyki drużyn z przyrostkami _g/_a, lista zawodników)."""
    staty, zawodnicy = {}, []
    for t in j["boxscore"]["teams"]:
        s = "g" if t.get("homeAway") == "home" else "a"
        d = {x["name"]: x["displayValue"] for x in t["statistics"]}
        fgm, fga = _para(d["fieldGoalsMade-fieldGoalsAttempted"])
        t3m, t3a = _para(d["threePointFieldGoalsMade-threePointFieldGoalsAttempted"])
        ftm, fta = _para(d["freeThrowsMade-freeThrowsAttempted"])
        staty.update({f"fgm_{s}": fgm, f"fga_{s}": fga, f"t3m_{s}": t3m, f"t3a_{s}": t3a,
                      f"ftm_{s}": ftm, f"fta_{s}": fta,
                      f"oreb_{s}": int(d["offensiveRebounds"]),
                      f"dreb_{s}": int(d["defensiveRebounds"]),
                      f"straty_{s}": int(d.get("totalTurnovers", d.get("turnovers", 0))),
                      f"faule_{s}": int(d.get("fouls", 0))})
    for t in j["boxscore"].get("players", []):
        skrot = t["team"]["abbreviation"]
        for blok in t.get("statistics", []):
            nazwy = blok["names"]
            for a in blok.get("athletes", []):
                if a.get("stats"):
                    zawodnicy.append({"druzyna": skrot, "id": a["athlete"].get("id"),
                                      "nazwisko": a["athlete"].get("displayName", "?"),
                                      "pierwsza_piatka": bool(a.get("starter")),
                                      **dict(zip(nazwy, a["stats"]))})
    return staty, zawodnicy


def _pobierz_box(mecz_id: str):
    try:
        j = pobierz(f"{ADRES}/summary?event={mecz_id.split(':')[1]}").json()
        return mecz_id, parsuj_box(j), None
    except (BladZrodla, ValueError, KeyError) as e:
        return mecz_id, None, str(e)


def odswiez(con=None, dzis: date | None = None, watki: int = 3) -> dict:
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, bledy = 0, []
    for d in dni(date(cfg["ogolne"]["pierwszy_sezon"], 10, 15), dzis):
        klucz = d.isoformat()
        if d.month in (7, 8, 9) or (klucz in gotowe and d < dzis - timedelta(days=3)):
            continue
        try:
            j = pobierz(f"{ADRES}/scoreboard?dates={d:%Y%m%d}").json()
            nowe = parsuj_dzien(j, klucz)
            # nie kasujemy statystyk meczów, które już mają pobrany box
            for m in nowe:
                stary = con.execute("SELECT staty FROM mecze WHERE id=?", (m["id"],)).fetchone()
                if stary and stary["staty"] and "fga_g" in stary["staty"]:
                    m["staty"] = stary["staty"]
            n += baza.zapisz_mecze(con, nowe)
            baza.oznacz_pobranie(con, ZRODLO, klucz)
        except (BladZrodla, ValueError, KeyError) as e:
            bledy.append(f"{klucz}: {e}")
            if len(bledy) >= 5:
                break
    braki = [r[0] for r in con.execute(
        "SELECT id FROM mecze WHERE zrodlo=? AND id NOT IN (SELECT mecz_id FROM boxy)", (ZRODLO,))]
    boxy = 0
    with ThreadPoolExecutor(watki) as pula:
        for mecz_id, wynik, blad in pula.map(_pobierz_box, braki):
            if blad:
                bledy.append(f"{mecz_id}: {blad}")
                continue
            staty, zawodnicy = wynik
            stare = json.loads(con.execute("SELECT staty FROM mecze WHERE id=?", (mecz_id,)).fetchone()[0] or "{}")
            stare.update(staty)
            con.execute("UPDATE mecze SET staty=? WHERE id=?", (json.dumps(stare), mecz_id))
            con.execute("INSERT OR REPLACE INTO boxy VALUES (?,?,?)",
                        (mecz_id, json.dumps(zawodnicy, ensure_ascii=False), baza.teraz()))
            boxy += 1
            if boxy % 50 == 0:
                con.commit()
    con.commit()
    return {"NBA": n, "boxy": boxy, "bledy": bledy[:20], "liczba_bledow": len(bledy)}


if __name__ == "__main__":
    print(odswiez())
