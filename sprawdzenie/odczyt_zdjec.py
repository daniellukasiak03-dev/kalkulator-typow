"""Sprawdzian odczytu ze zdjęć: porównuje to, co aplikacja odczytała z obrazu, z wzorcem przepisanym ręcznie.

    python -m sprawdzenie.odczyt_zdjec                       (katalogi sprawdzenie/zdjecia_probne i sprawdzenie/zdjecia)
    python -m sprawdzenie.odczyt_zdjec C:\\sciezka\\do\\katalogu

Do każdego obrazu (PNG / JPG) potrzebny jest plik tekstowy o tej samej nazwie z rozszerzeniem .txt:
    pierwszy wiersz:   tabela        albo   wyniki;pilka;jeden   albo   terminarz;hokej;dwa
                       (rodzaj; dyscyplina; układ: jeden = mecz w jednym wierszu, dwa = drużyna pod drużyną)
    kolejne wiersze:   to, co POWINNO się odczytać, w tym samym zapisie, w jakim trafia do pola formularza:
                       tabela      druzyna;m;z;r;p;gz;gs
                       wyniki      data;gospodarz;gosc;wynik;...   (jak w polu „Rozegrane mecze", bez nagłówka)
                       terminarz   data;godzina;gospodarz;gosc
Wiersz zaczynający się od # to komentarz. Własne zdjęcia wkładaj do sprawdzenie/zdjecia (katalog poza repozytorium).

Wynik: tabela w sprawdzenie/odczyt_zdjec.md. Dla każdego obrazu: ile wierszy wzorca odczytano bezbłędnie, ile z samą
literówką w nazwie (liczby dobre), ile źle albo wcale, i ile wierszy odczyt dodał od siebie.
"""
from __future__ import annotations

import sys
from pathlib import Path

from aplikacja import mecze_zdjecie, tabela_zdjecie, zrzut
from dane import baza

KATALOG = Path(__file__).resolve().parent
OBRAZY = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")


def _wzorzec(plik: Path) -> tuple[list[str], list[str]]:
    wiersze = [w.strip() for w in plik.read_text(encoding="utf-8-sig").splitlines() if w.strip() and not w.lstrip().startswith("#")]
    if not wiersze:
        raise ValueError("pusty plik wzorca")
    return [x.strip().lower() for x in wiersze[0].split(";")], wiersze[1:]


def odczytaj_wiersze(tekst: str, opis: list[str]) -> list[str]:
    """Wiersze, które aplikacja zrobiłaby z tekstu odczytanego z obrazu, w zapisie wzorca."""
    if opis[0] == "tabela":
        return [";".join(str(w[k]) for k in ("druzyna", "m", "z", "r", "p", "gz", "gs")) for w in tabela_zdjecie.parsuj(tekst)["wiersze"]]
    rodzaj, dyscyplina, uklad = opis[0], (opis[1] if len(opis) > 1 else "pilka"), (opis[2] if len(opis) > 2 else "jeden")
    return mecze_zdjecie.parsuj(tekst, rodzaj, dyscyplina, uklad=uklad)["csv"].splitlines()[1:]


def ocena(tekst: str, opis: list[str]):
    """Ta sama miara co w aplikacji (serwer.py): według niej zostaje zwykły albo powiększony odczyt obrazu."""
    if opis[0] == "tabela":
        return len(tabela_zdjecie.parsuj(tekst)["wiersze"])
    return mecze_zdjecie.ocena(mecze_zdjecie.parsuj(tekst, opis[0], opis[1] if len(opis) > 1 else "pilka",
                                                    uklad=opis[2] if len(opis) > 2 else "jeden"))


def _bez_nazw(wiersz: str, opis: list[str]) -> str:
    """Wiersz bez nazw drużyn: do odróżnienia literówki w nazwie od błędu w liczbach."""
    p = wiersz.split(";")
    if opis[0] == "tabela":
        return ";".join(p[1:])
    return ";".join(p[:2] if opis[0] == "terminarz" else p[:1] + p[3:])


def porownaj(odczyt: list[str], wzorzec: list[str], opis: list[str]) -> dict:
    """Liczy wiersze wzorca: dobre, z samą literówką w nazwie, złe albo brakujące; oraz wiersze nadmiarowe odczytu."""
    zostalo = list(odczyt)
    dobre, niedopasowane = 0, []
    for w in wzorzec:
        if w in zostalo:
            zostalo.remove(w)
            dobre += 1
        else:
            niedopasowane.append(w)
    nazwy, zle = 0, []
    for w in niedopasowane:
        kandydat = next((o for o in zostalo if _bez_nazw(o, opis) == _bez_nazw(w, opis)), None)
        if kandydat is not None:
            zostalo.remove(kandydat)
            nazwy += 1
        else:
            zle.append(w)
    return {"wzorzec": len(wzorzec), "dobre": dobre, "nazwy": nazwy, "zle": len(zle), "nadmiar": len(zostalo),
            "zle_wiersze": zle, "nadmiarowe_wiersze": zostalo}


def sprawdz_katalog(katalog: Path, cfg: dict) -> list[dict]:
    wyniki = []
    for obraz in sorted(p for p in katalog.iterdir() if p.suffix.lower() in OBRAZY):
        wzor = obraz.with_suffix(".txt")
        if not wzor.is_file():
            wyniki.append({"plik": obraz.name, "blad": "brak pliku wzorca .txt"})
            continue
        try:
            opis, wzorzec = _wzorzec(wzor)
            tekst = zrzut.odczytaj_najlepiej(obraz.read_bytes(), cfg, lambda t: ocena(t, opis))
            wyniki.append({"plik": obraz.name, "opis": " / ".join(opis), **porownaj(odczytaj_wiersze(tekst, opis), wzorzec, opis)})
        except (ValueError, zrzut.BrakTesseracta) as e:
            wyniki.append({"plik": obraz.name, "blad": str(e)})
    return wyniki


def raport(grupy: list[tuple[str, list[dict]]]) -> str:
    linie = ["# Odczyt ze zdjęć: porównanie z wzorcem", "",
             "Kolumny: wiersze wzorca; odczytane bezbłędnie; z samą literówką w nazwie drużyny (liczby dobre); "
             "odczytane źle albo wcale; wiersze, które odczyt dodał od siebie.", ""]
    for nazwa, wyniki in grupy:
        linie += [f"## {nazwa}", "", "| obraz | rodzaj | wzorzec | bezbłędnie | literówka w nazwie | źle albo brak | nadmiarowe |",
                  "|---|---|---|---|---|---|---|"]
        for w in wyniki:
            linie.append(f"| {w['plik']} | {w['blad']} | | | | | |" if "blad" in w else
                         f"| {w['plik']} | {w['opis']} | {w['wzorzec']} | {w['dobre']} | {w['nazwy']} | {w['zle']} | {w['nadmiar']} |")
        ok = [w for w in wyniki if "blad" not in w]
        if ok:
            s = {k: sum(w[k] for w in ok) for k in ("wzorzec", "dobre", "nazwy", "zle", "nadmiar")}
            linie.append(f"| **razem** | | {s['wzorzec']} | {s['dobre']} | {s['nazwy']} | {s['zle']} | {s['nadmiar']} |")
        linie.append("")
        for w in ok:
            if w["zle_wiersze"] or w["nadmiarowe_wiersze"]:
                linie += [f"{w['plik']}:"] + [f"- brak albo źle: `{x}`" for x in w["zle_wiersze"]] + \
                         [f"- odczyt dodał: `{x}`" for x in w["nadmiarowe_wiersze"]] + [""]
    return "\n".join(linie)


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    if not zrzut.znajdz_tesseract(cfg):
        print("Nie ma programu Tesseract: sprawdzianu nie da się uruchomić (instalacja w README).")
        return 1
    katalogi = [Path(a) for a in argv] or [KATALOG / "zdjecia_probne", KATALOG / "zdjecia"]
    grupy = []
    for k in katalogi:
        if not k.is_dir():
            continue
        for pod in [k, *sorted(p for p in k.iterdir() if p.is_dir())]:
            wyniki = sprawdz_katalog(pod, cfg)
            if wyniki:
                grupy.append((str(pod.relative_to(KATALOG.parent)) if pod.is_relative_to(KATALOG.parent) else str(pod), wyniki))
    if not grupy:
        print("Nie znalazłem żadnych obrazów. Włóż zdjęcia z plikami wzorca .txt do sprawdzenie/zdjecia.")
        return 1
    tresc = raport(grupy)
    (KATALOG / "odczyt_zdjec.md").write_text(tresc + "\n", encoding="utf-8", newline="\n")
    print(tresc)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
