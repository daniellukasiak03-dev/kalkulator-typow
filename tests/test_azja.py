"""Ligi azjatyckie (zrodla/azja.py): czytanie list meczów i kwart, dogrywki, zamiana stron, zapisy niespójne."""
from datetime import datetime

from zrodla import azja
from zrodla.azja import CBA, KBL, TPBL, WJBL


def test_kbl_lista_bez_rezerw_i_pucharu_oraz_kwarty_z_dogrywka():
    wiersz = lambda **z: {"gmkey": "S49G01N48", "seasonGrade": 1, "gameCode": "01", "gameDate": "20261101", "gameStart": "1400",
                          "tcodeH": "66", "tcodeA": "06", "scoreH": 96, "scoreA": 103, "isEnded": 1, "tnameFH": "고양 소노", **z}
    lista = KBL.parsuj_liste([wiersz(), wiersz(gmkey="x", seasonGrade=2), wiersz(gmkey="y", gameCode="13"),
                              wiersz(gmkey="S49G03N1", gameCode="03", isEnded=0, scoreH=None, scoreA=None)])
    assert [(m["nr"], m["typ"], m["koniec"]) for m in lista] == [("S49G01N48", "zasadniczy", True), ("S49G03N1", "playoff", False)]
    szcz = KBL.parsuj_szczegoly({"teamrecords": {"home": {"scoreq1": 29, "scoreq2": 23, "scoreq3": 25, "scoreq4": 19, "scoreeq": [0]},
                                                 "away": {"scoreq1": 20, "scoreq2": 30, "scoreq3": 28, "scoreq4": 18, "scoreeq": [7]}}})
    m = azja.zbuduj(KBL, "Korea KBL", 2026, lista[0], szcz)
    assert (m["id"], m["data"], m["start_utc"]) == ("kbl:S49G01N48", "2026-11-01", "2026-11-01T05:00Z")      # 14:00 w Seulu
    assert (m["gospodarz"], m["gosc"]) == ("Goyang Sono Skygunners", "Suwon KT Sonicboom")
    assert (m["zakonczenie"], m["reg_g"], m["reg_a"], m["pkt_a"], m["staty"]["dogrywki"]) == ("OT", 96, 96, 103, 1)


def test_wjbl_tylko_najwyzsza_dywizja_i_dogrywki():
    mecz = lambda nr, **z: {"play_schedule_id": nr, "game_year": "2026", "game_date": "12.05", "game_start_time": "13:00",
                            "game_status": "fixed", "cancel_flg": 0, "home_team_id": 13, "away_team_id": 999,
                            "home_team_score": 85, "away_team_score": 89, "away_season_team_name": "新チーム", **z}
    j = {"seasons": {"179": {"season_full_name": "26-27 Wリーグ レギュラーシーズン プレミア", "play_schedules": [mecz(1), mecz(2, cancel_flg=1)]},
                     "180": {"season_full_name": "26-27 Wリーグ レギュラーシーズン フューチャー", "play_schedules": [mecz(3)]},
                     "175": {"season_full_name": "25-26 Wリーグ プレーオフ セミファイナル", "play_schedules": [mecz(4)]},
                     "174": {"season_full_name": "25-26 Wリーグ 入替戦", "play_schedules": [mecz(5)]}}}
    lista = WJBL.parsuj_miesiac(j)
    assert [(m["nr"], m["typ"]) for m in lista] == [("1", "zasadniczy"), ("4", "playoff")]
    strona = lambda p, ot: {"score_p1": p[0], "score_p2": p[1], "score_p3": p[2], "score_p4": p[3], "score_ot1": ot, "score_ot2": None}
    m = azja.zbuduj(WJBL, "W", 2026, lista[0], WJBL.parsuj_szczegoly({"home": strona([20, 20, 20, 14], 11), "away": strona([18, 19, 17, 20], 15)}))
    assert (m["zakonczenie"], m["reg_g"], m["okresy_a"], m["staty"]["dogrywki"]) == ("OT", 74, [18, 19, 17, 20], 1)
    assert (m["gospodarz"], m["gosc"]) == ("Toyota Antelopes", "新チーム")       # nieznany numer drużyny: nazwa ze źródła


def test_cba_etapy_dogrywki_i_gospodarz_po_prawej():
    wiersz = lambda mid, opis, **z: {"mid": mid, "matchDesc": opis, "startTime": "2026-12-08 19:35:00", "leftId": "40318", "rightId": "40305",
                                     "leftGoal": "98", "rightGoal": "96", "matchPeriod": "2", "quarter": "加时1", **z}
    lista = CBA.parsuj_liste({"data": {"2026-12-08": [wiersz("100008:1", "CBA常规赛第11轮"), wiersz("100008:2", "CBA季前赛高县站"),
                                                      wiersz("100008:3", "CBA季后赛", matchPeriod="0", quarter="未开始", leftGoal="0", rightGoal="0")]}})
    assert [(m["nr"], m["typ"], m["koniec"], m["dogr"]) for m in lista] == [("100008:1", "zasadniczy", True, 1), ("100008:3", "playoff", False, 0)]
    tabela = {"type": "12", "goals": [{"head": ["Q1", "Q2", "Q3", "Q4", "OT1", "总分"],
                                       "rows": [["28", "13", "23", "22", "12", "98"], ["19", "23", "28", "16", "10", "96"]]}]}
    j = {"data": {"teamInfo": {"isHomeTeam": "right"}, "stats": [{"type": "1"}, tabela]}}
    m = azja.zbuduj(CBA, "Chiny CBA", 2026, lista[0], CBA.parsuj_szczegoly(j))
    assert (m["gospodarz"], m["gosc"], m["pkt_g"], m["pkt_a"]) == ("Zhejiang Guangsha Lions", "Shandong Heroes", 96, 98)
    assert (m["okresy_g"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["staty"]["minuty"]) == ([19, 23, 28, 16], 86, 86, "OT", 40)
    # kwarty, które nie sumują się do wyniku: zostaje wynik końcowy i liczba dogrywek z listy, bez wyniku po 4 kwartach
    tabela["goals"][0]["rows"][0][0] = "30"
    zly = azja.zbuduj(CBA, "Chiny CBA", 2026, lista[0], CBA.parsuj_szczegoly(j))
    assert zly["okresy_g"] is None and zly["reg_g"] is None and zly["zakonczenie"] == "OT"


def test_tpbl_bez_kwart_dogrywka_z_liczby_czesci_i_remis_odrzucony():
    gra = lambda nr, stan, czesci, pg, pa, etap=656: {"id": nr, "division_id": etap, "status": stan, "round": czesci,
                                                      "game_date": "2026-10-17", "game_time": "14:30:00",
                                                      "home_team": {"id": 6, "name": "新北中信特攻", "won_score": pg},
                                                      "away_team": {"id": 2, "name": "高雄全家海神", "won_score": pa}}
    lista = TPBL.parsuj_liste([gra(1, "COMPLETED", 5, 136, 133), gra(2, "COMPLETED", 4, 100, 90, etap=655),
                               gra(3, "NOT_STARTED", 0, None, None), gra(4, "COMPLETED", 4, 90, 90)], {656: "zasadniczy"})
    assert [(m["nr"], m["koniec"], m["dogr"]) for m in lista] == [("1", True, 1), ("3", False, None), ("4", True, 0)]
    m = azja.zbuduj(TPBL, "Tajwan TPBL", 2026, lista[0])
    assert (m["gospodarz"], m["zakonczenie"], m["reg_g"], m["okresy_g"], m["start_utc"]) == ("New Taipei CTBC DEA", "OT", None, None, "2026-10-17T06:30Z")
    assert azja.zbuduj(TPBL, "Tajwan TPBL", 2026, lista[2]) is None and azja.zbuduj(TPBL, "Tajwan TPBL", 2026, lista[1]) is None
    assert isinstance(lista[0]["start"], datetime)


def test_plk_strona_terminarza_kwarty_dogrywka_i_puchar_odrzucony():
    import json
    from zrodla.europa import PLK

    def gra(nr, **z):
        g = {"id": nr, "seasonId": "29", "league": {"id": 2, "shortName": "PGE PLK"}, "round": {"id": 1, "name": "Runda Zasadnicza"},
             "homeTeamName": "AMW Arka Gdynia", "guestTeamName": "Dziki Warszawa", "homeTeam": {"id": 121}, "guestTeam": {"id": 4000},
             "isFinished": True, "date": "2026-12-05T16:30:00.000Z", "quarters": ["22:26", "22:22", "20:23", "28:21"],
             "resultHome": 115, "resultGuest": 100, "overtime": ["23:8"]}
        g.update(z)
        return g
    gry = [gra("1"), gra("2", league={"id": 22, "shortName": "PPM-PLK"}), gra("3", seasonId="26"),
           gra("4", round={"id": 6, "name": "Finał"}, overtime=None, resultHome=92, resultGuest=92),
           gra("5", isFinished=False, quarters=None, overtime=None, resultHome=None, resultGuest=None)]
    dane = json.dumps({"x": gry}, ensure_ascii=False, separators=(",", ":"))
    html = '<script>self.__next_f.push([1,"' + json.dumps(dane, ensure_ascii=False)[1:-1] + '"])</script>'
    lista = PLK.parsuj_strone(html, 2026)
    assert [(m["nr"], m["typ"], m["koniec"]) for m in lista] == [("1", "zasadniczy", True), ("4", "playoff", True), ("5", "zasadniczy", False)]
    m = azja.zbuduj(PLK, "Polska PLK", 2026, lista[0], PLK.szczegoly(lista[0]))
    assert (m["gospodarz"], m["pkt_g"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["okresy_a"]) == ("AMW Arka Gdynia", 115, 92, 92, "OT", [26, 22, 23, 21])
    assert m["staty"]["klub_g"] == "121" and m["start_utc"] == "2026-12-05T16:30Z"
    stal = PLK.parsuj_strone(html.replace('\\"id\\":121}', '\\"id\\":11309}'), 2026)[0]
    assert stal["g"] == "1492"                                      # klub z nowym numerem na stronie to ten sam klub
    assert azja.zbuduj(PLK, "Polska PLK", 2026, lista[1], PLK.szczegoly(lista[1])) is None       # remis w zapisie: nie zgadujemy


def test_lba_kalendarz_i_kwarty():
    from zrodla.europa import LBA
    j = {"matches": [{"id": 25422, "game_status": "2", "match_datetime": "2026-11-15T17:30:00.000+01:00", "h_team_id": 1765, "v_team_id": 1752, "h_club_code": "CNT", "v_club_code": "TOR",
                      "h_team_name": "Acqua S.Bernardo Cantù", "v_team_name": "Bertram Derthona Tortona", "home_final_score": 92,
                      "visitor_final_score": 106, "additional_time": 1},
                     {"id": 25500, "game_status": "0", "match_datetime": "2026-12-20T18:00:00.000+01:00", "h_team_id": 1, "v_team_id": 2,
                      "home_final_score": 0, "visitor_final_score": 0, "additional_time": 0}]}
    lista = LBA.parsuj_kalendarz(j, "zasadniczy")
    assert [(m["nr"], m["koniec"], m["dogr"]) for m in lista] == [("25422", True, 1), ("25500", False, None)]
    assert LBA.parsuj_kalendarz({"matches": None}, "playoff") == []
    szcz = LBA.parsuj_szczegoly({"match": {"q1_hs": 23, "q2_hs": 18, "q3_hs": 21, "q4_hs": 25, "q1_vs": 29, "q2_vs": 21, "q3_vs": 19, "q4_vs": 18,
                                           "ot_hs": 5, "ot_vs": 19, "additional_time": 1}})
    m = azja.zbuduj(LBA, "Włochy", 2026, lista[0], szcz)
    assert (m["reg_g"], m["reg_a"], m["pkt_a"], m["zakonczenie"], m["data"], m["start_utc"]) == (87, 87, 106, "OT", "2026-11-15", "2026-11-15T16:30Z")
    assert (m["staty"]["klub_g"], m["staty"]["klub_a"]) == ("CAN", "TOR")       # kod klubu, po zmianie kodu ten dawny; mecz bez kodu: numer drużyny
    assert (lista[1]["g"], lista[1]["a"]) == ("1", "2")


def test_aba_kalendarz_skrot_druzyny_faza_i_kwarty_z_dogrywka():
    from zrodla.europa import ABA

    def wiersz(nr, kody, nazwy, wynik, kiedy):
        a = f'<a href="https://www.aba-liga.com/match/{nr}/26/1/Overview/q1/1/home/x/" class="">'
        return (f'<tr> <td> <p class="visible-xs"> {a}{kody[0]} <span>:</span> {kody[1]}</a> </p> <p class="hidden-xs"> {a}{nazwy[0]} <span>:</span> '
                f'{nazwy[1]}</a> </p> </td> <td class="scoretable"> {wynik} </td> <td class="locationtable"> {kiedy} </td> <td>A</td> </tr>')
    naglowek = '<div class="panel-heading" role="tab"><h4 class="panel-title"><a role="button">{} <i></i></a></h4></div><table><tbody>'
    html = (naglowek.format("ROUND 1")
            + wiersz(1, ("BOR", "CZV"), ("Borac Mozzart", "Crvena zvezda Meridianbet"), "<span>92 : 88</span>", "Friday, 03.10.2026 18:30 CET")
            + wiersz(2, ("DUB", "ZAD"), ("Dubai Basketball", "Zadar"), "", "Sunday, 20.12.2026 17:00 CET (20:00 Dubai local time)")
            + wiersz(3, ("SPA", "ILI"), ("Spartak Office Shoes", "Perspektiva Ilirija"), "", "Friday, 05.02.2027 - Monday, 08.02.2027")
            + naglowek.format("Semi-final") + wiersz(4, ("PAR", "BUD"), ("Partizan Mozzart Bet", "Budućnost VOLI"), "80 : 85", "Monday, 24.05.2027 20:00 CEST")
            + wiersz(5, ("", ""), ("", ""), "", "Sunday, 06.06.2027"))
    lista = ABA.parsuj_kalendarz(html, 2026)
    assert [(m["nr"], m["g"], m["nazwa_a"], m["koniec"], m["typ"]) for m in lista] == [
        ("2026:1", "BOR", "Crvena zvezda Meridianbet", True, "zasadniczy"), ("2026:2", "DUB", "Zadar", False, "zasadniczy"),
        ("2026:4", "PAR", "Budućnost VOLI", True, "playoff")]
    assert lista[1]["start"].astimezone(azja.UTC).strftime("%Y-%m-%dT%H:%MZ") == "2026-12-20T16:00Z"
    tabela = '<table id="match_cetrtine_rezultat"><tr><td><strong>Q1</strong></td></tr><tr><td>28:20</td><td> 21:25</td><td> 20:19</td><td> 12:17</td><td> 11:7</td></tr></table>'
    szcz = ABA.parsuj_mecz(tabela)
    assert szcz == ([28, 21, 20, 12], [20, 25, 19, 17], 11, 7, 1)
    m = azja.zbuduj(ABA, "Liga Adriatycka ABA", 2026, lista[0], szcz)
    assert (m["id"], m["gospodarz"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["staty"]["klub_g"]) == ("aba:2026:1", "Borac Mozzart", 81, 81, "OT", "BOR")
    assert ABA.parsuj_mecz("<html>brak tabeli</html>") is None


def test_gbl_kolejka_nazwy_lacinka_kwarty_i_dogrywka():
    from zrodla.europa import GBL

    def gra(nr, kiedy, kluby, nazwy, wynik="", kwarty=""):
        return ('<div class="esake-program-game"><div class="one-col"><img src="/skn/clock.svg" style="x" class="mr-xs">' + kiedy + '</div>'
                f'<a href="/el/action/EsakegameView?idgame={nr}&mode=3"></a><div class="esake-program-game-final-score-wrapper"><div>'
                f'<span>{nazwy[0]}</span><img src="/dat/esaketeam/{kluby[0]}/photo.png"></div><div>{wynik}</div>'
                f'<div><img src="/dat/esaketeam/{kluby[1]}/photo.png"><span>{nazwy[1]}</span></div></div>'
                f'<div class="esake-program-game-hidden-row"><table>{kwarty}</table></div></div>')
    kw = "".join(f"<tr><td>{g}</td><td>{n}</td><td>{a}</td></tr>" for g, n, a in ((23, "Q1", 27), (19, "Q2", 12), (24, "Q3", 20), (14, "Q4", 21), (6, "ΟΤ1", 6), (18, "ΟΤ2", 7)))
    html = (gra("AA11", "Σαβ 7 Οκτ - 17:00", ("0000000C", "2A25C696"), ("ΠΑΟΚ", "ΠΡΟΜΗΘΕΑΣ<br/>ΠΑΤΡΑΣ"), "<span>104&nbsp;-&nbsp;93</span>", kw)
            + gra("BB22", "Κυρ 14 Ιαν - 13:00", ("2A25C696", "0000000C"), ("", "")))
    lista = GBL.parsuj_kolejke(html, 2023, "zasadniczy")
    assert [(m["nr"], m["g"], m["nazwa_g"], m["nazwa_a"], m["koniec"]) for m in lista] == [
        ("AA11", "0000000C", "PAOK", "PROMITHEAS PATRAS", True), ("BB22", "2A25C696", None, None, False)]
    assert lista[1]["start"].date().isoformat() == "2024-01-14"           # styczeń sezonu 2023/24
    m = azja.zbuduj(GBL, "Grecja GBL", 2023, lista[0], GBL.szczegoly(lista[0]))
    assert (m["pkt_g"], m["pkt_a"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["staty"]["dogrywki"], m["start_utc"]) == (104, 93, 80, 80, "OT", 2, "2023-10-07T14:00Z")
    assert GBL.latynka("Ολυμπιακός") == "OLYMPIAKOS"
