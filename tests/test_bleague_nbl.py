"""B.League (bleague.jp) i NBL (ESPN): czytanie terminarza dnia i strony meczu, dogrywka, nazwy drużyn."""
import json

from zrodla import bleague, nba_espn


def _terminarz() -> str:
    def mecz(nr, gosp, gosc, wynik):
        punkty = (f'<span class="number home-score "><span>{wynik[0]}</span></span><span class="hifun"></span>'
                  f'<span class="number away-score gr"><span>{wynik[1]}</span></span>') if wynik else ""
        stan = "<span>FINAL</span>" if wynik else '<span class="text-link">見どころ</span>'
        return (f'<li class="list-item" id="{nr}"><div class="inner"><div class="game ">'
                f'<span class="team home"><span class="team-logo"><img alt="{gosp}"></span><span class="team-name">{gosp}</span></span>'
                f'<span class="point font-blg">{punkty}</span>'
                f'<span class="team away"><span class="team-name">{gosc}</span><span class="team-logo"><img alt="{gosc}"></span></span></div>'
                f'<div class="info"><span>愛知県 | IGアリ</span><span>14:05</span><div class="info-scorestate">{stan}</div></div></div></li>')
    return ('<select name="year"><option value="2026" >2026-27</option></select><select name="club"><option value="">すべて</option><option value="693" >秋田</option><option value="704" >千葉J</option></select>'
            '<span class="title">2026.12.12(土) </span>' + mecz(506638, "秋田", "千葉J", (91, 90))
            + '<span class="title">2026.12.13(日) </span>' + mecz(506654, "千葉J", "秋田", None))


def _strona_meczu(**zmiany) -> str:
    g = {"Code": 546, "ScheduleKey": 506638, "MaxPeriod": 4, "ConventionNameE": "Resona Group B.LEAGUE 2026-27 B.LEAGUE PREMIER LEAGUE GAME",
         "Year": 2026, "GameEndedFlg": True, "RecordFixedFlg": True, "GameDateTime": "1797051900",
         "HomeTeamID": "693", "HomeTeamNameE": "AKITA NORTHERN HAPPINETS", "HomeTeamScore01": 24, "HomeTeamScore02": 23,
         "HomeTeamScore03": 22, "HomeTeamScore04": 22, "HomeTeamScore": 91,
         "AwayTeamID": "704", "AwayTeamNameE": "CHIBAJETS", "AwayTeamScore01": 25, "AwayTeamScore02": 26,
         "AwayTeamScore03": 20, "AwayTeamScore04": 19, "AwayTeamScore": 90}
    g.update(zmiany)
    return '<script>_contexts.x = {"a": 1};_contexts.Game = ' + json.dumps(g) + ',"PlayByPlays":[{"Period":1}]</script>'


def test_bleague_terminarz_dnia():
    mecze, kluby = bleague.parsuj_dzien(_terminarz())
    assert kluby == {"秋田": 693, "千葉J": 704}
    assert [(m["klucz"], m["data"], m["koniec"], m["godzina"]) for m in mecze] == [
        (506638, "2026-12-12", True, "14:05"), (506654, "2026-12-13", False, "14:05")]
    assert (mecze[0]["gospodarz"], mecze[0]["gosc"]) == ("秋田", "千葉J")
    # strona jednego dnia nie ma nagłówka z datą: data pochodzi z zapytania
    bez = bleague.parsuj_dzien(_terminarz().replace('<span class="title">2026.12.12(土) </span>', ""), "2026-12-12")[0]
    assert bez[0]["data"] == "2026-12-12"


def test_bleague_mecz_kwarty_nazwy_i_czas_japonski():
    m = bleague.parsuj_mecz(_strona_meczu(), "Japonia B.League")
    assert (m["id"], m["sezon"], m["data"], m["start_utc"]) == ("bleague:506638", 2026, "2026-12-12", "2026-12-12T05:05Z")
    assert (m["gospodarz"], m["gosc"]) == ("Akita Northern Happinets", "Chiba Jets")
    assert (m["pkt_g"], m["pkt_a"], m["reg_g"], m["reg_a"], m["zakonczenie"], m["typ"]) == (91, 90, 91, 90, "REG", "zasadniczy")
    assert m["okresy_g"] == [24, 23, 22, 22] and m["staty"]["klub_a"] == 704


def test_bleague_dogrywka_playoff_i_zapisy_niespojne():
    ot = bleague.parsuj_mecz(_strona_meczu(GameCurrentPeriod=5, HomeTeamScore04=21, HomeTeamScore=99, AwayTeamScore=95,
                                           ConventionNameE="NISSAY B.LEAGUE CHAMPIONSHIP 2023-24"), "Japonia B.League")
    assert (ot["zakonczenie"], ot["reg_g"], ot["reg_a"], ot["pkt_g"], ot["typ"]) == ("OT", 90, 90, 99, "playoff")
    assert ot["staty"]["dogrywki"] == 1
    # kwarty nie sumują się do wyniku: zostaje wynik końcowy bez kwart
    zle = bleague.parsuj_mecz(_strona_meczu(HomeTeamScore01=30), "Japonia B.League")
    assert zle["okresy_g"] is None and (zle["reg_g"], zle["pkt_g"]) == (91, 91)
    # mecz w toku, remis w zapisie albo strona bez danych: nic nie zapisujemy
    assert bleague.parsuj_mecz(_strona_meczu(RecordFixedFlg=False), "x") is None
    assert bleague.parsuj_mecz(_strona_meczu(AwayTeamScore=91), "x") is None
    assert bleague.parsuj_mecz("<html></html>", "x") is None
    assert bleague.parsuj_mecz(_strona_meczu(ConventionNameE="B.LEAGUE ALL-STAR GAME 2024"), "x") is None
    # druga liga ma własne nazwy rozgrywek: mecz B2 nie trafia do najwyższej ligi i odwrotnie
    b2 = _strona_meczu(ConventionNameE="Resona Group B2 PLAYOFFS 2025-26")
    assert bleague.parsuj_mecz(b2, "x") is None and bleague.parsuj_mecz(b2, "Japonia B2", 2)["typ"] == "playoff"
    assert bleague.parsuj_mecz(_strona_meczu(), "Japonia B2", 2) is None
    assert bleague.parsuj_mecz(_strona_meczu(ConventionNameE="B.LEAGUE 2026-27 B.LEAGUE ONE LEAGUE GAME"), "Japonia B2", 2)["typ"] == "zasadniczy"


def test_nbl_w_espn_ma_pelne_nazwy_i_sezon_od_jesieni():
    u = nba_espn.ustawienia("Australia NBL")
    kwarty = lambda p: [{"value": float(x)} for x in p]
    j = {"events": [{"id": "401", "date": "2026-12-11T06:30Z", "season": {"year": 2027, "type": 2}, "competitions": [{
        "status": {"type": {"name": "STATUS_FINAL"}}, "competitors": [
            {"homeAway": "home", "score": "81", "team": {"id": "5", "abbreviation": "NZL", "displayName": "New Zealand Breakers"},
             "linescores": kwarty([18, 20, 12, 31])},
            {"homeAway": "away", "score": "87", "team": {"id": "9", "abbreviation": "SYD", "displayName": "Sydney Kings"},
             "linescores": kwarty([19, 33, 22, 13])}]}]}]}
    m = nba_espn.parsuj_dzien(j, "2026-12-11", u)[0]
    assert (m["liga"], m["sezon"], m["gospodarz"], m["gosc"], m["pkt_a"]) == ("Australia NBL", 2026, "New Zealand Breakers", "Sydney Kings", 87)
    assert m["staty"]["minuty"] == 40 and m["okresy_g"] == [18, 20, 12, 31]
