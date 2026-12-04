"""Pomiar czynników na resztach modelu: czy czynnik tłumaczy to, czego model sam nie widzi.

Reszta = wynik prawdziwy minus prognoza (z testu kroczącego, więc bez podglądania przyszłości).
Czynnik „broni się", gdy jego wpływ na różnicę lub sumę jest wyraźnie różny od zera (|t| >= 2,5).
Pozostałe zostają w aplikacji jako informacja i nie zmieniają procentów.

Uruchomienie:  python -m sprawdzenie.czynniki      (po teście kroczącym)
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

import numpy as np
import pandas as pd

from dane import baza
from model import online
from model.braki import Sklady
from model.podroze import MIASTA, odleglosc_km
from sprawdzenie.dane_testowe import wczytaj

PROG_T = 2.5
WYSOKOSC = {"NBA": {"DEN", "UTAH"}, "NHL": {"COL", "UTA"}}
PILKA = "piłka (wszystkie ligi)"


PUSTA_POGODA = {"temp": np.nan, "opad": np.nan, "wiatr": np.nan, "opad_przed": np.nan}


def pogoda_z_bazy() -> dict:
    """Pogoda w czasie meczu z archiwum (zrodla/pogoda.py). Pogoda nie zależy od wyniku, więc nie ma tu podglądania."""
    try:
        wiersze = baza.polacz().execute("SELECT mecz_id, temperatura, opad, wiatr, opad_przed FROM pogoda "
                                        "WHERE rodzaj='archiwum'").fetchall()
    except Exception:         # baza bez pobranej pogody
        return {}
    return {r[0]: {"temp": r[1], "opad": r[2], "wiatr": r[3], "opad_przed": np.nan if r[4] is None else r[4]}
            for r in wiersze}


def _dni(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def cechy_terminarza(liga: str, mecze_testu: pd.DataFrame) -> pd.DataFrame:
    """Dla każdego meczu: odpoczynek, zagęszczenie, wyjazdy, poprzednie spotkanie, forma z reszt.

    Każda cecha powstaje wyłącznie z meczów wcześniejszych niż dany mecz.
    """
    wszystkie = wczytaj(liga, tylko_zasadniczy=False)
    reszta_meczu = {r.id: (r.real_g - r.real_a) - (r.prog_g - r.prog_a) for r in mecze_testu.itertuples()}
    historia = defaultdict(list)      # drużyna -> [(data, czy_dom, reszta z perspektywy drużyny, strzały netto)]
    pary = {}                         # (sezon, para drużyn) -> (gospodarz, reszta)
    sklady = online.sklady_meczow(baza.polacz(), liga) if len(wszystkie) and wszystkie["dyscyplina"].iloc[0] == "koszykowka" else {}
    rotacje = Sklady(miara="punkty")
    reszta_sumy = {r.id: (r.real_g + r.real_a) - (r.prog_g + r.prog_a) for r in mecze_testu.itertuples()}
    miasta = MIASTA.get(liga, {})
    gdzie = {}                        # drużyna -> [(data, miasto ostatniego meczu albo None)]
    sedziowie = defaultdict(list)     # sędzia -> niespodzianki sumy goli w jego dotychczasowych meczach
    pogoda = pogoda_z_bazy()          # mecz -> pogoda z archiwum (tylko piłka, pięć lig z ESPN)
    wiersze = []
    for w in wszystkie.itertuples():
        c = {"id": w.id, **pogoda.get(w.id, PUSTA_POGODA)}
        # podróże (NBA, NHL): skąd drużyna przyjeżdża i ile stref czasowych dzieli ją od własnego miasta
        tu = miasta.get(w.gospodarz) if not w.neutralny else None
        for strona, dr in (("g", w.gospodarz), ("a", w.gosc)):
            trasa = gdzie.setdefault(dr, [])
            poprz = trasa[-1][1] if trasa and _dni(trasa[-1][0], w.data) <= 4 else None
            c[f"km_{strona}"] = odleglosc_km(poprz, tu) / 1000.0 if poprz and tu else np.nan
            km7, skad, znane = 0.0, None, bool(tu) and bool(trasa)
            for dzien, m_ in trasa[-6:] + [(w.data, tu)]:
                if _dni(dzien, w.data) > 7:
                    skad = m_
                    continue
                if m_ is None or skad is None:
                    znane = znane and (skad is None and m_ is not None)
                else:
                    km7 += odleglosc_km(skad, m_) / 1000.0
                skad = m_
            c[f"km7_{strona}"] = km7 if znane else np.nan
            dom = miasta.get(dr)
            c[f"strefy_{strona}"] = float(tu[2] - dom[2]) if tu and dom else np.nan     # plus = mecz na wschód od domu
            trasa.append((w.data, tu))
        sedzia = w.staty_d.get("sedzia")
        hist = sedziowie[sedzia] if sedzia else []
        c["sedzia_suma"] = float(np.mean(hist)) if len(hist) >= 15 else np.nan
        if sedzia and w.id in reszta_sumy:
            hist.append(reszta_sumy[w.id])
        for strona, dr in (("g", w.gospodarz), ("a", w.gosc)):
            h = historia[dr]
            c[f"odp_{strona}"] = min(_dni(h[-1][0], w.data), 7) if h else np.nan
            c[f"b2b_{strona}"] = float(bool(h) and _dni(h[-1][0], w.data) == 1)
            c[f"w4dni_{strona}"] = float(sum(1 for x in h[-4:] if _dni(x[0], w.data) <= 3))
            c[f"w7dni_{strona}"] = float(sum(1 for x in h[-7:] if _dni(x[0], w.data) <= 6))
            seria = 0
            for x in reversed(h):
                if x[1]:
                    break
                seria += 1
            c[f"seria_wyj_{strona}"] = float(seria)
            ost = [x[2] for x in h[-5:] if x[2] is not None]
            c[f"forma5_{strona}"] = float(np.mean(ost)) if len(ost) >= 3 else np.nan
            strz = [x[3] for x in h[-10:] if x[3] is not None]
            c[f"strzaly10_{strona}"] = float(np.mean(strz)) if len(strz) >= 5 else np.nan
        klucz = (w.sezon,) + tuple(sorted((w.gospodarz, w.gosc)))
        if klucz in pary:   # reszta poprzedniego spotkania z perspektywy dzisiejszego gospodarza
            poprz_gosp, poprz = pary[klucz]
            c["h2h"] = poprz if poprz_gosp == w.gospodarz else -poprz
        else:
            c["h2h"] = np.nan
        s = sklady.get(w.id)      # braki: kto z rotacji nie zagrał, względem tego, co model już zna (model/braki.py)
        c["braki_r"] = np.nan
        if s:
            dg = rotacje.wartosc(w.gospodarz, w.sezon, graja=set(s["g"]))
            da = rotacje.wartosc(w.gosc, w.sezon, graja=set(s["a"]))
            if dg is not None and da is not None:
                c["braki_r"] = dg - da
            rotacje.dodaj(w.gospodarz, w.sezon, s["g"])
            rotacje.dodaj(w.gosc, w.sezon, s["a"])
        wiersze.append(c)
        r = reszta_meczu.get(w.id)
        s = w.staty_d
        netto = None
        for k in ("celne", "strzaly"):
            if s.get(f"{k}_g") is not None and s.get(f"{k}_a") is not None:
                netto = s[f"{k}_g"] - s[f"{k}_a"]
                break
        historia[w.gospodarz].append((w.data, True, r, netto))
        historia[w.gosc].append((w.data, False, -r if r is not None else None, -netto if netto is not None else None))
        if r is not None:
            pary[klucz] = (w.gospodarz, r)
    return pd.DataFrame(wiersze)


def z_cechami(m: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([m[m["liga"] == liga].merge(cechy_terminarza(liga, m[m["liga"] == liga]), on="id", how="left")
                      for liga in sorted(m["liga"].unique())], ignore_index=True)


def _srednia(x: np.ndarray) -> tuple[float, float, int]:
    x = x[~np.isnan(x)]
    if len(x) < 30:
        return np.nan, np.nan, len(x)
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x))), len(x)


def _nachylenie(x: np.ndarray, y: np.ndarray) -> tuple[float, float, int]:
    ok = ~np.isnan(x) & ~np.isnan(y)
    x, y = x[ok], y[ok]
    if len(x) < 50 or x.std() == 0:
        return np.nan, np.nan, len(x)
    xc = x - x.mean()
    b = float((xc * y).sum() / (xc ** 2).sum())
    reszty = y - y.mean() - b * xc
    return b, float(np.sqrt((reszty ** 2).sum() / (len(x) - 2) / (xc ** 2).sum())), len(x)


def zmierz(m: pd.DataFrame) -> list[dict]:
    """`m`: mecze jednej dyscypliny z cechami terminarza."""
    if m.empty:
        return []
    dysc = m["dyscyplina"].iloc[0]
    rr = ((m["real_g"] - m["real_a"]) - (m["prog_g"] - m["prog_a"])).to_numpy(dtype=float)
    rs = ((m["real_g"] + m["real_a"]) - (m["prog_g"] + m["prog_a"])).to_numpy(dtype=float)
    wyniki = []

    def grupa(nazwa, maska, opis="średnia reszta w meczach z czynnikiem"):
        maska = np.asarray(maska, dtype=bool)
        wyniki.append(dict(czynnik=nazwa, jak=opis, roznica=_srednia(rr[maska]), suma=_srednia(rs[maska])))

    def liniowy(nazwa, x, opis, skala=1.0):
        x = np.asarray(x, dtype=float) / skala
        wyniki.append(dict(czynnik=nazwa, jak=opis, roznica=_nachylenie(x, rr), suma=_nachylenie(x, rs)))

    if dysc in ("koszykowka", "hokej"):
        grupa("Gospodarz dzień po dniu, gość wypoczęty", (m.b2b_g == 1) & (m.b2b_a == 0))
        grupa("Gość dzień po dniu, gospodarz wypoczęty", (m.b2b_a == 1) & (m.b2b_g == 0))
        grupa("Obie drużyny dzień po dniu", (m.b2b_a == 1) & (m.b2b_g == 1))
        liniowy("Różnica dni odpoczynku (gospodarz minus gość)", m.odp_g - m.odp_a, "na 1 dzień różnicy")
        liniowy("Różnica liczby meczów w 4 dni", m.w4dni_g - m.w4dni_a, "na 1 mecz różnicy")
        liniowy("Różnica liczby meczów w 7 dni", m.w7dni_g - m.w7dni_a, "na 1 mecz różnicy")
        grupa("Gość: 3. lub dalszy mecz wyjazdu z rzędu", m.seria_wyj_a >= 2)
        grupa("Gospodarz: pierwszy mecz u siebie po 4+ wyjazdach", m.seria_wyj_g >= 4)
        grupa("Wysokość (mecz w Denver / Utah)",
              [g in WYSOKOSC.get(liga, set()) for g, liga in zip(m.gospodarz, m.liga)])
        if m.km_a.notna().any():
            liniowy("Podróż na mecz: gość minus gospodarz (od poprzedniego meczu, do 4 dni wstecz)", m.km_a - m.km_g,
                    "na 1000 km różnicy")
            liniowy("Kilometry z ostatnich 7 dni: gość minus gospodarz", m.km7_a - m.km7_g, "na 1000 km różnicy")
            grupa("Gość gra 2+ strefy czasowe na wschód od swojego miasta", m.strefy_a >= 2)
            grupa("Gość gra 2+ strefy czasowe na zachód od swojego miasta", m.strefy_a <= -2)
            grupa("Gość po podróży ponad 1500 km i dzień po dniu", (m.km_a > 1.5) & (m.b2b_a == 1))
    else:
        liniowy("Różnica dni odpoczynku (tylko mecze ligowe)", m.odp_g - m.odp_a, "na 1 dzień różnicy")
        grupa("Gospodarz grał 3 dni temu lub mniej, gość nie", (m.odp_g <= 3) & (m.odp_a > 3))
        if m.sedzia_suma.notna().any():
            liniowy("Sędzia: średnia niespodzianka sumy goli w jego wcześniejszych meczach (tylko Premier League)",
                    m.sedzia_suma, "na 1 gol średniej z co najmniej 15 meczów sędziego")
        if m.temp.notna().any():
            gdzie_ = "(ligi z ESPN, bez Ekstraklasy; pogoda miasta w godzinie meczu i 2 następnych)"
            grupa(f"Pogoda: deszcz w czasie meczu, 1 mm lub więcej {gdzie_}", m.opad >= 1.0)
            grupa("Pogoda: ulewa w czasie meczu, 5 mm lub więcej", m.opad >= 5.0)
            grupa("Pogoda: mokro przed meczem (3 mm lub więcej w 6 godzin przed)", m.opad_przed >= 3.0)
            liniowy("Pogoda: wiatr", m.wiatr, "na 10 km/h średniego wiatru", skala=10.0)
            grupa("Pogoda: mocny wiatr (średnio 30 km/h lub więcej)", m.wiatr >= 30.0)
            liniowy("Pogoda: temperatura", m.temp, "na 10 stopni", skala=10.0)
            grupa("Pogoda: zimno (3 stopnie lub mniej)", m.temp <= 3.0)
            grupa("Pogoda: upał (27 stopni lub więcej)", m.temp >= 27.0)
    if dysc == "koszykowka" and m.braki_r.notna().any():
        liniowy("Braki zawodników rotacji (gospodarz minus gość)", m.braki_r,
                "na 1 pkt średniej zdobyczy zawodników, którzy grają ponad to, co model już zna")
    liniowy("Mecz bezpośredni z tego sezonu", m.h2h, "na 1 pkt/gol niespodzianki w poprzednim meczu")
    liniowy("Forma z 5 meczów ponad to, co widzi model", m.forma5_g - m.forma5_a,
            "na 1 pkt/gol średniej niespodzianki")
    if m.strzaly10_g.notna().any():
        liniowy("Przewaga strzałów z 10 meczów (w piłce: celnych)", m.strzaly10_g - m.strzaly10_a,
                "na 1 strzał różnicy na mecz")
    # atut własnego obiektu: czy drużyny z dodatnią resztą u siebie w jednym sezonie mają ją w następnym
    sr = m.assign(rr=rr).groupby(["liga", "gospodarz", "sezon"])["rr"].agg(["mean", "size"])
    sr = sr[sr["size"] >= 8]["mean"].unstack("sezon")
    x, y = [], []
    for s1, s2 in zip(sr.columns, sr.columns[1:]):
        ok = sr[s1].notna() & sr[s2].notna()
        x += list(sr.loc[ok, s1])
        y += list(sr.loc[ok, s2])
    if len(x) >= 10:
        r = float(np.corrcoef(x, y)[0, 1])
        wyniki.append(dict(czynnik="Atut własnego obiektu osobno dla drużyny",
                           jak="korelacja sezon do sezonu (0 = brak powtarzalności); liczba = pary sezonów drużyn",
                           roznica=(r, float(np.sqrt((1 - r ** 2) / (len(x) - 2))), len(x)),
                           suma=(np.nan, np.nan, len(x))))
    return wyniki


def _kom(w) -> str:
    b, se, n = w
    if np.isnan(b):
        return "za mało danych"
    return f"{b:+.2f} ± {se:.2f}".replace(".", ",")


def _t(w) -> float:
    b, se, _ = w
    return abs(b / se) if se and not np.isnan(b) and se > 0 else 0.0


def tabela(m: pd.DataFrame) -> str:
    wiersze = ["| Dyscyplina | Czynnik | Miara | Wpływ na różnicę (gosp.) | Wpływ na sumę | Meczów | Werdykt |",
               "|---|---|---|---|---|---|---|"]
    # piłka: wszystkie ligi razem (ten sam sport, więcej meczów); pozostałe ligi osobno
    m = m.assign(grupa=[PILKA if d == "pilka" else l for d, l in zip(m["dyscyplina"], m["liga"])])
    for grupa in sorted(m["grupa"].unique()):
        md = z_cechami(m[m["grupa"] == grupa])
        for w in zmierz(md):
            werdykt = "BRONI SIĘ" if max(_t(w["roznica"]), _t(w["suma"])) >= PROG_T else "tylko informacja"
            wiersze.append(f"| {grupa} | {w['czynnik']} | {w['jak']} | {_kom(w['roznica'])} "
                           f"| {_kom(w['suma'])} | {w['roznica'][2]} | {werdykt} |")
    return "\n".join(wiersze)


def wliczone() -> str:
    """Które czynniki już zmieniają procenty (z config.toml). Dla nich tabela pokazuje to, co zostało."""
    nazwy = {"b2b": "mecz dzień po dniu", "forma": "forma z 5 meczów", "braki": "braki zawodników rotacji"}
    cfg = baza.konfiguracja()
    ligi = [(PILKA, "pilka", "")] + [(r[0], r[1], r[0]) for r in baza.polacz().execute(
        "SELECT DISTINCT liga, dyscyplina FROM mecze WHERE dyscyplina != 'pilka' ORDER BY liga")]
    linie = ["Już wliczone do procentów (w tabeli widać dla nich tylko to, co zostało po wliczeniu, "
             "więc wynik bliski zera jest poprawny):", ""]
    for etykieta, dysc, liga in ligi:
        par = baza.parametry_modelu(cfg, dysc, liga)
        co = [nazwy.get(x, x) for x in par.get("poprawki", ())]
        if par.get("waga_strzalow", 0) > 0:
            co.append(f"strzały w ocenie siły (waga {par['waga_strzalow']})".replace(".", ","))
        linie.append(f"- {etykieta}: {', '.join(co) if co else 'nic'}")
    return "\n".join(linie)


def main() -> None:
    m = pd.read_csv(baza.KATALOG / "dane" / "prognozy_mecze.csv")
    tekst = ("# Czynniki zmierzone na wynikach\n\n"
             "Wpływ w punktach / golach, z błędem standardowym. Reszta = wynik minus prognoza modelu.\n"
             f"„BRONI SIĘ\" = efekt co najmniej {PROG_T} raza większy od błędu; reszta zostaje jako informacja.\n\n"
             + wliczone() + "\n\n" + tabela(m) + "\n")
    (baza.KATALOG / "sprawdzenie" / "czynniki.md").write_text(tekst, encoding="utf-8")
    print(tekst)


if __name__ == "__main__":
    main()
