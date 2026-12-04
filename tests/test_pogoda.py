"""Pogoda: wyliczenie z danych godzinowych, miejsca z ESPN, zapis i odczyt. Bez sieci."""
from dane import baza
from zrodla import pogoda


def _godziny():
    czasy = [f"2025-03-01T{h:02d}:00" for h in range(24)]
    return {"time": czasy, "temperature_2m": [float(h) for h in range(24)], "precipitation": [0.5] * 24,
            "wind_speed_10m": [10.0] * 12 + [20.0, 30.0, 40.0] + [0.0] * 9}


def test_pogoda_meczu_to_godzina_startu_i_dwie_nastepne():
    p = pogoda.z_godzin(_godziny(), "2025-03-01T12:30Z")
    assert p["temperatura"] == 13.0                 # godziny 12, 13, 14
    assert p["opad"] == 1.5
    assert p["wiatr"] == 30.0
    assert p["opad_przed"] == 3.0                   # sześć godzin przed meczem


def test_brak_godziny_albo_danych_to_brak_pogody():
    assert pogoda.z_godzin(_godziny(), "2025-03-02T12:30Z") is None
    g = _godziny()
    g["temperature_2m"] = [None] * 24
    assert pogoda.z_godzin(g, "2025-03-01T12:30Z") is None
    assert pogoda.z_godzin(_godziny(), "2025-03-01T03:00Z")["opad_przed"] is None     # za mało godzin wstecz


def _wydarzenie(gosp, gosc, wynik, miasto, stan="STATUS_FULL_TIME"):
    return {"id": "1", "date": "2025-03-01T15:00Z", "competitions": [{
        "status": {"type": {"name": stan}}, "venue": {"fullName": "X", "address": {"city": miasto, "country": "England"}} if miasto else {},
        "competitors": [{"homeAway": "home", "score": str(wynik[0]), "team": {"displayName": gosp}},
                        {"homeAway": "away", "score": str(wynik[1]), "team": {"displayName": gosc}}]}]}


def test_miejsca_tylko_z_meczow_zakonczonych_i_z_miastem():
    j = {"events": [_wydarzenie("A", "B", (2, 1), "Ipswich"), _wydarzenie("C", "D", (0, 0), None),
                    _wydarzenie("E", "F", (0, 0), "Leeds", stan="STATUS_SCHEDULED")]}
    m = pogoda.miejsca_z_dnia(j)
    assert [(x["gospodarz"], x["miasto"], x["kraj"]) for x in m] == [("A", "Ipswich", "England")]


def test_odczyt_dla_aplikacji_i_miasto_gospodarza(tmp_path):
    con = baza.polacz(tmp_path / "t.sqlite")
    con.executescript(pogoda.SCHEMAT)
    assert pogoda.pogoda_meczu(con, "m9", "Liga", "A") is None          # nic nie pobrano: brak, a nie zera
    for nr, miasto in enumerate(["Ipswich", "Ipswich", "London"]):
        con.execute("INSERT INTO mecze (id, dyscyplina, liga, sezon, data, gospodarz, gosc, pkt_g, pkt_a, neutralny, zrodlo, pobrano) "
                    "VALUES (?, 'pilka', 'Liga', 2024, ?, 'A', 'B', 1, 0, 0, 't', 't')", (f"m{nr}", f"2025-03-0{nr + 1}"))
        con.execute("INSERT INTO miejsca_meczow VALUES (?,?,?,?,?)", (f"m{nr}", miasto, "England", "2025-03-01T15:00Z", "t"))
    con.execute("INSERT INTO miejsca VALUES ('Ipswich', 'England', 52.06, 1.16, 'Ipswich', 't')")
    con.execute("INSERT INTO pogoda VALUES ('m9', 8.0, 1.2, 14.0, NULL, 'prognoza', '2025-03-01T10:00:00Z')")
    assert pogoda.miasto_gospodarza(con, "Liga", "A")[0] == "Ipswich"
    p = pogoda.pogoda_meczu(con, "m9", "Liga", "A")
    assert (p["temperatura"], p["rodzaj"], p["miasto"], p["opad_przed"]) == (8.0, "prognoza", "Ipswich", None)
