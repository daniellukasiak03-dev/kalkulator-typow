"""Ligi hokejowe i koszykarskie spoza NHL / NBA: parsowanie odpowiedzi źródeł. Bez internetu."""
from zrodla import hokej_ligi, nba_espn


def _ht(nr, dom, wyj, g, a, stan="Final", final="1", dzien="2026-11-01", **inne):
    return {"game_id": str(nr), "date_played": dzien, "GameDateISO8601": f"{dzien}T19:00:00-05:00", "home_team_code": dom,
            "visiting_team_code": wyj, "home_goal_count": str(g), "visiting_goal_count": str(a), "game_status": stan,
            "final": final, "started": final, "overtime": "0", "shootout": "0", "date_tbd": "0", **inne}


def test_hockeytech_wynik_dogrywka_karne_i_terminarz():
    stali = [_ht(100 + i, "AAA", "BBB", 2, 1) for i in range(10)]       # żeby drużyny miały po 10+ meczów
    j = {"SiteKit": {"Schedule": stali + [
        _ht(1, "AAA", "BBB", 4, 3, "Final OT", overtime="1"),
        _ht(2, "BBB", "AAA", 2, 3, "Final SO", shootout="1"),
        _ht(3, "AAA", "BBB", 5, 3, "Final OT"),                         # po dogrywce różnica 2: niespójne, pomijamy
        _ht(4, "AAA", "ZZZ", 6, 0),                                     # drużyna z jednym meczem: spoza ligi
        _ht(5, "BBB", "AAA", 0, 0, "7:00 pm EST", final="0", dzien="2026-12-06"),
        _ht(6, "BBB", "AAA", 0, 0, "7:00 pm EST", final="0", dzien="2027-02-01"),      # za daleko
    ]}}
    mecze, plan = hokej_ligi.parsuj_hockeytech(j, "AHL", "ahl", 2026, "2026-12-04")
    po = {m["id"]: m for m in mecze}
    assert len(mecze) == 12 and "ht:ahl:3" not in po and "ht:ahl:4" not in po
    assert (po["ht:ahl:1"]["zakonczenie"], po["ht:ahl:1"]["reg_g"], po["ht:ahl:1"]["reg_a"], po["ht:ahl:1"]["pkt_g"]) == ("OT", 3, 3, 4)
    assert (po["ht:ahl:2"]["zakonczenie"], po["ht:ahl:2"]["reg_g"], po["ht:ahl:2"]["reg_a"]) == ("SO", 2, 2)
    assert po["ht:ahl:1"]["okresy_g"] is None and po["ht:ahl:1"]["start_utc"] == "2026-11-02T00:00Z"
    assert [p["id"] for p in plan] == ["ht:ahl:5"]


def test_hockeytech_bierze_tylko_sezony_zasadnicze():
    j = {"SiteKit": {"Seasons": [
        {"season_id": "94", "season_name": "2026-27 Regular Season", "playoff": "0", "start_date": "2026-10-01"},
        {"season_id": "92", "season_name": "2026 Calder Cup Playoffs", "playoff": "1", "start_date": "2026-04-20"},
        {"season_id": "91", "season_name": "2026 All-Star Challenge", "playoff": "0", "start_date": "2026-02-01"},
        {"season_id": "8", "season_name": "2023-24 Regular Season", "playoff": "0", "start_date": "2024-01-01"},
        {"season_id": "70", "season_name": "2021-22 Regular Season", "playoff": "0", "start_date": "2021-10-15"}]}}
    assert hokej_ligi.sezony_hockeytech(j, 2023) == [("94", 2026), ("8", 2023)]


def test_liiga_tercje_i_numer_meczu_z_sezonem():
    def druzyna(nazwa, gole, okresy):
        return {"teamName": nazwa, "goals": gole, "gameStartDateTime": "2026-11-01T18:30:00+02:00",
                "goalEvents": [{"period": o, "goalTypes": []} for o in okresy]}
    j = [{"id": 11, "start": "2026-11-01T16:30:00Z", "ended": True, "started": True, "finishedType": "ENDED_DURING_EXTENDED_GAME_TIME",
          "homeTeam": druzyna("HIFK", 3, [1, 3, 4]), "awayTeam": druzyna("Tappara", 2, [2, 2])},
         {"id": 12, "start": "2026-12-05T16:30:00Z", "ended": False, "started": False, "finishedType": "ACTIVE_OR_NOT_STARTED",
          "homeTeam": {"teamName": "Tappara", "gameStartDateTime": "2026-12-05T18:30:00+02:00"}, "awayTeam": {"teamName": "HIFK"}}]
    mecze, plan = hokej_ligi.parsuj_liiga(j, "Liiga", 2026, "2026-12-04")
    m = mecze[0]
    assert m["id"] == "liiga:2026:11" and (m["reg_g"], m["reg_a"], m["pkt_g"], m["zakonczenie"]) == (2, 2, 3, "OT")
    assert (m["okresy_g"], m["okresy_a"]) == ([1, 0, 1], [0, 2, 0])
    assert [(p["gospodarz"], p["data"]) for p in plan] == [("Tappara", "2026-12-05")]


def test_shl_wynik_i_zakonczenie():
    def mecz(uuid, stan, g, a, **inne):
        return {"uuid": uuid, "state": stan, "startDateTime": "2026-11-01 19:00:00", "rawStartDateTime": "2026-11-01T18:00:00.000Z",
                "overtime": False, "shootout": False, "homeTeamInfo": {"names": {"short": "Frölunda "}, "score": g},
                "awayTeamInfo": {"names": {"short": "Luleå"}, "score": a}, **inne}
    j = {"gameInfo": [mecz("a", "post-game", 2, 1), mecz("b", "post-game", 2, 3, shootout=True), mecz("c", "pre-game", 0, 0)]}
    mecze, plan = hokej_ligi.parsuj_shl(j, "SHL", 2026, "2026-10-25")
    assert [(m["gospodarz"], m["zakonczenie"], m["reg_g"], m["reg_a"]) for m in mecze] == [("Frölunda", "REG", 2, 1), ("Frölunda", "SO", 2, 2)]
    assert len(plan) == 1 and plan[0]["start_utc"] == "2026-11-01T18:00Z"


def test_espn_inna_liga_koszykarska_ma_wlasna_nazwe_sezon_i_minuty():
    u = {"liga": "WNBA", "slug": "wnba", "prefiks": "espn-wnba", "maks_id": None, "minuty": 40, "miesiace": [5, 6, 7, 8, 9, 10],
         "sezon_od_roku": 0}

    def strona(gdzie, skrot, kwarty):
        return {"homeAway": gdzie, "score": str(sum(kwarty)), "team": {"id": "55", "abbreviation": skrot},
                "linescores": [{"value": k} for k in kwarty]}
    j = {"events": [{"id": "9", "date": "2026-08-15T23:00Z", "season": {"year": 2026, "type": 2},
                     "competitions": [{"status": {"type": {"name": "STATUS_FINAL"}},
                                       "competitors": [strona("home", "CON", [20, 22, 18, 25]), strona("away", "NY", [19, 21, 24, 20])]}]}]}
    m = nba_espn.parsuj_dzien(j, "2026-08-15", u)[0]
    assert (m["id"], m["liga"], m["sezon"], m["zrodlo"], m["staty"]["minuty"]) == ("espn-wnba:9", "WNBA", 2026, "espn-wnba", 40)
    assert nba_espn.parsuj_dzien(j, "2026-08-15") == []          # te same dane jako NBA: numer drużyny powyżej 30, odrzucone


def test_espn_ncaa_dwie_polowy_i_nazwa_uczelni():
    u = {"liga": "NCAA", "slug": "mens-college-basketball", "prefiks": "espn-ncaa", "maks_id": None, "minuty": 40,
         "miesiace": [11, 12, 1, 2, 3, 4], "sezon_od_roku": -1, "okresow": 2, "nazwa": "location", "parametry": "&groups=50&limit=500"}

    def strona(gdzie, uczelnia, czesci):
        return {"homeAway": gdzie, "score": str(sum(czesci)), "team": {"id": "248", "abbreviation": "X", "location": uczelnia},
                "linescores": [{"value": k} for k in czesci]}

    def mecz(nr, g, a, stan="STATUS_FINAL"):
        return {"id": nr, "date": "2026-12-05T22:30Z", "season": {"year": 2027, "type": 2},
                "competitions": [{"status": {"type": {"name": stan}}, "neutralSite": False,
                                  "competitors": [strona("home", "Houston", g), strona("away", "Texas State", a)]}]}
    j = {"events": [mecz("1", [26, 47], [25, 26]), mecz("2", [30, 30, 9], [28, 32, 7]), mecz("3", [], [], "STATUS_SCHEDULED")]}
    a, b = nba_espn.parsuj_dzien(j, "2026-12-05", u)
    assert (a["gospodarz"], a["gosc"], a["sezon"], a["pkt_g"], a["reg_g"], a["zakonczenie"], a["okresy_g"]) == \
        ("Houston", "Texas State", 2026, 73, 73, "REG", None)
    assert a["staty"] == {"dogrywki": 0, "minuty": 40, "polowy_g": [26, 47], "polowy_a": [25, 26]}
    assert (b["pkt_g"], b["reg_g"], b["reg_a"], b["zakonczenie"], b["staty"]["dogrywki"]) == (69, 60, 60, "OT", 1)
    plan, _ = nba_espn.parsuj_terminarz(j, "2026-12-05", u)
    assert [(m["gospodarz"], m["gosc"]) for m in plan] == [("Houston", "Texas State")]
    assert nba_espn._adres_dnia(u, "2026-12-05").endswith("mens-college-basketball/scoreboard?dates=20261205&groups=50&limit=500")
