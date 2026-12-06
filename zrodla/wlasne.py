"""Własne ligi: wyniki, tabela startowa i terminarz z pliku CSV albo wklejone w terminalu. Piłka, hokej, koszykówka.

    python -m zrodla.wlasne tabela.csv --liga "IV liga" --dyscyplina pilka --tabela 2026-12-01      (start ligi z tabeli)
    python -m zrodla.wlasne terminarz.csv --liga "IV liga" --dyscyplina pilka --terminarz

    python -m zrodla.wlasne wyniki.csv --liga "II liga" --dyscyplina pilka
    python -m zrodla.wlasne --wklej --liga "II liga" --dyscyplina pilka      (wklej wiersze, zakończ Ctrl+Z i Enter)

Kolumny (nagłówek obowiązkowy; przecinek, średnik albo tabulator):
    data, gospodarz, gosc, wynik            np. 2026-11-28;Legia II;Unia;2:1
    polowa (opcjonalnie)                    np. 1:0  (piłka: wynik do przerwy)
    zakonczenie (opcjonalnie, hokej)        REG / OT / SO; wynik to wtedy wynik końcowy
Zamiast „wynik" mogą być dwie kolumny: gole_g, gole_a. Data: RRRR-MM-DD albo DD.MM.RRRR.

Koszykówka (liczona z samych wyników, bez statystyk meczu):
    python -m zrodla.wlasne wyniki.csv --liga "I liga kosz" --dyscyplina koszykowka --minuty 40
    wynik                                   wynik końcowy, z dogrywką, np. 88:81
    kwarty (opcjonalnie)                    np. 20:18 25:22 19:24 21:20 (kolejne dogrywki dopisz na końcu)
    po4 (wymagane po dogrywce bez kwart)    wynik po 4 kwartach, np. 80:80
    zakonczenie (opcjonalnie)               REG / OT
Typy na połowy i kwarty pojawią się, gdy liga ma co najmniej 100 meczów z kwartami.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import datetime

from dane import baza, reczne

ZRODLO = "wlasne"


class BladImportu(ValueError):
    """Lista błędów w danych nowej ligi; nic nie zostało zapisane."""

    def __init__(self, bledy: list[str]):
        super().__init__("; ".join(bledy))
        self.bledy = bledy


def _data(t: str) -> str:
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(t.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"nieczytelna data „{t}\"")


def _para(t: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[:\-]\s*(\d+)\s*", t)
    if not m:
        raise ValueError(f"nieczytelny wynik „{t}\" (zapis: 2:1)")
    return int(m[1]), int(m[2])


def _kosz(w: dict, g: int, a: int, minuty: int) -> dict:
    """Pola meczu koszykarskiego z wiersza: wynik po 4 kwartach, kwarty, liczba dogrywek."""
    if g == a:
        raise ValueError("w koszykówce nie ma remisu: podaj wynik końcowy, po dogrywce")
    pary = [(int(x), int(y)) for x, y in re.findall(r"(\d+)\s*[:\-]\s*(\d+)", w.get("kwarty") or "")]
    koniec = (w.get("zakonczenie") or "").upper()
    if koniec not in ("", "REG", "OT"):
        raise ValueError(f"nieznane zakończenie „{koniec}\"")
    okr_g = okr_a = None
    if pary:
        if len(pary) < 4:
            raise ValueError("kwarty: potrzebne 4 wyniki (i ewentualne dogrywki)")
        if (sum(x for x, _ in pary), sum(y for _, y in pary)) != (g, a):
            raise ValueError("suma kwart nie zgadza się z wynikiem końcowym")
        okr_g, okr_a = [x for x, _ in pary[:4]], [y for _, y in pary[:4]]
        rg, ra, dogr = sum(okr_g), sum(okr_a), len(pary) - 4
        if (rg == ra) != (dogr > 0) or (koniec == "REG" and dogr) or (koniec == "OT" and not dogr):
            raise ValueError("kwarty nie zgadzają się z zakończeniem (remis po 4 kwartach oznacza dogrywkę)")
    elif koniec == "OT" or w.get("po4"):
        if not w.get("po4"):
            raise ValueError("mecz z dogrywką: podaj kwarty albo kolumnę po4 (wynik po 4 kwartach)")
        rg, ra = _para(w["po4"])
        if rg != ra or rg > min(g, a):
            raise ValueError("po4: wynik po 4 kwartach meczu z dogrywką musi być remisem, nie wyższym od końcowego")
        dogr = int(w["dogrywki"]) if w.get("dogrywki") else 1
    else:
        rg, ra, dogr = g, a, 0
    return dict(reg_g=rg, reg_a=ra, okresy_g=okr_g, okresy_a=okr_a, zakonczenie="OT" if dogr else "REG",
                staty={"dogrywki": dogr, "minuty": minuty})


def parsuj(tekst: str, liga: str, dyscyplina: str, minuty: int = 40) -> tuple[list[dict], list[str]]:
    """Zwraca (mecze, błędy z numerem wiersza). Wiersz z błędem jest pomijany, reszta wchodzi.
    `minuty`: czas gry w koszykówce (40 w Europie, 48 w NBA)."""
    if dyscyplina not in ("pilka", "hokej", "koszykowka"):
        raise ValueError("obsługiwane dyscypliny: pilka, hokej, koszykowka")
    tekst = tekst.lstrip("\ufeff")
    pierwszy = tekst.splitlines()[0] if tekst.strip() else ""
    sep = max(";\t,", key=pierwszy.count)
    mecze, bledy = [], []
    for nr, w in enumerate(csv.DictReader(io.StringIO(tekst), delimiter=sep), start=2):
        w = {(k or "").strip().lower(): (v or "").strip() for k, v in w.items()}
        try:
            d = _data(w["data"])
            gosp, gosc = w["gospodarz"], w["gosc"]
            if not gosp or not gosc or gosp == gosc:
                raise ValueError("brak nazwy drużyny albo ta sama drużyna dwa razy")
            g, a = _para(w["wynik"]) if w.get("wynik") else (int(w["gole_g"]), int(w["gole_a"]))
            if dyscyplina == "koszykowka":
                mecze.append(dict(
                    id=f"wlasne:{liga}:{d}:{gosp}:{gosc}", dyscyplina=dyscyplina, liga=liga, sezon=_sezon(d), data=d,
                    gospodarz=gosp, gosc=gosc, pkt_g=g, pkt_a=a, typ="zasadniczy", neutralny=0, zrodlo=ZRODLO,
                    **_kosz(w, g, a, minuty)))
                continue
            koniec = (w.get("zakonczenie") or "REG").upper()
            if koniec not in ("REG", "OT", "SO") or (koniec != "REG" and dyscyplina != "hokej"):
                raise ValueError(f"nieznane zakończenie „{koniec}\"")
            if koniec != "REG" and abs(g - a) != 1:
                raise ValueError("po dogrywce lub karnych różnica musi wynosić 1")
            if koniec == "REG" and dyscyplina == "hokej" and g == a:
                raise ValueError("remis w hokeju bez dogrywki: podaj zakończenie OT lub SO i wynik końcowy")
            rg, ra = (g, a) if koniec == "REG" else (min(g, a), min(g, a))
            okr_g = okr_a = None
            if w.get("polowa") and dyscyplina == "pilka":
                hg, ha = _para(w["polowa"])
                if hg > g or ha > a:
                    raise ValueError("wynik do przerwy większy niż końcowy")
                okr_g, okr_a = [hg, g - hg], [ha, a - ha]
            mecze.append(dict(
                id=f"wlasne:{liga}:{d}:{gosp}:{gosc}", dyscyplina=dyscyplina, liga=liga,
                sezon=int(d[:4]) if int(d[5:7]) >= 7 else int(d[:4]) - 1, data=d, gospodarz=gosp, gosc=gosc,
                pkt_g=g, pkt_a=a, reg_g=rg, reg_a=ra, okresy_g=okr_g, okresy_a=okr_a, zakonczenie=koniec,
                typ="zasadniczy", neutralny=0, zrodlo=ZRODLO))
        except (KeyError, ValueError) as e:
            bledy.append(f"wiersz {nr}: {e if isinstance(e, ValueError) else f'brak kolumny {e}'}")
    return mecze, bledy


KOL_TABELI = ["m_dom", "z_dom", "r_dom", "p_dom", "gz_dom", "gs_dom", "m_wyj", "z_wyj", "r_wyj", "p_wyj", "gz_wyj", "gs_wyj"]
KOL_DOGRYWEK = ["zd_dom", "pd_dom", "zd_wyj", "pd_wyj"]     # hokej: zwycięstwa i porażki po dogrywce lub karnych


def _wiersze(tekst: str):
    tekst = tekst.lstrip("﻿")
    pierwszy = tekst.splitlines()[0] if tekst.strip() else ""
    sep = max(";\t,", key=pierwszy.count)
    for nr, w in enumerate(csv.DictReader(io.StringIO(tekst), delimiter=sep), start=2):
        yield nr, {(k or "").strip().lower(): (v or "").strip() for k, v in w.items()}


def _sezon(d: str) -> int:
    return int(d[:4]) if int(d[5:7]) >= 7 else int(d[:4]) - 1


def parsuj_tabele(tekst: str, dyscyplina: str = "pilka") -> tuple[list[dict], list[str]]:
    """Tabela u siebie i na wyjeździe. Kolumny: druzyna oraz dla „dom" i „wyj": m, z, r, p, gz, gs
    (mecze, zwycięstwa, remisy, porażki, gole zdobyte, gole stracone), np. m_dom, z_dom, ..., gs_wyj.
    Zwraca (wiersze, błędy). Błędy obejmują też niezgodności całej tabeli: każdy gol strzelony u siebie
    jest golem straconym na wyjeździe, więc sumy muszą się zgadzać (to wyłapuje pomyłki przy przepisywaniu).

    Hokej: zamiast remisów kolumny zd i pd (zwycięstwa i porażki po dogrywce lub karnych), a gole takie jak
    w tabeli ligi, czyli z golem z dogrywki lub za wygrane karne. Zwycięzca po dogrywce ma zawsze dokładnie jeden
    gol więcej, więc gole z 60 minut to gz - zd i gs - pd, a mecze z dogrywką to remisy po 60 minutach.
    W wierszach wynikowych gz, gs i r dotyczą już 60 minut; zd i pd są zachowane do tabeli."""
    wiersze, bledy = [], []
    hokej = dyscyplina == "hokej"
    for nr, w in _wiersze(tekst):
        try:
            if not w.get("druzyna"):
                raise ValueError("brak nazwy drużyny")
            if hokej:
                r = {"druzyna": w["druzyna"], **{k: int(w[k]) for k in KOL_TABELI if k[0] != "r"}, **{k: int(w[k]) for k in KOL_DOGRYWEK}}
                for s_ in ("dom", "wyj"):
                    r[f"r_{s_}"] = r[f"zd_{s_}"] + r[f"pd_{s_}"]
                    r[f"gz_{s_}"] -= r[f"zd_{s_}"]
                    r[f"gs_{s_}"] -= r[f"pd_{s_}"]
            else:
                r = {"druzyna": w["druzyna"], **{k: int(w[k]) for k in KOL_TABELI}}
            if min(r[k] for k in r if k != "druzyna") < 0:
                raise ValueError("liczba ujemna")
            for s_ in ("dom", "wyj"):
                if r[f"m_{s_}"] != r[f"z_{s_}"] + r[f"r_{s_}"] + r[f"p_{s_}"]:
                    raise ValueError(f"{r['druzyna']}: mecze ({s_}) to nie suma zwycięstw, remisów i porażek")
            wiersze.append(r)
        except (KeyError, ValueError) as e:
            bledy.append(f"wiersz {nr}: {e if isinstance(e, ValueError) else f'brak kolumny {e}'}")
    if len({r["druzyna"] for r in wiersze}) != len(wiersze):
        bledy.append("ta sama drużyna występuje w tabeli dwa razy")
    suma = lambda k: sum(r[k] for r in wiersze)
    for a_, b_, opis in (("gz_dom", "gs_wyj", "gole gospodarzy"), ("gs_dom", "gz_wyj", "gole gości"), ("m_dom", "m_wyj", "liczba meczów"),
                         ("z_dom", "p_wyj", "zwycięstwa gospodarzy"), ("r_dom", "r_wyj", "remisy"), ("p_dom", "z_wyj", "zwycięstwa gości"),
                         *((("zd_dom", "pd_wyj", "zwycięstwa gospodarzy po dogrywce"), ("pd_dom", "zd_wyj", "zwycięstwa gości po dogrywce"))
                           if hokej else ())):
        if wiersze and suma(a_) != suma(b_):
            bledy.append(f"tabela się nie zgadza ({opis}): u siebie {suma(a_)}, na wyjeździe {suma(b_)}")
    return wiersze, bledy


def zapisz_tabele(con, liga: str, dyscyplina: str, stan: str, wiersze: list[dict]) -> int:
    """Zastępuje tabelę startową ligi. Mecze ligi z dnia `stan` i wcześniejsze przestają liczyć się do siły (są w tabeli)."""
    con.execute("DELETE FROM tabele_startowe WHERE liga=?", (liga,))
    con.executemany(
        f"INSERT INTO tabele_startowe (liga, dyscyplina, sezon, stan, druzyna, {', '.join(KOL_TABELI + KOL_DOGRYWEK)}, pobrano) "
        f"VALUES (?,?,?,?,?,{','.join('?' * len(KOL_TABELI + KOL_DOGRYWEK))},?)",
        [(liga, dyscyplina, _sezon(stan), stan, r["druzyna"], *(r.get(k) for k in KOL_TABELI + KOL_DOGRYWEK), baza.teraz()) for r in wiersze])
    con.commit()
    return len(wiersze)


def parsuj_terminarz(tekst: str, liga: str, dyscyplina: str, druzyny: set[str] | None = None) -> tuple[list[dict], list[str]]:
    """Terminarz: kolumny data, gospodarz, gosc i opcjonalnie godzina (czas polski, np. 18:30).
    Gdy podano `druzyny`, nazwa spoza tej listy jest błędem (literówka dałaby „nową" drużynę bez danych)."""
    from zoneinfo import ZoneInfo
    mecze, bledy = [], []
    for nr, w in _wiersze(tekst):
        try:
            d = _data(w["data"])
            gosp, gosc = w["gospodarz"], w["gosc"]
            if not gosp or not gosc or gosp == gosc:
                raise ValueError("brak nazwy drużyny albo ta sama drużyna dwa razy")
            for x in (gosp, gosc):
                if druzyny is not None and x not in druzyny:
                    raise ValueError(f"nieznana drużyna „{x}\" (nie ma jej w tabeli ani w wynikach ligi)")
            start = None
            if w.get("godzina"):
                lokalnie = datetime.strptime(f"{d} {w['godzina'].replace('.', ':')}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Europe/Warsaw"))
                start = lokalnie.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%MZ")
            mecze.append(dict(id=f"wlasne:{liga}:{d}:{gosp}:{gosc}", dyscyplina=dyscyplina, liga=liga, sezon=_sezon(d), data=d,
                              start_utc=start, gospodarz=gosp, gosc=gosc, neutralny=0, zrodlo=ZRODLO))
        except (KeyError, ValueError) as e:
            bledy.append(f"wiersz {nr}: {e if isinstance(e, ValueError) else f'brak kolumny {e}'}")
    return mecze, bledy


def zapisz_terminarz(con, liga: str, mecze: list[dict]) -> int:
    """Zastępuje cały terminarz własnej ligi (także mecze zaległe). Mecze z wpisanym wynikiem nie wracają."""
    rozegrane = {r[0] for r in con.execute("SELECT id FROM mecze WHERE liga=?", (liga,))}
    return baza.zapisz_terminarz(con, liga, [m for m in mecze if m["id"] not in rozegrane], "0000-00-00")


def druzyny_ligi(con, liga: str) -> set[str]:
    d = {r[0] for r in con.execute("SELECT druzyna FROM tabele_startowe WHERE liga=?", (liga,))}
    for r in con.execute("SELECT gospodarz, gosc FROM mecze WHERE liga=? AND sezon=(SELECT MAX(sezon) FROM mecze WHERE liga=?)", (liga, liga)):
        d |= {r[0], r[1]}
    return d


def druzyny_z_terminarzem(con, liga: str) -> set[str]:
    """Drużyny własnej ligi: z tabeli startowej, z wyników ostatniego sezonu i z terminarza."""
    d = druzyny_ligi(con, liga)
    for r in con.execute("SELECT gospodarz, gosc FROM terminarz WHERE liga=?", (liga,)):
        d |= {r[0], r[1]}
    return d


def dodaj_mecz(con, liga: str, data: str, gospodarz: str, gosc: str, godzina: str | None = None,
               nowe: tuple[str, ...] = ()) -> dict:
    """Dopisuje jeden mecz do terminarza własnej ligi (mecz zaległy, przełożony, pominięty w pliku).
    Drużyny muszą już być w lidze: literówka dałaby „nową" drużynę bez danych. Nową drużynę trzeba podać
    wprost w `nowe`; nazwa różniąca się od istniejącej tylko wielkością liter albo odstępami jest odrzucana."""
    obce = con.execute("SELECT 1 FROM mecze WHERE liga=? AND zrodlo!=? UNION SELECT 1 FROM terminarz WHERE liga=? AND zrodlo!=?",
                       (liga, ZRODLO, liga, ZRODLO)).fetchone()
    dysc = con.execute("SELECT dyscyplina FROM tabele_startowe WHERE liga=? UNION SELECT dyscyplina FROM mecze WHERE liga=? "
                       "UNION SELECT dyscyplina FROM terminarz WHERE liga=?", (liga, liga, liga)).fetchone()
    if obce or dysc is None:
        raise ValueError("mecz można dopisać tylko do własnej ligi")
    tekst = io.StringIO()
    zapis = csv.writer(tekst, delimiter=";")
    zapis.writerow(["data", "gospodarz", "gosc", "godzina"])
    zapis.writerow([data, gospodarz, gosc, godzina or ""])
    znane = druzyny_z_terminarzem(con, liga)
    klucz = lambda x: " ".join(x.casefold().split())
    for n in nowe:
        if not n.strip() or n != n.strip():
            raise ValueError("pusta nazwa nowej drużyny")
        if n in znane:
            raise ValueError(f"drużyna „{n}\" już jest w lidze")
        podobna = [z for z in znane if klucz(z) == klucz(n)]
        if podobna:
            raise ValueError(f"nazwa „{n}\" różni się od istniejącej „{podobna[0]}\" tylko wielkością liter albo odstępami")
    try:
        mecze, bledy = parsuj_terminarz(tekst.getvalue(), liga, dysc[0], znane | set(nowe))
    except (ValueError, TypeError):
        raise ValueError("nieczytelna data albo godzina") from None
    if bledy or not mecze:
        raise ValueError(bledy[0].split(": ", 1)[1] if bledy else "nieczytelny wiersz")
    m = mecze[0]
    stan = con.execute("SELECT MAX(stan) FROM tabele_startowe WHERE liga=?", (liga,)).fetchone()[0]
    if stan and m["data"] <= stan:
        raise ValueError(f"mecz z dnia {m['data']} jest już wliczony w tabelę startową (stan na {stan})")
    if con.execute("SELECT 1 FROM mecze WHERE id=? UNION SELECT 1 FROM terminarz WHERE id=?", (m["id"], m["id"])).fetchone():
        raise ValueError("taki mecz (ten dzień i te drużyny) już jest w lidze")
    con.execute("INSERT INTO terminarz VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (m["id"], m["dyscyplina"], liga, m["sezon"], m["data"], m["start_utc"], m["gospodarz"], m["gosc"], 0, ZRODLO, baza.teraz()))
    con.commit()
    return m


def usun_z_terminarza(con, mecz_id: str) -> None:
    """Usuwa mecz bez wyniku z terminarza własnej ligi (odwołany albo dopisany przez pomyłkę)."""
    r = con.execute("SELECT zrodlo FROM terminarz WHERE id=?", (mecz_id,)).fetchone()
    if r is None or r["zrodlo"] != ZRODLO:
        raise ValueError("można usunąć tylko mecz z terminarza własnej ligi")
    con.execute("DELETE FROM terminarz WHERE id=?", (mecz_id,))
    con.commit()


def minuty_ligi(con, liga: str) -> int:
    """Czas gry ligi koszykarskiej: z ostatniego meczu w bazie, a gdy liga nie ma jeszcze meczów,
    ten podany przy zakładaniu ligi na stronie (domyślnie 40)."""
    r = con.execute("SELECT staty FROM mecze WHERE liga=? AND staty IS NOT NULL ORDER BY data DESC LIMIT 1", (liga,)).fetchone()
    try:
        return int(json.loads(r[0])["minuty"])
    except (TypeError, KeyError, ValueError):
        return int(reczne.wszystkie(con, "liga_minuty").get(liga) or 40)


def jest_wlasna(con, liga: str) -> bool:
    """Liga istnieje i wszystko, co w niej jest, zostało wpisane ręcznie (nic ze źródeł)."""
    obce = con.execute("SELECT 1 FROM mecze WHERE liga=? AND zrodlo!=? UNION SELECT 1 FROM terminarz WHERE liga=? AND zrodlo!=?",
                       (liga, ZRODLO, liga, ZRODLO)).fetchone()
    jest = con.execute("SELECT 1 FROM tabele_startowe WHERE liga=? UNION SELECT 1 FROM mecze WHERE liga=? "
                       "UNION SELECT 1 FROM terminarz WHERE liga=?", (liga, liga, liga)).fetchone()
    return jest is not None and obce is None


def zaloz_lige(con, liga: str, dyscyplina: str, minuty: int = 40, tabela_tekst: str = "", stan: str = "",
               wyniki_tekst: str = "", terminarz_tekst: str = "") -> dict:
    """Zakłada nową własną ligę z wklejonych danych: tabeli startowej (piłka i hokej), listy wyników i terminarza.
    Wszystko albo nic: przy jakimkolwiek błędzie rzuca BladImportu z listą błędów i niczego nie zapisuje."""
    liga = " ".join(liga.split())
    bledy = []
    if not liga:
        bledy.append("podaj nazwę ligi")
    if dyscyplina not in ("pilka", "hokej", "koszykowka"):
        raise BladImportu(["nieznana dyscyplina"])
    klucz = lambda x: " ".join(x.casefold().split())
    istniejace = {r[0] for r in con.execute("SELECT liga FROM mecze UNION SELECT liga FROM terminarz UNION SELECT liga FROM tabele_startowe")}
    if any(klucz(x) == klucz(liga) for x in istniejace):
        bledy.append(f"liga „{liga}\" już istnieje: wybierz inną nazwę albo najpierw usuń tamtą")
    if dyscyplina == "koszykowka" and minuty not in (40, 48):
        bledy.append("czas gry w koszykówce: 40 albo 48 minut")
    tabela_tekst, wyniki_tekst, terminarz_tekst = (x.strip() for x in (tabela_tekst, wyniki_tekst, terminarz_tekst))
    if not (tabela_tekst or wyniki_tekst or terminarz_tekst):
        bledy.append("wklej przynajmniej jedno: " + ("tabelę, " if dyscyplina != "koszykowka" else "") + "wyniki albo terminarz")
    wiersze, mecze, plan, dzien = [], [], [], None
    if tabela_tekst:
        if dyscyplina == "koszykowka":
            bledy.append("start z tabeli działa tylko w piłce i hokeju: w koszykówce wklej listę wyników")
        else:
            try:
                dzien = _data(stan)
            except ValueError:
                bledy.append("tabela: podaj dzień, na który tabela jest aktualna")
            wiersze, b = parsuj_tabele(tabela_tekst, dyscyplina)
            bledy += [f"tabela: {x}" for x in b]
            if not wiersze and not b:
                bledy.append("tabela: nie ma w niej żadnego wiersza (sprawdź nagłówek)")
    if wyniki_tekst:
        mecze, b = parsuj(wyniki_tekst, liga, dyscyplina, minuty)
        bledy += [f"wyniki: {x}" for x in b]
        if not mecze and not b:
            bledy.append("wyniki: nie ma w nich żadnego wiersza (sprawdź nagłówek)")
        if len({m["id"] for m in mecze}) != len(mecze):
            bledy.append("wyniki: ten sam mecz (dzień i drużyny) występuje dwa razy")
    druzyny = {r["druzyna"] for r in wiersze} | {m[k] for m in mecze for k in ("gospodarz", "gosc")}
    if terminarz_tekst:
        plan, b = parsuj_terminarz(terminarz_tekst, liga, dyscyplina, druzyny or None)
        bledy += [f"terminarz: {x}" for x in b]
        if not plan and not b:
            bledy.append("terminarz: nie ma w nim żadnego wiersza (sprawdź nagłówek)")
        rozegrane = {m["id"] for m in mecze}
        for m in plan:
            if m["id"] in rozegrane:
                bledy.append(f"terminarz: mecz {m['data']} {m['gospodarz']} – {m['gosc']} jest też w wynikach")
            elif dzien and m["data"] <= dzien:
                bledy.append(f"terminarz: mecz {m['data']} {m['gospodarz']} – {m['gosc']} ma datę nie późniejszą niż stan tabeli ({dzien}); "
                             "jeśli jest zaległy, wpisz dzień, w którym będzie rozegrany")
        if len({m["id"] for m in plan}) != len(plan):
            bledy.append("terminarz: ten sam mecz (dzień i drużyny) występuje dwa razy")
    nazwy = {}
    for n in sorted(druzyny | {m[k] for m in plan for k in ("gospodarz", "gosc")}):
        if klucz(n) in nazwy:
            bledy.append(f"drużyny „{nazwy[klucz(n)]}\" i „{n}\" różnią się tylko wielkością liter albo odstępami: ujednolić nazwę")
        nazwy[klucz(n)] = n
    if bledy:
        raise BladImportu(bledy)
    if wiersze:
        zapisz_tabele(con, liga, dyscyplina, dzien, wiersze)
    baza.zapisz_mecze(con, mecze)
    if plan:
        zapisz_terminarz(con, liga, plan)
    if dyscyplina == "koszykowka":
        reczne.ustaw(con, "liga_minuty", liga, minuty)
    con.commit()
    return {"liga": liga, "druzyny": len(nazwy), "tabela": len(wiersze), "wyniki": len(mecze), "terminarz": len(plan)}


def usun_lige(con, liga: str) -> dict:
    """Usuwa całą własną ligę: tabelę startową, wyniki i terminarz. Lig pobieranych ze źródeł nie rusza."""
    if not jest_wlasna(con, liga):
        raise ValueError("można usunąć tylko własną ligę")
    ile = {t: con.execute(f"DELETE FROM {t} WHERE liga=?", (liga,)).rowcount for t in ("mecze", "terminarz", "tabele_startowe")}
    reczne.usun(con, "liga_minuty", liga)
    con.commit()
    return ile


def wpisz_wynik(con, mecz_id: str, wynik: str, polowa: str | None = None, zakonczenie: str = "REG",
                kwarty: str | None = None, po4: str | None = None) -> dict:
    """Wynik meczu z terminarza własnej ligi (albo poprawka wyniku już wpisanego). Mecz przechodzi do historii.
    Koszykówka: `wynik` to wynik końcowy (z dogrywką), `kwarty` i `po4` jak w pliku wyników."""
    r = con.execute("SELECT * FROM terminarz WHERE id=?", (mecz_id,)).fetchone() or \
        con.execute("SELECT * FROM mecze WHERE id=?", (mecz_id,)).fetchone()
    if r is None or r["zrodlo"] != ZRODLO:
        raise ValueError("wynik można wpisać tylko dla meczu własnej ligi")
    kosz = r["dyscyplina"] == "koszykowka"
    wiersz = {"data": r["data"], "gospodarz": r["gospodarz"], "gosc": r["gosc"], "wynik": wynik}
    wiersz.update({"kwarty": kwarty or "", "po4": po4 or ""} if kosz else {"polowa": polowa or "", "zakonczenie": zakonczenie})
    tekst = io.StringIO()
    zapis = csv.DictWriter(tekst, list(wiersz), delimiter=";")
    zapis.writeheader()
    zapis.writerow(wiersz)
    try:
        mecze, bledy = parsuj(tekst.getvalue(), r["liga"], r["dyscyplina"], minuty_ligi(con, r["liga"]) if kosz else 40)
    except (ValueError, TypeError):
        raise ValueError("nieczytelny wynik") from None
    if bledy:
        raise ValueError(bledy[0].split(": ", 1)[1])
    if not mecze:
        raise ValueError("nieczytelny wynik")
    mecze[0]["start_utc"] = r["start_utc"]
    baza.zapisz_mecze(con, mecze)
    con.execute("DELETE FROM terminarz WHERE id=?", (mecz_id,))
    con.commit()
    return mecze[0]


def cofnij_wynik(con, mecz_id: str) -> None:
    """Usuwa ręcznie wpisany wynik; mecz wraca do terminarza."""
    r = con.execute("SELECT * FROM mecze WHERE id=?", (mecz_id,)).fetchone()
    if r is None or r["zrodlo"] != ZRODLO:
        raise ValueError("można cofnąć tylko wynik własnej ligi")
    con.execute("INSERT OR REPLACE INTO terminarz VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (r["id"], r["dyscyplina"], r["liga"], r["sezon"], r["data"], r["start_utc"], r["gospodarz"], r["gosc"], 0,
                 ZRODLO, baza.teraz()))
    con.execute("DELETE FROM mecze WHERE id=?", (mecz_id,))
    con.commit()


def tabela(con, liga: str, pkt_zwyciestwo: int = 3) -> dict | None:
    """Tabela bieżącego sezonu (piłka: 3 punkty za zwycięstwo, 1 za remis): tabela startowa plus późniejsze wyniki,
    a w lidze z listą meczów wszystkie mecze ostatniego sezonu. Kolejność: punkty, różnica goli, gole zdobyte.
    Koszykówka: liczy się wynik końcowy (z dogrywką), kolejność według odsetka zwycięstw i różnicy punktów.
    Hokej: wynik końcowy (zwycięstwo po dogrywce lub karnych to jeden gol więcej); `pkt_zwyciestwo` punktów za zwycięstwo
    w regulaminowym czasie, 2 za zwycięstwo po dogrywce lub karnych (kolumna zd), 1 za taką porażkę (pd)."""
    start = con.execute("SELECT * FROM tabele_startowe WHERE liga=?", (liga,)).fetchall()
    sezon = con.execute("SELECT MAX(sezon) FROM mecze WHERE liga=? AND typ='zasadniczy'", (liga,)).fetchone()[0]
    if not start and sezon is None:
        t = con.execute("SELECT dyscyplina, MIN(sezon) FROM terminarz WHERE liga=? AND zrodlo=?", (liga, ZRODLO)).fetchone()
        if t[0] is None:
            return None
        return {"liga": liga, "dyscyplina": t[0], "sezon": t[1], "stan_tabeli_startowej": None, "wynikow_po_starcie": None,
                "meczow": 0, "druzyny": []}
    stan = start[0]["stan"] if start else None
    if start:
        sezon = max(sezon or 0, start[0]["sezon"])
    wiersze = {}

    def w(dr):
        return wiersze.setdefault(dr, {k: 0 for k in KOL_TABELI})

    for r in start:
        if r["sezon"] == sezon:
            for k in KOL_TABELI:
                w(r["druzyna"])[k] += r[k] or 0
            if r["dyscyplina"] == "hokej":      # w bazie gole i remisy z 60 minut; tabela pokazuje wynik końcowy
                x = w(r["druzyna"])
                for s_ in ("dom", "wyj"):
                    zd, pd_ = r[f"zd_{s_}"] or 0, r[f"pd_{s_}"] or 0
                    x[f"zd_{s_}"], x[f"pd_{s_}"] = x.get(f"zd_{s_}", 0) + zd, x.get(f"pd_{s_}", 0) + pd_
                    x[f"gz_{s_}"] += zd
                    x[f"gs_{s_}"] += pd_
                    x[f"r_{s_}"] = 0
    mecze = con.execute("SELECT * FROM mecze WHERE liga=? AND sezon=? AND typ='zasadniczy' AND data>? ORDER BY data",
                        (liga, sezon, stan if start and start[0]["sezon"] == sezon else "")).fetchall()
    dysc = start[0]["dyscyplina"] if start else con.execute("SELECT dyscyplina FROM mecze WHERE liga=? LIMIT 1", (liga,)).fetchone()[0]
    kosz, hokej = dysc == "koszykowka", dysc == "hokej"
    for m in mecze:
        g, a = (m["pkt_g"], m["pkt_a"]) if kosz or hokej else (m["reg_g"], m["reg_a"])
        po_czasie = hokej and m["zakonczenie"] != "REG"
        for dr, s_, za, przeciw in ((m["gospodarz"], "dom", g, a), (m["gosc"], "wyj", a, g)):
            x = w(dr)
            x[f"m_{s_}"] += 1
            x[f"gz_{s_}"] += za
            x[f"gs_{s_}"] += przeciw
            pole = ("zd" if za > przeciw else "pd") if po_czasie else "z" if za > przeciw else "r" if za == przeciw else "p"
            x[f"{pole}_{s_}"] = x.get(f"{pole}_{s_}", 0) + 1
    wynik = []
    for dr, x in wiersze.items():
        czesci = {}
        for nazwa, strony in (("razem", ("dom", "wyj")), ("dom", ("dom",)), ("wyj", ("wyj",))):
            c = {k: sum(x.get(f"{k}_{s_}", 0) for s_ in strony) for k in ("m", "z", "r", "p", "gz", "gs") + (("zd", "pd") if hokej else ())}
            c["pkt"] = pkt_zwyciestwo * c["z"] + 2 * c["zd"] + c["pd"] if hokej else 3 * c["z"] + c["r"]
            czesci[nazwa] = c
        wynik.append({"druzyna": dr, **czesci})
    if kosz:
        wynik.sort(key=lambda r: (-r["razem"]["z"] / max(r["razem"]["m"], 1), -(r["razem"]["gz"] - r["razem"]["gs"]), r["druzyna"]))
    else:
        wynik.sort(key=lambda r: (-r["razem"]["pkt"], -(r["razem"]["gz"] - r["razem"]["gs"]), -r["razem"]["gz"], r["druzyna"]))
    return {"liga": liga, "dyscyplina": dysc, "sezon": sezon, "stan_tabeli_startowej": stan, "wynikow_po_starcie": len(mecze) if start else None,
            "meczow": len(mecze), "druzyny": wynik}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Własna liga: wyniki, tabela startowa albo terminarz")
    ap.add_argument("plik", nargs="?")
    ap.add_argument("--wklej", action="store_true")
    ap.add_argument("--liga", required=True)
    ap.add_argument("--dyscyplina", required=True, choices=["pilka", "hokej", "koszykowka"])
    ap.add_argument("--minuty", type=int, default=40, choices=[40, 48], help="koszykówka: czas gry (domyślnie 40)")
    ap.add_argument("--tabela", metavar="DZIEN", help="plik to tabela u siebie / na wyjeździe ze stanem na ten dzień (RRRR-MM-DD)")
    ap.add_argument("--terminarz", action="store_true", help="plik to terminarz (data, godzina, gospodarz, gosc)")
    a = ap.parse_args(argv)
    if a.wklej:
        tekst = sys.stdin.read()
    elif a.plik:
        with open(a.plik, encoding="utf-8-sig") as f:
            tekst = f.read()
    else:
        ap.error("podaj plik albo --wklej")
    con = baza.polacz()
    inna = con.execute("SELECT DISTINCT dyscyplina, zrodlo FROM mecze WHERE liga=?", (a.liga,)).fetchall()
    if any(r[1] != ZRODLO or r[0] != a.dyscyplina for r in inna):
        print(f"Liga „{a.liga}\" już istnieje z innego źródła lub w innej dyscyplinie. Wybierz inną nazwę.")
        return 1
    if a.tabela:
        if a.dyscyplina == "koszykowka":
            print("Start z tabeli działa tylko w piłce i hokeju.")
            return 1
        wiersze, bledy = parsuj_tabele(tekst, a.dyscyplina)
        for b in bledy:
            print(f"  ! {b}")
        if bledy or not wiersze:
            print("Tabela NIE została zapisana: popraw błędy (zwykle to pomyłka w jednej liczbie).")
            return 1
        print(f"Zapisano tabelę: {zapisz_tabele(con, a.liga, a.dyscyplina, _data(a.tabela), wiersze)} drużyn, stan na {_data(a.tabela)}.")
        return 0
    if a.terminarz:
        mecze, bledy = parsuj_terminarz(tekst, a.liga, a.dyscyplina, druzyny_ligi(con, a.liga) or None)
        for b in bledy:
            print(f"  ! {b}")
        if bledy:
            print("Terminarz NIE został zapisany: popraw błędy.")
            return 1
        print(f"Zapisano terminarz: {zapisz_terminarz(con, a.liga, mecze)} meczów.")
        return 0
    mecze, bledy = parsuj(tekst, a.liga, a.dyscyplina, a.minuty)
    n = baza.zapisz_mecze(con, mecze)
    print(f"Zapisano meczów: {n}. Pominięto wierszy: {len(bledy)}.")
    for b in bledy:
        print(f"  ! {b}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
