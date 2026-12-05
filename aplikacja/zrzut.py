"""Kursy ze zrzutu ekranu albo z tekstu skopiowanego ze strony bukmachera.

Obraz czyta Tesseract (osobny program, instalowany raz: README, „Zrzuty ekranu"). Z tekstu wyłuskiwane są tylko
proste, jednoznaczne zapisy: 1X2, zwycięzca, suma i handicap. Wynik to PROPOZYCJE: nic nie zapisuje się samo,
użytkownik zaznacza, co jest dobrze odczytane. Czego nie da się odczytać pewnie, tego tu nie ma.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ZWYKLE_MIEJSCA = (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe")
MAKS_OBRAZ = 12 * 1024 * 1024
WLASNE_JEZYKI = Path(__file__).resolve().parent.parent / "dane" / "tessdata"     # języki bez uprawnień administratora
_KURS = r"(\d{1,3}[.,]\d{2})"
_LINIA = r"(\d{1,3}(?:[.,]\d{1,2})?)"
_POW = r"(?:powy[zż]ej|ponad|wi[eę]cej ni[zż]|over)"
_PON = r"(?:poni[zż]ej|mniej ni[zż]|under)"


class BrakTesseracta(Exception):
    pass


def znajdz_tesseract(cfg: dict | None = None) -> str | None:
    wpisana = ((cfg or {}).get("ocr") or {}).get("tesseract")
    for sciezka in (wpisana, shutil.which("tesseract"), *ZWYKLE_MIEJSCA):
        if sciezka and Path(sciezka).is_file():
            return str(sciezka)
    return None


def katalog_jezykow(cfg: dict | None = None) -> str | None:
    """Katalog z plikami *.traineddata: wpisany w config.toml ([ocr] tessdata) albo dane/tessdata, jeśli zawiera
    język angielski (Tesseract czyta wtedy tylko z niego). None = domyślny katalog Tesseracta."""
    wpisany = ((cfg or {}).get("ocr") or {}).get("tessdata")
    for k in (wpisany, WLASNE_JEZYKI):
        if k and (Path(k) / "eng.traineddata").is_file():
            return str(k)
    return None


def odczytaj(obraz: bytes, cfg: dict | None = None) -> str:
    """Tekst z obrazu. BrakTesseracta, gdy programu nie ma; ValueError, gdy obrazu nie da się odczytać."""
    program = znajdz_tesseract(cfg)
    if not program:
        raise BrakTesseracta("Na tym komputerze nie ma programu Tesseract. Instalacja jest opisana w README; "
                             "do tego czasu możesz wkleić tekst skopiowany ze strony bukmachera.")
    if not obraz or len(obraz) > MAKS_OBRAZ:
        raise ValueError("Obraz jest pusty albo większy niż 12 MB.")
    kat_jezykow = katalog_jezykow(cfg)
    skad = ["--tessdata-dir", kat_jezykow] if kat_jezykow else []
    jezyki = subprocess.run([program, *skad, "--list-langs"], capture_output=True, text=True, errors="replace").stdout.split()
    jezyk = "pol+eng" if "pol" in jezyki else "eng"
    with tempfile.TemporaryDirectory() as kat:
        plik = Path(kat) / "zrzut"
        plik.write_bytes(obraz)
        p = subprocess.run([program, str(plik), "stdout", *skad, "-l", jezyk, "--psm", "6"], capture_output=True, timeout=60)
    if p.returncode != 0:
        raise ValueError("Tesseract nie odczytał tego pliku. Czy to na pewno obraz (PNG albo JPG)?")
    return p.stdout.decode("utf-8", errors="replace")


_POWIEKSZ = r"""
Add-Type -AssemblyName System.Drawing
$a = [System.Drawing.Image]::FromFile($env:KT_WE)
$k = [double]$env:KT_RAZY
if ($a.Width * $k -le 6000 -and $a.Height * $k -le 6000) {
  $b = New-Object System.Drawing.Bitmap ([int]($a.Width * $k)), ([int]($a.Height * $k))
  $g = [System.Drawing.Graphics]::FromImage($b)
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $g.DrawImage($a, 0, 0, $b.Width, $b.Height)
  $b.Save($env:KT_WY, [System.Drawing.Imaging.ImageFormat]::Png)
}
"""


def powieksz(obraz: bytes, razy: int = 3) -> bytes | None:
    """Obraz powiększony `razy` razy (PNG). Robi to Windows (System.Drawing przez PowerShell), bez dodatkowych bibliotek.
    None, gdy się nie da: inny system, plik nie jest obrazem albo po powiększeniu miałby ponad 6000 pikseli."""
    program = shutil.which("powershell")
    if not program or not obraz:
        return None
    with tempfile.TemporaryDirectory() as kat:
        we, wy = Path(kat) / "we", Path(kat) / "wy.png"
        we.write_bytes(obraz)
        try:
            subprocess.run([program, "-NoProfile", "-NonInteractive", "-Command", _POWIEKSZ], capture_output=True, timeout=60,
                           env={**os.environ, "KT_WE": str(we), "KT_WY": str(wy), "KT_RAZY": str(razy)})
        except (OSError, subprocess.TimeoutExpired):
            return None
        return wy.read_bytes() if wy.is_file() else None


def odczytaj_najlepiej(obraz: bytes, cfg: dict | None, ocena) -> str:
    """Tekst z obrazu czytanego dwa razy: w oryginalnej wielkości i powiększonego trzykrotnie (drobne litery ze zrzutów
    stron czytają się wtedy dużo lepiej, ale duże bywają gorzej). Zwraca ten odczyt, który według `ocena(tekst)` daje
    więcej; przy remisie oryginalny."""
    tekst = odczytaj(obraz, cfg)
    duzy = powieksz(obraz)
    if duzy:
        try:
            tekst_duzy = odczytaj(duzy, cfg)
        except ValueError:
            return tekst
        if ocena(tekst_duzy) > ocena(tekst):
            return tekst_duzy
    return tekst


def _f(x: str) -> float:
    return float(x.replace(",", "."))


def _kurs_ok(k: float) -> bool:
    return 1.0 < k <= 200.0


def rozpoznaj(tekst: str, dyscyplina: str) -> list[dict]:
    """Propozycje kursów z tekstu: [{rynek, strona, linia, kurs, zrodlo}]. Bez powtórzeń, w kolejności z tekstu."""
    wiersze = [re.sub(r"\s+", " ", w).strip() for w in tekst.replace("\u00a0", " ").splitlines()]
    wiersze = [w for w in wiersze if w]
    wynik, byly = [], set()

    def dodaj(rynek, strona, linia, kurs, zrodlo, niepewny=False):
        klucz = (rynek, strona, linia)
        if _kurs_ok(kurs) and klucz not in byly:
            byly.add(klucz)
            wynik.append({"rynek": rynek, "strona": strona, "linia": linia, "kurs": kurs, "zrodlo": zrodlo,
                          "niepewny": niepewny})

    w_handicapie = False
    for i, w in enumerate(wiersze):
        male = w.lower()
        naglowek = wiersze[i - 1].lower() if i else ""
        # sumy: „Powyżej 2.5 1.85" i „Poniżej 2.5 1.95", także obie w jednym wierszu
        for wzor, strona in ((_POW, "powyzej"), (_PON, "ponizej")):
            for m in re.finditer(wzor + r"\s*\(?" + _LINIA + r"\)?\D{0,12}?" + _KURS + r"(?![\d.,])", male):
                linia = _f(m.group(1))
                if linia * 2 == int(linia * 2):
                    dodaj("suma", strona, linia, _f(m.group(2)), w)
        if re.search(_POW + "|" + _PON, male):
            continue
        if "handicap" in male or "handicap" in naglowek:
            w_handicapie = True
        elif not re.search(r"\d", male):
            w_handicapie = False
        if w_handicapie:      # „1 (-1.5) 2.10", „2 (+1.5) 1.72"
            for m in re.finditer(r"(?<![\d.,])([12])\s*\(?\s*([+-]\s?\d{1,2}(?:[.,]5)?)\s*\)?\s+" + _KURS + r"(?![\d.,])", w):
                dodaj("handicap", m.group(1), _f(m.group(2).replace(" ", "")), _f(m.group(3)), w)
            continue
        # 1X2 / zwycięzca: wiersz z samymi kursami (ewentualnie z oznaczeniami 1 X 2) albo po nagłówku rynku
        # Tesseract potrafi zgubić przecinek i skleić oznaczenie z kursem („1 1,65 X 4,10" -> „1165 X 410").
        # Taki wiersz odtwarzamy tylko jako propozycję NIEPEWNĄ: użytkownik musi ją sam zaznaczyć.
        sklejony = re.fullmatch(r"1\s*(\d{1,2})[.,]?(\d{2})\s+x\s*(\d{1,2})[.,]?(\d{2})\s+2\s*(\d{1,2})[.,]?(\d{2})", male)
        if sklejony and dyscyplina in ("pilka", "hokej") and len(re.findall(_KURS, w)) < 3:
            for nr, strona in enumerate(("1", "X", "2")):
                dodaj("1x2", strona, None, float(f"{sklejony.group(2 * nr + 1)}.{sklejony.group(2 * nr + 2)}"), w, niepewny=True)
            continue
        kursy = [_f(x) for x in re.findall(r"(?<![\d.,:])" + _KURS + r"(?![\d.,:])", w)]
        reszta = re.sub(_KURS, " ", male)
        sam_rynek = re.fullmatch(r"[\s12x|:/\-–]*", reszta) is not None
        z_naglowka = bool(re.search(r"1x2|wynik meczu|zwyci[eę]zca|mecz\b", naglowek)) and not re.search(r"\d[.,]\d", naglowek)
        if not (sam_rynek or z_naglowka) or not all(_kurs_ok(k) for k in kursy):
            continue
        if len(kursy) == 3 and dyscyplina in ("pilka", "hokej"):
            for strona, k in zip(("1", "X", "2"), kursy):
                dodaj("1x2", strona, None, k, w)
        elif len(kursy) == 2 and dyscyplina in ("koszykowka", "hokej") and (sam_rynek or "zwyci" in naglowek):
            for strona, k in zip(("1", "2"), kursy):
                dodaj("zwyciezca", strona, None, k, w)
    return wynik
