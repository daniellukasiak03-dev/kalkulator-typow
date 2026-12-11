"""Piłka: terminarz i kursy z nieoficjalnego JSON ESPN (pięć głównych lig).

ESPN nazywa drużyny inaczej niż football-data (np. „Manchester United" / „Man United"). Nazw nie zgadujemy:
słownik powstaje z meczów już rozegranych, przez dopasowanie tego samego dnia i tego samego wyniku.
Drużyna, której nie udało się tak dopasować, jest pomijana i wypisana w raporcie odświeżania;
można ją wtedy dopisać ręcznie:  python -m dane.reczne nazwa "Premier League" "Nazwa ESPN" "Nazwa w bazie"
"""
from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from dane import baza, reczne
from zrodla import pilka_csv
from zrodla.nba_espn import kurs_dziesietny
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "espn-pilka"
ADRES = "https://site.api.espn.com/apis/site/v2/sports/soccer"
SCHEMAT = "CREATE TABLE IF NOT EXISTS nazwy (zrodlo TEXT, liga TEXT, obca TEXT, nasza TEXT, PRIMARY KEY (zrodlo, liga, obca))"


def parsuj_dzien(j: dict) -> list[dict]:
    wynik = []
    for e in j.get("events", []):
        c = e["competitions"][0]
        dr = {t["homeAway"]: t for t in c["competitors"]}
        if "home" not in dr or "away" not in dr:
            continue
        stan = c["status"]["type"]["name"]
        m = dict(espn_id=e["id"], start_utc=e.get("date"), stan=stan,
                 gospodarz=dr["home"]["team"]["displayName"], gosc=dr["away"]["team"]["displayName"],
                 neutralny=int(bool(c.get("neutralSite"))), kursy=[])
        if stan == "STATUS_FULL_TIME":
            m["wynik"] = (int(dr["home"]["score"]), int(dr["away"]["score"]))
        elif stan in ("STATUS_FINAL_AET", "STATUS_FINAL_PEN"):     # z golami z dogrywki: tylko do historii spotkań
            try:
                m["wynik_po_dogrywce"] = (int(dr["home"]["score"]), int(dr["away"]["score"]))
            except (KeyError, ValueError, TypeError):
                pass
        for o in [x for x in (c.get("odds") or []) if x][:1]:
            buk = (o.get("provider") or {}).get("name") or "ESPN"
            ml, suma = o.get("moneyline") or {}, o.get("total") or {}

            def dodaj(rynek, strona, wezel, linia=None):
                kurs = kurs_dziesietny(((wezel or {}).get("close") or {}).get("odds"))
                if kurs:
                    m["kursy"].append(dict(bukmacher=buk, rynek=rynek, strona=strona, linia=linia, kurs=kurs,
                                           zrodlo=ZRODLO))

            dodaj("1x2", "1", ml.get("home"))
            dodaj("1x2", "X", ml.get("draw"))
            dodaj("1x2", "2", ml.get("away"))
            if o.get("overUnder") is not None:
                dodaj("suma", "powyzej", suma.get("over"), float(o["overUnder"]))
                dodaj("suma", "ponizej", suma.get("under"), float(o["overUnder"]))
        wynik.append(m)
    return wynik


def dopasuj_nazwy(espn: list[tuple[str, dict]], nasze: list[tuple]) -> dict[str, str]:
    """Słownik nazwa ESPN -> nazwa w bazie z meczów o tym samym dniu (±1) i wyniku.

    `espn`: [(dzień, mecz z wynikiem)], `nasze`: [(dzień, gospodarz, gość, gole g, gole a)].
    Liczą się tylko pary jednoznaczne; nazwa musi wskazać tę samą drużynę co najmniej 2 razy i nigdy inną.
    """
    glosy = defaultdict(Counter)
    for dzien, m in espn:
        d = date.fromisoformat(dzien)
        okno = {(d + timedelta(days=k)).isoformat() for k in (-1, 0, 1)}
        kandydaci = [n for n in nasze if n[0] in okno and (n[3], n[4]) == m["wynik"]]
        tacy_sami = [x for dz, x in espn if dz in okno and x["wynik"] == m["wynik"]]
        if len(kandydaci) == 1 and len(tacy_sami) == 1:
            glosy[m["gospodarz"]][kandydaci[0][1]] += 1
            glosy[m["gosc"]][kandydaci[0][2]] += 1
    slownik = {obca: next(iter(c)) for obca, c in glosy.items() if len(c) == 1 and next(iter(c.values())) >= 2}
    # Drugi krok: rywal już rozpoznany, więc mecz „ten sam dzień, ten sam rywal, ten sam wynik" wskazuje drużynę.
    dodatkowe = defaultdict(Counter)
    for dzien, m in espn:
        d = date.fromisoformat(dzien)
        okno = {(d + timedelta(days=k)).isoformat() for k in (-1, 0, 1)}
        for obca, rywal, moja, jego in ((m["gospodarz"], m["gosc"], 1, 2), (m["gosc"], m["gospodarz"], 2, 1)):
            if obca in slownik or rywal not in slownik:
                continue
            for n in nasze:
                if n[0] in okno and n[jego] == slownik[rywal] and (n[3], n[4]) == m["wynik"]:
                    dodatkowe[obca][n[moja]] += 1
    zajete = set(slownik.values())
    for obca, c in dodatkowe.items():
        if len(c) == 1 and next(iter(c)) not in zajete:
            slownik[obca] = next(iter(c))
    return slownik


def _dzien(arg):
    slug, d = arg
    try:
        return d.isoformat(), parsuj_dzien(pobierz(f"{ADRES}/{slug}/scoreboard?dates={d:%Y%m%d}").json()), None
    except (BladZrodla, ValueError, KeyError) as e:
        return d.isoformat(), [], str(e)


def odswiez(con=None, dzis: date | None = None, wstecz: int = 45, naprzod: int = 14) -> dict:
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    con.execute(SCHEMAT)
    dzis = dzis or date.today()
    kody = {liga: kod for kod, liga in {**cfg["pilka"]["ligi"], **cfg["pilka"].get("dodatkowe", {})}.items()}
    raport = {}
    for liga, slug in cfg["pilka"].get("espn", {}).items():
        gotowe = baza.pobrane_klucze(con, ZRODLO)
        przeszle = [d for d in dni(dzis - timedelta(days=wstecz), dzis - timedelta(days=1))
                    if f"{liga}:{d.isoformat()}" not in gotowe]
        przyszle = list(dni(dzis, dzis + timedelta(days=naprzod)))
        with ThreadPoolExecutor(4) as pula:
            wyniki = list(pula.map(_dzien, [(slug, d) for d in przeszle + przyszle]))
        bledy = [f"{d}: {b}" for d, _, b in wyniki if b]
        if len(bledy) > 3:
            raport[f"{liga} terminarz"] = f"BŁĄD: {bledy[0]} (zostaje poprzedni terminarz)"
            continue
        # 1) nauka nazw z rozegranych meczów
        rozegrane = [(d, m) for d, mecze, b in wyniki if not b for m in mecze if "wynik" in m]
        nasze = [tuple(r) for r in con.execute(
            "SELECT data, gospodarz, gosc, pkt_g, pkt_a FROM mecze WHERE liga=? AND data>=?",
            (liga, (dzis - timedelta(days=wstecz + 2)).isoformat()))]
        for obca, nasza in dopasuj_nazwy(rozegrane, nasze).items():
            con.execute("INSERT OR REPLACE INTO nazwy VALUES (?,?,?,?)", (ZRODLO, liga, obca, nasza))
        for d, _, b in wyniki:
            if not b and d < (dzis - timedelta(days=4)).isoformat():   # świeże dni sprawdzamy ponownie
                baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{d}")
        slownik = {r[0]: r[1] for r in con.execute("SELECT obca, nasza FROM nazwy WHERE zrodlo=? AND liga=?",
                                                    (ZRODLO, liga))}
        slownik.update({k.split("|", 1)[1]: v for k, v in reczne.wszystkie(con, "nazwa").items()
                        if k.split("|", 1)[0] == liga})
        # 2) terminarz
        mecze, kursy, nieznane = [], [], set()
        for d, lista, b in wyniki:
            for m in lista:
                if b or m["stan"] != "STATUS_SCHEDULED" or d < dzis.isoformat():
                    continue
                g, a = slownik.get(m["gospodarz"]), slownik.get(m["gosc"])
                if not g or not a:
                    nieznane |= {n for n, s in ((m["gospodarz"], g), (m["gosc"], a)) if not s}
                    continue
                mid = f"fd:{kody[liga]}:{d}:{g}:{a}"       # ten sam identyfikator co późniejszy wynik
                sezon = pilka_csv.sezon_meczu(liga, d, cfg)
                mecze.append(dict(id=mid, dyscyplina="pilka", liga=liga, sezon=sezon, data=d,
                                  start_utc=m["start_utc"], gospodarz=g, gosc=a, neutralny=m["neutralny"],
                                  zrodlo=ZRODLO))
                kursy += [dict(k, mecz_id=mid) for k in m["kursy"]]
        raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, mecze, dzis.isoformat())
        raport[f"{liga} kursy"] = baza.zapisz_kursy(con, kursy)
        if nieznane:
            raport[f"{liga} nierozpoznane nazwy"] = sorted(nieznane)
    return raport


if __name__ == "__main__":
    for k, v in odswiez().items():
        print(f"{k}: {v}")
