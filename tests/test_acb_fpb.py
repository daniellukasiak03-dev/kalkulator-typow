"""ACB (acb.com) i ligi portugalskie (fpb.pt): czytanie stron, dogrywki bez kwart, łączenie nazw drużyn."""
import json

from model import rynki
from zrodla import acb, fpb


def _strona_acb() -> str:
    druzyny = [{"id": 1, "clubId": 9, "fullName": "Real Madrid"}, {"id": 2, "clubId": 10, "fullName": "Kids&Us Manresa"}]
    mecz = lambda nr, g, a, pg, pa, kiedy, stan, kw: {"id": nr, "homeTeam": f"$4f:props:data:teams:{g}", "awayTeam": f"$4f:props:data:teams:{a}",
                                                    "homeTeamScore": pg, "awayTeamScore": pa, "startDateTime": kiedy,
                                                    "matchStatus": stan, "currentQuarter": kw}
    kolejki = [{"id": 1, "roundNumber": 1, "subphase": None, "matches": [
                   mecz(11, 0, 1, 90, 80, "2026-10-03T22:30:00Z", "FINALIZED", 4),
                   mecz(12, 1, 0, 101, 104, "2026-10-10T16:00:00Z", "FINALIZED", 6),
                   mecz(13, 0, 1, None, None, "2026-12-20T17:00:00Z", "NOT_STARTED", None)]},
               {"id": 2, "roundNumber": 35, "subphase": {"id": 293, "subphaseNumber": 1}, "matches": [
                   mecz(14, 1, 0, 70, 75, "2027-06-01T18:00:00Z", "FINALIZED", 4)]}]
    dane = json.dumps({"teams": druzyny, "rounds": kolejki}, separators=(",", ":"))
    return "<script>self.__next_f.push([1,\"" + dane.replace('"', '\\"') + "\"])</script>"


def test_acb_sezon_dogrywka_bez_kwart_i_terminarz():
    rozegrane, przyszle = acb.parsuj_sezon(_strona_acb(), 2026, "Hiszpania ACB", "2026-12-12")
    m = {x["id"]: x for x in rozegrane}
    assert set(m) == {"acb:11", "acb:12", "acb:14"} and [x["id"] for x in przyszle] == ["acb:13"]
    assert m["acb:11"]["data"] == "2026-10-04"                      # 22:30 UTC to już następny dzień w Madrycie
    assert (m["acb:11"]["reg_g"], m["acb:11"]["zakonczenie"]) == (90, "REG")
    assert m["acb:12"]["zakonczenie"] == "OT" and m["acb:12"]["staty"]["dogrywki"] == 2
    assert m["acb:12"]["reg_g"] is None and m["acb:12"]["reg_a"] is None    # wyniku po 4 kwartach nie znamy, więc go nie wpisujemy
    assert m["acb:14"]["typ"] == "playoff" and m["acb:11"]["typ"] == "zasadniczy"
    assert m["acb:12"]["staty"]["klub_g"] == 10 and acb.id_sezonu(2026) == 91


def test_dogrywka_bez_wyniku_po_4_kwartach_rozlicza_wynik_koncowy_i_remis():
    sym = rynki.symulacja_z_wyniku("koszykowka", 101, 104, None, None, None, None)
    assert int(sym.kon_g[0]) == 101 and int(sym.kon_a[0]) == 104
    assert int(sym.reg_g[0]) == int(sym.reg_a[0])                    # po 4 kwartach był remis


def _dzien_fpb(data: str, mecze: list[tuple]) -> str:
    html = f'<div class="day-wrapper appear-animation"><h3 class="date"> {data} </h3>'
    for nr, g, hg, a, ha, wynik in mecze:
        srodek = (f'<h3 class="results_text align-self-center "> {wynik[0]}</h3><h3 class="results_text right"> {wynik[1]}</h3>'
                  if isinstance(wynik, tuple) else f'<div class="hour align-self-center"><h3>{wynik} </h3></div>')
        html += (f'<a href="/ficha-de-jogo?internalID={nr}" class="game-wrapper-a"><img  alt="Logo {g} " src="{hg}">'
                 f'<span class="sigla">{g} </span><span class="fullName">{g} </span>{srodek}'
                 f'<img  alt="Logo {a} " src="{ha}"><span class="sigla">{a} </span><span class="fullName">{a} </span></a>')
    return html + "</div>"


def test_fpb_lista_meczow_i_kalendarz():
    html = _dzien_fpb("10 NOV 2026", [(416541, "Beira-Mar / Trevo", "h1.png", "Galitos QVIAGEM B", "h2.png", (41, 65))]) + \
           _dzien_fpb("11 DEZ 2026", [(418629, "BC Limiense", "h3.png", "CPN B ANTARTE", "h4.png", "21H00")])
    m = fpb.parsuj_dni(html)
    assert [(x["nr"], x["data"]) for x in m] == [("416541", "2026-11-10"), ("418629", "2026-12-11")]
    assert (m[0]["pkt_g"], m[0]["pkt_a"], m[0]["herb_a"]) == (41, 65, "h2.png")
    assert m[1]["godzina"] == "21:00" and "pkt_g" not in m[1]


def test_fpb_karta_meczu_kwarty_dogrywka_i_niezgodnosc():
    karta = ("<div>1ª Fase - Série C 5</div><div>10 NOV 2026</div><div>A</div><div>70</div><div>75</div><div>B</div>"
             "<span>Q1</span><b>15</b><i>- </i><b>20</b><span>Q2</span><b>20</b><i>- </i><b>15</b><span>Q3</span><b>10</b><i>- </i><b>15</b>"
             "<span>Q4</span><b>20</b><i>- </i><b>15</b><span>OT1</span><b>5</b><i>- </i><b>10</b><div>Juízes</div>")
    k = fpb.parsuj_karte(karta)
    assert k["kw_g"] == [15, 20, 10, 20] and k["dogr_a"] == [10] and k["faza"].startswith("1ª Fase")
    mecz = dict(pkt_g=70, pkt_a=75, staty={"dogrywki": 0, "karta": 0})
    pelny = fpb.uzupelnij_z_karty(mecz, k)
    assert (pelny["reg_g"], pelny["reg_a"], pelny["zakonczenie"], pelny["typ"]) == (65, 65, "OT", "zasadniczy")
    assert pelny["staty"]["karta"] == 1 and pelny["staty"]["dogrywki"] == 1
    assert fpb.uzupelnij_z_karty(dict(mecz, pkt_g=71), k) is None         # karta nie zgadza się z wynikiem: nie zgadujemy
    assert fpb.uzupelnij_z_karty(mecz, {}) is None
    final = fpb.uzupelnij_z_karty(dict(pkt_g=65, pkt_a=64, staty={}), dict(k, kw_a=[14, 20, 15, 15], dogr_g=[], dogr_a=[], faza="3ª Fase - Final Zona Norte"))
    assert final["typ"] == "playoff" and final["zakonczenie"] == "REG"


def test_fpb_nazwy_ze_zmiana_sponsora_lacza_sie_tylko_ostroznie():
    w = [("Galitos QVIAGEM B", "galitos.png", "2025-11-01"), ("Galitos QVIAGEM B", "galitos.png", "2026-04-01"),
         ("Galitos Barreiro B", "galitos.png", "2026-10-20"),            # ten sam herb, wspólne słowo, później: ta sama drużyna
         ("Galitos Barreiro", "galitos.png", "2026-10-21"),              # pierwszy zespół klubu: inna drużyna (bez „B")
         ("Sangalhos DC", "domyslny.png", "2025-11-01"), ("CD Póvoa", "domyslny.png", "2026-10-20"),      # wspólny herb, brak wspólnego słowa
         ("Vasco A", "vasco.png", "2026-10-03"), ("Vasco A", "vasco.png", "2026-10-10"),                  # dwa zespoły klubu
         ("Vasco Gama", "vasco.png", "2026-10-04"), ("Vasco Gama", "vasco.png", "2026-10-11"),              # grają w te same weekendy
         ("FC Porto", "porto.png", "2024-10-05"), ("FC Porto", "porto.png", "2026-11-22"),                 # nazwa wraca po sezonie
         ("Futebol Clube do Porto", "porto.png", "2025-10-04"), ("Futebol Clube do Porto", "porto.png", "2026-06-14")]
    assert fpb.lancuchy_nazw(w) == {"Galitos QVIAGEM B": "Galitos Barreiro B", "Futebol Clube do Porto": "FC Porto"}


def test_hockeytech_tercje_z_podsumowania_i_zachowanie_przy_odswiezeniu(tmp_path):
    from dane import baza
    from zrodla import hokej_ligi
    j = {"GC": {"Gamesummary": {"goalsByPeriod": {"home": {"1": 1, "2": 2, "3": 0, "OT1": 1}, "visitor": {"1": 0, "2": 2, "3": 1}}}}}
    assert hokej_ligi.parsuj_tercje(j) == ([1, 2, 0], [0, 2, 1])        # dogrywka nie wchodzi do tercji
    assert hokej_ligi.parsuj_tercje({"GC": {"Gamesummary": {}}}) is None
    con = baza.polacz(tmp_path / "t.sqlite")
    m = hokej_ligi._mecz("ht:ohl:1", "OHL", 2026, "2026-12-01", None, "A", "B", 4, 3, "OT")
    baza.zapisz_mecze(con, [dict(m, okresy_g=[1, 2, 0], okresy_a=[0, 2, 1])])
    nowe = [dict(m), dict(hokej_ligi._mecz("ht:ohl:2", "OHL", 2026, "2026-12-02", None, "A", "B", 2, 1, "REG"))]
    hokej_ligi.zachowaj_tercje(con, nowe)       # lista sezonu nie ma tercji: wcześniej pobrane nie mogą zniknąć
    assert nowe[0]["okresy_g"] == "[1, 2, 0]" and nowe[1]["okresy_g"] is None
