"""Tabela ligi piłkarskiej ze zdjęcia albo z tekstu skopiowanego ze strony.

Obraz czyta Tesseract (ten sam program co przy kursach ze zrzutu, aplikacja/zrzut.py). Z każdego wiersza wyłuskiwane są:
nazwa drużyny, mecze, zwycięstwa, remisy, porażki i gole. Wiersz jest przyjęty tylko wtedy, gdy mecze są sumą
zwycięstw, remisów i porażek; pozostałe wracają jako nieodczytane. Wynik to PROPOZYCJA do sprawdzenia:
nic nie zapisuje się samo, a liga powstaje dopiero po zatwierdzeniu formularza (i jego własnych sprawdzeniach).
"""
from __future__ import annotations

import re

from aplikacja.mecze_zdjecie import _nazwa

_LICZBA = re.compile(r"^[+\-]?\d+$")
_GOLE = re.compile(r"^(\d+)[:\-](\d+)$")
_SMIEC = re.compile(r"^(?:[^\W\d_]|.*[^\w.'\-].*)$")       # jedna litera albo słowo ze znakiem spoza liter, cyfr i . ' -


def _wiersz(linia: str) -> dict | None | str:
    """Wiersz tabeli jako słownik; None dla linii bez liczb (nagłówek, śmieci); tekst linii, gdy nie da się jej odczytać."""
    linia = re.sub(r"[|«»#]", " ", linia).replace("—", "-").replace("–", "-").replace("−", "-")
    linia = re.sub(r"(\d)\s*:\s*(\d)", r"\1:\2", linia).strip()
    slowa = linia.split()
    if slowa and re.fullmatch(r"\d{1,2}[.)]?", slowa[0]):
        slowa = slowa[1:]
    while len(slowa) > 1 and _SMIEC.match(slowa[0]):      # resztki herbu przed nazwą: „@", „($)", pojedyncza litera
        slowa = slowa[1:]
    if slowa:
        slowa[0] = slowa[0].lstrip("[({&@©®$%*")
    ogon = []
    while slowa and (_LICZBA.match(slowa[-1]) or _GOLE.match(slowa[-1])):
        ogon.insert(0, slowa.pop())
    nazwa = _nazwa(" ".join(slowa))
    if len(ogon) < 4:
        return None if not re.search(r"\d", linia) else linia if re.search(r"[^\W\d_]{2}", linia) and len(ogon) >= 2 else None
    if not re.search(r"[^\W\d_]{2}", nazwa):
        return linia
    gole = next((i for i, x in enumerate(ogon) if _GOLE.match(x) and not _LICZBA.match(x)), None)
    if gole is not None:
        gz, gs = map(int, _GOLE.match(ogon[gole]).groups())
        liczby = [int(x) for x in ogon[:gole]]
        reszta = [int(x) for x in ogon[gole + 1:]]
    else:
        liczby, reszta = [int(x) for x in ogon], []
    if not liczby or min(liczby) < 0:
        liczby = [abs(x) for x in liczby]
    m = liczby[0] if liczby else -1
    trojki = [i for i in range(1, len(liczby) - 2) if sum(liczby[i:i + 3]) == m]
    if not trojki:
        return linia

    def punkty_pasuja(i):
        z, r = liczby[i], liczby[i + 1]
        inne = liczby[1:i] + liczby[i + 3 + (0 if gole is not None else 2):] + reszta
        return 3 * z + r in [abs(x) for x in inne]

    i = next((t for t in trojki if punkty_pasuja(t)), trojki[0])
    z, r, p = liczby[i:i + 3]
    if gole is None:
        if len(liczby) < i + 5:
            return linia
        gz, gs = liczby[i + 3], liczby[i + 4]
        osobno_pewne = len(liczby) > i + 5 and abs(gz - gs) == abs(liczby[i + 5]) and _mozliwe(m, z, p, gz, gs)
        if not osobno_pewne:
            # „41:9 32" odczytane bez dwukropka jako „419 32": gole rozdziela kolumna różnicy bramek (41 - 9 = 32)
            cyfry, roznica = ogon[i + 3].lstrip("+-"), ogon[i + 4]
            podzialy = {(int(cyfry[:k]), int(cyfry[k:])) for k in range(1, len(cyfry)) if cyfry[k] != "0" or k == len(cyfry) - 1}
            pasuje = [(a, b) for a, b in podzialy if _mozliwe(m, z, p, a, b) and
                      (a - b == int(roznica) if roznica[0] in "+-" else abs(a - b) == int(roznica))]
            if len(pasuje) == 1:
                gz, gs = pasuje[0]
    if not _mozliwe(m, z, p, gz, gs):
        return linia
    return {"druzyna": nazwa, "m": m, "z": z, "r": r, "p": p, "gz": gz, "gs": gs}


def _wiersz_hokej(linia: str) -> dict | None | str:
    """Wiersz tabeli hokejowej: mecze, zwycięstwa, zwycięstwa po dogrywce lub karnych, takie porażki, porażki, gole
    (np. „1. Pardubice 25 17 2 1 5 97:58 56"). Przyjęty tylko, gdy mecze są sumą czterech liczb i gole są możliwe."""
    linia = re.sub(r"[|«»#]", " ", linia).replace("—", "-").replace("–", "-").replace("−", "-")
    linia = re.sub(r"(\d)\s*:\s*(\d)", r"\1:\2", linia).strip()
    slowa = linia.split()
    if slowa and re.fullmatch(r"\d{1,2}[.)]?", slowa[0]):
        slowa = slowa[1:]
    while len(slowa) > 1 and _SMIEC.match(slowa[0]):
        slowa = slowa[1:]
    if slowa:
        slowa[0] = slowa[0].lstrip("[({&@©®$%*")
    ogon = []
    while slowa and (_LICZBA.match(slowa[-1]) or _GOLE.match(slowa[-1])):
        ogon.insert(0, slowa.pop())
    nazwa = _nazwa(" ".join(slowa))
    if len(ogon) < 5:
        return None if not re.search(r"\d", linia) else linia if re.search(r"[^\W\d_]{2}", linia) and len(ogon) >= 2 else None
    if not re.search(r"[^\W\d_]{2}", nazwa):
        return linia
    gole = next((i for i, x in enumerate(ogon) if _GOLE.match(x) and not _LICZBA.match(x)), None)
    try:
        liczby = [abs(int(x)) for x in (ogon[:gole] if gole is not None else ogon)]
    except ValueError:
        return linia
    if len(liczby) < 5:
        return linia
    m, z, zd, pd_, p = liczby[:5]
    if gole is not None:
        gz, gs = map(int, _GOLE.match(ogon[gole]).groups())
    elif len(liczby) >= 7:
        gz, gs = liczby[5], liczby[6]
    else:
        return linia
    if m != z + zd + pd_ + p or not _mozliwe(m, z + zd, p + pd_, gz, gs):
        return linia
    return {"druzyna": nazwa, "m": m, "z": z, "zd": zd, "pd": pd_, "p": p, "gz": gz, "gs": gs}


def _mozliwe(m: int, z: int, p: int, gz: int, gs: int) -> bool:
    """Czy takie gole mogą być prawdziwe: najwyżej 10 na mecz, a każde zwycięstwo to co najmniej jeden gol strzelony
    i każda porażka co najmniej jeden stracony. Odrzuca zlepione liczby („8 12" odczytane jako „812")."""
    return max(gz, gs) <= 10 * max(m, 1) and gz >= z and gs >= p


def parsuj(tekst: str, dyscyplina: str = "pilka") -> dict:
    """{"wiersze": [...], "nieodczytane": [linie]} z tekstu tabeli (z OCR albo skopiowanego ze strony).
    Hokej: wiersze mają zd i pd (zwycięstwa i porażki po dogrywce lub karnych) zamiast remisów."""
    wiersze, zle, byly = [], [], set()
    for linia in tekst.splitlines():
        w = _wiersz_hokej(linia) if dyscyplina == "hokej" else _wiersz(linia)
        if isinstance(w, str):
            zle.append(w)
        elif w and w["druzyna"].casefold() not in byly:
            byly.add(w["druzyna"].casefold())
            wiersze.append(w)
    return {"wiersze": wiersze, "nieodczytane": zle}
