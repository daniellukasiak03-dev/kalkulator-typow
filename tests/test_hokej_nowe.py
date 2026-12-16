"""Czytniki nowych lig hokejowych: pliki sezonów (Czechy, DEL, ICE...), KHL, Szwajcaria, HockeyAllsvenskan, strony HTML, Francja."""
from zrodla import hokej_ligi as h

DZIS = "2026-12-12"


def _zapis(nr, status="AFTER_MATCH", dom=(2, 3), tercje=((1, 0), (1, 1), (0, 1)), ot=True, karne=False, czesc="Tipsport extraliga 2026/27",
           kiedy="2026-12-01 18:00:00", walkower=False):
    return {"id": nr, "start_date": kiedy, "league_part_name": czesc, "status": status,
            "home": {"id": 1, "name": "HC Sparta Praha"}, "guest": {"id": 2, "name": "Mountfield HK, a.s."},
            "results": {"extra_time": ot, "shooting": karne, "contumacy": walkower,
                        "score": {"final": {"score_home": dom[0], "score_guest": dom[1]},
                                  **{k: {"score_home": t[0], "score_guest": t[1]} for k, t in zip(("first_period", "second_period", "third_period"), tercje)}}}}


def test_zapis_dogrywka_tercje_playoff_walkower_i_terminarz():
    j = {"matches": [_zapis(1), _zapis(2, czesc="Tipsport extraliga - play-off 2026/27"), _zapis(3, walkower=True),
                     _zapis(4, status="BEFORE_MATCH", dom=(0, 0), ot=False, kiedy="2026-12-20 17:30:00"),
                     _zapis(5, status="BEFORE_MATCH", dom=(0, 0), ot=False, kiedy="2027-02-20 17:30:00"),
                     _zapis(6, dom=(4, 1), tercje=((2, 0), (1, 1), (1, 0)), ot=False, kiedy="2026-12-02 00:30:00")]}
    mecze, plan = h.parsuj_zapis(j, "Czechy Extraliga", "cz", 2026, DZIS, "Europe/Prague", {2: "Mountfield HK"})
    assert [m["id"] for m in mecze] == ["cz:1", "cz:6"] and [p["id"] for p in plan] == ["cz:4"]
    m = mecze[0]
    assert (m["gosc"], m["pkt_g"], m["pkt_a"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["okresy_g"], m["okresy_a"]) == \
        ("Mountfield HK", 2, 3, 2, 2, "OT", [1, 1, 0], [0, 1, 1])
    assert (m["data"], m["start_utc"]) == ("2026-12-01", "2026-12-01T17:00Z")
    assert (mecze[1]["data"], mecze[1]["start_utc"], mecze[1]["zakonczenie"]) == ("2026-12-02", "2026-12-01T23:30Z", "REG")


def test_khl_nazwy_karne_i_mecz_przyszly():
    def ev(nr, stan, wynik, tercje, ot=None, karne=None, start=1796470200000, a=37, b=25):
        return {"event": {"khl_id": nr, "game_state_key": stan, "start_at": start, "score": wynik,
                          "team_a": {"khl_id": a, "name": "Металлург Мг"}, "team_b": {"khl_id": b, "name": "Трактор"},
                          "scores": {"first_period": tercje[0], "second_period": tercje[1], "third_period": tercje[2], "overtime": ot, "bullitt": karne}}}
    mecze, plan = h.parsuj_khl([ev(1, "finished", "0:3", ("0:3", "0:0", "0:0")),
                                ev(2, "finished", "2:1", ("1:0", "0:1", "0:0"), ot="0:0", karne="1:0"),
                                ev(3, "finished", "5:1", ("1:0", "0:1", "0:0"), ot="1:0"),      # dogrywka z różnicą 4: niespójne, pomijamy
                                ev(4, "not_yet_started", None, (None, None, None), start=1797400000000, a=9999)], "KHL", 2026, DZIS)
    assert [(m["id"], m["zakonczenie"], m["reg_g"], m["reg_a"]) for m in mecze] == [("khl:1", "REG", 0, 3), ("khl:2", "SO", 1, 1)]
    assert (mecze[0]["gospodarz"], mecze[0]["gosc"], mecze[0]["okresy_a"]) == ("Metallurg Magnitogorsk", "Traktor Chelyabinsk", [3, 0, 0])
    assert [(p["gospodarz"], p["gosc"]) for p in plan] == [("Металлург Мг", "Traktor Chelyabinsk")]     # nieznany numer: nazwa ze źródła


def test_szwajcaria_bez_sparingow_i_play_off():
    def g(nr, kiedy, status="finished", wynik=(3, 2), ot=False, karne=False, pokaz=False, kod="1105"):
        return {"gameId": f"2027{kod}{nr:06d}", "date": kiedy, "status": status, "homeTeamId": str(nr % 2), "homeTeamName": "EV Zug",
                "awayTeamName": "HC Davos", "homeTeamResult": wynik[0], "awayTeamResult": wynik[1], "isOvertime": ot, "isShootout": karne,
                "isExhibition": pokaz}
    j = [g(1, "2026-09-10T17:45:00+00:00", ot=True), g(2, "2026-08-10T17:45:00+00:00", pokaz=True),
         g(3, "2026-09-12T17:45:00+00:00", wynik=(1, 4)), g(4, "2027-03-20T18:00:00+00:00", wynik=(2, 1)),
         g(5, "2026-12-14T18:45:00+00:00", status="beforeStartOfPlay", wynik=(None, None))]
    mecze, plan = h.parsuj_nl(j, "Szwajcaria NL", 2026, DZIS, ile_zasadniczych=3)
    assert [(m["id"][-1], m["zakonczenie"], m["reg_g"]) for m in mecze] == [("1", "OT", 2), ("3", "REG", 1)]      # czwarty według daty to już play-off
    assert len(plan) == 1 and plan[0]["start_utc"] == "2026-12-14T18:45Z"


def test_allsvenskan_tercje_i_karne():
    j = {"results": [{"Date": "2026-09-18", "Time": "19:00", "HomeTeam": "AIK", "AwayTeam": "MoDo", "GameStatnetId": 1,
                      "GameResult": {"Home": 3, "Away": 2}, "decided_in": "SO",
                      "PeriodScores": [{"Home": 1, "Away": 0}, {"Home": 0, "Away": 1}, {"Home": 1, "Away": 1}, {"Home": 0, "Away": 0}, {"Home": 1, "Away": 0}]},
                     {"Date": "2026-12-15", "Time": "19:00", "HomeTeam": "IKO", "AwayTeam": "VIS", "GameStatnetId": 2,
                      "GameResult": {"Home": "", "Away": ""}, "decided_in": "", "PeriodScores": []}]}
    mecze, plan = h.parsuj_allsvenskan(j, "Szwecja HockeyAllsvenskan", 2026, DZIS)
    assert (mecze[0]["zakonczenie"], mecze[0]["reg_g"], mecze[0]["okresy_g"], mecze[0]["okresy_a"], mecze[0]["start_utc"]) == \
        ("SO", 2, [1, 0, 1], [0, 1, 1], "2026-09-18T17:00Z")
    assert [p["id"] for p in plan] == ["ha:2"]


def test_del2_wiersze_strony():
    def w(rodzaj, nr, reszta, dop=""):
        return (f'<div class="games-row games-row-{rodzaj}" data-gameday="1"><span class="games-meta-time">19:30</span>'
                f'<a href="/spiel/a-vs-b_{nr}" class="games-score" aria-label="Spielpaarung: Dresdner Eisl&ouml;wen gegen EC Kassel Huskies am {reszta}>'
                f'<span class="games-score-value">3</span>{dop}</a></div>')
    strona = (w("played", 1, '18.09.2026, Ergebnis: 3 zu 4" title="Drittel: 2:0, 1:1, 0:2, 0:1"', '<span class="games-score-extra">OT</span>')
              + w("played", 2, '20.09.2026, Ergebnis: 3 zu 7" title="Drittel: 0:2, 2:2, 1:3"')
              + w("played", 3, '21.09.2026, Ergebnis: 5 zu 0" title="Drittel: 0:0, 0:0, 0:0"', '<span class="games-score-extra">OR</span>')
              + w("upcoming", 4, '13.12.2026"'))
    mecze, plan = h.parsuj_del2(strona, "Niemcy DEL2", 2026, DZIS)
    assert [(m["id"], m["zakonczenie"], m["reg_g"], m["reg_a"], m["okresy_g"]) for m in mecze] == \
        [("del2:1", "OT", 3, 3, [2, 1, 0]), ("del2:2", "REG", 3, 7, [0, 2, 1])]
    assert mecze[0]["gospodarz"] == "Dresdner Eislöwen" and [p["data"] for p in plan] == ["2026-12-13"]


def test_mestis_i_magnus():
    def w(d, nr, wynik, dop):
        return (f'<tr data-time="{d}"><td>1</td><td>Pe</td><td class="h-l">18:30</td><td class="ta-l"><a href="/fi/ottelut/2026-2027/runkosarja/{nr}/">'
                f' Hermes - KeuPa HT </a></td><td>x</td><td>{wynik}</td><td> {dop} </td><td>848</td></tr>')
    mecze, plan = h.parsuj_mestis(w("20260911", 1, "5 &mdash; 0", "") + w("20260912", 2, "2 &mdash; 3", "VL") + w("20261216", 3, "-", ""),
                                  "Finlandia Mestis", 2026, DZIS)
    assert [(m["id"], m["zakonczenie"], m["reg_a"], m["start_utc"]) for m in mecze] == \
        [("mestis:2026:1", "REG", 0, "2026-09-11T15:30Z"), ("mestis:2026:2", "SO", 2, "2026-09-12T15:30Z")]
    assert [(p["gospodarz"], p["gosc"]) for p in plan] == [("Hermes", "KeuPa HT")]

    def r(nr, etat, jak, gole, kiedy="2026-09-15 20:00"):
        return {"id": nr, "date_rencontre": kiedy, "etat": etat, "victoire_par": jak,
                "receveur": {"id": 366, "libelle_complet": "Rapaces de Gap"}, "visiteur": {"id": 611, "libelle_complet": "Pionniers de Chamonix"},
                "score": [{"equipe_id": 611, "score": gole[1]}, {"equipe_id": 366, "score": gole[0]}]}
    mecze, plan = h.parsuj_magnus({"data": {"data": [r(1, "T", "PRL", (2, 1)), r(2, "T", "S", (0, 4)), r(3, None, "S", (None, None), "2026-12-18 20:00")]}},
                                  "Francja Ligue Magnus", 2026, DZIS)
    assert [(m["pkt_g"], m["pkt_a"], m["reg_g"], m["zakonczenie"]) for m in mecze] == [(2, 1, 1, "OT"), (0, 4, 0, "REG")]
    assert len(plan) == 1 and plan[0]["start_utc"] == "2026-12-18T19:00Z"


def test_slowacja_tylko_czesc_zasadnicza_i_skroty():
    def w(nr, dom, wyj, gole=None, dop="", kiedy="15.09.2026"):
        def druzyna(kod, nazwa):
            return (f'<td><span class="visible-xs competitor-img"> <img src="x.svg" alt="{nazwa}"> {kod} </span> <span class="hidden-xs"> '
                    f'<img src="x.svg" width="" alt="{nazwa}" title="{nazwa}" class="i"> {nazwa} </span></td>')
        wynik = (f'<span class="matchresult">{gole[0]}</span> <span class="nopadding">-</span> <span class="matchresult">{gole[1]}</span> {dop}' if gole else "")
        return (f'<tr class="fn-tap-row "> {druzyna(*dom)} <td> <div class="game-clash-result text-center hidden-xs"> <a href="/sk/stats/matches/1197/x/match/{nr}"> '
                f'{wynik} </a> </div> <div class="game-clash-result text-center visible-xs"> {kiedy} </div> </td> {druzyna(*wyj)} '
                f'<td> {kiedy} <div class="hidden-xs hover-hide ">18:00</div> </td> </tr>')
    pp = '<span title="po predĺžení" class="nopadding font-small">pp</span>'
    strona = ('<h2>Z&#225;kladn&#225; časť</h2>' + w(1, ("NIT", "HK Nitra"), ("SBA", "HC Slovan Bratislava"), (2, 4))
              + w(2, ("SBA", "HC SLOVAN Bratislava"), ("NIT", "HK Nitra"), (3, 4), pp) + w(3, ("NIT", "HK Nitra"), ("SBA", "HC Slovan Bratislava"), kiedy="18.12.2026")
              + '<h2>Štvrťfin&#225;le Play-Off</h2>' + w(4, ("NIT", "HK Nitra"), ("SBA", "HC Slovan Bratislava"), (1, 0)))
    nazwy = {}
    mecze, plan = h.parsuj_slowacja(strona, "Słowacja Extraliga", 2026, DZIS, nazwy)
    assert [(m["id"], m["zakonczenie"], m["reg_g"], m["gospodarz"]) for m in mecze] == [("svk:1", "REG", 2, "\x00NIT"), ("svk:2", "OT", 3, "\x00SBA")]
    assert nazwy == {"NIT": "HK Nitra", "SBA": "HC Slovan Bratislava"} and [p["id"] for p in plan] == ["svk:3"]
    mecze, _ = h.parsuj_slowacja(strona, "Słowacja Extraliga", 2026, DZIS)
    assert mecze[1]["gospodarz"] == "HC SLOVAN Bratislava" and mecze[0]["start_utc"] == "2026-09-15T16:00Z"


def test_sezon_zasadniczy_ushl_po_samej_nazwie():
    j = {"SiteKit": {"Seasons": [{"season_id": "91", "season_name": "2026-27", "playoff": "0", "start_date": "2026-09-15"},
                                 {"season_id": "92", "season_name": "2026-27 Preseason", "playoff": "0", "start_date": "2026-09-03"},
                                 {"season_id": "90", "season_name": "2025-26 Playoffs", "playoff": "1", "start_date": "2026-04-07"}]}}
    assert h.sezony_hockeytech(j, 2023, r"^\d{4}-\d{2}$") == [("91", 2026)] and h.sezony_hockeytech(j, 2023) == []


def test_odmowa_jednej_ligi_nie_zatrzymuje_pozostalych(monkeypatch):
    """Strona ligi francuskiej odesłała serwerowi GitHuba sam tekst: liga ma dostać opis błędu, a następne mają się pobrać."""
    import pytest
    with pytest.raises(h.BladZrodla, match="Forbidden"):
        h._lista({"success": False, "data": "Forbidden"})
    assert h._lista({"data": {"data": [1]}}) == [1] and h._lista({"data": None}) == []

    def pada(*a):
        raise AttributeError("'str' object has no attribute 'get'")
    monkeypatch.setattr(h, "RODZAJE", {"zla": pada, "dobra": lambda *a: (7, [])})
    monkeypatch.setattr(h.baza, "konfiguracja", lambda: {"ogolne": {"pierwszy_sezon": 2023}, "hokej": {"ligi": {
        "A": {"rodzaj": "zla"}, "B": {"rodzaj": "dobra"}}}})
    monkeypatch.setattr(h.baza, "zapisz_terminarz", lambda *a: 0)
    r = h.odswiez(con=object())
    assert r["A"].startswith("BŁĄD") and r["B"] == 7


def test_mecz_bez_podanej_pary_nie_trafia_do_terminarza(tmp_path):
    from dane import baza
    con = baza.polacz(tmp_path / "t.sqlite")
    m = dict(liga="G League", dyscyplina="koszykowka", sezon=2026, data="2026-12-19", start_utc=None, zrodlo="x")
    assert baza.zapisz_terminarz(con, "G League", [dict(m, id="a", gospodarz="TBD", gosc="TBD"), dict(m, id="b", gospodarz="A", gosc="TBD"),
                                                   dict(m, id="c", gospodarz="A", gosc="B")], "2026-12-16") == 1
    assert [r[0] for r in con.execute("SELECT id FROM terminarz")] == ["c"]


def test_magnus_brak_starego_sezonu_nie_odrzuca_biezacego(monkeypatch, tmp_path):
    from datetime import date
    from dane import baza
    mecz = {"id": 5, "date_rencontre": "2026-12-01 20:00:00", "etat": "T", "victoire_par": "S", "receveur": {"id": 1, "libelle_complet": "Rouen"},
            "visiteur": {"id": 2, "libelle_complet": "Angers"}, "score": [{"equipe_id": 1, "score": 4}, {"equipe_id": 2, "score": 2}]}

    class Odp:
        def __init__(self, j): self.j = j
        def json(self): return self.j

    def pobierz(url, **k):
        if "get_competition" in url:
            return Odp({"data": {"data": [{"id": 1, "saison": 2026}, {"id": 2, "saison": 2027}]}})
        if "get_phases" in url:
            return Odp({"data": {"data": [{"id": 9, "libelle": "Saison régulière"}]}})
        return Odp({"success": False, "data": "Aucune donnée disponible"} if "competition_id=1&" in url else {"data": {"data": [mecz]}})
    monkeypatch.setattr(h, "pobierz", pobierz)
    con = baza.polacz(tmp_path / "t.sqlite")
    n, _ = h._magnus(con, "Francja Ligue Magnus", {}, 2025, date(2026, 12, 16))
    assert n == 1 and baza.pobrane_klucze(con, h.ZRODLO) == {"Francja Ligue Magnus:2026"}       # 2025 zostaje do ponowienia
