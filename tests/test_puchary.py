"""Europejskie puchary: mecze z ESPN, łączenie z ligami krajowymi, poprawka na remisy tylko z pucharów."""
import numpy as np
import pandas as pd

from model.sila import dopasuj_poisson
from zrodla import pilka_puchary


def _mecz(nr, stan, g="Real Madrid", a="Lech Poznan", wynik=None):
    m = dict(espn_id=nr, start_utc="2026-12-09T20:00Z", stan=stan, gospodarz=g, gosc=a, neutralny=0,
             kursy=[dict(bukmacher="X", rynek="1x2", strona="1", linia=None, kurs=1.3, zrodlo="espn-pilka")])
    if wynik:
        m["wynik"] = wynik
    return m


def test_mecze_dnia_wynik_po_90_minutach_a_dogrywka_pominieta():
    lista = [_mecz("1", "STATUS_FULL_TIME", wynik=(3, 1)), _mecz("2", "STATUS_FINAL_AET", wynik=(2, 1)),
             _mecz("3", "STATUS_FINAL_PEN", wynik=(1, 1)), _mecz("4", "STATUS_SCHEDULED"), _mecz("5", "STATUS_POSTPONED")]
    rozegrane, plan, kursy, dogrywki = pilka_puchary.mecze_dnia(lista, "Liga Mistrzów", "2026-12-09")
    assert [(m["id"], m["reg_g"], m["reg_a"], m["sezon"], m["liga"], m["zakonczenie"]) for m in rozegrane] == \
        [("espn-puchar:1", 3, 1, 2026, "Liga Mistrzów", "REG")]
    assert dogrywki == 2 and [m["id"] for m in plan] == ["espn-puchar:4"]
    assert kursy == [dict(bukmacher="X", rynek="1x2", strona="1", linia=None, kurs=1.3, zrodlo="espn-puchar", mecz_id="espn-puchar:4")]
    assert pilka_puchary._sezon("2027-03-10") == 2026 and pilka_puchary._sezon("2026-09-15") == 2026


def test_poprawka_na_remisy_tylko_ze_wskazanych_meczow():
    rng = np.random.default_rng(3)
    wiersze = []
    for k in range(600):
        g, a = rng.choice(8, 2, replace=False)
        puchar = k % 3 == 0
        gg, ga = rng.poisson(1.5), rng.poisson(1.2)
        if not puchar and gg != ga and rng.random() < 0.35:     # w „lidze” dużo remisów, w „pucharze” tyle, ile daje Poisson
            ga = gg
        wiersze.append(dict(id=str(k), data=f"2026-{1 + k // 60:02d}-{1 + k % 28:02d}", gospodarz=f"D{g}", gosc=f"D{a}",
                            reg_g=gg, reg_a=ga, pkt_g=gg, pkt_a=ga, zakonczenie="REG", puchar=puchar))
    m = pd.DataFrame(wiersze)
    wszystkie = dopasuj_poisson(m, "2027-01-01", 300, 8.0)
    z_pucharu = dopasuj_poisson(m, "2027-01-01", 300, 8.0, remisy_z="puchar")
    assert wszystkie.mnoznik_remisow > 1.3 and z_pucharu.mnoznik_remisow < wszystkie.mnoznik_remisow - 0.2
    assert np.allclose(wszystkie.atak, z_pucharu.atak)       # siła drużyn ta sama, zmienia się tylko poprawka na remisy


def test_archiwum_pucharow_zostawia_mecz_po_dogrywce_i_wybiera_dni():
    from datetime import date
    from zrodla import archiwum
    j = {"events": [{"id": str(n), "date": "2016-05-28T18:45Z", "competitions": [{"status": {"type": {"name": stan}}, "competitors": [
        {"homeAway": "home", "score": g, "team": {"displayName": "Real Madrid"}},
        {"homeAway": "away", "score": a, "team": {"displayName": "Atlético Madrid"}}]}]}
        for n, (stan, g, a) in enumerate([("STATUS_FINAL_PEN", "1", "1"), ("STATUS_FULL_TIME", "2", "0"), ("STATUS_POSTPONED", "0", "0")])]}
    m = archiwum._mecze_pucharu(j, "2016-05-28", "Liga Mistrzów")
    assert sorted((x["zakonczenie"], x["pkt_g"], x["pkt_a"], x["sezon"]) for x in m) == [("REG", 2, 0, 2015), ("SO", 1, 1, 2015)]
    assert archiwum._dzien_pucharowy(date(2016, 5, 28)) and archiwum._dzien_pucharowy(date(2020, 8, 23))     # finały
    assert archiwum._dzien_pucharowy(date(2018, 10, 23)) and not archiwum._dzien_pucharowy(date(2018, 10, 27))
    assert not archiwum._dzien_pucharowy(date(2018, 7, 24))                                                 # eliminacje pomijamy
