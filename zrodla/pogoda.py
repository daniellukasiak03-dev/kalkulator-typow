"""Pogoda w meczach piłkarskich (pięć głównych lig).

Skąd co pochodzi:
- miasto stadionu i godzina meczu: nieoficjalny JSON ESPN (jedno zapytanie na dzień meczowy ligi),
- współrzędne miasta: geokodowanie Open-Meteo (pierwszy wynik w podanym kraju),
- pogoda: Open-Meteo, archiwum dla meczów rozegranych i prognoza dla nadchodzących. Bez klucza.

Pogoda dotyczy MIASTA, nie stadionu: aplikacja nie wie, czy stadion ma zamykany dach.
Ekstraklasy nie ma w ESPN, więc nie ma dla niej ani miejsc, ani pogody.

    python -m zrodla.pogoda            (uzupełnia historię i prognozy; pierwsze pobranie trwa kilkanaście minut)
"""
from __future__ import annotations

import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from dane import baza, reczne
from zrodla import pilka_espn
from zrodla.wspolne import BladZrodla, pobierz

ZRODLO = "pogoda"
SCHEMAT = """
CREATE TABLE IF NOT EXISTS miejsca_meczow (   -- gdzie i o której grano (z ESPN)
    mecz_id TEXT PRIMARY KEY, miasto TEXT NOT NULL, kraj TEXT, start_utc TEXT, pobrano TEXT NOT NULL );
CREATE TABLE IF NOT EXISTS miejsca (          -- współrzędne miast (z geokodowania); lat NULL = nie znaleziono
    miasto TEXT NOT NULL, kraj TEXT NOT NULL, lat REAL, lon REAL, znalezione TEXT, pobrano TEXT NOT NULL,
    PRIMARY KEY (miasto, kraj) );
CREATE TABLE IF NOT EXISTS pogoda (           -- pogoda w czasie meczu: średnia z godziny rozpoczęcia i dwóch następnych
    mecz_id TEXT PRIMARY KEY, temperatura REAL, opad REAL, wiatr REAL, opad_przed REAL,
    rodzaj TEXT NOT NULL,                     -- archiwum / prognoza
    pobrano TEXT NOT NULL );
"""
KRAJE = {"England": "GB", "Wales": "GB", "Scotland": "GB", "Spain": "ES", "Germany": "DE", "Italy": "IT", "France": "FR",
         "Monaco": "MC", "Netherlands": "NL"}
# ESPN podaje część miast w pisowni, której geokodowanie nie zna: (miasto, kraj z ESPN) -> (szukana nazwa, kod kraju)
INNE_NAZWY = {("Roma", "Italy"): ("Rome", "IT"), ("La Coruña", "Spain"): ("A Coruña", "ES"),
              ("Monaco", "France"): ("Monaco", "MC"), ("Hamburg Norderstedt", "Germany"): ("Norderstedt", "DE"),
              ("Den Haag", "Netherlands"): ("The Hague", "NL")}
ZMIENNE = "temperature_2m,precipitation,wind_speed_10m"
OPOZNIENIE_ARCHIWUM = 6      # dni: archiwum Open-Meteo jest uzupełniane z kilkudniowym opóźnieniem


def polacz():
    con = baza.polacz()
    con.executescript(SCHEMAT)
    con.execute(pilka_espn.SCHEMAT)
    return con


def _dzien(arg):
    slug, d = arg
    try:
        return d, pobierz(f"{pilka_espn.ADRES}/{slug}/scoreboard?dates={d.replace('-', '')}").json(), None
    except (BladZrodla, ValueError) as e:
        return d, None, str(e)


def miejsca_z_dnia(j: dict) -> list[dict]:
    """Mecze zakończone z jednego dnia ESPN: drużyny, wynik, miasto stadionu, godzina."""
    wynik = []
    for m, e in zip(pilka_espn.parsuj_dzien(j), [e for e in j.get("events", [])
                                                  if {"home", "away"} <= {t["homeAway"] for t in e["competitions"][0]["competitors"]}]):
        adres = ((e["competitions"][0].get("venue") or {}).get("address") or {})
        if "wynik" in m and adres.get("city"):
            wynik.append({**m, "miasto": adres["city"].strip(), "kraj": (adres.get("country") or "").strip()})
    return wynik


def pobierz_miejsca(con, postep=None) -> dict:
    """Dla rozegranych meczów bez zapisanego miejsca: dzień po dniu z ESPN, dopasowanie po dniu, wyniku i nazwach."""
    cfg = baza.konfiguracja()
    raport = {}
    for liga, slug in cfg["pilka"].get("espn", {}).items():
        if liga not in cfg["pilka"].get("pogoda", cfg["pilka"]["espn"]):
            continue
        gotowe = baza.pobrane_klucze(con, ZRODLO)
        braki = [r[0] for r in con.execute(
            "SELECT DISTINCT data FROM mecze WHERE liga=? AND id NOT IN (SELECT mecz_id FROM miejsca_meczow) ORDER BY data",
            (liga,)) if f"miejsca:{liga}:{r[0]}" not in gotowe]
        if not braki:
            continue
        # mecz bywa w ESPN pod sąsiednią datą (inna strefa czasowa): pytamy tylko o dni z brakami
        with ThreadPoolExecutor(4) as pula:
            wyniki = list(pula.map(_dzien, [(slug, d) for d in braki]))
        espn = [(d, m) for d, j, b in wyniki if not b for m in miejsca_z_dnia(j)]
        nasze = [tuple(r) for r in con.execute("SELECT data, gospodarz, gosc, pkt_g, pkt_a, id FROM mecze WHERE liga=?", (liga,))]
        slownik = {r[0]: r[1] for r in con.execute("SELECT obca, nasza FROM nazwy WHERE zrodlo=? AND liga=?",
                                                    (pilka_espn.ZRODLO, liga))}
        slownik.update(pilka_espn.dopasuj_nazwy(espn, [n[:5] for n in nasze]))
        slownik.update({k.split("|", 1)[1]: v for k, v in reczne.wszystkie(con, "nazwa").items() if k.split("|", 1)[0] == liga})
        indeks = {(n[0], n[1], n[2]): n[5] for n in nasze}
        zapisane = 0
        for d, m in espn:
            g, a = slownik.get(m["gospodarz"]), slownik.get(m["gosc"])
            dz = date.fromisoformat(d)
            for k in (0, -1, 1):
                mid = indeks.get(((dz + timedelta(days=k)).isoformat(), g, a))
                if mid:
                    con.execute("INSERT OR REPLACE INTO miejsca_meczow VALUES (?,?,?,?,?)",
                                (mid, m["miasto"], m["kraj"], m["start_utc"], baza.teraz()))
                    zapisane += 1
                    break
        for d, _, b in wyniki:
            if not b:
                baza.oznacz_pobranie(con, ZRODLO, f"miejsca:{liga}:{d}")
        con.commit()
        bledy = sum(1 for _, _, b in wyniki if b)
        raport[f"{liga} miejsca meczów"] = zapisane if not bledy else f"{zapisane}, błędy pobierania: {bledy} dni"
        if postep:
            postep(f"{liga}: miejsca {zapisane} meczów z {len(braki)} dni")
    return raport


def geokoduj(con) -> dict:
    """Współrzędne dla miast, których jeszcze nie znamy. Miasto nieznalezione zostaje zapisane bez współrzędnych."""
    nowe = con.execute("SELECT DISTINCT miasto, COALESCE(kraj, '') FROM miejsca_meczow WHERE (miasto, COALESCE(kraj, '')) "
                       "NOT IN (SELECT miasto, kraj FROM miejsca WHERE lat IS NOT NULL)").fetchall()
    nieznalezione = []
    for miasto, kraj in nowe:
        szukaj, kod = INNE_NAZWY.get((miasto, kraj), (miasto.split(",")[0].strip(), KRAJE.get(kraj)))
        try:
            wyniki = pobierz("https://geocoding-api.open-meteo.com/v1/search", proby=2,
                             params={"name": szukaj, "count": 10, "language": "en"}).json().get("results") or []
        except (BladZrodla, ValueError):
            continue                          # spróbujemy przy następnym odświeżaniu
        trafione = [w for w in wyniki if kod is None or w.get("country_code") == kod]
        w = trafione[0] if trafione and kod else None      # bez znanego kraju nie zgadujemy
        con.execute("INSERT OR REPLACE INTO miejsca VALUES (?,?,?,?,?,?)",
                    (miasto, kraj, w and w["latitude"], w and w["longitude"],
                     w and f"{w['name']}, {w.get('admin1', '')}, {w.get('country_code', '')}", baza.teraz()))
        if not w:
            nieznalezione.append(f"{miasto} ({kraj})")
        time.sleep(0.15)
    con.commit()
    return {"nowe miasta": len(nowe), **({"miasta bez współrzędnych": nieznalezione} if nieznalezione else {})}


def z_godzin(godziny: dict, start_utc: str) -> dict | None:
    """Pogoda meczu z godzinowych danych Open-Meteo (czas UTC): godzina rozpoczęcia i dwie następne."""
    czasy = godziny.get("time") or []
    try:
        i = czasy.index(start_utc[:13] + ":00")
    except ValueError:
        return None

    def kawalek(nazwa, od, do):
        return [x for x in (godziny.get(nazwa) or [])[max(od, 0):do] if x is not None]

    t, o, w = kawalek("temperature_2m", i, i + 3), kawalek("precipitation", i, i + 3), kawalek("wind_speed_10m", i, i + 3)
    if not t or not o or not w:
        return None
    return {"temperatura": sum(t) / len(t), "opad": sum(o), "wiatr": sum(w) / len(w),
            "opad_przed": sum(kawalek("precipitation", i - 6, i)) if i >= 6 else None}


def _pogoda_dla(con, mecze: list[tuple], adres: str, rodzaj: str, dodatkowe: dict) -> int:
    """`mecze`: [(mecz_id, start_utc, lat, lon)] z tego samego okna dat. Jedno zapytanie dla wszystkich miejsc."""
    wsp = sorted({(m[2], m[3]) for m in mecze})
    j = pobierz(adres, proby=3, params={"latitude": ",".join(str(x[0]) for x in wsp), "longitude": ",".join(str(x[1]) for x in wsp),
                                        "hourly": ZMIENNE, "timezone": "GMT", **dodatkowe}).json()
    odp = dict(zip(wsp, j if isinstance(j, list) else [j]))
    n = 0
    for mid, start, lat, lon in mecze:
        p = z_godzin(odp[(lat, lon)].get("hourly") or {}, start)
        if p:
            con.execute("INSERT OR REPLACE INTO pogoda VALUES (?,?,?,?,?,?,?)",
                        (mid, p["temperatura"], p["opad"], p["wiatr"], p["opad_przed"], rodzaj, baza.teraz()))
            n += 1
    con.commit()
    return n


def pobierz_archiwum(con, dzis: date | None = None, postep=None) -> dict:
    dzis = dzis or date.today()
    granica = (dzis - timedelta(days=OPOZNIENIE_ARCHIWUM)).isoformat()
    wiersze = con.execute(
        "SELECT mm.mecz_id, mm.start_utc, mi.lat, mi.lon FROM miejsca_meczow mm JOIN miejsca mi ON mi.miasto=mm.miasto AND "
        "mi.kraj=COALESCE(mm.kraj, '') WHERE mi.lat IS NOT NULL AND mm.start_utc IS NOT NULL AND substr(mm.start_utc, 1, 10) <= ? "
        "AND mm.mecz_id NOT IN (SELECT mecz_id FROM pogoda WHERE rodzaj='archiwum')", (granica,)).fetchall()
    dni = defaultdict(list)
    for r in wiersze:
        dni[r[1][:10]].append(tuple(r))
    zapisane, bledy = 0, 0
    for nr, (d, mecze) in enumerate(sorted(dni.items())):
        try:
            zapisane += _pogoda_dla(con, mecze, "https://archive-api.open-meteo.com/v1/archive", "archiwum",
                                    {"start_date": d, "end_date": (date.fromisoformat(d) + timedelta(days=1)).isoformat()})
        except (BladZrodla, ValueError, KeyError):
            bledy += 1
            if bledy >= 5:
                break
        if postep and nr % 50 == 0:
            postep(f"pogoda: dzień {nr + 1} z {len(dni)}")
        time.sleep(0.25)
    return {"pogoda z archiwum (mecze)": zapisane if not bledy else f"{zapisane}, BŁĄD w {bledy} dniach (reszta przy następnym odświeżaniu)"}


def miasto_gospodarza(con, liga: str, gospodarz: str):
    """Miasto, w którym drużyna najczęściej grała u siebie w ostatnich 12 meczach: (miasto, kraj, lat, lon) albo None."""
    r = con.execute("SELECT mm.miasto, COALESCE(mm.kraj, '') FROM miejsca_meczow mm JOIN mecze m ON m.id=mm.mecz_id "
                    "WHERE m.liga=? AND m.gospodarz=? AND m.neutralny=0 ORDER BY m.data DESC LIMIT 12", (liga, gospodarz)).fetchall()
    if not r:
        return None
    miasto, kraj = Counter((x[0], x[1]) for x in r).most_common(1)[0][0]
    w = con.execute("SELECT lat, lon FROM miejsca WHERE miasto=? AND kraj=? AND lat IS NOT NULL", (miasto, kraj)).fetchone()
    return (miasto, kraj, w[0], w[1]) if w else None


def pobierz_prognozy(con, teraz: datetime | None = None) -> dict:
    """Prognoza dla meczów z terminarza na najbliższe 14 dni (w mieście, w którym gospodarz gra u siebie)."""
    teraz = teraz or datetime.now(timezone.utc)
    do = (teraz + timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    mecze = []
    for r in con.execute("SELECT id, liga, gospodarz, start_utc FROM terminarz WHERE dyscyplina='pilka' AND neutralny=0 AND "
                         "start_utc IS NOT NULL AND start_utc BETWEEN ? AND ?", (teraz.strftime("%Y-%m-%dT%H:%M:%SZ"), do)).fetchall():
        m = miasto_gospodarza(con, r["liga"], r["gospodarz"])
        if m:
            mecze.append((r["id"], r["start_utc"], m[2], m[3]))
    if not mecze:
        return {"prognozy pogody (mecze)": 0}
    return {"prognozy pogody (mecze)": _pogoda_dla(con, mecze, "https://api.open-meteo.com/v1/forecast", "prognoza",
                                                    {"forecast_days": 16})}


def pogoda_meczu(con, mecz_id: str | None, liga: str, gospodarz: str) -> dict | None:
    """Do pokazania w aplikacji: pogoda zapisana dla meczu i miasto. None = nie mamy."""
    try:
        r = con.execute("SELECT * FROM pogoda WHERE mecz_id=?", (mecz_id,)).fetchone() if mecz_id else None
    except Exception:      # baza sprzed dodania pogody
        return None
    if not r:
        return None
    m = miasto_gospodarza(con, liga, gospodarz)
    return {"temperatura": r["temperatura"], "opad": r["opad"], "wiatr": r["wiatr"], "opad_przed": r["opad_przed"],
            "rodzaj": r["rodzaj"], "pobrano": r["pobrano"], "miasto": m[0] if m else None}


def odswiez(con=None, postep=None) -> dict:
    con = con or polacz()
    con.executescript(SCHEMAT)
    raport = {}
    for nazwa, f in (("miejsca", lambda: pobierz_miejsca(con, postep)), ("miasta", lambda: geokoduj(con)),
                     ("archiwum", lambda: pobierz_archiwum(con, postep=postep)), ("prognozy", lambda: pobierz_prognozy(con))):
        try:
            raport.update(f())
        except Exception as e:      # jedna część nie zatrzymuje pozostałych
            raport[f"pogoda: {nazwa}"] = f"BŁĄD: {e}"
    return raport


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for k, v in odswiez(postep=lambda t: print("  " + t, flush=True)).items():
        print(f"{k}: {v}")
