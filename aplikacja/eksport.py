"""Wersja bez komputera: gotowe prognozy zapisane do plików, które da się wystawić jako zwykłą stronę (np. GitHub Pages).

    python -m aplikacja.eksport <katalog> [dni] [ile]  (dni: na ile dni naprzód liczyć mecze, domyślnie 3;
                                                        ile: tylko tyle pierwszych meczów, do próby)

Do katalogu trafia strona (ta sama co w aplikacji) i folder `dane/` z policzonymi meczami. Strona w tym trybie tylko
pokazuje to, co policzono: nie ma trybu live, własnego meczu, własnej linii, kuponu, dziennika ani ręcznych poprawek,
bo te rzeczy liczy na bieżąco komputer. Procenty są z chwili eksportu.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

from aplikacja import obliczenia
from dane import baza

STRONA = Path(__file__).resolve().parent / "strona"


def skrot(tekst: str) -> str:
    """Nazwa pliku z klucza (liga|gospodarz|gość|...): dwa skróty FNV-1a po 32 bity. Ta sama funkcja jest w app.js."""
    a, b = 0x811C9DC5, 0x01000193
    for bajt in tekst.encode("utf-8"):
        a = ((a ^ bajt) * 0x01000193) & 0xFFFFFFFF
        b = ((b ^ bajt) * 0x811C9DC5) & 0xFFFFFFFF
    return f"{a:08x}{b:08x}"


def _zapisz(sciezka: Path, tresc) -> None:
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(json.dumps(tresc, ensure_ascii=False, separators=(",", ":"), default=obliczenia._liczba), encoding="utf-8")


def eksportuj(katalog: Path, dni: int = 3, postep=print, ile: int | None = None) -> dict:
    if katalog.exists():
        shutil.rmtree(katalog)
    shutil.copytree(STRONA, katalog)
    dane = katalog / "dane"
    con = baza.polacz()
    mecze = obliczenia.najblizsze(dni)[:ile]
    policzone, bledy, start = [], [], time.time()
    for nr, m in enumerate(mecze, 1):
        klucz = f"{m['liga']}|{m['gospodarz']}|{m['gosc']}|{m['data']}|{int(m['neutralny'])}"
        try:
            _zapisz(dane / "mecz" / f"{skrot(klucz)}.json",
                    obliczenia.mecz(m["liga"], m["gospodarz"], m["gosc"], m["data"], m["neutralny"]))
        except Exception as e:                      # mecz, którego nie da się policzyć, zostaje na liście z wyjaśnieniem
            bledy.append(f"{m['liga']}: {m['gospodarz']} - {m['gosc']}: {e}")
            _zapisz(dane / "mecz" / f"{skrot(klucz)}.json", {"blad": str(e)})
        try:
            _zapisz(dane / "historia" / f"{skrot('|'.join((m['liga'], m['gospodarz'], m['gosc'])))}.json",
                    obliczenia.historia(m["liga"], m["gospodarz"], m["gosc"]))
        except Exception:
            pass
        policzone.append(m)
        if nr % 25 == 0:
            postep(f"  {nr}/{len(mecze)} meczów, {time.time() - start:.0f} s", flush=True)
    ligi = obliczenia.ligi()
    for liga in ligi:
        try:
            _zapisz(dane / "tabela" / f"{skrot(liga['liga'])}.json", obliczenia.tabela(liga["liga"]))
        except Exception:
            pass
    teraz = baza.teraz()
    _zapisz(dane / "mecze.json", {"mecze": policzone})
    _zapisz(dane / "stan.json", {"ligi": ligi, "tesseract": False, "odswiezanie": {"w_toku": False},
                                 "ostatnie_pobranie": con.execute("SELECT MAX(pobrano) FROM pobrania").fetchone()[0]})
    (katalog / "tryb.js").write_text(f"window.STATYCZNA = {json.dumps({'policzono': teraz, 'dni': dni})};\n", encoding="utf-8")
    (katalog / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (katalog / ".nojekyll").write_text("", encoding="utf-8")
    return {"mecze": len(policzone), "bledy": bledy, "sekund": round(time.time() - start)}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not argv:
        print(__doc__)
        return 2
    w = eksportuj(Path(argv[0]), int(argv[1]) if len(argv) > 1 else 3, ile=int(argv[2]) if len(argv) > 2 else None)
    print(f"Zapisano {w['mecze']} meczów w {w['sekund']} s, nie udało się policzyć: {len(w['bledy'])}")
    for b in w["bledy"][:20]:
        print("  " + b)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
