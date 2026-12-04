"""Warstwa między modelem a stroną: liczy mecz raz, pamięta wynik i oddaje go jako zwykły słownik.

Niczego nie odsiewa i nie poleca: oddaje wszystkie typy od najwyższej szansy.
"""
from __future__ import annotations

import math
import threading
import zlib
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone

import numpy as np

import licz
from dane import baza, reczne
from model import rynki

ROZMIAR_PAMIECI = 12          # tyle ostatnio liczonych meczów trzymamy (symulacja koszykówki to kilka MB)
OKRESY = {"pilka": ["reg", "1p", "2p"], "hokej": ["reg", "mecz", "t1", "t2", "t3"],
          "koszykowka": ["mecz", "1p", "2p", "k1", "k2", "k3", "k4"]}

_blokada = threading.RLock()
_pamiec: OrderedDict = OrderedDict()


class Blad(Exception):
    """Błąd, który pokazujemy użytkownikowi (nieznana liga, drużyna, zła linia)."""


def wersja_danych(con) -> tuple:
    """Zmienia się po każdym pobraniu, ręcznej poprawce i zmianie ustawień: wtedy liczymy od nowa."""
    w = []
    for sql in ("SELECT COUNT(*), MAX(pobrano) FROM mecze", "SELECT COUNT(*), MAX(pobrano) FROM terminarz",
                "SELECT COUNT(*), MAX(pobrano) FROM braki", "SELECT COUNT(*), MAX(pobrano) FROM kursy",
                "SELECT COUNT(*), MAX(zapisano) FROM reczne"):
        w.append(tuple(con.execute(sql).fetchone()))
    w.append((baza.KATALOG / "config.toml").stat().st_mtime)
    return tuple(w)


def _liczba(x):
    """JSON nie zna NaN: brak wartości to None."""
    x = float(x)
    return None if math.isnan(x) or math.isinf(x) else x


def _policz(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool):
    con = baza.polacz()
    klucz = (liga, gosp.lower(), gosc.lower(), data, bool(neutralny), date.today().isoformat(), wersja_danych(con))
    with _blokada:
        if klucz in _pamiec:
            _pamiec.move_to_end(klucz)
            return _pamiec[klucz]
        if gosp.lower() == gosc.lower():
            raise Blad("Gospodarz i gość to ta sama drużyna.")
        try:
            # stałe ziarno: ten sam mecz na tych samych danych daje zawsze te same procenty
            w = licz.policz(liga, gosp, gosc, neutralny, ziarno=zlib.crc32(repr(klucz[:5]).encode()), data_meczu=data)
        except SystemExit as e:
            raise Blad(str(e)) from None
        _pamiec[klucz] = w
        while len(_pamiec) > ROZMIAR_PAMIECI:
            _pamiec.popitem(last=False)
        return w


def _typ(sym, t: rynki.Typ) -> dict:
    s = rynki.szansa(sym, t)
    return {"kod": t.kod, "grupa": t.grupa, "nazwa": t.nazwa, "okres": t.kod.split(":", 1)[0],
            **{k: _liczba(v) for k, v in s.items()}}


def mecz(liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False) -> dict:
    """Wszystko o meczu dla strony: prognoza, ostrzeżenia, braki, kursy i pełna tabela typów."""
    with _blokada:
        w = _policz(liga, gosp, gosc, data, neutralny)
        if len(w) == 8:
            return w[7]
        sym, p, ostrz, ostatnia, gosp, gosc, info = w
        con = baza.polacz()
        g, a = rynki.punkty(sym, "mecz")
        typy = [_typ(sym, t) for t in rynki.wszystkie_rynki(sym)]
        typy.sort(key=lambda t: -(t["p"] if t["p"] is not None else -1))
        kursy = []
        for k in sorted(info["kursy"], key=lambda k: (k["rynek"], str(k["linia"]), k["strona"], k["bukmacher"])):
            t = licz.typ_z_kursu(sym, k)
            kursy.append({"bukmacher": k["bukmacher"], "rynek": k["rynek"], "strona": k["strona"], "linia": k["linia"],
                          "kurs": k["kurs"], "pobrano": k["pobrano"], "reczny": k["bukmacher"] == "ręcznie",
                          "typ": _typ(sym, t) if t is not None else None})
        braki = {}
        for strona, d in (("gospodarz", gosp), ("gosc", gosc)):
            lista, dzien = info["braki"][d]
            braki[strona] = {"druzyna": d, "dzien": dzien, "lista": lista}
        poprawki_reczne = [{"rodzaj": "brak", "klucz": k, "opis": f"{k.split('|', 2)[2]} ({k.split('|', 2)[1]}): {v['status']}"}
                           for k, v in reczne.wszystkie(con, "brak").items()
                           if k.split("|", 2)[0] == liga and k.split("|", 2)[1] in (gosp, gosc)]
        if info["mecz_id"]:
            for k, v in reczne.wszystkie(con, "kurs").items():
                mid, rynek, strona, linia = k.split("|")
                if mid == info["mecz_id"]:
                    poprawki_reczne.append({"rodzaj": "kurs", "klucz": k,
                                            "opis": f"kurs {v['kurs']:.2f}: {rynek} {strona}" + ("" if linia == "-" else f" {linia}")})
        wynik = {
            "liga": liga, "dyscyplina": sym.dyscyplina, "gospodarz": gosp, "gosc": gosc, "neutralny": bool(neutralny),
            "data": info["data"], "start_utc": info["start_utc"], "z_terminarza": info["z_terminarza"],
            "mecz_id": info["mecz_id"], "dane_do": ostatnia, "symulacji": sym.n,
            "prognoza": {"gospodarz": float(g.mean()), "gosc": float(a.mean()), "suma": float(np.mean(g + a)),
                         "roznica": float(np.mean(g - a))},
            "poprawki": [{"nazwa": licz.NAZWY_POPRAWEK.get(n, n), "wartosc": float(v)} for n, v in p.poprawki.items()],
            "ostrzezenia": ostrz, "braki": braki, "braki_wliczone": info["braki_wliczone"], "kursy": kursy,
            "reczne": poprawki_reczne,
            "okresy": [{"kod": o, "nazwa": rynki.NAZWY_OKRESOW[o]} for o in OKRESY[sym.dyscyplina] if rynki.ma_okres(sym, o)],
            "grupy": list(dict.fromkeys(t["grupa"] for t in sorted(typy, key=lambda t: t["grupa"]))),
            "typy": typy,
            "podatek": rynki.PODATEK,
        }
        klucz = next(reversed(_pamiec))
        _pamiec[klucz] = (*w, wynik)
        return wynik


def wlasna_linia(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool,
                 rynek: str, linia: float, okres: str) -> list[dict]:
    """Szansa dla linii wpisanej przez użytkownika: obie strony tego samego rynku."""
    with _blokada:
        sym = _policz(liga, gosp, gosc, data, neutralny)[0]
        if okres not in OKRESY[sym.dyscyplina] or not rynki.ma_okres(sym, okres):
            raise Blad(f"Nieznany okres gry: {okres}.")
        if linia * 2 != int(linia * 2):
            raise Blad("Linie ćwiartkowe (np. 2,25) dzielą stawkę na dwa typy i nie są jeszcze obsługiwane. "
                       "Podaj linię pełną albo połówkową.")
        if rynek == "handicap":
            typy = [rynki.handicap(sym, linia, 1, okres), rynki.handicap(sym, -linia, 2, okres)]
        elif rynek == "suma":
            typy = [rynki.suma(sym, linia, True, okres), rynki.suma(sym, linia, False, okres)]
        elif rynek in ("suma1", "suma2"):
            s = int(rynek[-1])
            typy = [rynki.suma_druzyny(sym, linia, s, True, okres), rynki.suma_druzyny(sym, linia, s, False, okres)]
        else:
            raise Blad(f"Nieznany rynek: {rynek}.")
        return [_typ(sym, t) for t in typy]


def typ(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool, kod: str) -> dict:
    """Jeden typ po kodzie (także z własną linią), liczony na tej samej symulacji co tabela meczu."""
    with _blokada:
        sym = _policz(liga, gosp, gosc, data, neutralny)[0]
        try:
            return _typ(sym, rynki.typ_z_kodu(sym, kod))
        except ValueError as e:
            raise Blad(f"Nie umiem policzyć typu: {e}.") from None


def najblizsze(dni: int = 7, teraz: datetime | None = None) -> list[dict]:
    """Mecze z terminarza: od tych, które zaczęły się najwyżej 3 godziny temu, na `dni` dni naprzód."""
    teraz = teraz or datetime.now(timezone.utc)
    con = baza.polacz()
    od = (teraz - timedelta(days=1)).date().isoformat()
    do = (teraz + timedelta(days=dni)).date().isoformat()
    prog = (teraz - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    z_kursami = {r[0] for r in con.execute("SELECT DISTINCT mecz_id FROM kursy")}
    z_kursami |= {k.split("|")[0] for k in reczne.wszystkie(con, "kurs")}
    mecze = []
    for r in con.execute("SELECT * FROM terminarz WHERE data BETWEEN ? AND ? ORDER BY COALESCE(start_utc, data), liga, gospodarz",
                         (od, do)):
        if (r["start_utc"] and r["start_utc"] < prog) or (not r["start_utc"] and r["data"] < teraz.date().isoformat()):
            continue
        mecze.append({"id": r["id"], "liga": r["liga"], "dyscyplina": r["dyscyplina"], "data": r["data"],
                      "start_utc": r["start_utc"], "gospodarz": r["gospodarz"], "gosc": r["gosc"],
                      "neutralny": bool(r["neutralny"]), "kursy": r["id"] in z_kursami})
    return mecze


def ligi() -> list[dict]:
    """Stan danych każdej ligi i lista drużyn z ostatniego sezonu (do meczu wpisywanego ręcznie)."""
    con = baza.polacz()
    term = dict(con.execute("SELECT liga, COUNT(*) FROM terminarz GROUP BY liga").fetchall())
    braki = {r[0]: (r[1], r[2]) for r in con.execute(
        "SELECT liga, MAX(dzien), COUNT(*) FROM braki b WHERE dzien=(SELECT MAX(dzien) FROM braki WHERE liga=b.liga) "
        "GROUP BY liga")}
    wynik = []
    for r in con.execute("SELECT liga, dyscyplina, COUNT(*) n, MAX(data) ostatni, MAX(pobrano) pobrano, MAX(sezon) sezon "
                         "FROM mecze GROUP BY liga, dyscyplina ORDER BY dyscyplina, liga").fetchall():
        dr = con.execute("SELECT gospodarz FROM mecze WHERE liga=? AND sezon=? UNION SELECT gosc FROM mecze "
                         "WHERE liga=? AND sezon=? ORDER BY 1", (r["liga"], r["sezon"], r["liga"], r["sezon"]))
        wynik.append({"liga": r["liga"], "dyscyplina": r["dyscyplina"], "mecze": r["n"], "ostatni_mecz": r["ostatni"],
                      "pobrano": r["pobrano"], "terminarz": term.get(r["liga"], 0),
                      "braki_dzien": braki.get(r["liga"], (None, 0))[0], "braki": braki.get(r["liga"], (None, 0))[1],
                      "druzyny": [x[0] for x in dr]})
    return wynik
