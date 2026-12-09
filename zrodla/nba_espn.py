"""Koszykówka NBA: nieoficjalne JSON ESPN. Terminarz dnia daje kwarty, podsumowanie meczu statystyki."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from dane import baza
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "espn-nba"
BAZA_ADRESU = "https://site.api.espn.com/apis/site/v2/sports/basketball"
ADRES = f"{BAZA_ADRESU}/nba"
# NBA: drużyny o numerach powyżej 30 to Mecz Gwiazd itp. Inne ligi (config.toml, [koszykowka.espn]) mają własne ustawienia.
NBA = {"liga": "NBA", "slug": "nba", "prefiks": "espn-nba", "maks_id": 30, "minuty": 48,
       "miesiace": [10, 11, 12, 1, 2, 3, 4, 5, 6], "sezon_od_roku": -1}


def ustawienia(liga: str = "NBA") -> dict:
    if liga == "NBA":
        return NBA
    u = baza.konfiguracja().get("koszykowka", {}).get("espn", {}).get(liga)
    if u is None:
        raise KeyError(f"brak ligi {liga} w config.toml [koszykowka.espn]")
    return {"liga": liga, "maks_id": None, **u}


def _nazwa(t: dict, u: dict) -> str | None:
    """Nazwa drużyny: zwykle skrót; w lidze z setkami drużyn (NCAA) pole wskazane w ustawieniach, np. nazwa uczelni."""
    return t["team"].get(u.get("nazwa", "abbreviation"))


def _adres_dnia(u: dict, dzien: str) -> str:
    return f"{BAZA_ADRESU}/{u['slug']}/scoreboard?dates={dzien.replace('-', '')}{u.get('parametry', '')}"


def _obca_druzyna(dr: dict, u: dict) -> bool:
    if u["maks_id"] is None:
        return False
    try:
        return int(dr["home"]["team"]["id"]) > u["maks_id"] or int(dr["away"]["team"]["id"]) > u["maks_id"]
    except (ValueError, KeyError):
        return True


def parsuj_dzien(j: dict, dzien: str, u: dict = NBA) -> list[dict]:
    wynik = []
    for e in j.get("events", []):
        c = e["competitions"][0]
        typ = e.get("season", {}).get("type")
        if typ not in (2, 3, 5) or c["status"]["type"]["name"] != "STATUS_FINAL":
            continue
        dr = {t["homeAway"]: t for t in c["competitors"]}
        if "home" not in dr or "away" not in dr:
            continue
        if _obca_druzyna(dr, u) or not _nazwa(dr["home"], u) or not _nazwa(dr["away"], u):
            continue  # Mecz Gwiazd itp.
        lg = [int(float(x["value"])) for x in dr["home"].get("linescores", [])]
        la = [int(float(x["value"])) for x in dr["away"].get("linescores", [])]
        ile = u.get("okresow", 4)       # części czasu regulaminowego: 4 kwarty albo 2 połowy (NCAA)
        if len(lg) < ile or len(la) < ile or len(lg) != len(la):
            continue
        pg, pa = int(dr["home"]["score"]), int(dr["away"]["score"])
        if sum(lg) != pg or sum(la) != pa:
            continue
        sezon = int(e["season"]["year"]) + u["sezon_od_roku"]
        wynik.append(dict(
            id=f"{u['prefiks']}:{e['id']}", dyscyplina="koszykowka", liga=u["liga"], sezon=sezon,
            data=dzien, start_utc=e.get("date"),
            gospodarz=_nazwa(dr["home"], u), gosc=_nazwa(dr["away"], u),
            pkt_g=pg, pkt_a=pa, reg_g=sum(lg[:ile]), reg_a=sum(la[:ile]),
            # model kwart zna tylko 4 kwarty; połowy zostają w statystykach (na razie nieużywane w prognozie)
            okresy_g=lg[:4] if ile == 4 else None, okresy_a=la[:4] if ile == 4 else None,
            zakonczenie="OT" if len(lg) > ile else "REG",
            typ="zasadniczy" if typ in u.get("zasadnicze", (2,)) else "playoff",
            neutralny=int(bool(c.get("neutralSite"))),
            staty={"dogrywki": len(lg) - ile, **({"minuty": u["minuty"]} if u["minuty"] != 48 else {}),
                   **({"polowy_g": lg[:ile], "polowy_a": la[:ile]} if ile != 4 else {})}, zrodlo=u["prefiks"]))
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


def _pobierz_box(arg):
    mecz_id, slug = arg if isinstance(arg, tuple) else (arg, "nba")
    try:
        j = pobierz(f"{BAZA_ADRESU}/{slug}/summary?event={mecz_id.split(':')[1]}").json()
        return mecz_id, parsuj_box(j), None
    except (BladZrodla, ValueError, KeyError) as e:
        return mecz_id, None, str(e)


def odswiez(con=None, dzis: date | None = None, watki: int = 3, liga: str = "NBA") -> dict:
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    u = ustawienia(liga)
    zrodlo, adres = u["prefiks"], f"{BAZA_ADRESU}/{u['slug']}"
    gotowe = baza.pobrane_klucze(con, zrodlo)
    n, bledy = 0, []
    poczatek = date(cfg["ogolne"]["pierwszy_sezon"], 10, 15) if liga == "NBA" else date(cfg["ogolne"]["pierwszy_sezon"], 7, 1)
    do_pobrania = [d.isoformat() for d in dni(poczatek, dzis)
                   if d.month in u["miesiace"] and not (d.isoformat() in gotowe and d < dzis - timedelta(days=3))]

    def dzien(klucz):
        try:
            return klucz, pobierz(_adres_dnia(u, klucz)).json(), None
        except (BladZrodla, ValueError) as e:
            return klucz, None, str(e)

    with ThreadPoolExecutor(watki if len(do_pobrania) < 30 else 6) as pula:      # pierwsze pobranie ligi: setki dni
        for klucz, j, blad in pula.map(dzien, do_pobrania):
            if blad:
                bledy.append(f"{klucz}: {blad}")
                continue
            try:
                nowe = parsuj_dzien(j, klucz, u)
            except (ValueError, KeyError) as e:
                bledy.append(f"{klucz}: {e}")
                continue
            for m in nowe:       # nie kasujemy statystyk meczów, które już mają pobrany box
                stary = con.execute("SELECT staty FROM mecze WHERE id=?", (m["id"],)).fetchone()
                if stary and stary["staty"] and "fga_g" in stary["staty"]:
                    m["staty"] = stary["staty"]
            n += baza.zapisz_mecze(con, nowe)
            baza.oznacz_pobranie(con, zrodlo, klucz)
    braki = [(r[0], u["slug"]) for r in con.execute(
        "SELECT id FROM mecze WHERE zrodlo=? AND id NOT IN (SELECT mecz_id FROM boxy)", (zrodlo,))] if u.get("boxy", True) else []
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
    return {liga: n, "boxy": boxy, "bledy": bledy[:20], "liczba_bledow": len(bledy)}


def kurs_dziesietny(amerykanski) -> float | None:
    """+124 -> 2.24, -148 -> 1.68. Zwraca None, gdy zapis jest nieczytelny."""
    try:
        a = float(str(amerykanski).replace("EVEN", "100"))
    except (TypeError, ValueError):
        return None
    if a == 0:
        return None
    return round(1 + (a / 100 if a > 0 else 100 / -a), 3)


def parsuj_terminarz(j: dict, dzien: str, u: dict = NBA) -> tuple[list[dict], list[dict]]:
    """Zwraca (mecze nierozegrane, kursy podane przez ESPN: zwycięzca, handicap, suma)."""
    mecze, kursy = [], []
    for e in j.get("events", []):
        c = e["competitions"][0]
        typ = e.get("season", {}).get("type")
        if typ not in (2, 3, 5) or c["status"]["type"]["name"] != "STATUS_SCHEDULED":
            continue
        dr = {t["homeAway"]: t for t in c["competitors"]}
        if "home" not in dr or "away" not in dr or _obca_druzyna(dr, u) or not _nazwa(dr["home"], u) or not _nazwa(dr["away"], u):
            continue
        mid = f"{u['prefiks']}:{e['id']}"
        mecze.append(dict(id=mid, dyscyplina="koszykowka", liga=u["liga"], sezon=int(e["season"]["year"]) + u["sezon_od_roku"],
                          data=dzien, start_utc=e.get("date"), gospodarz=_nazwa(dr["home"], u),
                          gosc=_nazwa(dr["away"], u), neutralny=int(bool(c.get("neutralSite"))),
                          zrodlo=u["prefiks"]))
        for o in [x for x in (c.get("odds") or []) if x]:
            buk = (o.get("provider") or {}).get("name") or "ESPN"

            def dodaj(rynek, strona, wezel, linia=None):
                kurs = kurs_dziesietny(((wezel or {}).get("close") or {}).get("odds"))
                if kurs:
                    kursy.append(dict(mecz_id=mid, bukmacher=buk, rynek=rynek, strona=strona, linia=linia,
                                      kurs=kurs, zrodlo=u["prefiks"]))

            ml, hcp, suma = o.get("moneyline") or {}, o.get("pointSpread") or {}, o.get("total") or {}
            dodaj("zwyciezca", "1", ml.get("home"))
            dodaj("zwyciezca", "2", ml.get("away"))
            try:
                linia = float(hcp["home"]["close"]["line"])
                dodaj("handicap", "1", hcp.get("home"), linia)
                dodaj("handicap", "2", hcp.get("away"), -linia)
            except (KeyError, TypeError, ValueError):
                pass
            if o.get("overUnder") is not None:
                dodaj("suma", "powyzej", suma.get("over"), float(o["overUnder"]))
                dodaj("suma", "ponizej", suma.get("under"), float(o["overUnder"]))
            break       # tylko pierwszy (główny) dostawca
    return mecze, kursy


def odswiez_terminarz(con=None, dzis: date | None = None, dni_naprzod: int = 10, liga: str = "NBA") -> dict:
    con = con or baza.polacz()
    dzis = dzis or date.today()
    u = ustawienia(liga)
    mecze, kursy = [], []
    for d in dni(dzis, dzis + timedelta(days=dni_naprzod)):
        if d.month not in u["miesiace"]:
            continue
        m, k = parsuj_terminarz(pobierz(_adres_dnia(u, d.isoformat())).json(), d.isoformat(), u)
        mecze += m
        kursy += k
    raport = {}
    if u.get("tylko_znane"):
        # liga z rywalami spoza rozgrywek (NCAA: uczelnie niższych dywizji): mecz z drużyną, której model nie zna, pomijamy
        # znana = grała w bieżącym sezonie mecz liczony do modelu (drużyna z 1-2 meczami w sezonie to gość spoza ligi)
        znane = {r[0] for r in con.execute(
            "SELECT gospodarz FROM mecze WHERE liga=:l AND typ='zasadniczy' AND sezon=(SELECT MAX(sezon) FROM mecze WHERE liga=:l) "
            "UNION SELECT gosc FROM mecze WHERE liga=:l AND typ='zasadniczy' AND sezon=(SELECT MAX(sezon) FROM mecze WHERE liga=:l)",
            {"l": liga})}
        dobre = {m["id"] for m in mecze if m["gospodarz"] in znane and m["gosc"] in znane}
        raport[f"{liga} pominięte (rywal spoza ligi)"] = len(mecze) - len(dobre)
        mecze = [m for m in mecze if m["id"] in dobre]
        kursy = [k for k in kursy if k["mecz_id"] in dobre]
    return {**raport, f"{liga} terminarz": baza.zapisz_terminarz(con, liga, mecze, dzis.isoformat()),
            f"{liga} kursy": baza.zapisz_kursy(con, kursy)}


def usun_mecze_pokazowe(con, liga: str) -> int:
    """Mecz Gwiazd itp.: w sezonie, który ma już 100+ meczów, drużyna z najwyżej 2 meczami nie jest drużyną ligi."""
    from collections import Counter
    wiersze = con.execute("SELECT id, sezon, gospodarz, gosc FROM mecze WHERE liga=?", (liga,)).fetchall()
    ile, w_sezonie = Counter(), Counter(r["sezon"] for r in wiersze)
    for r in wiersze:
        ile[(r["sezon"], r["gospodarz"])] += 1
        ile[(r["sezon"], r["gosc"])] += 1
    zle = [r["id"] for r in wiersze if w_sezonie[r["sezon"]] >= 100
           and min(ile[(r["sezon"], r["gospodarz"])], ile[(r["sezon"], r["gosc"])]) <= 2]
    con.executemany("UPDATE mecze SET typ='pokazowy' WHERE id=?", [(i,) for i in zle])
    con.commit()
    return len(zle)


def odswiez_inne(con=None, dzis: date | None = None) -> dict:
    """Ligi z ESPN poza NBA (config.toml, [koszykowka.espn]): wyniki, statystyki i terminarz. Błąd jednej nie zatrzymuje reszty."""
    raport = {}
    for liga in baza.konfiguracja().get("koszykowka", {}).get("espn", {}):
        try:
            w = odswiez(con, dzis, liga=liga)
            raport.update({liga: w[liga], f"{liga} statystyki": w["boxy"]})
            usun_mecze_pokazowe(con or baza.polacz(), liga)
            if w["liczba_bledow"]:
                raport[f"{liga} błędy"] = f"{w['liczba_bledow']}, np. {w['bledy'][0]}"
            raport.update(odswiez_terminarz(con, dzis, liga=liga))
        except Exception as e:
            raport[liga] = f"BŁĄD: {e} (zostają dane z poprzedniego pobrania)"
    return raport


if __name__ == "__main__":
    print(odswiez())
