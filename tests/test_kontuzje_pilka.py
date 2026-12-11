"""Braki w piłce: czytanie strony, dopasowanie nazw drużyn, drużyna spoza pobranej listy."""
from dane import baza, reczne
from zrodla import kontuzje_pilka as k


def _wiersz(rodzaj, zawodnik, poz, mecze, gole, uraz, powrot):
    return (f'<div class="inj-row"> <div class="inj-container"> <span class="inj-type {rodzaj}"></span> '
            f'<span class="inj-player">{zawodnik}</span> <span class="inj-position h-sm">{poz}</span> '
            f'<span class="inj-game h-sm">{mecze}</span> <span class="inj-goals h-sm">{gole}</span> '
            f'<span class="inj-assist h-sm">-</span> <span class="inj-info">{uraz}</span> '
            f'<span class="inj-return h-sm">{powrot}</span> </div> <div class="injury-hidden-content">'
            f'<span class="inj-position d-inline-sm">Position: X</span></div> </div>')


NAGLOWEK = ('<div class="inj-container inj-titles"> <span class="inj-type">Type</span> <span class="inj-player">Name</span> '
            '<span class="inj-info">Info</span> <span class="inj-return h-sm">Expected Return</span> </div>')
STRONA = ('<h2>Liga</h2><h3 class="injuries-title" id="arsenal"><a href="/news/arsenal/">Arsenal</a></h3>' + NAGLOWEK
          + _wiersz("injury-plus", "Bukayo Saka", "F", 7, 3, "Thigh", "2026-12-20")
          + _wiersz("injury-questionmark", "Jan O&#039;Brien", "D", "-", "-", "Dziwny uraz", "-")
          + _wiersz("redcard", "Ktoś Trzeci", "M", 12, 1, "Red card (direct)", "2026-12-13")
          + '<h3 class="injuries-title" id="nottingham-forest"><a href="/x/">Nott’m Forest</a></h3>' + NAGLOWEK)


def test_parsuj_strone():
    d = k.parsuj(STRONA)
    assert list(d) == ["Arsenal", "Nott’m Forest"] and d["Nott’m Forest"] == []
    assert d["Arsenal"][0] == dict(zawodnik="Bukayo Saka", pozycja="NAP", status="Out", uraz="udo", powrot="2026-12-20",
                                   opis="w tych rozgrywkach: mecze 7, gole 3")
    assert (d["Arsenal"][1]["zawodnik"], d["Arsenal"][1]["status"], d["Arsenal"][1]["uraz"], d["Arsenal"][1]["powrot"]) == \
        ("Jan O'Brien", "Day-To-Day", "Dziwny uraz", None)
    assert (d["Arsenal"][2]["status"], d["Arsenal"][2]["uraz"]) == ("Suspension", "zawieszenie za czerwoną kartkę")


def test_dopasowanie_nazw_druzyn():
    nasze = ["Man City", "Man United", "Nott'm Forest", "Ath Madrid", "Ein Frankfurt", "Sociedad", "Paris SG", "Wolves", "Santander"]
    s = k.dopasuj(["Manchester City", "Manchester United", "Nott’m Forest", "Frankfurt", "Real Sociedad", "PSG", "Racing Club", "Zupełnie Inna"],
                  nasze, {"PSG": ["Paris Saint-Germain", "Paris SG"], "Racing Club": "Santander"})
    assert s == {"Manchester City": "Man City", "Manchester United": "Man United", "Nott’m Forest": "Nott'm Forest",
                 "Frankfurt": "Ein Frankfurt", "Real Sociedad": "Sociedad", "PSG": "Paris SG", "Racing Club": "Santander"}
    # dwie równie dobre pary: żadna, zamiast zgadywania
    assert k.dopasuj(["Sporting"], ["Sporting Gijon", "Sporting Braga"]) == {}


def test_druzyna_spoza_listy_nie_udaje_zdrowej(tmp_path):
    con = baza.polacz(tmp_path / "b.sqlite")
    con.execute("INSERT INTO braki VALUES ('L','2026-12-11','A','A|Jan','Jan','NAP','Out','udo',NULL,'opis',NULL,'sportsgambler','t')")
    con.executemany("INSERT INTO braki_pokrycie VALUES ('L','2026-12-11',?)", [("A",), ("B",)])
    lista, dzien = reczne.braki_druzyny(con, "L", "A")
    assert dzien == "2026-12-11" and lista[0]["status"] == "nie gra" and lista[0]["opis"] == "opis"
    assert reczne.braki_druzyny(con, "L", "B") == ([], "2026-12-11")      # była na liście, nikt nie zgłoszony
    assert reczne.braki_druzyny(con, "L", "C") == ([], None)              # nie było jej na liście
