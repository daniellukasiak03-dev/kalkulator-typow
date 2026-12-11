"""Kontuzje i zawieszenia w piłce: strony sportsgambler.com (jedna strona na ligę, czytany jest HTML).

ESPN list kontuzji dla piłki nie podaje. To lista ogłoszonych braków, a nie potwierdzony skład: znak zapytania
na stronie znaczy „niepewny". Nazwy drużyn ze strony są dopasowywane do nazw w bazie po podobieństwie; pary,
których nie da się dopasować pewnie, wpisuje się w `[pilka.braki_nazwy]` w config.toml.
"""
from __future__ import annotations

import html
import re
import time
import unicodedata
from datetime import date
from difflib import SequenceMatcher

from dane import baza
from zrodla.wspolne import pobierz

ZRODLO = "sportsgambler"
ADRES = "https://www.sportsgambler.com/injuries/football/{}/"
# rodzaj wpisu na stronie -> status w tabeli `braki` (te same nazwy co w ESPN, żeby reszta aplikacji czytała je tak samo)
STATUS = {"injury-plus": "Out", "injury-questionmark": "Day-To-Day", "redcard": "Suspension", "yellowcard": "Suspension"}
URAZ = {"Thigh": "udo", "Knee": "kolano", "Ankle": "kostka", "Calf": "łydka", "Groin": "pachwina", "Foot": "stopa",
        "Hamstring": "mięsień dwugłowy", "Muscle": "mięsień", "Illness": "choroba", "Other": "inne", "Back": "plecy",
        "Shoulder": "bark", "Hip": "biodro", "Achilles": "ścięgno Achillesa", "Head": "głowa", "Toe": "palec stopy",
        "Hand": "ręka", "Arm": "ręka", "Leg": "noga", "Rib": "żebra", "Concussion": "wstrząśnienie mózgu",
        "Cruciate ligame": "więzadło krzyżowe", "Cruciate ligament": "więzadło krzyżowe", "Knock": "stłuczenie",
        "Yellow cards": "zawieszenie za żółte kartki", "Red card (direct)": "zawieszenie za czerwoną kartkę",
        "2nd yellow (Red)": "zawieszenie za drugą żółtą kartkę", "Suspended": "zawieszenie", "Suspension": "zawieszenie"}
POZYCJA = {"G": "BR", "D": "OBR", "M": "POM", "F": "NAP"}
_PUSTE = {"fc", "cf", "afc", "sc", "ac", "as", "cd", "ud", "sv", "fk", "if", "bk", "ff", "sk", "club", "de", "the", "ca", "cp"}


def _pole(wiersz: str, klasa: str) -> str:
    m = re.search(rf'<span class="{klasa}[^"]*">(.*?)</span>', wiersz, re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


def _liczba(tekst: str) -> int:
    return int(tekst) if tekst.isdigit() else 0


def parsuj(strona: str) -> dict[str, list[dict]]:
    """Zwraca {nazwa drużyny na stronie: [braki]}. Drużyna bez braków ma pustą listę."""
    wynik = {}
    for blok in strona.split('<h3 class="injuries-title"')[1:]:
        m = re.search(r">\s*(?:<a[^>]*>)?\s*([^<]+?)\s*<", blok)
        if not m:
            continue
        lista = wynik.setdefault(html.unescape(m.group(1)), [])
        for w in blok.split('<div class="inj-row">')[1:]:
            rodzaj = re.search(r'<span class="inj-type ([^"]+)"', w)
            zawodnik = _pole(w, "inj-player")
            if not rodzaj or not zawodnik:
                continue
            uraz, powrot = _pole(w, "inj-info"), _pole(w, "inj-return")
            mecze, gole = _liczba(_pole(w, "inj-game")), _liczba(_pole(w, "inj-goals"))
            lista.append(dict(zawodnik=zawodnik, pozycja=POZYCJA.get(_pole(w, "inj-position")),
                              status=STATUS.get(rodzaj.group(1).strip(), "Day-To-Day"), uraz=URAZ.get(uraz, uraz) or None,
                              powrot=powrot if re.fullmatch(r"\d{4}-\d{2}-\d{2}", powrot) else None,
                              opis=f"w tych rozgrywkach: mecze {mecze}, gole {gole}"))
    return wynik


def _norm(nazwa: str) -> list[str]:
    s = unicodedata.normalize("NFKD", nazwa.lower().replace("ø", "o").replace("ł", "l").replace("ß", "ss"))
    s = re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", ""))
    slowa = [x for x in s.split() if x not in _PUSTE]
    return slowa or s.split()


def _podobienstwo(a: str, b: str) -> float:
    x, y = _norm(a), _norm(b)
    if x == y:
        return 1.0
    krotsza, dluzsza = sorted((x, y), key=len)
    # „Man City" i „Manchester City": każde słowo krótszej nazwy zaczyna któreś słowo dłuższej (albo odwrotnie)
    if all(any(d.startswith(k) or k.startswith(d) for d in dluzsza) for k in krotsza):
        return 0.9 if len(krotsza) == len(dluzsza) else 0.8
    return 0.75 * SequenceMatcher(None, " ".join(x), " ".join(y)).ratio()


def dopasuj(obce: list[str], nasze: list[str], reczne: dict | None = None, prog: float = 0.6) -> dict[str, str]:
    """Nazwa ze strony -> nazwa w bazie. Każda nazwa z bazy najwyżej raz; poniżej progu albo przy dwóch równie
    dobrych kandydatach drużyna zostaje niedopasowana (lepiej brak niż braki przypisane cudzej drużynie)."""
    wynik = {}
    for o in obce:
        wpis = (reczne or {}).get(o, [])
        for n in [wpis] if isinstance(wpis, str) else wpis:
            if n in nasze and n not in wynik.values():
                wynik[o] = n
                break
    wolne_o, wolne_n = [o for o in obce if o not in wynik], [n for n in nasze if n not in wynik.values()]
    pary = sorted(((_podobienstwo(o, n), o, n) for o in wolne_o for n in wolne_n), reverse=True)
    for p, o, n in pary:
        if p < prog or o in wynik or n in wynik.values():
            continue
        rywale = [q for q, o2, n2 in pary if q == p and (o2 == o) != (n2 == n) and o2 not in wynik and n2 not in wynik.values()]
        if rywale and p < 1.0:
            continue
        wynik[o] = n
    return wynik


def _druzyny(con, liga: str) -> list[str]:
    """Drużyny ligi w ostatnim sezonie z bazy (puchary: nazwy z meczów pucharowych)."""
    sezon = con.execute("SELECT MAX(sezon) FROM mecze WHERE liga=?", (liga,)).fetchone()[0]
    return sorted({d for r in con.execute("SELECT gospodarz, gosc FROM mecze WHERE liga=? AND sezon=? UNION "
                                          "SELECT gospodarz, gosc FROM terminarz WHERE liga=?", (liga, sezon, liga)) for d in r})


def odswiez(con=None, dzis: date | None = None, przerwa: float = 1.0) -> dict:
    con = con or baza.polacz()
    cfg = baza.konfiguracja()["pilka"]
    dzien = (dzis or date.today()).isoformat()
    raport, niedopasowane = {}, {}
    for liga, slug in cfg.get("braki", {}).items():
        try:
            druzyny = parsuj(pobierz(ADRES.format(slug)).text)
        except Exception as e:      # jedna liga nie blokuje pozostałych
            raport[f"{liga} braki"] = f"BŁĄD: {e}"
            continue
        if not druzyny:
            raport[f"{liga} braki"] = "BŁĄD: strona bez drużyn (zostają poprzednie dane)"
            continue
        slownik = dopasuj(list(druzyny), _druzyny(con, liga), cfg.get("braki_nazwy", {}))
        obce = [d for d in druzyny if d not in slownik]
        if obce:
            niedopasowane[liga] = obce
        t = baza.teraz()
        wiersze = [(liga, dzien, slownik[d], f"{slownik[d]}|{b['zawodnik']}", b["zawodnik"], b["pozycja"], b["status"], b["uraz"],
                    b["powrot"], b["opis"], None, ZRODLO, t) for d, lista in druzyny.items() if d in slownik for b in lista]
        if not wiersze:     # cała liga bez jednego wpisu: strona tej ligi nie prowadzi, a nie „wszyscy zdrowi"
            raport[f"{liga} braki"] = "strona bez żadnego wpisu (nie zapisuję: to nie znaczy, że wszyscy są zdrowi)"
            continue
        con.execute("DELETE FROM braki WHERE liga=? AND dzien=?", (liga, dzien))
        con.execute("DELETE FROM braki_pokrycie WHERE liga=? AND dzien=?", (liga, dzien))
        con.executemany("INSERT INTO braki_pokrycie VALUES (?,?,?)", [(liga, dzien, n) for n in slownik.values()])
        con.executemany("INSERT OR REPLACE INTO braki VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", wiersze)
        con.commit()
        raport[f"{liga} braki"] = len(wiersze)
        bez_listy = [n for n in _druzyny(con, liga) if n not in slownik.values()]
        if bez_listy:
            raport[f"{liga}: drużyny bez listy"] = len(bez_listy)
        time.sleep(przerwa)
    if niedopasowane:
        raport["drużyny bez dopasowanej nazwy (braki pominięte)"] = niedopasowane
    return raport


if __name__ == "__main__":
    print(odswiez())
