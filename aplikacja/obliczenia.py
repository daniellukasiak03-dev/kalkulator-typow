"""Warstwa między modelem a stroną: liczy mecz raz, pamięta wynik i oddaje go jako zwykły słownik.

Niczego nie odsiewa i nie poleca: oddaje wszystkie typy od najwyższej szansy.
"""
from __future__ import annotations

import json
import math
import threading
import zlib
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone

import numpy as np

import licz
from dane import baza, reczne
from model import live as mlive
from model import rynki
from model import zawodnicy as mz
from zrodla import pogoda as zpogoda
from zrodla import wlasne

ROZMIAR_PAMIECI = 12          # tyle ostatnio liczonych meczów trzymamy (symulacja koszykówki to kilka MB)
OKRESY = {"pilka": ["reg", "1p", "2p"], "hokej": ["reg", "mecz", "t1", "t2", "t3"],
          "koszykowka": ["mecz", "1p", "2p", "k1", "k2", "k3", "k4"]}

_blokada = threading.RLock()
_pamiec: OrderedDict = OrderedDict()
_pamiec_live: OrderedDict = OrderedDict()      # (klucz meczu, stan live) -> (symulacja reszty meczu, stan, opis)
NAZWY_CZESCI = {"pilka": ("1. połowa", "2. połowa"), "hokej": ("1. tercja", "2. tercja", "3. tercja"),
                "koszykowka": ("1. kwarta", "2. kwarta", "3. kwarta", "4. kwarta")}
UWAGI_LIVE = {
    "pilka": "Tryb live nie zna czerwonych kartek ani doliczonego czasu i zakłada, że obie drużyny grają dalej tak, "
             "jak przewidywała prognoza sprzed meczu (przegrywający nie atakuje mocniej).",
    "hokej": "Tryb live nie zna kar ani wycofania bramkarza: przy różnicy jednego lub dwóch goli w końcówce 3. tercji "
             "szansa na kolejne gole jest zaniżona.",
    "koszykowka": "Tryb live nie zna fauli taktycznych w końcówce, limitu fauli ani tego, kto jest na parkiecie.",
}


class Blad(Exception):
    """Błąd, który pokazujemy użytkownikowi (nieznana liga, drużyna, zła linia)."""


def wersja_danych(con) -> tuple:
    """Zmienia się po każdym pobraniu, ręcznej poprawce i zmianie ustawień: wtedy liczymy od nowa."""
    w = []
    for sql in ("SELECT COUNT(*), MAX(pobrano) FROM mecze", "SELECT COUNT(*), MAX(pobrano) FROM terminarz",
                "SELECT COUNT(*), MAX(pobrano) FROM braki", "SELECT COUNT(*), MAX(pobrano) FROM kursy",
                "SELECT COUNT(*), MAX(zapisano) FROM reczne", "SELECT COUNT(*), MAX(pobrano) FROM tabele_startowe"):
        w.append(tuple(con.execute(sql).fetchone()))
    w.append((baza.KATALOG / "config.toml").stat().st_mtime)
    return tuple(w)


def _liczba(x):
    """JSON nie zna NaN: brak wartości to None."""
    x = float(x)
    return None if math.isnan(x) or math.isinf(x) else x


def _klucz(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool) -> tuple:
    return (liga, gosp.lower(), gosc.lower(), data, bool(neutralny), date.today().isoformat(), wersja_danych(baza.polacz()))


def _policz(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool):
    klucz = _klucz(liga, gosp, gosc, data, neutralny)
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


def _stan_live(dysc: str, p, live: str) -> tuple[mlive.StanMeczu, str]:
    """Stan meczu z zapisu „część,minuta,gole1,gole2[,gole1 na początku części,gole2 na początku części]"."""
    try:
        x = [c.strip() for c in live.split(",")]
        czesc, minuta = int(x[0]), float(x[1])
        wynik = (int(x[2]), int(x[3]))
        przed = (int(x[4]), int(x[5])) if len(x) >= 6 and x[4] != "" and x[5] != "" else None
    except (ValueError, IndexError):
        raise Blad("Nie rozumiem stanu meczu. Podaj część gry, minutę i wynik.") from None
    nazwy = NAZWY_CZESCI[dysc]
    dlugosc = p.minuty / 4.0 if dysc == "koszykowka" else mlive.MINUTY_CZESCI[dysc]
    if not 1 <= czesc <= len(nazwy):
        raise Blad("Nie ma takiej części gry. Dogrywki w toku nie liczę.")
    if minuta < 0:
        raise Blad("Minuta nie może być ujemna.")
    stan = mlive.StanMeczu(czesc - 1, min(minuta / dlugosc, 0.98), wynik, przed)
    try:
        stan.sprawdz(dysc)
    except ValueError as e:
        raise Blad(f"Zły stan meczu: {e}.") from None
    kiedy = "przed rozpoczęciem" if minuta == 0 and czesc > 1 else f"{minuta:g}. minuta".replace(".", ",", minuta != int(minuta))
    if minuta == 0 and czesc > 1:
        opis = f"przerwa przed: {nazwy[czesc - 1]}, wynik {wynik[0]}:{wynik[1]}"
    else:
        opis = f"{nazwy[czesc - 1]}, {kiedy}, wynik {wynik[0]}:{wynik[1]}"
    if minuta > dlugosc:
        opis += " (czas ponad długość tej części gry: liczę jak sam jej koniec)"
    return stan, opis


def _symulacja(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool, live: str | None = None):
    """(symulacja, stan live albo None, opis stanu, wynik liczenia sprzed meczu). Z `live` losowana jest tylko reszta meczu."""
    w = _policz(liga, gosp, gosc, data, neutralny)
    if not live:
        return w[0], None, None, w
    klucz = (_klucz(liga, gosp, gosc, data, neutralny), live)
    if klucz in _pamiec_live:
        _pamiec_live.move_to_end(klucz)
        return (*_pamiec_live[klucz], w)
    sym0, p = w[0], w[1]
    stan, opis = _stan_live(sym0.dyscyplina, p, live)
    par = baza.parametry_modelu(baza.konfiguracja(), sym0.dyscyplina, liga)
    rng = np.random.default_rng(zlib.crc32(repr((klucz[0][:5], live)).encode()))
    sym = mlive.symuluj_live(p, sym0.dyscyplina, stan, sym0.n, rng, tuple(par.get("live_przeniesienie", (0.0, 0.0))))
    _pamiec_live[klucz] = (sym, stan, opis)
    while len(_pamiec_live) > ROZMIAR_PAMIECI:
        _pamiec_live.popitem(last=False)
    return sym, stan, opis, w


def _typy_live(sym, stan) -> list[rynki.Typ]:
    """Typy mające jeszcze sens w trakcie meczu: bez zakończonych części gry i bez typów już rozstrzygniętych."""
    typy = rynki.wszystkie_rynki(sym)
    if sym.dyscyplina != "koszykowka":      # stałe linie sum mogą być już przekroczone: dokładamy linie nad obecnym wynikiem
        teraz = sum(stan.wynik)
        for l in (teraz + 0.5, teraz + 1.5, teraz + 2.5, teraz + 3.5):
            typy += [rynki.suma(sym, l, True, "reg"), rynki.suma(sym, l, False, "reg")]
    wynik, byly = [], set()
    for t in typy:
        okres = t.kod.split(":", 1)[0]
        rozstrzygniety = (t.wygrana.all() or not t.wygrana.any()) and (t.zwrot is None or not t.zwrot.any() or t.zwrot.all())
        if t.kod in byly or not mlive.typ_otwarty(sym, stan, okres) or rozstrzygniety:
            continue
        byly.add(t.kod)
        wynik.append(t)
    return wynik


def _typ(sym, t: rynki.Typ) -> dict:
    s = rynki.szansa(sym, t)
    return {"kod": t.kod, "grupa": t.grupa, "nazwa": t.nazwa, "okres": t.kod.split(":", 1)[0],
            **{k: _liczba(v) for k, v in s.items()}}


def mecz(liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False, live: str | None = None) -> dict:
    """Wszystko o meczu dla strony: prognoza, ostrzeżenia, braki, kursy i pełna tabela typów.
    Z `live` (stan meczu w trakcie) prognoza i typy dotyczą reszty meczu."""
    if live:
        with _blokada:
            przed = mecz(liga, gosp, gosc, data, neutralny)
            sym, stan, opis, _ = _symulacja(liga, gosp, gosc, data, neutralny, live)
            g, a = rynki.punkty(sym, "mecz")
            typy = [_typ(sym, t) for t in _typy_live(sym, stan)]
            typy.sort(key=lambda t: -(t["p"] if t["p"] is not None else -1))
            okresy = [o for o in przed["okresy"] if mlive.typ_otwarty(sym, stan, o["kod"])]
            return {**przed, "typy": typy, "okresy": okresy, "kursy": [],
                    "grupy": list(dict.fromkeys(t["grupa"] for t in sorted(typy, key=lambda t: t["grupa"]))),
                    "prognoza": {"gospodarz": float(g.mean()), "gosc": float(a.mean()), "suma": float(np.mean(g + a)),
                                 "roznica": float(np.mean(g - a))},
                    "live": {"zapis": live, "opis": opis, "uwaga": UWAGI_LIVE[sym.dyscyplina],
                             "bez_podzialu": stan.przed_czescia is None,
                             "przed_meczem": przed["prognoza"]}}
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
            "live": None,
            "pogoda": zpogoda.pogoda_meczu(con, info["mecz_id"], liga, gosp) if sym.dyscyplina == "pilka" and not neutralny else None,
            "czesci": list(NAZWY_CZESCI[sym.dyscyplina]),
            "minut_czesci": p.minuty / 4.0 if sym.dyscyplina == "koszykowka" else mlive.MINUTY_CZESCI[sym.dyscyplina],
        }
        klucz = next(reversed(_pamiec))
        _pamiec[klucz] = (*w, wynik)
        return wynik


def wlasna_linia(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool,
                 rynek: str, linia: float, okres: str, live: str | None = None) -> list[dict]:
    """Szansa dla linii wpisanej przez użytkownika: obie strony tego samego rynku."""
    with _blokada:
        sym, stan, _, _ = _symulacja(liga, gosp, gosc, data, neutralny, live)
        if okres not in OKRESY[sym.dyscyplina] or not rynki.ma_okres(sym, okres):
            raise Blad(f"Nieznany okres gry: {okres}.")
        if stan is not None and not mlive.typ_otwarty(sym, stan, okres):
            raise Blad("Ta część gry już się skończyła albo nie podano wyniku z jej początku.")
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


def typ(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool, kod: str, live: str | None = None) -> dict:
    """Jeden typ po kodzie (także z własną linią), liczony na tej samej symulacji co tabela meczu."""
    with _blokada:
        sym, stan, _, _ = _symulacja(liga, gosp, gosc, data, neutralny, live)
        try:
            if stan is not None and not mlive.typ_otwarty(sym, stan, kod.split(":", 1)[0]):
                raise ValueError("ta część gry już się skończyła albo nie podano wyniku z jej początku")
            return _typ(sym, rynki.typ_z_kodu(sym, kod))
        except ValueError as e:
            raise Blad(f"Nie umiem policzyć typu: {e}.") from None


_zaw: dict = {}      # (liga, sezon, stan zapisów meczów) -> historia statystyk zawodników


def _zawodnicy_ligi(liga: str, sezon) -> mz.Zawodnicy:
    con = baza.polacz()
    klucz = (liga, sezon, tuple(con.execute("SELECT COUNT(*), MAX(pobrano) FROM boxy").fetchone()))
    if klucz not in _zaw:
        z = mz.Zawodnicy()
        for r in con.execute("SELECT b.json, m.gospodarz, m.gosc FROM boxy b JOIN mecze m ON m.id=b.mecz_id "
                             "WHERE m.liga=? AND m.sezon=? ORDER BY m.data, m.id", (liga, sezon)).fetchall():
            box = json.loads(r["json"])
            for dr in (r["gospodarz"], r["gosc"]):
                grali = {str(x["id"]): mz.staty_z_boxu(x) for x in box if x.get("druzyna") == dr and x.get("id") is not None}
                grali = {k: v for k, v in grali.items() if v}
                if len(grali) >= 5:
                    z.dodaj_mecz(sezon, dr, grali, {str(x["id"]): x.get("nazwisko", "?") for x in box})
        _zaw.clear()
        _zaw[klucz] = z
    return _zaw[klucz]


UWAGA_ZAWODNICY = ("Szansa zakłada, że zawodnik zagra w zwykłym dla siebie wymiarze. Nie wiem o ograniczeniu minut po "
                   "kontuzji, o zmianie roli ani o tym, kto wejdzie do pierwszej piątki. Braki kolegów liczę ze zgłoszeń "
                   "„nie gra” i z tego, kto nie grał w 8 ostatnich meczach drużyny.")


def zawodnicy(liga: str, gosp: str, gosc: str, data: str | None = None, neutralny: bool = False) -> dict:
    """Rynki zawodników obu drużyn: oczekiwane wartości i szanse dla linii najbliższej oczekiwanej wartości."""
    with _blokada:
        sym, p, _, _, gosp, gosc, info = _policz(liga, gosp, gosc, data, neutralny)[:7]
        kz = info.get("zawodnicy")
        if not kz:
            return {"dostepne": False, "powod": "Rynki zawodników liczę tylko w NBA: w pozostałych ligach nie ma w bazie "
                                                "pełnych statystyk zawodników z każdego meczu."}
        con = baza.polacz()
        sezon, sklady = int(kz["sezon"]), kz["sklady"]
        z = _zawodnicy_ligi(liga, sezon)
        druzyny = []
        for dr, prognoza in ((gosp, float(sym.kon_g.mean())), (gosc, float(sym.kon_a.mean()))):
            rot = sklady.rotacja(dr, sezon) or {}
            ostatnie = sklady.mecze.get((dr, sezon), [])[-8:]
            dawno = {k for k in rot if not any(k in m for m in ostatnie)}
            nieobecni = set(kz["nie_graja"][dr]) | dawno
            statusy = {b.get("id_w_skladzie"): b["status"] for b in info["braki"][dr][0] if b.get("id_w_skladzie")}
            pkt = [r[0] for r in con.execute(
                "SELECT CASE WHEN gospodarz=? THEN reg_g ELSE reg_a END FROM mecze WHERE liga=? AND sezon=? AND "
                "(gospodarz=? OR gosc=?) ORDER BY data DESC, id DESC LIMIT 20", (dr, liga, sezon, dr, dr))]
            tempo = prognoza / float(np.mean(pkt)) if len(pkt) >= 10 else None
            lista = []
            for x in z.sklad(dr, sezon):
                status = statusy.get(x["id"], "gra")
                wiersz = {"id": x["id"], "zawodnik": x["zawodnik"], "mecze": x["mecze"], "minuty": x["min"], "status": status,
                          "dawno_nie_gral": x["id"] in dawno, "staty": None}
                if x["id"] not in nieobecni:
                    brak = mz.brak_kolegow(rot, x["id"], nieobecni) if rot else None
                    po = mz.popraw(x, brak, tempo)
                    wiersz["brak_kolegow"] = brak
                    wiersz["staty"] = {}
                    for k in mz.STATY:
                        linia = math.floor(po[k]) + 0.5
                        wiersz["staty"][k] = {"srednia_sezonu": x[k], "oczekiwane": po[k], "linia": linia, **mz.szansa(po[k], k, linia)}
                lista.append(wiersz)
            druzyny.append({"druzyna": dr, "tempo": tempo, "zawodnicy": lista})
        return {"dostepne": True, "druzyny": druzyny, "staty": mz.STATY, "uwaga": UWAGA_ZAWODNICY,
                "min_meczow": mz.MIN_MECZOW, "min_minut": mz.MIN_MINUT}


def linia_zawodnika(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool, zawodnik: str, stat: str,
                    linia: float) -> dict:
    if stat not in mz.STATY:
        raise Blad("Nieznana statystyka.")
    if linia < 0 or linia * 2 != int(linia * 2):
        raise Blad("Podaj linię pełną albo połówkową, np. 22,5.")
    w = zawodnicy(liga, gosp, gosc, data, neutralny)
    if not w["dostepne"]:
        raise Blad(w["powod"])
    for d in w["druzyny"]:
        for x in d["zawodnicy"]:
            if x["id"] == zawodnik:
                if x["staty"] is None:
                    raise Blad("Ten zawodnik jest oznaczony jako nieobecny.")
                s = x["staty"][stat]
                return {"zawodnik": x["zawodnik"], "stat": mz.STATY[stat], "linia": linia, "oczekiwane": s["oczekiwane"],
                        **mz.szansa(s["oczekiwane"], stat, linia)}
    raise Blad("Nie ma takiego zawodnika w składach tego meczu.")


def propozycje_kursow(liga: str, gosp: str, gosc: str, data: str | None, neutralny: bool, tekst: str) -> dict:
    """Kursy rozpoznane w tekście, każdy z szansą modelu dla dokładnie tego typu. Zapis dopiero po potwierdzeniu."""
    from aplikacja import zrzut
    with _blokada:
        sym = _policz(liga, gosp, gosc, data, neutralny)[0]
        propozycje = zrzut.rozpoznaj(tekst, sym.dyscyplina)
        for k in propozycje:
            t = licz.typ_z_kursu(sym, k)
            k["typ"] = _typ(sym, t) if t is not None else None
        return {"tekst": tekst, "propozycje": propozycje}


STANY_POZYCJI = ("model", "weszlo", "nie_weszlo", "zwrot")


def kupon(pozycje: list[dict], stawka: float | None = None, kurs_laczny: float | None = None,
          oferta: float | None = None) -> dict:
    """Kupon z kilku typów (także w trakcie meczów) i wartość cash-outu.

    Typy z tego samego meczu liczone są RAZEM na jednej symulacji (zależą od siebie), różne mecze mnożone jak niezależne.
    Typ ze zwrotem liczy się u bukmachera jak kurs 1,00: kupon gra dalej na pozostałych typach.
    """
    if not pozycje:
        raise Blad("Kupon jest pusty.")
    if len(pozycje) > 30:
        raise Blad("Za dużo typów na jednym kuponie (najwyżej 30).")
    for nazwa, x in (("Stawka", stawka), ("Oferta cash-outu", oferta)):
        if x is not None and x <= 0:
            raise Blad(f"{nazwa} musi być większa od zera.")
    if kurs_laczny is not None and kurs_laczny <= 1:
        raise Blad("Kurs łączny musi być większy od 1.")
    with _blokada:
        grupy: OrderedDict = OrderedDict()
        for i, z in enumerate(pozycje):
            if z.get("kurs") is not None and z["kurs"] <= 1:
                raise Blad("Kurs musi być większy od 1.")
            if z.get("stan", "model") not in STANY_POZYCJI:
                raise Blad("Nieznany stan typu na kuponie.")
            klucz = (z["liga"], z["gosp"], z["gosc"], z.get("data"), bool(z.get("neutralny")), z.get("live") or None)
            grupy.setdefault(klucz, []).append(i)
        wiersze: list = [None] * len(pozycje)
        p_wszystkie, p_nieprzegrany, mnoznik, mecze = 1.0, 1.0, 1.0, []
        kursy_sa = all(z.get("kurs") for z in pozycje)
        for klucz, indeksy in grupy.items():
            liga, gosp, gosc, data, neutralny, live = klucz
            sym, stan, opis, w = _symulacja(liga, gosp, gosc, data, neutralny, live)
            wygrane = np.ones(sym.n, dtype=bool)        # wszystkie typy z tego meczu trafione
            zywe = np.ones(sym.n, dtype=bool)           # żaden nie przegrał (trafiony albo zwrot)
            czynnik = np.ones(sym.n)                    # kurs trafionych, 1 przy zwrocie, 0 przy przegranej
            for i in indeksy:
                z = pozycje[i]
                stan_typu = z.get("stan", "model")
                try:
                    if stan is not None and stan_typu == "model" and not mlive.typ_otwarty(sym, stan, z["kod"].split(":", 1)[0]):
                        raise ValueError("ta część gry już się skończyła: zaznacz ręcznie, czy typ wszedł")
                    t = rynki.typ_z_kodu(sym, z["kod"])
                except ValueError as e:
                    raise Blad(f"{w[4]} – {w[5]}: nie umiem policzyć typu ({e}).") from None
                if stan_typu == "model":
                    wyg, zwr = t.wygrana, (t.zwrot if t.zwrot is not None else np.zeros(sym.n, dtype=bool))
                else:
                    wyg = np.full(sym.n, stan_typu == "weszlo")
                    zwr = np.full(sym.n, stan_typu == "zwrot")
                wygrane &= wyg & ~zwr
                zywe &= wyg | zwr
                czynnik *= np.where(zwr, 1.0, np.where(wyg, z.get("kurs") or 1.0, 0.0))
                sz = rynki.szansa(sym, t)
                wiersze[i] = {"nazwa": t.nazwa, "kod": t.kod, "mecz": f"{w[4]} – {w[5]}", "liga": liga, "kurs": z.get("kurs"),
                              "stan": stan_typu, "live": opis,
                              "p": _liczba(sz["p"]) if stan_typu == "model" else (1.0 if stan_typu == "weszlo" else 0.0 if stan_typu == "nie_weszlo" else None),
                              "p_zwrot": _liczba(sz["p_zwrot"]) if stan_typu == "model" else (1.0 if stan_typu == "zwrot" else 0.0)}
            pg = float(wygrane.mean())
            p_wszystkie *= pg
            p_nieprzegrany *= float(zywe.mean())
            mnoznik *= float(czynnik.mean())
            mecze.append({"mecz": f"{w[4]} – {w[5]}", "typow": len(indeksy), "p_razem": pg, "live": opis, "zapis": live,
                          "indeksy": indeksy, "czesci": list(NAZWY_CZESCI[sym.dyscyplina]),
                          "minut_czesci": w[1].minuty / 4.0 if sym.dyscyplina == "koszykowka" else mlive.MINUTY_CZESCI[sym.dyscyplina],
                          "iloczyn": float(np.prod([wiersze[i]["p"] for i in indeksy if wiersze[i]["p"] is not None]))
                          if len(indeksy) > 1 else None})
        kurs_iloczyn = float(np.prod([z["kurs"] for z in pozycje if z.get("stan", "model") != "zwrot"])) if kursy_sa else None
        kurs = kurs_laczny or kurs_iloczyn
        wynik = {"pozycje": wiersze, "mecze": mecze, "p": p_wszystkie, "p_nieprzegrany": p_nieprzegrany,
                 "kurs_z_iloczynu": kurs_iloczyn, "kurs": kurs, "kurs_wpisany": kurs_laczny is not None,
                 "podatek": rynki.PODATEK, "stawka": stawka, "wyplata": None, "wartosc": None, "oferta": oferta,
                 "oferta_do_wartosci": None, "kurs_progowy": None}
        if kurs:
            wynik["kurs_progowy"] = kurs * (1 - rynki.PODATEK)       # tyle razy stawka wraca przy trafieniu
        if kurs and stawka:
            wynik["wyplata"] = rynki.wygrana_po_podatku(stawka, kurs)
            # średnia wypłata, gdy kupon zostaje: przy kursie łącznym wpisanym ręcznie zwroty liczymy jak przegraną części
            srednio = kurs_laczny * p_wszystkie if kurs_laczny else mnoznik
            wynik["wartosc"] = stawka * (1 - rynki.PODATEK) * srednio
            if oferta:
                wynik["oferta_do_wartosci"] = oferta / wynik["wartosc"] if wynik["wartosc"] > 0 else None
        return wynik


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
        dr = con.execute("SELECT gospodarz FROM mecze WHERE liga=? AND sezon=? AND typ!='pokazowy' UNION SELECT gosc FROM mecze "
                         "WHERE liga=? AND sezon=? AND typ!='pokazowy' ORDER BY 1", (r["liga"], r["sezon"], r["liga"], r["sezon"]))
        wynik.append({"liga": r["liga"], "dyscyplina": r["dyscyplina"], "mecze": r["n"], "ostatni_mecz": r["ostatni"],
                      "pobrano": r["pobrano"], "terminarz": term.get(r["liga"], 0),
                      "braki_dzien": braki.get(r["liga"], (None, 0))[0], "braki": braki.get(r["liga"], (None, 0))[1],
                      "druzyny": sorted({x[0] for x in dr} | wlasne.druzyny_ligi(con, r["liga"]))})
    znane = {w["liga"] for w in wynik}
    for r in con.execute("SELECT liga, dyscyplina, stan, MAX(pobrano) pobrano FROM tabele_startowe GROUP BY liga").fetchall():
        if r["liga"] not in znane:      # liga, która ma na razie tylko tabelę startową
            wynik.append({"liga": r["liga"], "dyscyplina": r["dyscyplina"], "mecze": 0, "ostatni_mecz": r["stan"],
                          "pobrano": r["pobrano"], "terminarz": term.get(r["liga"], 0), "braki_dzien": None, "braki": 0,
                          "druzyny": sorted(wlasne.druzyny_ligi(con, r["liga"]))})
    wlasne_ligi = {r[0] for r in con.execute("SELECT liga FROM tabele_startowe UNION SELECT liga FROM mecze WHERE zrodlo=? "
                                             "UNION SELECT liga FROM terminarz WHERE zrodlo=?", (wlasne.ZRODLO, wlasne.ZRODLO))}
    znane = {w["liga"] for w in wynik}
    for r in con.execute("SELECT liga, dyscyplina, MAX(pobrano) pobrano FROM terminarz WHERE zrodlo=? GROUP BY liga", (wlasne.ZRODLO,)).fetchall():
        if r["liga"] not in znane:      # własna liga, która ma na razie tylko terminarz
            wynik.append({"liga": r["liga"], "dyscyplina": r["dyscyplina"], "mecze": 0, "ostatni_mecz": None,
                          "pobrano": r["pobrano"], "terminarz": term.get(r["liga"], 0), "braki_dzien": None, "braki": 0, "druzyny": []})
    for w in wynik:
        w["wlasna"] = w["liga"] in wlasne_ligi
    return wynik


def tabela(liga: str) -> dict:
    """Tabela ligi piłkarskiej albo własnej ligi koszykarskiej, a we własnej lidze także mecze czekające na wynik
    i ostatnio wpisane wyniki."""
    con = baza.polacz()
    pkt = 2 if liga in baza.konfiguracja().get("tabele", {}).get("hokej_2pkt", []) else 3
    t = wlasne.tabela(con, liga, pkt)
    if t is None:
        raise Blad(f"Nie ma ligi „{liga}” w bazie.")
    if t["dyscyplina"] == "hokej":
        if con.execute("SELECT 1 FROM mecze WHERE liga=? AND zrodlo!=? LIMIT 1", (liga, wlasne.ZRODLO)).fetchone():
            raise Blad("Tabelę hokejową pokazuję tylko dla własnych lig.")
        t["pkt_zwyciestwo"] = pkt
    elif t["dyscyplina"] == "koszykowka":
        if con.execute("SELECT 1 FROM mecze WHERE liga=? AND zrodlo!=? LIMIT 1", (liga, wlasne.ZRODLO)).fetchone():
            raise Blad("Tabelę koszykarską pokazuję tylko dla własnych lig.")
        t["minuty"] = wlasne.minuty_ligi(con, liga)
        t["z_kwartami"] = con.execute("SELECT COUNT(*) FROM mecze WHERE liga=? AND okresy_g IS NOT NULL", (liga,)).fetchone()[0]
    elif t["dyscyplina"] != "pilka":
        raise Blad("Tabelę pokazuję tylko dla lig piłkarskich oraz własnych lig hokejowych i koszykarskich.")
    dzis = date.today().isoformat()
    kol = "id, data, start_utc, gospodarz, gosc"
    t["do_wpisania"] = [dict(r) for r in con.execute(
        f"SELECT {kol} FROM terminarz WHERE liga=? AND zrodlo=? AND data<=? ORDER BY data, gospodarz", (liga, wlasne.ZRODLO, dzis))]
    t["nadchodzace"] = con.execute("SELECT COUNT(*) FROM terminarz WHERE liga=? AND data>?", (liga, dzis)).fetchone()[0]
    t["przyszle"] = [dict(r) for r in con.execute(
        f"SELECT {kol} FROM terminarz WHERE liga=? AND zrodlo=? AND data>? ORDER BY data, gospodarz", (liga, wlasne.ZRODLO, dzis))]
    t["druzyny_ligi"] = sorted(wlasne.druzyny_z_terminarzem(con, liga))
    t["wpisane"] = [dict(r) for r in con.execute(
        f"SELECT {kol}, pkt_g, pkt_a, reg_g, reg_a, okresy_g, okresy_a, zakonczenie FROM mecze WHERE liga=? AND zrodlo=? ORDER BY data DESC, gospodarz LIMIT 20",
        (liga, wlasne.ZRODLO))]
    t["wlasna"] = bool(t["stan_tabeli_startowej"]) or bool(t["do_wpisania"]) or bool(t["wpisane"]) or \
        con.execute("SELECT 1 FROM terminarz WHERE liga=? AND zrodlo=?", (liga, wlasne.ZRODLO)).fetchone() is not None
    return t


PUCHAR = "espn-puchar"


def _te_same_druzyny(con, liga: str, druzyna: str):
    """Zwraca funkcję (wiersz meczu, nazwa w wierszu) -> czy to ta drużyna. Hokej i koszykówka: tylko ta liga.
    Piłka: drużyna ma inną nazwę w lidze krajowej, a inną w europejskich pucharach, więc łączymy je słownikiem nazw."""
    dysc = con.execute("SELECT dyscyplina FROM mecze WHERE liga=? LIMIT 1", (liga,)).fetchone()
    if not dysc or dysc[0] != "pilka":
        return {druzyna}, lambda r, n: r["liga"] == liga and n == druzyna
    from sprawdzenie.dane_testowe import nazwy_na_espn
    na_espn = nazwy_na_espn(con)
    if liga in baza.konfiguracja()["pilka"].get("puchary", {}):
        krajowe = {n for n, e in na_espn.items() if e == druzyna}
        liga_kraj = None
        if krajowe:     # ta sama nazwa bywa w dwóch ligach: bierzemy ligę, w której drużyna grała ostatnio
            znaki = ",".join("?" * len(krajowe))
            r = con.execute(f"SELECT liga FROM mecze WHERE dyscyplina='pilka' AND zrodlo NOT IN (?,?) AND (gospodarz IN ({znaki}) OR gosc IN ({znaki})) "
                            "ORDER BY data DESC LIMIT 1", (PUCHAR, wlasne.ZRODLO, *krajowe, *krajowe)).fetchone()
            liga_kraj = r[0] if r else None
        return {druzyna} | krajowe, lambda r, n: (r["zrodlo"] == PUCHAR and n == druzyna) or (r["liga"] == liga_kraj and n in krajowe)
    w_pucharach = na_espn.get(druzyna)
    return {druzyna} | ({w_pucharach} if w_pucharach else set()), \
        lambda r, n: (r["liga"] == liga and n == druzyna) or (r["zrodlo"] == PUCHAR and w_pucharach is not None and n == w_pucharach)


def _wiersz_historii(r, liga: str, u_siebie: bool) -> dict:
    """Mecz z punktu widzenia jednej drużyny. Piłka: wynik po 90 minutach; hokej i koszykówka: wynik końcowy."""
    pilka = r["dyscyplina"] == "pilka"
    g, a = (r["reg_g"], r["reg_a"]) if pilka else (r["pkt_g"], r["pkt_a"])
    za, przeciw = (g, a) if u_siebie else (a, g)
    polowa = None
    if pilka and r["okresy_g"] and r["okresy_a"]:
        polowa = [json.loads(r["okresy_g"])[0], json.loads(r["okresy_a"])[0]]
    return {"data": r["data"], "liga": r["liga"], "gospodarz": r["gospodarz"], "gosc": r["gosc"], "g": g, "a": a, "polowa": polowa,
            "po": None if pilka or r["zakonczenie"] in (None, "REG") else ("karne" if r["zakonczenie"] == "SO" else "dogrywka"),
            "u_siebie": u_siebie, "za": za, "przeciw": przeciw, "wynik": "Z" if za > przeciw else "R" if za == przeciw else "P",
            "ta_liga": r["liga"] == liga, "typ": r["typ"]}


def historia(liga: str, gosp: str, gosc: str, ile: int = 40) -> dict:
    """Zakładki widoku meczu: ostatnie mecze obu drużyn, mecze bezpośrednie i tabela. Same fakty z bazy, bez modelu."""
    con = baza.polacz()
    dysc = con.execute("SELECT dyscyplina FROM mecze WHERE liga=? UNION SELECT dyscyplina FROM terminarz WHERE liga=? LIMIT 1", (liga, liga)).fetchone()
    if not dysc:
        raise Blad(f"Nie ma ligi „{liga}” w bazie.")
    wynik = {"liga": liga, "dyscyplina": dysc[0], "gospodarz": gosp, "gosc": gosc}
    testy = {}
    for strona, d in (("gospodarz", gosp), ("gosc", gosc)):
        nazwy, czy = _te_same_druzyny(con, liga, d)
        testy[strona] = czy
        znaki = ",".join("?" * len(nazwy))
        wiersze = con.execute(f"SELECT * FROM (SELECT * FROM mecze UNION ALL SELECT * FROM mecze_dawne) WHERE dyscyplina=? AND typ!='pokazowy' AND pkt_g IS NOT NULL AND (gospodarz IN ({znaki}) OR gosc IN ({znaki})) "
                              "ORDER BY data DESC, id DESC", (dysc[0], *nazwy, *nazwy)).fetchall()
        lista = []
        for r in wiersze:
            dom, wyj = czy(r, r["gospodarz"]), czy(r, r["gosc"])
            if dom != wyj:
                lista.append(_wiersz_historii(r, liga, dom))
        wynik[f"mecze_{strona}"] = lista[:ile]
    # mecze bezpośrednie: z punktu widzenia dzisiejszego gospodarza, bez limitu sezonów
    nazwy_g, _ = _te_same_druzyny(con, liga, gosp)
    znaki = ",".join("?" * len(nazwy_g))
    h2h = []
    for r in con.execute(f"SELECT * FROM (SELECT * FROM mecze UNION ALL SELECT * FROM mecze_dawne) WHERE dyscyplina=? AND typ!='pokazowy' AND pkt_g IS NOT NULL AND (gospodarz IN ({znaki}) OR gosc IN ({znaki})) "
                         "ORDER BY data DESC, id DESC", (dysc[0], *nazwy_g, *nazwy_g)):
        if testy["gospodarz"](r, r["gospodarz"]) and testy["gosc"](r, r["gosc"]):
            h2h.append(_wiersz_historii(r, liga, True))
        elif testy["gospodarz"](r, r["gosc"]) and testy["gosc"](r, r["gospodarz"]):
            h2h.append(_wiersz_historii(r, liga, False))
    wynik["h2h"] = h2h[:ile]
    wynik["najstarszy_mecz"] = con.execute("SELECT MIN(data) FROM (SELECT data FROM mecze WHERE liga=? UNION ALL SELECT data FROM mecze_dawne WHERE liga=?)",
                                           (liga, liga)).fetchone()[0]
    pkt = 2 if liga in baza.konfiguracja().get("tabele", {}).get("hokej_2pkt", []) else 3
    t = wlasne.tabela(con, liga, pkt)
    if t and t["druzyny"]:
        wynik["tabela"] = {"sezon": t["sezon"], "meczow": t["meczow"], "druzyny": t["druzyny"], "pkt_zwyciestwo": pkt,
                           "stan_tabeli_startowej": t["stan_tabeli_startowej"],
                           "puchar": liga in baza.konfiguracja()["pilka"].get("puchary", {})}
    else:
        wynik["tabela"] = None
    return wynik


def wpisz_wynik(mecz_id: str, wynik: str, polowa: str | None, kwarty: str | None = None, po4: str | None = None,
                zakonczenie: str | None = None) -> dict:
    try:
        m = wlasne.wpisz_wynik(baza.polacz(), mecz_id, wynik.strip(), (polowa or "").strip() or None, (zakonczenie or "REG").strip(),
                               kwarty=(kwarty or "").strip() or None, po4=(po4 or "").strip() or None)
    except ValueError as e:
        raise Blad(f"Nie zapisałem wyniku: {e}.") from None
    return {"ok": True, "liga": m["liga"]}


def zaloz_lige(liga: str, dyscyplina: str, minuty: int, tabela: str, stan: str, wyniki: str, terminarz: str) -> dict:
    try:
        w = wlasne.zaloz_lige(baza.polacz(), liga, dyscyplina, minuty, tabela, stan, wyniki, terminarz)
    except wlasne.BladImportu as e:
        reszta = len(e.bledy) - 15
        raise Blad("Liga NIE została założona, nic nie zapisałem. Do poprawy:\n" + "\n".join(f"• {b}" for b in e.bledy[:15])
                   + (f"\n… i jeszcze {reszta}" if reszta > 0 else "")) from None
    return {"ok": True, **w}


def usun_lige(liga: str) -> dict:
    try:
        return {"ok": True, **wlasne.usun_lige(baza.polacz(), liga)}
    except ValueError as e:
        raise Blad(f"Nie usunąłem ligi: {e}.") from None


def dodaj_mecz(liga: str, data: str, gospodarz: str, gosc: str, godzina: str | None, nowe: list[str] | None = None) -> dict:
    try:
        m = wlasne.dodaj_mecz(baza.polacz(), liga.strip(), data.strip(), gospodarz.strip(), gosc.strip(), (godzina or "").strip() or None,
                              tuple(n.strip() for n in nowe or []))
    except ValueError as e:
        raise Blad(f"Nie dopisałem meczu: {e}.") from None
    return {"ok": True, "id": m["id"]}


def usun_mecz(mecz_id: str) -> dict:
    try:
        wlasne.usun_z_terminarza(baza.polacz(), mecz_id)
    except ValueError as e:
        raise Blad(f"Nie usunąłem meczu: {e}.") from None
    return {"ok": True}


def cofnij_wynik(mecz_id: str) -> dict:
    try:
        wlasne.cofnij_wynik(baza.polacz(), mecz_id)
    except ValueError as e:
        raise Blad(f"Nie cofnąłem wyniku: {e}.") from None
    return {"ok": True}
