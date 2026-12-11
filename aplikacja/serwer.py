"""Serwer strony: FastAPI oddaje dane z modelu, przeglądarka je pokazuje.

    python -m aplikacja.serwer         (adres i port w config.toml, sekcja [serwer])
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from aplikacja import mecze_zdjecie, obliczenia, tabela_zdjecie, zrzut
from dane import baza, reczne
from dziennik import archiwum, wpisy

STRONA = Path(__file__).resolve().parent / "strona"
app = FastAPI(title="Kalkulator typów", docs_url=None, redoc_url=None)

_odsw_blokada = threading.Lock()
_odsw = {"w_toku": False, "start": None, "koniec": None, "kod": None, "wynik": ""}


@app.exception_handler(obliczenia.Blad)
def _blad(_, e: obliczenia.Blad):
    return JSONResponse({"blad": str(e)}, status_code=400)


@app.middleware("http")
async def _bez_pamieci_przegladarki(request, call_next):
    odp = await call_next(request)
    odp.headers["Cache-Control"] = "no-cache"     # po aktualizacji aplikacji telefon nie trzyma starej strony
    return odp


@app.get("/api/stan")
def stan():
    con = baza.polacz()
    return {"ligi": obliczenia.ligi(), "tesseract": zrzut.znajdz_tesseract(baza.konfiguracja()) is not None,
            "ostatnie_pobranie": con.execute("SELECT MAX(pobrano) FROM pobrania").fetchone()[0],
            "odswiezanie": dict(_odsw)}


@app.get("/api/mecze")
def mecze(dni: int = Query(7, ge=1, le=200)):
    return {"mecze": obliczenia.najblizsze(dni)}


@app.get("/api/mecz")
def mecz(liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False, live: str | None = None):
    return obliczenia.mecz(liga, gosp, gosc, _data(data), neutralny, live or None)


@app.get("/api/linia")
def linia(liga: str, gosp: str, gosc: str, rynek: str, linia: float, okres: str,
          data: str | None = None, neutralny: bool = False, live: str | None = None):
    return {"typy": obliczenia.wlasna_linia(liga, gosp, gosc, _data(data), neutralny, rynek, linia, okres, live or None)}


@app.get("/api/historia")
def historia(liga: str, gosp: str, gosc: str):
    return obliczenia.historia(liga, gosp, gosc)


@app.get("/api/zawodnicy")
def zawodnicy(liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False):
    return obliczenia.zawodnicy(liga, gosp, gosc, _data(data), neutralny)


@app.get("/api/zawodnik")
def zawodnik(liga: str, gosp: str, gosc: str, zawodnik: str, stat: str, linia: float,
             data: str | None = None, neutralny: bool = False):
    return obliczenia.linia_zawodnika(liga, gosp, gosc, _data(data), neutralny, zawodnik, stat, linia)


def _data(d: str | None) -> str | None:
    if not d:
        return None
    try:
        from datetime import date
        return date.fromisoformat(d).isoformat()
    except ValueError:
        raise obliczenia.Blad(f"Zła data: {d}. Podaj RRRR-MM-DD.") from None


class Brak(BaseModel):
    liga: str
    druzyna: str
    zawodnik: str
    status: str


class Kurs(BaseModel):
    mecz_id: str
    rynek: str
    strona: str
    linia: float | None = None
    kurs: float


class Klucz(BaseModel):
    rodzaj: str
    klucz: str


@app.post("/api/reczne/brak")
def reczny_brak(b: Brak):
    zawodnik = b.zawodnik.strip()
    if b.status not in reczne.STATUSY:
        raise obliczenia.Blad(f"Status musi być jednym z: {', '.join(reczne.STATUSY)}.")
    if not zawodnik or "|" in zawodnik:
        raise obliczenia.Blad("Podaj nazwisko zawodnika.")
    reczne.ustaw(baza.polacz(), "brak", f"{b.liga}|{b.druzyna}|{zawodnik}", {"status": b.status})
    return {"ok": True}


class Wynik(BaseModel):
    mecz_id: str
    wynik: str | None = None
    polowa: str | None = None
    kwarty: str | None = None
    po4: str | None = None
    zakonczenie: str | None = None
    cofnij: bool = False


@app.get("/api/tabela")
def tabela(liga: str):
    return obliczenia.tabela(liga)


@app.post("/api/wynik")
def wynik(w: Wynik):
    """Wynik meczu własnej ligi: wpisanie, poprawka albo cofnięcie (mecz wraca do terminarza)."""
    if w.cofnij:
        return obliczenia.cofnij_wynik(w.mecz_id)
    if not w.wynik:
        raise obliczenia.Blad("Podaj wynik, np. 2:1.")
    return obliczenia.wpisz_wynik(w.mecz_id, w.wynik, w.polowa, w.kwarty, w.po4, w.zakonczenie)


class LigaWlasna(BaseModel):
    liga: str
    dyscyplina: str = "pilka"
    minuty: int = 40
    tabela: str = ""
    stan: str = ""
    wyniki: str = ""
    terminarz: str = ""
    usun: bool = False


@app.post("/api/liga-wlasna")
def liga_wlasna(l: LigaWlasna):
    """Założenie nowej własnej ligi z wklejonych danych albo usunięcie całej własnej ligi."""
    if l.usun:
        return obliczenia.usun_lige(l.liga)
    return obliczenia.zaloz_lige(l.liga, l.dyscyplina, l.minuty, l.tabela, l.stan, l.wyniki, l.terminarz)


class MeczWlasny(BaseModel):
    liga: str | None = None
    data: str | None = None
    gospodarz: str | None = None
    gosc: str | None = None
    godzina: str | None = None
    nowe: list[str] = []
    mecz_id: str | None = None
    usun: bool = False


@app.post("/api/mecz-wlasny")
def mecz_wlasny(m: MeczWlasny):
    """Terminarz własnej ligi: dopisanie jednego meczu albo usunięcie meczu bez wyniku."""
    if m.usun:
        return obliczenia.usun_mecz(m.mecz_id or "")
    if not (m.liga and m.data and m.gospodarz and m.gosc):
        raise obliczenia.Blad("Podaj ligę, datę i obie drużyny.")
    return obliczenia.dodaj_mecz(m.liga, m.data, m.gospodarz, m.gosc, m.godzina, m.nowe)


RYNKI_KURSOW = {"1x2": ("1", "X", "2"), "zwyciezca": ("1", "2"), "handicap": ("1", "2"), "suma": ("powyzej", "ponizej")}


@app.post("/api/reczne/kurs")
def reczny_kurs(k: Kurs):
    if k.rynek not in RYNKI_KURSOW or k.strona not in RYNKI_KURSOW[k.rynek]:
        raise obliczenia.Blad("Nieznany rynek albo strona.")
    if k.kurs <= 1:
        raise obliczenia.Blad("Kurs musi być większy od 1.")
    z_linia = k.rynek in ("handicap", "suma")
    if z_linia and k.linia is None:
        raise obliczenia.Blad("Ten rynek wymaga linii.")
    con = baza.polacz()
    if not con.execute("SELECT 1 FROM terminarz WHERE id=?", (k.mecz_id,)).fetchone():
        raise obliczenia.Blad("Kurs można zapisać tylko dla meczu z terminarza.")
    linia = str(float(k.linia)) if z_linia else "-"
    reczne.ustaw(con, "kurs", f"{k.mecz_id}|{k.rynek}|{k.strona}|{linia}", {"kurs": k.kurs, "zapisano": baza.teraz()})
    return {"ok": True}


@app.post("/api/zrzut")
async def kursy_ze_zrzutu(request: Request, liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False):
    """Propozycje kursów z obrazu (treść żądania = plik) albo z tekstu ({"tekst": ...}). Niczego nie zapisuje."""
    tresc = await request.body()
    if request.headers.get("content-type", "").startswith("application/json"):
        import json
        try:
            tekst = str(json.loads(tresc).get("tekst") or "")
        except (ValueError, AttributeError):
            tekst = ""
        if not tekst.strip():
            raise obliczenia.Blad("Wklej tekst z kursami.")
    else:
        try:
            tekst = zrzut.odczytaj(tresc, baza.konfiguracja())
        except (zrzut.BrakTesseracta, ValueError) as e:
            raise obliczenia.Blad(str(e)) from None
    return obliczenia.propozycje_kursow(liga, gosp, gosc, _data(data), neutralny, tekst[:20000])


async def _tekst_z_zadania(request: Request, czego: str, ocena) -> str:
    """Tekst z obrazu (treść żądania = plik) albo z JSON-u {"tekst": ...}. Obraz jest czytany w dwóch wielkościach;
    zostaje odczyt, z którego `ocena` (liczba przyjętych wierszy) wyciąga więcej."""
    tresc = await request.body()
    if request.headers.get("content-type", "").startswith("application/json"):
        import json
        try:
            tekst = str(json.loads(tresc).get("tekst") or "")
        except (ValueError, AttributeError):
            tekst = ""
        if not tekst.strip():
            raise obliczenia.Blad(f"Wklej tekst {czego}.")
        return tekst[:40000]
    try:
        return zrzut.odczytaj_najlepiej(tresc, baza.konfiguracja(), ocena)[:40000]
    except (zrzut.BrakTesseracta, ValueError) as e:
        raise obliczenia.Blad(str(e)) from None


@app.post("/api/tabela-ze-zdjecia")
async def tabela_ze_zdjecia(request: Request, dyscyplina: str = "pilka"):
    """Wiersze tabeli piłkarskiej albo hokejowej z obrazu albo z tekstu. Niczego nie zapisuje."""
    if dyscyplina not in ("pilka", "hokej"):
        raise obliczenia.Blad("Tabelę da się odczytać tylko dla piłki i hokeja.")
    tekst = await _tekst_z_zadania(request, "tabeli", lambda t: len(tabela_zdjecie.parsuj(t, dyscyplina)["wiersze"]))
    return {**tabela_zdjecie.parsuj(tekst, dyscyplina), "tekst": tekst}


@app.post("/api/mecze-ze-zdjecia")
async def mecze_ze_zdjecia(request: Request, rodzaj: str, dyscyplina: str, uklad: str = "jeden"):
    """Wyniki albo terminarz (rodzaj) z obrazu albo z tekstu, jako wiersze CSV do formularza ligi. Niczego nie zapisuje."""
    if rodzaj not in ("wyniki", "terminarz") or dyscyplina not in ("pilka", "hokej", "koszykowka") or uklad not in mecze_zdjecie.UKLADY:
        raise obliczenia.Blad("Nieznany rodzaj danych, dyscyplina albo układ.")
    tekst = await _tekst_z_zadania(request, "wyników" if rodzaj == "wyniki" else "terminarza",
                                   lambda t: mecze_zdjecie.ocena(mecze_zdjecie.parsuj(t, rodzaj, dyscyplina, uklad=uklad)))
    return {**mecze_zdjecie.parsuj(tekst, rodzaj, dyscyplina, uklad=uklad), "tekst": tekst}


@app.post("/api/reczne/usun")
def reczne_usun(k: Klucz):
    if k.rodzaj not in ("brak", "kurs"):
        raise obliczenia.Blad("Stąd można usuwać tylko ręczne braki i kursy.")
    return {"usunieto": reczne.usun(baza.polacz(), k.rodzaj, k.klucz)}


class Wpis(BaseModel):
    liga: str
    gosp: str
    gosc: str
    data: str | None = None
    neutralny: bool = False
    kod: str
    kurs: float | None = None
    stawka: float | None = None
    bukmacher: str | None = None
    notatka: str | None = None
    live: str | None = None


class Pozycja(BaseModel):
    liga: str
    gosp: str
    gosc: str
    data: str | None = None
    neutralny: bool = False
    kod: str
    kurs: float | None = None
    live: str | None = None
    stan: str = "model"


class Kupon(BaseModel):
    pozycje: list[Pozycja]
    stawka: float | None = None
    kurs_laczny: float | None = None
    oferta: float | None = None


class Zmiana(BaseModel):
    kurs: float | None = None
    stawka: float | None = None
    bukmacher: str | None = None
    notatka: str | None = None


class Wynik(BaseModel):
    wynik: str | None = None


def _dziennik(f, *a, **k):
    try:
        return f(*a, **k)
    except ValueError as e:
        raise obliczenia.Blad(str(e)) from None


@app.get("/api/dziennik")
def dziennik():
    con = archiwum.polacz()
    wpisy.rozlicz(con)
    return {**wpisy.wszystko(con), "archiwum": archiwum.kalibracja(con)}


@app.post("/api/dziennik")
def dziennik_dodaj(w: Wpis):
    con = archiwum.polacz()
    m = obliczenia.mecz(w.liga, w.gosp, w.gosc, _data(w.data), w.neutralny)
    if wpisy.znajdz_wynik(con, m["mecz_id"], m["liga"], m["gospodarz"], m["gosc"], m["data"]) is not None:
        raise obliczenia.Blad("Ten mecz ma już wynik w bazie. Szansa modelu byłaby policzona po fakcie, więc typu nie zapisuję.")
    typ = obliczenia.typ(w.liga, w.gosp, w.gosc, _data(w.data), w.neutralny, w.kod, w.live or None)
    notatka = w.notatka
    if w.live:      # typ grany w trakcie meczu: w dzienniku zostaje ślad, przy jakim stanie liczono szansę
        opis = obliczenia.mecz(w.liga, w.gosp, w.gosc, _data(w.data), w.neutralny, w.live)["live"]["opis"]
        notatka = f"live: {opis}" + (f" · {notatka}" if notatka else "")
    return {"id": _dziennik(wpisy.dodaj, con, m, typ, w.kurs, w.stawka, w.bukmacher, notatka)}


@app.post("/api/kupon")
def kupon(k: Kupon):
    pozycje = [{**z.model_dump(), "data": _data(z.data)} for z in k.pozycje]
    return obliczenia.kupon(pozycje, k.stawka, k.kurs_laczny, k.oferta)


@app.post("/api/dziennik/{wpis_id}/zmien")
def dziennik_zmien(wpis_id: int, z: Zmiana):
    _dziennik(wpisy.zmien, archiwum.polacz(), wpis_id, **z.model_dump())
    return {"ok": True}


@app.post("/api/dziennik/{wpis_id}/wynik")
def dziennik_wynik(wpis_id: int, w: Wynik):
    _dziennik(wpisy.ustaw_wynik, archiwum.polacz(), wpis_id, w.wynik)
    return {"ok": True}


@app.post("/api/dziennik/{wpis_id}/usun")
def dziennik_usun(wpis_id: int):
    return {"usunieto": wpisy.usun(archiwum.polacz(), wpis_id)}


def _odswiez_w_tle() -> None:
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", "-m", "zrodla.odswiez"], cwd=baza.KATALOG, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        wynik, kod = (p.stdout or "") + (p.stderr or ""), p.returncode
    except Exception as e:      # np. brak Pythona w środowisku
        wynik, kod = f"Nie udało się uruchomić odświeżania: {e}", 1
    with open(baza.KATALOG / "dane" / "odswiez.log", "a", encoding="utf-8") as f:
        f.write(f"=== {baza.teraz()} (ze strony) ===\n{wynik}\n")
    _odsw.update(w_toku=False, koniec=baza.teraz(), kod=kod, wynik=wynik[-6000:])


@app.post("/api/odswiez")
def odswiez():
    with _odsw_blokada:
        if _odsw["w_toku"]:
            return {"uruchomiono": False, "odswiezanie": dict(_odsw)}
        _odsw.update(w_toku=True, start=baza.teraz(), koniec=None, kod=None, wynik="")
    threading.Thread(target=_odswiez_w_tle, daemon=True).start()
    return {"uruchomiono": True, "odswiezanie": dict(_odsw)}


@app.get("/api/{reszta:path}")
def _nie_ma(reszta: str):
    raise HTTPException(404, "Nie ma takiego adresu.")


app.mount("/", StaticFiles(directory=STRONA, html=True), name="strona")


def _adresy_w_sieci(port: int) -> list[str]:
    import socket
    adresy = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))      # nic nie wysyła: tylko pyta system, którą kartą wyszedłby pakiet
        adresy.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return [f"http://{a}:{port}" for a in adresy if not a.startswith("127.")]


def main() -> None:
    import uvicorn
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja().get("serwer", {})
    adres, port = cfg.get("adres", "0.0.0.0"), int(cfg.get("port", 8000))
    print(f"Kalkulator typów działa. Na tym komputerze: http://localhost:{port}", flush=True)
    if adres == "0.0.0.0":
        for a in _adresy_w_sieci(port):
            print(f"Z telefonu w tej samej sieci Wi-Fi: {a}", flush=True)
    print("Zatrzymanie: Ctrl+C", flush=True)
    uvicorn.run(app, host=adres, port=port, log_level="warning")


if __name__ == "__main__":
    main()
