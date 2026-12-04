# Rynki zawodników NBA: sprawdzian na historii

Prognoza przed każdym meczem tylko z wcześniejszych meczów sezonu. Liczą się zawodnicy, którzy ZAGRALI (co najmniej 8 meczów w sezonie i średnio 15 minut): szansa jest warunkowa, zakłada występ w zwykłym wymiarze. Ustawienia dobrane na sezonie 2024/25, ocena na późniejszych.

Występów zawodników: 59994 (sezon decyzji 18896, późniejsze 22471).

## Błąd kalibracji według statystyki (pp)

| Statystyka | Typów (późniejsze) | Błąd (sezon decyzji) | Błąd (późniejsze) | Średni błąd bez okoliczności | Średni błąd z okolicznościami |
|---|---|---|---|---|---|
| punkty | 219690 | 1,52 | 1,22 | 4,96 | 4,88 |
| zbiórki | 221280 | 0,18 | 0,18 | 1,98 | 1,97 |
| asysty | 202190 | 0,31 | 0,29 | 1,47 | 1,46 |
| trafione trójki | 119780 | 0,66 | 0,52 | 0,98 | 0,98 |
| punkty + zbiórki + asysty | 223844 | 1,31 | 1,11 | 6,39 | 6,26 |

## Kalibracja, późniejsze sezony, wszystkie statystyki

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 26389 | 0,066 | 0,080 | +1,4 |
| 10-20% | 119121 | 0,154 | 0,157 | +0,3 |
| 20-30% | 123852 | 0,251 | 0,256 | +0,6 |
| 30-40% | 119341 | 0,347 | 0,341 | -0,6 |
| 40-50% | 104689 | 0,448 | 0,459 | +1,1 |
| 50-60% | 104689 | 0,552 | 0,541 | -1,1 |
| 60-70% | 119341 | 0,653 | 0,659 | +0,6 |
| 70-80% | 123852 | 0,749 | 0,744 | -0,6 |
| 80-90% | 119121 | 0,846 | 0,843 | -0,3 |
| 90-100% | 26389 | 0,934 | 0,920 | -1,4 |

## Gdy minuty odbiegają od zwykłych (późniejsze sezony, punkty)

To pokazuje, ile szansa jest warta, gdy zawodnik gra krócej lub dłużej niż zwykle (kontuzja w meczu, faule, wysokie prowadzenie). Tego przed meczem nie wiadomo.

| index | Występów | Punkty ponad oczekiwane |
|---|---|---|
| 8+ minut mniej | 2117 | -5,84 |
| 3-8 mniej | 4354 | -2,76 |
| jak zwykle (±3) | 8982 | -0,06 |
| 3-8 więcej | 5087 | 2,56 |
| 8+ więcej | 1931 | 5,38 |
