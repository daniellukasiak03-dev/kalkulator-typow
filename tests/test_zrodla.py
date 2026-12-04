"""Testy pobierania: parsery na zapisanych próbkach odpowiedzi, bez internetu."""
import json

from dane import baza
from zrodla import nba_espn, nhl, pilka_csv

CSV = ("\ufeffDiv,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,Referee,HS,AS,HST,AST,HC,AC,HY,AY,HR,AR,AvgCH,AvgCD,AvgCA\n"
       "E0,16/08/2025,15:00,Arsenal,Chelsea,2,1,H,1,0,H,M Oliver,14,9,6,3,7,4,2,3,0,0,1.9,3.6,4.2\n"
       "E0,17/08/2025,15:00,Leeds,Everton,,,,,,,,,,,,,,,,,,,,\n").encode("utf-8")


def test_pilka_csv():
    m = pilka_csv.parsuj_glowna(CSV, "E0", "Premier League", 2025)
    assert len(m) == 1                      # mecz bez wyniku pominięty
    x = m[0]
    assert (x["data"], x["gospodarz"], x["pkt_g"], x["pkt_a"]) == ("2025-08-16", "Arsenal", 2, 1)
    assert x["okresy_g"] == [1, 1] and x["okresy_a"] == [0, 1]
    assert x["staty"]["celne_g"] == 6 and x["staty"]["sedzia"] == "M Oliver"
    assert x["kursy"]["AvgCH"] == 1.9


def test_pilka_dodatkowa_liga():
    csv = ("Country,League,Season,Date,Time,Home,Away,HG,AG,Res,AvgCH,AvgCD,AvgCA\n"
           "Poland,Ekstraklasa,2012/2013,17/08/2012,17:00,Pogon,Zaglebie,4,0,H,2.3,3.1,3.0\n"
           "Poland,Ekstraklasa,2025/2026,02/11/2025,17:00,Legia,Lech,1,1,D,2.3,3.1,3.0\n").encode()
    m = pilka_csv.parsuj_dodatkowa(csv, "POL", "Ekstraklasa", 2023)
    assert len(m) == 1 and m[0]["sezon"] == 2025 and "okresy_g" not in m[0]


def _mecz_nhl(koniec, gole, wynik):
    return {"id": 1, "season": 20252026, "gameType": 2, "gameState": "OFF", "gameDate": "2025-11-01",
            "homeTeam": {"abbrev": "BOS", "score": wynik[0], "sog": 30},
            "awayTeam": {"abbrev": "CAR", "score": wynik[1], "sog": 25},
            "gameOutcome": {"lastPeriodType": koniec},
            "goals": [{"period": p, "timeInPeriod": "10:00", "teamAbbrev": t, "strength": "ev",
                       "goalModifier": "none", "periodDescriptor": {"periodType": typ}} for p, t, typ in gole]}


def test_nhl_tercje_i_dogrywka():
    j = {"games": [_mecz_nhl("OT", [(1, "BOS", "REG"), (3, "CAR", "REG"), (4, "BOS", "OT")], (2, 1))]}
    m = nhl.parsuj_dzien(j, "2025-11-01")[0]
    assert (m["reg_g"], m["reg_a"], m["pkt_g"], m["pkt_a"], m["zakonczenie"]) == (1, 1, 2, 1, "OT")
    assert m["okresy_g"] == [1, 0, 0] and m["okresy_a"] == [0, 0, 1] and m["sezon"] == 2025


def test_nhl_odrzuca_niespojny_zapis():
    j = {"games": [_mecz_nhl("REG", [(1, "BOS", "REG")], (3, 1))]}
    assert nhl.parsuj_dzien(j, "2025-11-01") == []


def _dr(strona, skrot, ident, kwarty):
    return {"homeAway": strona, "score": str(sum(kwarty)), "team": {"id": ident, "abbreviation": skrot},
            "linescores": [{"value": float(k)} for k in kwarty]}


def test_nba_kwarty_i_dogrywka():
    j = {"events": [{"id": "9", "date": "2025-11-02T00:00Z", "season": {"year": 2026, "type": 2},
                     "competitions": [{"status": {"type": {"name": "STATUS_FINAL"}}, "neutralSite": False,
                                       "competitors": [_dr("home", "MIL", "15", [30, 25, 28, 27, 12]),
                                                       _dr("away", "SAC", "23", [28, 27, 30, 25, 9])]}]}]}
    m = nba_espn.parsuj_dzien(j, "2025-11-01")[0]
    assert (m["reg_g"], m["reg_a"], m["pkt_g"], m["pkt_a"]) == (110, 110, 122, 119)
    assert m["zakonczenie"] == "OT" and m["staty"]["dogrywki"] == 1 and m["sezon"] == 2025


def test_nba_box():
    def druzyna(strona):
        return {"homeAway": strona, "statistics": [
            {"name": "fieldGoalsMade-fieldGoalsAttempted", "displayValue": "40-88"},
            {"name": "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "displayValue": "12-35"},
            {"name": "freeThrowsMade-freeThrowsAttempted", "displayValue": "18-22"},
            {"name": "offensiveRebounds", "displayValue": "10"}, {"name": "defensiveRebounds", "displayValue": "33"},
            {"name": "totalTurnovers", "displayValue": "13"}, {"name": "fouls", "displayValue": "20"}]}
    j = {"boxscore": {"teams": [druzyna("away"), druzyna("home")],
                      "players": [{"team": {"abbreviation": "MIL"}, "statistics": [
                          {"names": ["MIN", "PTS"], "athletes": [
                              {"athlete": {"id": "1", "displayName": "Jan Kowalski"}, "starter": True, "stats": ["30", "22"]},
                              {"athlete": {"id": "2", "displayName": "Nie Gral"}, "stats": []}]}]}]}}
    staty, zawodnicy = nba_espn.parsuj_box(j)
    assert staty["fga_g"] == 88 and staty["t3m_a"] == 12 and staty["straty_g"] == 13
    assert len(zawodnicy) == 1 and zawodnicy[0]["PTS"] == "22" and zawodnicy[0]["pierwsza_piatka"]


def test_baza_zapis_i_data_pobrania(tmp_path):
    con = baza.polacz(tmp_path / "t.sqlite")
    m = pilka_csv.parsuj_glowna(CSV, "E0", "Premier League", 2025)
    assert baza.zapisz_mecze(con, m) == 1
    assert baza.zapisz_mecze(con, m) == 1          # ponowne pobranie nie dubluje
    w = con.execute("SELECT * FROM mecze").fetchall()
    assert len(w) == 1 and w[0]["pobrano"].endswith("Z") and json.loads(w[0]["okresy_g"]) == [1, 1]
    baza.oznacz_pobranie(con, "x", "k")
    assert baza.pobrane_klucze(con, "x") == {"k"}
