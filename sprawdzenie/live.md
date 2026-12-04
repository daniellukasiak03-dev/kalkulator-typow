# Sprawdzian trybu live na historii

Stan meczu brany jest z prawdziwych wyników części gry (w NHL także z minut goli), a szanse liczone są tak, jak w aplikacji w trakcie meczu. Prognoza sprzed meczu pochodzi z testu kroczącego (bez podglądania przyszłości).

Sezon 2024/25 służył do decyzji, późniejsze sezony do oceny.

## hokej

Błąd kalibracji (średnia różnica między szansą a częstością, w pp) według momentu i rynku:

| Moment | Rynek | Meczów | Błąd (sezon decyzji) | Błąd (późniejsze) |
|---|---|---|---|---|
| po 1. tercji | 1X2 | 3075 | 1,17 | 2,22 |
| po 1. tercji | suma: linia sprzed meczu | 3075 | 2,49 | 2,64 |
| po 1. tercji | suma: linie nad obecnym wynikiem | 3075 | 2,18 | 2,04 |
| po 1. tercji | zwycięzca | 3075 | 2,29 | 2,41 |
| po 2. tercji | 1X2 | 3075 | 1,26 | 1,69 |
| po 2. tercji | suma: linia sprzed meczu | 3075 | 1,38 | 2,93 |
| po 2. tercji | suma: linie nad obecnym wynikiem | 3075 | 2,11 | 1,47 |
| po 2. tercji | zwycięzca | 3075 | 1,35 | 2,21 |
| w połowie 1. tercji | 1X2 | 3075 | 1,03 | 1,50 |
| w połowie 1. tercji | suma: linia sprzed meczu | 3075 | 1,79 | 2,58 |
| w połowie 1. tercji | suma: linie nad obecnym wynikiem | 3075 | 1,40 | 1,58 |
| w połowie 1. tercji | zwycięzca | 3075 | 2,12 | 1,53 |
| w połowie 2. tercji | 1X2 | 3075 | 1,43 | 2,17 |
| w połowie 2. tercji | suma: linia sprzed meczu | 3075 | 3,03 | 2,31 |
| w połowie 2. tercji | suma: linie nad obecnym wynikiem | 3075 | 2,28 | 2,15 |
| w połowie 2. tercji | zwycięzca | 3075 | 1,68 | 1,27 |
| w połowie 3. tercji | 1X2 | 3075 | 1,62 | 1,74 |
| w połowie 3. tercji | suma: linia sprzed meczu | 3075 | 2,20 | 1,66 |
| w połowie 3. tercji | suma: linie nad obecnym wynikiem | 3075 | 5,82 | 4,13 |
| w połowie 3. tercji | zwycięzca | 3075 | 2,08 | 2,26 |

Wszystkie momenty razem, późniejsze sezony:

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 18662 | 0,041 | 0,036 | -0,5 |
| 10-20% | 12295 | 0,147 | 0,137 | -1,0 |
| 20-30% | 13151 | 0,246 | 0,253 | +0,7 |
| 30-40% | 13193 | 0,351 | 0,339 | -1,2 |
| 40-50% | 7216 | 0,445 | 0,441 | -0,4 |
| 50-60% | 6682 | 0,555 | 0,559 | +0,4 |
| 60-70% | 11545 | 0,648 | 0,655 | +0,7 |
| 70-80% | 7131 | 0,748 | 0,745 | -0,3 |
| 80-90% | 9392 | 0,855 | 0,872 | +1,6 |
| 90-100% | 14518 | 0,956 | 0,960 | +0,5 |

Czy dotychczasowa niespodzianka (wynik ponad prognozę) utrzymuje się w reszcie meczu ponad to, co już liczy symulacja: nachylenie 0 = nic nie zostało do poprawy, plus = model za mało ufa temu, co widać na boisku.

| Moment | Co | Sezony | Nachylenie | Meczów |
|---|---|---|---|---|
| po 1. tercji | różnica | sezon decyzji | +0,026 ± 0,019 | 1312 |
| po 1. tercji | różnica | późniejsze | -0,000 ± 0,016 | 1763 |
| po 1. tercji | suma | sezon decyzji | +0,028 ± 0,017 | 1312 |
| po 1. tercji | suma | późniejsze | -0,006 ± 0,015 | 1763 |
| po 2. tercji | różnica | sezon decyzji | +0,086 ± 0,040 | 1312 |
| po 2. tercji | różnica | późniejsze | +0,094 ± 0,033 | 1763 |
| po 2. tercji | suma | sezon decyzji | -0,002 ± 0,035 | 1312 |
| po 2. tercji | suma | późniejsze | -0,004 ± 0,030 | 1763 |
| w połowie 1. tercji | różnica | sezon decyzji | +0,006 ± 0,012 | 1312 |
| w połowie 1. tercji | różnica | późniejsze | +0,006 ± 0,010 | 1763 |
| w połowie 1. tercji | suma | sezon decyzji | +0,015 ± 0,012 | 1312 |
| w połowie 1. tercji | suma | późniejsze | +0,008 ± 0,009 | 1763 |
| w połowie 2. tercji | różnica | sezon decyzji | +0,024 ± 0,028 | 1312 |
| w połowie 2. tercji | różnica | późniejsze | +0,033 ± 0,023 | 1763 |
| w połowie 2. tercji | suma | sezon decyzji | +0,002 ± 0,024 | 1312 |
| w połowie 2. tercji | suma | późniejsze | -0,009 ± 0,022 | 1763 |
| w połowie 3. tercji | różnica | sezon decyzji | +0,301 ± 0,069 | 1312 |
| w połowie 3. tercji | różnica | późniejsze | +0,280 ± 0,060 | 1763 |
| w połowie 3. tercji | suma | sezon decyzji | +0,012 ± 0,061 | 1312 |
| w połowie 3. tercji | suma | późniejsze | -0,094 ± 0,051 | 1763 |

## koszykowka

Błąd kalibracji (średnia różnica między szansą a częstością, w pp) według momentu i rynku:

| Moment | Rynek | Meczów | Błąd (sezon decyzji) | Błąd (późniejsze) |
|---|---|---|---|---|
| po 1. kwarcie | handicap: linia sprzed meczu | 3620 | 1,89 | 1,44 |
| po 1. kwarcie | handicap: linia z chwili live | 3620 | 0,78 | 0,52 |
| po 1. kwarcie | suma: linia sprzed meczu | 3620 | 1,79 | 3,39 |
| po 1. kwarcie | suma: linia z chwili live | 3620 | 1,46 | 0,67 |
| po 1. kwarcie | zwycięzca | 3620 | 2,98 | 1,72 |
| po 2. kwarcie | handicap: linia sprzed meczu | 3620 | 1,51 | 1,36 |
| po 2. kwarcie | handicap: linia z chwili live | 3620 | 1,24 | 0,77 |
| po 2. kwarcie | suma: linia sprzed meczu | 3620 | 2,61 | 1,80 |
| po 2. kwarcie | suma: linia z chwili live | 3620 | 2,26 | 1,12 |
| po 2. kwarcie | zwycięzca | 3620 | 1,53 | 1,39 |
| po 3. kwarcie | handicap: linia sprzed meczu | 3620 | 0,65 | 1,27 |
| po 3. kwarcie | handicap: linia z chwili live | 3620 | 1,72 | 0,58 |
| po 3. kwarcie | suma: linia sprzed meczu | 3620 | 0,54 | 0,99 |
| po 3. kwarcie | suma: linia z chwili live | 3620 | 1,59 | 1,39 |
| po 3. kwarcie | zwycięzca | 3620 | 1,68 | 1,37 |

Wszystkie momenty razem, późniejsze sezony:

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 3923 | 0,039 | 0,038 | -0,1 |
| 10-20% | 3436 | 0,155 | 0,150 | -0,5 |
| 20-30% | 13309 | 0,257 | 0,265 | +0,8 |
| 30-40% | 18646 | 0,339 | 0,340 | +0,0 |
| 40-50% | 16838 | 0,472 | 0,475 | +0,3 |
| 50-60% | 17016 | 0,527 | 0,524 | -0,3 |
| 60-70% | 18692 | 0,661 | 0,660 | -0,0 |
| 70-80% | 13243 | 0,743 | 0,735 | -0,8 |
| 80-90% | 3449 | 0,844 | 0,849 | +0,5 |
| 90-100% | 3742 | 0,958 | 0,960 | +0,1 |

Czy dotychczasowa niespodzianka (wynik ponad prognozę) utrzymuje się w reszcie meczu ponad to, co już liczy symulacja: nachylenie 0 = nic nie zostało do poprawy, plus = model za mało ufa temu, co widać na boisku.

| Moment | Co | Sezony | Nachylenie | Meczów |
|---|---|---|---|---|
| po 1. kwarcie | różnica | sezon decyzji | +0,017 ± 0,013 | 1537 |
| po 1. kwarcie | różnica | późniejsze | +0,024 ± 0,011 | 2083 |
| po 1. kwarcie | suma | sezon decyzji | -0,008 ± 0,017 | 1537 |
| po 1. kwarcie | suma | późniejsze | +0,046 ± 0,014 | 2083 |
| po 2. kwarcie | różnica | sezon decyzji | +0,026 ± 0,026 | 1537 |
| po 2. kwarcie | różnica | późniejsze | +0,040 ± 0,021 | 2083 |
| po 2. kwarcie | suma | sezon decyzji | -0,017 ± 0,028 | 1537 |
| po 2. kwarcie | suma | późniejsze | +0,012 ± 0,023 | 2083 |
| po 3. kwarcie | różnica | sezon decyzji | +0,045 ± 0,047 | 1537 |
| po 3. kwarcie | różnica | późniejsze | +0,018 ± 0,040 | 2083 |
| po 3. kwarcie | suma | sezon decyzji | -0,002 ± 0,047 | 1537 |
| po 3. kwarcie | suma | późniejsze | +0,019 ± 0,039 | 2083 |

## pilka

Błąd kalibracji (średnia różnica między szansą a częstością, w pp) według momentu i rynku:

| Moment | Rynek | Meczów | Błąd (sezon decyzji) | Błąd (późniejsze) |
|---|---|---|---|---|
| po 1. połowie | 1X2 | 4110 | 2,16 | 1,16 |
| po 1. połowie | obie strzelą | 4110 | 1,32 | 1,64 |
| po 1. połowie | suma: linia sprzed meczu | 4110 | 1,49 | 2,39 |
| po 1. połowie | suma: linie nad obecnym wynikiem | 4110 | 1,53 | 1,09 |

Wszystkie momenty razem, późniejsze sezony:

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 2355 | 0,037 | 0,044 | +0,6 |
| 10-20% | 3651 | 0,160 | 0,160 | +0,1 |
| 20-30% | 4724 | 0,246 | 0,228 | -1,8 |
| 30-40% | 3083 | 0,351 | 0,368 | +1,7 |
| 40-50% | 3544 | 0,451 | 0,455 | +0,4 |
| 50-60% | 3267 | 0,547 | 0,546 | -0,1 |
| 60-70% | 2115 | 0,649 | 0,622 | -2,7 |
| 70-80% | 3833 | 0,754 | 0,769 | +1,5 |
| 80-90% | 2871 | 0,838 | 0,840 | +0,2 |
| 90-100% | 629 | 0,936 | 0,935 | -0,1 |

Czy dotychczasowa niespodzianka (wynik ponad prognozę) utrzymuje się w reszcie meczu ponad to, co już liczy symulacja: nachylenie 0 = nic nie zostało do poprawy, plus = model za mało ufa temu, co widać na boisku.

| Moment | Co | Sezony | Nachylenie | Meczów |
|---|---|---|---|---|
| po 1. połowie | różnica | sezon decyzji | -0,042 ± 0,022 | 1751 |
| po 1. połowie | różnica | późniejsze | -0,052 ± 0,018 | 2359 |
| po 1. połowie | suma | sezon decyzji | -0,003 ± 0,020 | 1751 |
| po 1. połowie | suma | późniejsze | +0,031 ± 0,018 | 2359 |
