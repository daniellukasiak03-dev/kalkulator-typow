"""Etap 2: terminarz, kursy, braki, Euroliga, własne ligi, ręczne poprawki. Bez internetu."""
import pytest

from dane import baza, reczne
from zrodla import euroliga, kontuzje_espn, nba_espn, nhl, pilka_csv, pilka_espn, wlasne


@pytest.fixture
def con(tmp_path):
    return baza.polacz(tmp_path / "test.sqlite")


def test_nhl_terminarz_pomija_przelozone_i_rozegrane():
    def mecz(i, stan, plan="OK"):
        return {"id": i, "season": 20262027, "gameType": 2, "gameState": stan, "gameScheduleState": plan,
                "startTimeUTC": "2026-12-05T00:00:00Z", "homeTeam": {"abbrev": "NYI"}, "awayTeam": {"abbrev": "SJS"}}
    j = {"gameWeek": [{"date": "2026-12-04", "games": [mecz(1, "FUT"), mecz(2, "OFF"), mecz(3, "FUT", "PPD")]},
                      {"date": "2026-12-03", "games": [mecz(4, "FUT")]}]}
    m = nhl.parsuj_terminarz(j, "2026-12-04")
    assert [x["id"] for x in m] == ["nhl:1"]
    assert (m[0]["gospodarz"], m[0]["gosc"], m[0]["sezon"]) == ("NYI", "SJS", 2026)


def test_kurs_amerykanski_na_dziesietny():
    assert nba_espn.kurs_dziesietny("+124") == 2.24
    assert nba_espn.kurs_dziesietny("-148") == pytest.approx(1.676, abs=0.001)
    assert nba_espn.kurs_dziesietny("EVEN") == 2.0
    assert nba_espn.kurs_dziesietny(None) is None and nba_espn.kurs_dziesietny("brak") is None


def test_nba_terminarz_i_kursy():
    kurs = lambda x: {"close": {"odds": x}}
    j = {"events": [{"id": "77", "date": "2026-12-06T00:30Z", "season": {"year": 2027, "type": 2}, "competitions": [{
        "status": {"type": {"name": "STATUS_SCHEDULED"}},
        "competitors": [{"homeAway": "home", "team": {"id": "8", "abbreviation": "DET"}},
                        {"homeAway": "away", "team": {"id": "2", "abbreviation": "BOS"}}],
        "odds": [None, {"provider": {"name": "DraftKings"}, "overUnder": 207.5,
                        "moneyline": {"home": kurs("+124"), "away": kurs("-148")},
                        "pointSpread": {"home": {"close": {"line": "+2.5", "odds": "-110"}},
                                        "away": {"close": {"line": "-2.5", "odds": "-110"}}},
                        "total": {"over": kurs("-110"), "under": kurs("-110")}}]}]}]}
    mecze, kursy = nba_espn.parsuj_terminarz(j, "2026-12-05")
    assert mecze[0]["id"] == "espn-nba:77" and mecze[0]["sezon"] == 2026
    k = {(x["rynek"], x["strona"]): x for x in kursy}
    assert len(kursy) == 6
    assert k[("zwyciezca", "1")]["kurs"] == 2.24
    assert (k[("handicap", "1")]["linia"], k[("handicap", "2")]["linia"]) == (2.5, -2.5)
    assert k[("suma", "powyzej")]["linia"] == 207.5


def test_pilka_terminarz_z_pliku():
    csv = ("Div,Date,Time,HomeTeam,AwayTeam,AvgH,AvgD,AvgA,Avg>2.5,Avg<2.5,AHh,AvgAHH,AvgAHA\n"
           "E0,05/12/2026,12:30,Chelsea,Liverpool,3.2,3.6,2.1,1.6,2.3,0.5,1.8,2.05\n"
           "E2,05/12/2026,15:00,Inna,Liga,2,3,4,,,,,\n").encode()
    mecze, kursy = pilka_csv.parsuj_terminarz(csv, {"E0": ("E0", "Premier League")})
    assert [m["id"] for m in mecze] == ["fd:E0:2026-12-05:Chelsea:Liverpool"]
    assert len(kursy) == 7 and {k["bukmacher"] for k in kursy} == {"średnia rynku"}


def test_nazwy_espn_tylko_z_jednoznacznych_dopasowan():
    def e(d, g, a, wg, wa):
        return d, {"gospodarz": g, "gosc": a, "wynik": (wg, wa)}
    espn = [e("2026-11-01", "Manchester United", "Leeds United", 2, 1),
            e("2026-11-08", "Leeds United", "Manchester United", 0, 3),
            e("2026-11-01", "AFC Bournemouth", "Hull City", 1, 1),      # dwa mecze 1:1 tego dnia: niejednoznaczne
            e("2026-11-01", "Fulham FC", "Brentford FC", 1, 1),
            e("2026-11-08", "Hull City", "Manchester United", 4, 0)]
    nasze = [("2026-11-01", "Man United", "Leeds", 2, 1), ("2026-11-08", "Leeds", "Man United", 0, 3),
             ("2026-11-01", "Bournemouth", "Hull", 1, 1), ("2026-11-01", "Fulham", "Brentford", 1, 1),
             ("2026-11-08", "Hull", "Man United", 4, 0)]
    s = pilka_espn.dopasuj_nazwy(espn, nasze)
    assert s["Manchester United"] == "Man United" and s["Leeds United"] == "Leeds"
    assert s["Hull City"] == "Hull"                       # przez rozpoznanego rywala
    assert "Fulham FC" not in s and "AFC Bournemouth" not in s      # nie zgadujemy


def test_kontuzje_espn():
    j = {"injuries": [{"injuries": [
        {"status": "Out", "date": "2026-11-17T21:16Z", "shortComment": "operacja",
         "details": {"type": "Toe", "returnDate": "2027-03-17"},
         "athlete": {"displayName": "Asa Newell", "position": {"abbreviation": "F"}, "team": {"abbreviation": "TB"},
                     "links": [{"href": "https://www.espn.com/nba/player/_/id/4873201/asa-newell"}]}},
        {"status": "Out", "athlete": {"displayName": "Bez Drużyny"}}]}]}
    w = kontuzje_espn.parsuj(j, "NHL", "2026-12-04")
    assert len(w) == 1
    assert (w[0]["druzyna"], w[0]["zawodnik_id"], w[0]["uraz"], w[0]["powrot"]) == ("TBL", "4873201", "Toe", "2027-03-17")


def _mecz_el(kod, played, kw_g, kw_a, dog=None, faza="RS", data="2026-10-01T20:00:00"):
    def strona(klub, kw, d):
        return {"club": {"code": klub}, "score": sum(kw) + sum(d or []),
                "partials": {**{f"partials{i + 1}": v for i, v in enumerate(kw)},
                             "extraPeriods": {str(i + 1): v for i, v in enumerate(d or [])}}}
    return {"identifier": kod, "season": {"year": 2026}, "phaseType": {"code": faza}, "played": played,
            "date": data, "localDate": data, "utcDate": data + "Z",
            "local": strona("OLY", kw_g, dog and dog[0]), "road": strona("MAD", kw_a, dog and dog[1])}


def test_euroliga_wyniki_dogrywka_i_terminarz():
    j = {"data": [_mecz_el("E2026_1", True, [20, 22, 20, 18], [26, 18, 21, 20]),
                  _mecz_el("E2026_2", True, [20, 20, 20, 20], [20, 20, 20, 20], dog=([10], [8])),
                  _mecz_el("E2026_3", True, [20, 20, 20, 20], [20, 20, 20, 20]),          # remis bez dogrywki: odrzucony
                  _mecz_el("E2026_4", False, [0] * 4, [0] * 4, data="2026-12-10T20:00:00"),
                  _mecz_el("E2026_5", False, [0] * 4, [0] * 4, data="2026-11-01T20:00:00")]}   # zaległy: nie w terminarzu
    rozegrane, przyszle = euroliga.parsuj_sezon(j, "2026-12-04")
    assert [m["id"] for m in rozegrane] == ["el:E2026_1", "el:E2026_2"]
    ot = rozegrane[1]
    assert (ot["pkt_g"], ot["reg_g"], ot["zakonczenie"], ot["staty"]) == (90, 80, "OT", {"dogrywki": 1, "minuty": 40})
    assert [m["id"] for m in przyszle] == ["el:E2026_4"]


def test_euroliga_statystyki_musza_zgadzac_sie_z_wynikiem():
    def druzyna(pkt):
        return {"total": {"points": float(pkt), "fieldGoalsMadeTotal": 32.0, "fieldGoalsAttemptedTotal": 70.0,
                          "fieldGoalsMade3": 12.0, "fieldGoalsAttempted3": 28.0, "freeThrowsMade": 9.0,
                          "freeThrowsAttempted": 12.0, "offensiveRebounds": 15.0, "defensiveRebounds": 19.0,
                          "turnovers": 14.0, "foulsCommited": 21.0},
                "players": [{"player": {"person": {"code": "P1", "name": "X, Y"}},
                             "stats": {"timePlayed": 1200.0, "points": 10.0, "startFive": True}},
                            {"player": {"person": {"code": "P2", "name": "Z"}}, "stats": {"timePlayed": 0.0}}]}
    staty, zawodnicy = euroliga.parsuj_statystyki({"local": druzyna(85), "road": druzyna(99)}, 85, 99)
    assert (staty["fga_g"], staty["fgm_a"], staty["t3m_g"], len(staty)) == (70, 32, 12, 20)
    assert [(z["strona"], z["MIN"]) for z in zawodnicy] == [("g", 20.0), ("a", 20.0)]
    with pytest.raises(ValueError):
        euroliga.parsuj_statystyki({"local": druzyna(85), "road": druzyna(99)}, 86, 99)


def test_minuty_euroligi_w_tempie():
    from model.sila import posiadania
    st = {f"{k}_{s}": v for s in "ga" for k, v in (("fga", 70), ("fta", 20), ("oreb", 10), ("straty", 12))}
    p, t48 = posiadania(st, 1)
    p40, t40 = posiadania({**st, "minuty": 40}, 1)
    assert p == p40 and t48 == pytest.approx(p * 48 / 53) and t40 == pytest.approx(p * 40 / 45)


def test_wlasna_liga_z_tekstu():
    tekst = ("data;gospodarz;gosc;wynik;polowa\n2026-11-28;Legia II;Unia;2:1;1:0\n28.11.2026;Unia;Polonia;0-0;\n"
             "zla data;A;B;1:0;\n2026-11-29;A;A;1:0;\n")
    mecze, bledy = wlasne.parsuj(tekst, "III liga", "pilka")
    assert len(mecze) == 2 and len(bledy) == 2 and bledy[0].startswith("wiersz 4")
    assert mecze[0]["okresy_g"] == [1, 1] and mecze[1]["data"] == "2026-11-28"
    hokej, bledy = wlasne.parsuj("data,gospodarz,gosc,wynik,zakonczenie\n2026-11-28,A,B,3:2,SO\n2026-11-28,C,D,2:2,\n",
                                 "PHL", "hokej")
    assert (hokej[0]["reg_g"], hokej[0]["reg_a"], hokej[0]["pkt_g"]) == (2, 2, 3) and len(bledy) == 1


def test_terminarz_zastepowany_i_kursy_bez_powtorek(con):
    m = dict(id="x:1", dyscyplina="hokej", liga="NHL", sezon=2026, data="2026-12-05", gospodarz="A", gosc="B", zrodlo="t")
    assert baza.zapisz_terminarz(con, "NHL", [m, dict(m, id="x:2", data="2026-12-06")], "2026-12-04") == 2
    baza.zapisz_terminarz(con, "NHL", [m], "2026-12-04")       # mecz x:2 przełożony: znika
    assert [r[0] for r in con.execute("SELECT id FROM terminarz")] == ["x:1"]
    k = dict(mecz_id="x:1", bukmacher="B", rynek="suma", strona="powyzej", linia=5.5, kurs=1.9, zrodlo="t")
    assert baza.zapisz_kursy(con, [k]) == 1 and baza.zapisz_kursy(con, [k]) == 0
    assert baza.zapisz_kursy(con, [dict(k, kurs=1.85)]) == 1


def test_reczna_poprawka_wygrywa(con):
    con.execute("INSERT INTO braki VALUES ('NBA','2026-12-04','BOS','1','Jan Kowalski','G','Out','Knee',NULL,NULL,NULL,'t','t')")
    con.execute("INSERT INTO braki VALUES ('NBA','2026-12-04','BOS','2','Adam Nowak','F','Day-To-Day',NULL,NULL,NULL,NULL,'t','t')")
    con.commit()
    lista, dzien = reczne.braki_druzyny(con, "NBA", "BOS")
    assert dzien == "2026-12-04" and {b["zawodnik"]: b["status"] for b in lista} == {"Jan Kowalski": "nie gra", "Adam Nowak": "niepewny"}
    reczne.ustaw(con, "brak", "NBA|BOS|Jan Kowalski", {"status": "gra"})          # wiem, że jednak zagra
    reczne.ustaw(con, "brak", "NBA|BOS|Piotr Nowy", {"status": "nie gra"})        # źródło go nie podaje
    lista, _ = reczne.braki_druzyny(con, "NBA", "BOS")
    assert {b["zawodnik"]: (b["status"], b["reczne"]) for b in lista} == {
        "Adam Nowak": ("niepewny", False), "Piotr Nowy": ("nie gra", True)}
    assert reczne.braki_druzyny(con, "NHL", "TOR") == ([], None)     # brak danych to nie „nikt kontuzjowany"

    k = dict(mecz_id="m1", bukmacher="DK", rynek="suma", strona="powyzej", linia=215.5, kurs=1.9, zrodlo="t")
    baza.zapisz_kursy(con, [k, dict(k, strona="ponizej")])
    reczne.ustaw(con, "kurs", "m1|suma|powyzej|215.5", {"kurs": 1.8})
    kursy = {(x["strona"], x["bukmacher"]): x["kurs"] for x in reczne.kursy_meczu(con, "m1")}
    assert kursy == {("powyzej", "ręcznie"): 1.8, ("ponizej", "DK"): 1.9}
