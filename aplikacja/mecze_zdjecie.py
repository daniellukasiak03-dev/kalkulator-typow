"""Wyniki i terminarz ligi ze zdjęcia albo z tekstu skopiowanego ze strony.

Obraz czyta Tesseract (aplikacja/zrzut.py). Rozumiane są mecze zapisane w JEDNYM wierszu:
    28.11.2026 Unia - Orzeł 2:1 (1:0)        Unia 2:1 Orzeł        12.12 18:30 Orzeł - Unia
Data może stać w wierszu meczu albo w osobnym wierszu nad meczami (nagłówek kolejki). Wynik to PROPOZYCJA w postaci
wierszy CSV do pola formularza: nic nie zapisuje się samo. Czego nie da się odczytać pewnie, wraca jako nieodczytane.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date
from difflib import SequenceMatcher

MIES = {"sty": 1, "lut": 2, "mar": 3, "kwi": 4, "maj": 5, "cze": 6, "lip": 7, "sie": 8, "wrz": 9, "paz": 10, "paź": 10,
        "lis": 11, "gru": 12}
_D_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_D_KROPKI = re.compile(r"(?<![\d:.])(\d{1,2})[./](\d{1,2})(?:[./](\d{4}|\d{2}))?\.?(?![\d:])")
_D_SLOWNIE = re.compile(r"\b(\d{1,2})\s+(sty|lut|mar|kwi|maj|cze|lip|sie|wrz|pa[zź]|lis|gru)[a-ząćęłńóśźż]*\.?(?:\s+(\d{4}))?", re.I)
_DZIEN_TYG = re.compile(r"\b(poniedzia\w+|wtor\w+|[śs]rod\w+|czwart\w+|pi[ąa]t\w+|sobot\w+|niedziel\w+|pon|wt|[śs]r|czw|pt|sob|niedz|nd)\b\.?,?", re.I)
_GODZINA = re.compile(r"(?<![\d:])([01]?\d|2[0-3])[:.]([0-5]\d)(?![\d:])")
_KONIEC = re.compile(r"[\s,]+(?:(po\s+dogr\w*\.?|pd\.?|dogr\.?|OT|AET)|(po\s+karnych|karne|rz\.?\s?k\.?|k\.|pk\.?|SO))\s*$", re.I)
_PARA = re.compile(r"(\d+)\s*[:\-]\s*(\d+)")
_WYNIK_NA_KONCU = re.compile(r"^(.+?)\s+-\s+(.+?)\s+(\d+)\s*[:\-]\s*(\d+)[.,]?$")
_WYNIK_W_SRODKU = re.compile(r"^(.+?)\s+(\d+)\s*[:\-]\s*(\d+)[.,]?\s+(.+)$")
_PARA_DRUZYN = re.compile(r"^(.+?)\s+(?:-|vs\.?)\s+(.+)$", re.I)
_LITERY = re.compile(r"[^\W\d_]{2}")


def _dzien(rok: int | None, mies: int, dzien: int, dzis: date) -> tuple[str | None, bool]:
    """(data, czy rok dopisany). Bez roku: ten rok, w którym dzień wypada najbliżej dzisiejszego."""
    try:
        if rok is not None:
            return date(rok if rok > 99 else 2000 + rok, mies, dzien).isoformat(), False
        kand = []
        for r in (dzis.year - 1, dzis.year, dzis.year + 1):
            try:
                kand.append(date(r, mies, dzien))
            except ValueError:
                pass
        return (min(kand, key=lambda d: abs((d - dzis).days)).isoformat(), True) if kand else (None, False)
    except ValueError:
        return None, False


def _wytnij_date(linia: str, dzis: date) -> tuple[str | None, bool, str]:
    for wz, jak in ((_D_ISO, "iso"), (_D_SLOWNIE, "slownie"), (_D_KROPKI, "kropki")):
        for m in wz.finditer(linia):
            if jak == "iso":
                d, dop = _dzien(int(m[1]), int(m[2]), int(m[3]), dzis)
            elif jak == "slownie":
                d, dop = _dzien(int(m[3]) if m[3] else None, MIES[m[2].lower()[:3]], int(m[1]), dzis)
            else:
                d, dop = _dzien(int(m[3]) if m[3] else None, int(m[2]), int(m[1]), dzis)
            if d:
                return d, dop, linia[:m.start()] + " " + linia[m.end():]
    return None, False, linia


def _nazwa(t: str) -> str:
    """Nazwa drużyny bez śmieci z brzegów. Końcowe „Il", „ll", „1I" to w odczycie prawie zawsze rzymskie II / III."""
    t = " ".join(t.replace(";", ",").split()).strip(" .,:-")
    return re.sub(r"(?<= )[Il1]{2,3}$", lambda m: "I" * len(m[0]), t) if re.search(r" (?![1]+$)[Il1]{2,3}$", t) else t


def _mecz(linia: str, rodzaj: str, dzis: date) -> dict:
    """Rozbiór jednego wiersza: {"data", "mecz" (albo None), "bez_wyniku", "probowal"}."""
    linia = re.sub(r"[—–−]", "-", linia.replace("|", " "))
    d, dopisany, t = _wytnij_date(linia, dzis)
    t = _DZIEN_TYG.sub(" ", t)
    pary = [(int(a), int(b)) for grupa in re.findall(r"\(([^)]*)\)", t) for a, b in _PARA.findall(grupa)]
    t = re.sub(r"\([^)]*\)", " ", t)
    godzina = None
    m = _GODZINA.search(t) if rodzaj == "terminarz" else re.match(r"^\W*([01]?\d|2[0-3])[:.]([0-5]\d)(?![\d:])(?=\s+\D)", t)
    if m:
        godzina, t = f"{int(m[1]):02d}:{m[2]}", t[:m.start()] + " " + t[m.end():]
    koniec = None
    m = _KONIEC.search(t)
    if m and rodzaj == "wyniki":
        koniec, t = ("OT" if m[1] else "SO"), t[:m.start()]
    t = re.sub(r"^\s*\d{1,3}[.)]\s+", "", " ".join(t.split())).strip(" ,;")
    wynik = {"data": d, "rok_dopisany": dopisany, "mecz": None, "bez_wyniku": False,
             "probowal": bool(_LITERY.search(t)) and (" - " in t or bool(_PARA.search(t)))}
    if rodzaj == "terminarz":
        m = _PARA_DRUZYN.match(t)
        if m and not _PARA.search(t):
            gosp, gosc = _nazwa(m[1]), _nazwa(m[2])
            if _LITERY.search(gosp) and _LITERY.search(gosc):
                wynik["mecz"] = {"gospodarz": gosp, "gosc": gosc, "godzina": godzina}
        return wynik
    m = _WYNIK_NA_KONCU.match(t)
    if m:
        gosp, gosc, g, a = _nazwa(m[1]), _nazwa(m[2]), int(m[3]), int(m[4])
    else:
        m = _WYNIK_W_SRODKU.match(t)
        if not m:
            # „bez wyniku" tylko wtedy, gdy w wierszu nie ma żadnych liczb po nazwach (inaczej to nieodczytany wynik)
            wynik["bez_wyniku"] = bool(_PARA_DRUZYN.match(t)) and not pary and not re.search(r"\d+[.,]?$", t)
            wynik["probowal"] = wynik["probowal"] and not wynik["bez_wyniku"]
            return wynik
        gosp, g, a, gosc = _nazwa(m[1]), int(m[2]), int(m[3]), _nazwa(m[4])
    if _LITERY.search(gosp) and _LITERY.search(gosc):
        wynik["mecz"] = {"gospodarz": gosp, "gosc": gosc, "g": g, "a": a, "pary": pary, "koniec": koniec}
    return wynik


def _ujednolic(mecze: list[dict]) -> tuple[list[str], list[str]]:
    """Nazwę odczytaną rzadziej zastępuje bardzo podobną, odczytaną częściej (OCR myli pojedyncze litery).
    Zwraca (połączone, podobne o tej samej liczbie wystąpień: do sprawdzenia)."""
    ile = Counter(m[k] for m in mecze for k in ("gospodarz", "gosc"))
    klucz = lambda x: re.sub(r"[\W_]", "", x.casefold())
    zamiana, polaczone, podobne = {}, [], []
    nazwy = sorted(ile, key=lambda n: (-ile[n], n))
    for i, rzadsza in enumerate(nazwy):
        for czestsza in nazwy[:i]:
            podobienstwo = SequenceMatcher(None, klucz(rzadsza), klucz(czestsza)).ratio()
            if czestsza in zamiana or podobienstwo < 0.8 or klucz(rzadsza) + "ii" == klucz(czestsza) or klucz(czestsza) + "ii" == klucz(rzadsza):
                continue
            if ile[czestsza] > ile[rzadsza] and podobienstwo >= 0.85:
                zamiana[rzadsza] = czestsza
                polaczone.append(f"{rzadsza} → {czestsza}")
            else:
                podobne.append(f"{czestsza} / {rzadsza}")
            break
    for m in mecze:
        for k in ("gospodarz", "gosc"):
            m[k] = zamiana.get(m[k], m[k])
    return polaczone, podobne


NAGLOWKI = {("wyniki", "pilka"): "data;gospodarz;gosc;wynik;polowa", ("wyniki", "hokej"): "data;gospodarz;gosc;wynik;zakonczenie",
            ("wyniki", "koszykowka"): "data;gospodarz;gosc;wynik;kwarty;po4;zakonczenie"}


def parsuj(tekst: str, rodzaj: str, dyscyplina: str, dzis: date | None = None) -> dict:
    """{"csv", "wiersze", "druzyny": {nazwa: ile meczów}, "nieodczytane", "uwagi"} z tekstu wyników albo terminarza."""
    if rodzaj not in ("wyniki", "terminarz") or dyscyplina not in ("pilka", "hokej", "koszykowka"):
        raise ValueError("nieznany rodzaj danych albo dyscyplina")
    dzis = dzis or date.today()
    mecze, zle, bez_wyniku, biezaca, dopisane = [], [], 0, None, False
    for linia in tekst.splitlines():
        if not linia.strip():
            continue
        w = _mecz(linia, rodzaj, dzis)
        if w["data"]:
            biezaca, rok_tej = w["data"], w["rok_dopisany"]
        if w["mecz"] is None:
            if w["bez_wyniku"]:
                bez_wyniku += 1
            elif w["probowal"]:
                zle.append(linia.strip())
            continue
        if biezaca is None:
            zle.append(f"{linia.strip()}   (brak daty)")
            continue
        dopisane = dopisane or rok_tej
        mecze.append({"data": biezaca, **w["mecz"]})
    polaczone, podobne = _ujednolic(mecze)
    linie, byly = [], set()
    for m in mecze:
        id_ = (m["data"], m["gospodarz"], m["gosc"])
        if id_ in byly or m["gospodarz"] == m["gosc"]:
            continue
        byly.add(id_)
        if rodzaj == "terminarz":
            linie.append(f"{m['data']};{m['godzina'] or ''};{m['gospodarz']};{m['gosc']}")
            continue
        poczatek, pary = f"{m['data']};{m['gospodarz']};{m['gosc']};{m['g']}:{m['a']}", m["pary"]
        if dyscyplina == "pilka":
            pol = f"{pary[0][0]}:{pary[0][1]}" if len(pary) == 1 and pary[0][0] <= m["g"] and pary[0][1] <= m["a"] else ""
            linie.append(f"{poczatek};{pol}")
        elif dyscyplina == "hokej":
            linie.append(f"{poczatek};{m['koniec'] or 'REG'}")
        else:
            zgodne = len(pary) >= 4 and (sum(x for x, _ in pary), sum(y for _, y in pary)) == (m["g"], m["a"])
            kwarty = " ".join(f"{x}:{y}" for x, y in pary) if zgodne else ""
            linie.append(f"{poczatek};{kwarty};;{'OT' if m['koniec'] and not kwarty else ''}")
    uwagi = []
    if dopisane:
        uwagi.append("W odczycie były daty bez roku: dopisałem rok, w którym dzień wypada najbliżej dzisiejszego. Sprawdź daty.")
    if polaczone:
        uwagi.append("Nazwy uznane za tę samą drużynę (rzadsza zamieniona na częstszą): " + "; ".join(polaczone) + ".")
    if podobne:
        uwagi.append("Bardzo podobne nazwy, których nie łączyłem (ta sama drużyna czy dwie różne?): " + "; ".join(podobne) + ".")
    if bez_wyniku:
        uwagi.append(f"Mecze bez wyniku pominięte: {bez_wyniku} (wczytaj je jako terminarz).")
    if rodzaj == "wyniki" and dyscyplina == "koszykowka" and any(l.endswith(";OT") for l in linie):
        uwagi.append("Mecze z dogrywką bez kwart mają puste po4: dopisz wynik po 4 kwartach, inaczej liga się nie założy.")
    naglowek = "data;godzina;gospodarz;gosc" if rodzaj == "terminarz" else NAGLOWKI[(rodzaj, dyscyplina)]
    druzyny = Counter(x for l in linie for x in l.split(";")[2 if rodzaj == "terminarz" else 1:][:2])
    return {"csv": "\n".join([naglowek, *linie]) if linie else "", "naglowek": naglowek, "wiersze": len(linie),
            "druzyny": dict(sorted(druzyny.items())), "nieodczytane": zle, "uwagi": uwagi}
