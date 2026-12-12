"""Piłka: europejskie puchary (Liga Mistrzów, Liga Europy, Liga Konferencji) z nieoficjalnego JSON ESPN.

Faza ligowa / grupowa i pucharowa, bez eliminacji (ESPN trzyma je w osobnych rozgrywkach). Zapisywany jest wynik
po 90 minutach. Mecz rozstrzygnięty w dogrywce lub karnych ESPN podaje z golami z dogrywki, więc wyniku po 90 minutach
z listy meczów nie da się odczytać: taki mecz jest pomijany (kilka w sezonie) i policzony w raporcie.

Drużyny mają nazwy z ESPN. Przy liczeniu siły mecze pucharowe są łączone z ligami krajowymi
(sprawdzenie/dane_testowe.py, `wczytaj`): nazwy krajowe są tam zamieniane na nazwy ESPN słownikiem z tabeli `nazwy`.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from dane import baza
from zrodla import pilka_csv
from zrodla.pilka_espn import ADRES, parsuj_dzien
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "espn-puchar"
ZRODLO_LIG = "espn-liga"
PO_90 = "STATUS_FULL_TIME"
PO_DOGRYWCE = ("STATUS_FINAL_AET", "STATUS_FINAL_PEN")


def puchary(cfg: dict | None = None) -> dict:
    """{nazwa rozgrywek: kod w ESPN} z config.toml, [pilka.puchary]."""
    return dict((cfg or baza.konfiguracja())["pilka"].get("puchary", {}))


def _sezon(d: str) -> int:
    return int(d[:4]) if d[5:7] >= "07" else int(d[:4]) - 1


def mecze_dnia(lista: list[dict], liga: str, dzien: str, zrodlo: str = ZRODLO, sezon: int | None = None) -> tuple[list[dict], list[dict], list[dict], int]:
    """Z meczów jednego dnia (wynik `pilka_espn.parsuj_dzien`): (rozegrane, zaplanowane, kursy, pominięte po dogrywce)."""
    rozegrane, plan, kursy, dogrywki = [], [], [], 0
    for m in lista:
        mid = f"{zrodlo}:{m['espn_id']}"
        wspolne = dict(id=mid, dyscyplina="pilka", liga=liga, sezon=_sezon(dzien) if sezon is None else sezon, data=dzien, start_utc=m["start_utc"],
                       gospodarz=m["gospodarz"], gosc=m["gosc"], neutralny=m["neutralny"], zrodlo=zrodlo)
        if m["stan"] == PO_90 and "wynik" in m:
            g, a = m["wynik"]
            rozegrane.append(dict(wspolne, pkt_g=g, pkt_a=a, reg_g=g, reg_a=a, zakonczenie="REG", typ="zasadniczy", staty={}))
        elif m["stan"] in PO_DOGRYWCE:
            dogrywki += 1
        elif m["stan"] == "STATUS_SCHEDULED":
            plan.append(wspolne)
            kursy += [dict(k, mecz_id=mid, zrodlo=zrodlo) for k in m["kursy"]]
    return rozegrane, plan, kursy, dogrywki


def _dzien(arg):
    slug, d = arg
    try:
        return d.isoformat(), parsuj_dzien(pobierz(f"{ADRES}/{slug}/scoreboard?dates={d:%Y%m%d}").json()), None
    except (BladZrodla, ValueError, KeyError) as e:
        return d.isoformat(), [], str(e)


def odswiez(con=None, dzis: date | None = None, naprzod: int = 14) -> dict:
    return _odswiez(puchary(baza.konfiguracja()), ZRODLO, con, dzis, naprzod)


def odswiez_ligi(con=None, dzis: date | None = None, naprzod: int = 14) -> dict:
    """Ligi krajowe, których nie ma w football-data.co.uk: config.toml, [pilka.espn_ligi]. Sam wynik po 90 minutach."""
    return _odswiez(dict(baza.konfiguracja()["pilka"].get("espn_ligi", {})), ZRODLO_LIG, con, dzis, naprzod)


def _odswiez(ligi: dict, zrodlo: str, con=None, dzis: date | None = None, naprzod: int = 14) -> dict:
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    raport = {}
    for liga, slug in ligi.items():
        gotowe = baza.pobrane_klucze(con, zrodlo)
        # przeszłe dni raz; ostatnie 4 dni ponownie (wynik bywa uzupełniany), przyszłe zawsze
        do_pobrania = [d for d in dni(date(cfg["ogolne"]["pierwszy_sezon"], 7, 1), dzis + timedelta(days=naprzod))
                       if not (f"{liga}:{d.isoformat()}" in gotowe and d < dzis - timedelta(days=4))]
        with ThreadPoolExecutor(8 if len(do_pobrania) > 60 else 4) as pula:
            wyniki = list(pula.map(_dzien, [(slug, d) for d in do_pobrania]))
        bledy = [f"{d}: {b}" for d, _, b in wyniki if b]
        nowe, plan, kursy, dogrywki = [], [], [], 0
        for d, lista, b in wyniki:
            if b:
                continue
            r, p, k, dg = mecze_dnia(lista, liga, d, zrodlo, pilka_csv.sezon_meczu(liga, d, cfg) if zrodlo == ZRODLO_LIG else None)
            nowe += r
            dogrywki += dg
            if d >= dzis.isoformat():
                plan += p
                kursy += k
            else:
                baza.oznacz_pobranie(con, zrodlo, f"{liga}:{d}")
        raport[liga] = baza.zapisz_mecze(con, nowe)
        if dogrywki:
            raport[f"{liga} pominięte (dogrywka lub karne)"] = dogrywki
        if len(bledy) > 3:
            raport[f"{liga} terminarz"] = f"BŁĄD: {bledy[0]} (zostaje poprzedni terminarz)"
            continue
        raport[f"{liga} terminarz"] = baza.zapisz_terminarz(con, liga, plan, dzis.isoformat())
        raport[f"{liga} kursy"] = baza.zapisz_kursy(con, kursy)
    return raport


if __name__ == "__main__":
    for k, v in odswiez().items():
        print(f"{k}: {v}")
