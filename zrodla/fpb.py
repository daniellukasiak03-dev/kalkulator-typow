"""Portugalia: rozgrywki federacji FPB (fpb.pt), m.in. 2. liga kobiet i mężczyzn.

Lista meczów: zapytania strony o wyniki z okresu (wynik końcowy). Kwarty, dogrywki i fazę rozgrywek podaje karta meczu:
jedno zapytanie na mecz, pobierane raz. Terminarz: strona kalendarza rozgrywek (najbliższe tygodnie).
Nazwy drużyn zawierają sponsora i zmieniają się między sezonami; łączymy je tylko wtedy, gdy mają ten sam herb,
wspólne słowo w nazwie i nie grały w tym samym czasie (patrz `lancuchy_nazw`).
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from dane import baza
from zrodla.wspolne import NAGLOWKI, BladZrodla, pobierz

ZRODLO = "fpb.pt"
AJAX = "https://www.fpb.pt/wp-admin/admin-ajax.php"
MINUTY = 40
MIESIACE = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12}
LIZBONA, UTC = ZoneInfo("Europe/Lisbon"), ZoneInfo("UTC")
PLAYOFF = re.compile(r"play|final|elimin|quartos|meias|apuramento|3\.?º|lugar", re.I)
POSPOLITE = {"clube", "club", "basket", "basquetebol", "associacao", "academia", "desportivo", "uniao"}


def _wyslij(dane: dict) -> str:
    try:
        r = requests.post(AJAX, data=dane, headers=NAGLOWKI, timeout=60)
    except requests.RequestException as e:
        raise BladZrodla(f"{AJAX}: {e}")
    if r.status_code != 200:
        raise BladZrodla(f"{AJAX}: HTTP {r.status_code}")
    return r.text


def parsuj_rozgrywki(html: str) -> dict[str, str]:
    """Skrót rozgrywek (np. „2 Div F") -> numer rozgrywek w sezonie."""
    wynik = {}
    for nr, reszta in re.findall(r'href="/competicao/(\d+)"(.*?)</a>', html, flags=re.S):
        m = re.search(r'league-category[^>]*>(.*?)</div>', reszta, flags=re.S)
        if m:
            wynik.setdefault(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip(), nr)
    return wynik


def rozgrywki(sezon: int) -> dict[str, str]:
    return parsuj_rozgrywki(_wyslij({"action": "get_competicoes_list", "epoca": f"{sezon}/{sezon + 1}", "idAssociacao": ""}))


def _data(tekst: str) -> str | None:
    m = re.search(r"(\d{1,2})\s+([A-Z]{3})\s+(\d{4})", tekst.upper())
    return f"{m.group(3)}-{MIESIACE[m.group(2)]:02d}-{int(m.group(1)):02d}" if m and m.group(2) in MIESIACE else None


def parsuj_dni(html: str) -> list[dict]:
    """Mecze z listy wyników albo kalendarza: numer karty, data, drużyny z herbami, wynik albo godzina."""
    mecze = []
    for dzien in html.split('class="day-wrapper')[1:]:
        d = re.search(r'<h3 class="date">(.*?)</h3>', dzien, flags=re.S)
        d = _data(d.group(1)) if d else None
        if not d:
            continue
        for g in re.split(r'<a href="/ficha-de-jogo\?internalID=', dzien)[1:]:
            nr = re.match(r"(\d+)", g)
            nazwy = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r'<span class="fullName">(.*?)</span>', g, flags=re.S)]
            herby = re.findall(r'<img\s+alt="Logo[^"]*"\s+src="([^"]*)"', g)
            if not nr or len(nazwy) != 2 or not all(nazwy) or nazwy[0] == nazwy[1]:
                continue
            herby = (herby + ["", ""])[:2]
            m = dict(nr=nr.group(1), data=d, gospodarz=_odkoduj(nazwy[0]), gosc=_odkoduj(nazwy[1]), herb_g=herby[0], herb_a=herby[1])
            pkt = re.findall(r'class="results_text[^"]*">\s*(\d+)\s*</h3>', g)
            godz = re.search(r'class="hour[^"]*">\s*<h3>\s*(\d{1,2})H(\d{2})', g)
            if len(pkt) == 2:
                m.update(pkt_g=int(pkt[0]), pkt_a=int(pkt[1]))
            if godz:
                m["godzina"] = f"{int(godz.group(1)):02d}:{godz.group(2)}"
            mecze.append(m)
    return mecze


def _odkoduj(s: str) -> str:
    return s.replace("&amp;", "&").replace("&#038;", "&").replace("&#8217;", "'").replace("&quot;", '"').strip()


def parsuj_karte(html: str) -> dict:
    """Karta meczu: punkty w kwartach i dogrywkach oraz nazwa fazy. Brak kwart = pusty słownik."""
    cialo = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    t = re.sub(r"(\|\s*)+", "|", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", cialo)))
    czesci = re.findall(r"\|\s*([A-Z]{1,3}\s?\d)\s*\|\s*(\d+)\s*\|\s*-\s*\|\s*(\d+)\s*(?=\|)", t)
    kw = [(int(a), int(b)) for e, a, b in czesci if e.replace(" ", "").startswith("Q")]
    dogr = [(int(a), int(b)) for e, a, b in czesci if not e.replace(" ", "").startswith("Q")]
    faza = re.search(r"\|([^|]*)\|\s*\d{1,2} [A-Z]{3} \d{4}\s*\|", t)
    if len(kw) != 4:
        return {}
    return {"kw_g": [a for a, _ in kw], "kw_a": [b for _, b in kw], "dogr_g": [a for a, _ in dogr], "dogr_a": [b for _, b in dogr],
            "faza": faza.group(1).strip() if faza else ""}


def _slowa(nazwa: str) -> set[str]:
    bez = nazwa.lower().translate(str.maketrans("áàâãéêíóôõúç", "aaaaeeiooouc"))
    return {s for s in re.findall(r"[a-z]{4,}", bez) if s not in POSPOLITE}


def lancuchy_nazw(wystapienia: list[tuple]) -> dict[str, str]:
    """Stara nazwa -> ostatnia nazwa tej samej drużyny. Wejście: (nazwa, herb, data) dla każdego występu w lidze.

    Dwie nazwy to ta sama drużyna tylko wtedy, gdy mają ten sam herb, wspólne słowo (co najmniej 4 litery, niepospolite),
    tę samą końcówkę rezerw („B") i nie grały w tych samych dniach (dwa zespoły jednego klubu grają w te same weekendy;
    drużyna pod dwiema nazwami nie może). Inaczej zostają osobno.
    """
    dni: dict = {}
    for nazwa, herb, d in wystapienia:
        if herb and d:
            dni.setdefault((herb, nazwa), set()).add(date.fromisoformat(d).toordinal())

    def razem(a: set, b: set) -> bool:      # co najmniej dwa razy grały w odstępie do 2 dni
        return sum(1 for x in a if any(x + k in b for k in (-2, -1, 0, 1, 2))) >= 2

    zmiana = {}
    for herb in {h for h, _ in dni}:
        nazwy = sorted((max(v), n) for (h, n), v in dni.items() if h == herb)
        grupy: list[list] = []
        for _, n in nazwy:
            for g in grupy:
                if all(_slowa(x) & _slowa(n) and bool(re.search(r"\bB\b", x)) == bool(re.search(r"\bB\b", n))
                       and not razem(dni[(herb, x)], dni[(herb, n)]) for x in g):
                    g.append(n)
                    break
            else:
                grupy.append([n])
        for g in grupy:     # nazwy posortowane po ostatnim meczu: ostatnia w grupie jest najnowsza
            for n in g[:-1]:
                zmiana[n] = g[-1]
    return {k: v for k, v in zmiana.items() if k != v}


def ujednolic_nazwy(con, liga: str, tabele: tuple = ("mecze", "mecze_dawne")) -> int:
    wyst = []
    for t in tabele:
        for r in con.execute(f"SELECT data, gospodarz, gosc, staty FROM {t} WHERE liga=?", (liga,)):
            s = json.loads(r["staty"] or "{}")
            wyst += [(r["gospodarz"], s.get("herb_g"), r["data"]), (r["gosc"], s.get("herb_a"), r["data"])]
    n = 0
    for stara, nowa in lancuchy_nazw(wyst).items():
        for t in tabele:
            for kol in ("gospodarz", "gosc"):
                n += con.execute(f"UPDATE {t} SET {kol}=? WHERE liga=? AND {kol}=?", (nowa, liga, stara)).rowcount
    con.commit()
    return n


def _mecz(m: dict, liga: str, sezon: int) -> dict:
    return dict(id=f"fpb:{m['nr']}", dyscyplina="koszykowka", liga=liga, sezon=sezon, data=m["data"], gospodarz=m["gospodarz"],
                gosc=m["gosc"], neutralny=0, zrodlo=ZRODLO)


def mecze_okresu(nr_rozgrywek: str, od: date, do: date, liga: str, sezon: int) -> list[dict]:
    """Rozegrane mecze rozgrywek z okresu (wynik końcowy; kwarty i dogrywki dochodzą z kart meczów)."""
    odp = pobierz(AJAX, params={"action": "get_results", "competicao": nr_rozgrywek, "period[time_option]": "loadmore",
                                "period[from_date]": od.strftime("%Y/%m/%d"), "period[to_date]": do.strftime("%Y/%m/%d")}).json()
    wynik = odp.get("result") or []
    html = "".join(wynik) if isinstance(wynik, list) else str(wynik)
    mecze = []
    for m in parsuj_dni(html):
        if "pkt_g" not in m or m["pkt_g"] == m["pkt_a"] or not od.isoformat() <= m["data"] <= do.isoformat():
            continue
        mecze.append(dict(_mecz(m, liga, sezon), pkt_g=m["pkt_g"], pkt_a=m["pkt_a"], reg_g=m["pkt_g"], reg_a=m["pkt_a"],
                          okresy_g=None, okresy_a=None, zakonczenie="REG", typ="zasadniczy",
                          staty={"dogrywki": 0, "minuty": MINUTY, "herb_g": m["herb_g"], "herb_a": m["herb_a"], "karta": 0}))
    return mecze


def mecze_sezonu(nr_rozgrywek: str, liga: str, sezon: int, od: date | None = None, do: date | None = None) -> list[dict]:
    od, do = od or date(sezon, 8, 1), do or date(sezon + 1, 7, 31)
    mecze, d = {}, od
    while d <= do:
        koniec = min(d + timedelta(days=30), do)
        for m in mecze_okresu(nr_rozgrywek, d, koniec, liga, sezon):
            mecze[m["id"]] = m
        d = koniec + timedelta(days=1)
        time.sleep(0.3)
    return list(mecze.values())


def terminarz(nr_rozgrywek: str, liga: str, sezon: int, dzis: str) -> list[dict]:
    mecze = []
    for m in parsuj_dni(pobierz(f"https://www.fpb.pt/calendario/{nr_rozgrywek}/").text):
        if "pkt_g" in m or m["data"] < dzis:
            continue
        w = _mecz(m, liga, sezon)
        if m.get("godzina"):
            lokalnie = datetime.strptime(f"{m['data']} {m['godzina']}", "%Y-%m-%d %H:%M").replace(tzinfo=LIZBONA)
            w["start_utc"] = lokalnie.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")
        mecze.append(w)
    return mecze


def uzupelnij_z_karty(m: dict, karta: dict) -> dict | None:
    """Dopisuje do meczu kwarty, dogrywki i fazę. None, gdy karta nie zgadza się z wynikiem (nie zgadujemy)."""
    if not karta:
        return None
    rg, ra = sum(karta["kw_g"]), sum(karta["kw_a"])
    dogr = len(karta["dogr_g"])
    if rg + sum(karta["dogr_g"]) != m["pkt_g"] or ra + sum(karta["dogr_a"]) != m["pkt_a"] or (rg == ra) != (dogr > 0):
        return None
    staty = dict(m["staty"] if isinstance(m["staty"], dict) else json.loads(m["staty"] or "{}"))
    staty.update(dogrywki=dogr, karta=1, faza=karta["faza"])
    return dict(m, reg_g=rg, reg_a=ra, okresy_g=karta["kw_g"], okresy_a=karta["kw_a"], zakonczenie="OT" if dogr else "REG",
                typ="playoff" if PLAYOFF.search(karta["faza"]) else "zasadniczy", staty=staty)


def _karta(r) -> tuple:
    try:
        return r, parsuj_karte(pobierz(f"https://www.fpb.pt/ficha-de-jogo?internalID={r['id'].split(':')[1]}").text), None
    except BladZrodla as e:
        return r, None, str(e)


def pobierz_karty(con, tabela: str = "mecze", watki: int = 4) -> dict:
    """Karty meczów, które jeszcze ich nie mają (kilka połączeń naraz, zapis w jednym wątku).

    Karta niezgodna z wynikiem jest oznaczana i nie jest pobierana ponownie; świeży mecz bez kwart czeka na następne odświeżenie.
    """
    odrzucone = {r[0] for r in con.execute("SELECT klucz FROM pobrania WHERE zrodlo=? AND status='odrzucone'", (ZRODLO,))}
    wiersze = [dict(r) for r in con.execute(f"SELECT * FROM {tabela} WHERE zrodlo=? AND staty LIKE '%\"karta\": 0%' ORDER BY data DESC", (ZRODLO,))
               if r["id"] not in odrzucone]
    n, bledy, swieze = 0, [], (date.today() - timedelta(days=14)).isoformat()
    with ThreadPoolExecutor(watki) as pula:
        for r, karta, blad in pula.map(_karta, wiersze):
            if blad:
                bledy.append(f"{r['id']}: {blad}")
                continue
            nowy = uzupelnij_z_karty(r, karta)
            if nowy is None and not karta and r["data"] >= swieze:
                continue        # świeży mecz: federacja jeszcze nie wpisała kwart, spróbujemy przy następnym odświeżeniu
            if nowy is None:
                baza.oznacz_pobranie(con, ZRODLO, r["id"], "odrzucone")
            else:
                nowy.pop("pobrano", None)
                baza.zapisz_mecze(con, [nowy], tabela)
                n += 1
    return {"karty": n, "bledy_kart": bledy[:5], "liczba_bledow_kart": len(bledy)}


def ligi() -> dict[str, str]:
    """Skrót rozgrywek na fpb.pt -> nazwa ligi w aplikacji (config.toml, [fpb.ligi])."""
    return baza.konfiguracja().get("fpb", {}).get("ligi", {})


def odswiez(con=None, dzis: date | None = None) -> dict:
    if not ligi():
        return {}
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    biezacy = dzis.year if dzis.month >= 8 else dzis.year - 1
    raport, bledy = {}, []
    for sezon in range(cfg["ogolne"]["pierwszy_sezon"], biezacy + 1):
        gotowe = baza.pobrane_klucze(con, ZRODLO)
        if sezon < biezacy and all(f"{liga}:sezon:{sezon}" in gotowe for liga in ligi().values()):
            continue
        try:
            numery = rozgrywki(sezon)
        except BladZrodla as e:
            bledy.append(f"sezon {sezon}: {e}")
            continue
        for skrot, liga in ligi().items():
            klucz = f"{liga}:sezon:{sezon}"
            if sezon < biezacy and klucz in gotowe:
                continue
            if skrot not in numery:
                bledy.append(f"{liga} {sezon}: nie ma rozgrywek „{skrot}” na liście fpb.pt")
                continue
            try:
                od = None
                if sezon == biezacy:        # bieżący sezon: tylko od ostatniego meczu w bazie (z tygodniem zapasu)
                    ost = con.execute("SELECT MAX(data) FROM mecze WHERE liga=? AND sezon=?", (liga, sezon)).fetchone()[0]
                    od = date.fromisoformat(ost) - timedelta(days=7) if ost else None
                mecze = mecze_sezonu(numery[skrot], liga, sezon, od, min(dzis, date(sezon + 1, 7, 31)))
                znane = {r[0] for r in con.execute("SELECT id FROM mecze WHERE liga=? AND sezon=?", (liga, sezon))}
                raport[liga] = raport.get(liga, 0) + baza.zapisz_mecze(con, [m for m in mecze if m["id"] not in znane])
                baza.oznacz_pobranie(con, ZRODLO, klucz)
                if sezon == biezacy:
                    raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, terminarz(numery[skrot], liga, sezon, dzis.isoformat()), dzis.isoformat())
            except (BladZrodla, ValueError, KeyError) as e:
                bledy.append(f"{liga} {sezon}: {e}")
    raport.update(pobierz_karty(con))
    for liga in ligi().values():
        ujednolic_nazwy(con, liga)
    raport["bledy"] = bledy[:10]
    return raport


if __name__ == "__main__":
    print(odswiez())
