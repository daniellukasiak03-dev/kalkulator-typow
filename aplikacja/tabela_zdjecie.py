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


def _wiersz(linia: str) -> dict | None | str:
    """Wiersz tabeli jako słownik; None dla linii bez liczb (nagłówek, śmieci); tekst linii, gdy nie da się jej odczytać."""
    linia = linia.replace("|", " ").replace("—", "-").replace("–", "-").replace("−", "-")
    linia = re.sub(r"(\d)\s*:\s*(\d)", r"\1:\2", linia).strip()
    slowa = linia.split()
    if slowa and re.fullmatch(r"\d{1,2}[.)]?", slowa[0]):
        slowa = slowa[1:]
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
    if max(gz, gs) > 10 * max(m, 1):          # ponad 10 goli na mecz: zlepione liczby („8 12" odczytane jako „812")
        return linia
    return {"druzyna": nazwa, "m": m, "z": z, "r": r, "p": p, "gz": gz, "gs": gs}


def parsuj(tekst: str) -> dict:
    """{"wiersze": [...], "nieodczytane": [linie]} z tekstu tabeli (z OCR albo skopiowanego ze strony)."""
    wiersze, zle, byly = [], [], set()
    for linia in tekst.splitlines():
        w = _wiersz(linia)
        if isinstance(w, str):
            zle.append(w)
        elif w and w["druzyna"].casefold() not in byly:
            byly.add(w["druzyna"].casefold())
            wiersze.append(w)
    return {"wiersze": wiersze, "nieodczytane": zle}
