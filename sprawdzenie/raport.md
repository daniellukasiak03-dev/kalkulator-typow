# Raport z testu na prawdziwych wynikach

Każdy mecz liczony wyłącznie z meczów rozegranych przed jego dniem. Bez kursów, braków i składów:
to test samego silnika (siła drużyn + symulacja).
Okres: 2024-07-19 do 2026-12-03. Meczów: 11548, typów: 730629.

## Ligi: skuteczność zwycięzców, błąd sumy i różnicy

Piłka: najbardziej prawdopodobny wynik 1X2. Hokej i koszykówka: zwycięzca z dogrywką.
Błąd = średni błąd bezwzględny (MAE); przesunięcie = prognoza minus wynik (0 = brak stałego błędu).

| dyscyplina | liga | meczow | trafnosc | blad_sumy | przes_sumy | blad_roznicy | przes_roznicy | remisy_prognoza | remisy_fakt |
|---|---|---|---|---|---|---|---|---|---|
| hokej | NHL | 3063 | 56,4% | 1,87 | -0,06 | 2,01 | +0,03 | 21,2% | 22,6% |
| koszykowka | Euroliga | 833 | 62,8% | 13,63 | -1,73 | 9,25 | +0,14 | 3,3% | 4,1% |
| koszykowka | NBA | 2787 | 68,0% | 14,90 | -0,13 | 10,99 | +0,19 | 4,3% | 4,6% |
| pilka | Bundesliga | 711 | 52,3% | 1,44 | -0,02 | 1,42 | -0,04 | 24,2% | 24,6% |
| pilka | Ekstraklasa | 754 | 46,3% | 1,32 | -0,09 | 1,24 | +0,00 | 26,6% | 25,5% |
| pilka | La Liga | 901 | 52,3% | 1,25 | -0,03 | 1,12 | -0,00 | 25,9% | 25,0% |
| pilka | Ligue 1 | 720 | 51,8% | 1,40 | -0,02 | 1,35 | -0,04 | 23,1% | 22,2% |
| pilka | Premier League | 889 | 50,4% | 1,30 | +0,15 | 1,27 | -0,00 | 24,3% | 26,2% |
| pilka | Serie A | 890 | 54,6% | 1,27 | +0,00 | 1,15 | +0,02 | 27,8% | 25,8% |

## Kalibracja: czy typy pokazane jako X% wchodzą w X%

### hokej (wszystkie rynki, błąd kalibracji 0,3 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 373 | 9,3% | 11,0% | +1,7 |
| 10-20% | 14388 | 15,4% | 15,1% | -0,4 |
| 20-30% | 25395 | 25,7% | 25,9% | +0,3 |
| 30-40% | 42739 | 34,7% | 34,9% | +0,2 |
| 40-50% | 27282 | 44,9% | 44,5% | -0,3 |
| 50-60% | 24858 | 54,9% | 55,4% | +0,5 |
| 60-70% | 24322 | 64,7% | 64,4% | -0,3 |
| 70-80% | 18866 | 75,1% | 74,6% | -0,5 |
| 80-90% | 14372 | 84,6% | 84,9% | +0,4 |
| 90-100% | 374 | 90,7% | 89,0% | -1,7 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| 1X2 | 9189 | 1,4 | 0 | nan% | nan% |
| handicap | 12252 | 4,0 | 1597 | 83,8% | 79,4% |
| podwójna szansa | 9189 | 1,3 | 917 | 81,2% | 78,2% |
| suma | 18378 | 0,9 | 14 | 81,3% | 64,3% |
| suma drużyny | 36756 | 0,6 | 2881 | 83,5% | 82,9% |
| suma z dogrywką | 18378 | 2,2 | 444 | 81,8% | 79,1% |
| tercje: 1X2 | 27567 | 0,3 | 0 | nan% | nan% |
| tercje: suma | 55134 | 1,5 | 8891 | 85,8% | 87,8% |
| zwycięzca | 6126 | 1,7 | 2 | 82,8% | 100,0% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| NHL | 2024 | 82656 | 0,4 |
| NHL | 2025 | 82656 | 0,4 |
| NHL | 2026 | 27657 | 1,0 |

### koszykowka (wszystkie rynki, błąd kalibracji 0,2 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 4349 | 4,9% | 5,4% | +0,4 |
| 10-20% | 45360 | 16,1% | 16,2% | +0,1 |
| 20-30% | 44229 | 24,6% | 24,9% | +0,2 |
| 30-40% | 40474 | 33,8% | 33,7% | -0,1 |
| 40-50% | 39256 | 47,6% | 48,1% | +0,5 |
| 50-60% | 39440 | 52,4% | 51,9% | -0,5 |
| 60-70% | 40516 | 66,2% | 66,3% | +0,1 |
| 70-80% | 44117 | 75,4% | 75,2% | -0,2 |
| 80-90% | 45428 | 83,8% | 83,8% | -0,1 |
| 90-100% | 731 | 90,8% | 90,2% | -0,7 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| handicap | 50680 | 1,0 | 4260 | 82,6% | 83,3% |
| kwarty: handicap | 43440 | 0,8 | 283 | 80,6% | 77,7% |
| kwarty: suma | 43440 | 0,3 | 14237 | 84,0% | 84,1% |
| połowa: handicap | 36200 | 0,4 | 1030 | 81,6% | 81,5% |
| połowa: suma | 36200 | 0,6 | 7240 | 84,8% | 85,0% |
| remis po 4 kwartach | 3620 | 0,4 | 0 | nan% | nan% |
| suma | 50680 | 0,7 | 8603 | 86,1% | 85,5% |
| suma drużyny | 72400 | 0,5 | 10043 | 82,3% | 81,9% |
| zwycięzca | 7240 | 0,9 | 463 | 85,1% | 87,7% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| Euroliga | 2024 | 29070 | 1,4 |
| Euroliga | 2025 | 36100 | 0,7 |
| Euroliga | 2026 | 13965 | 1,0 |
| NBA | 2024 | 116945 | 0,2 |
| NBA | 2025 | 116945 | 0,3 |
| NBA | 2026 | 30875 | 1,4 |

### pilka (wszystkie rynki, błąd kalibracji 0,3 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 3966 | 6,7% | 6,4% | -0,2 |
| 10-20% | 15864 | 15,8% | 15,6% | -0,3 |
| 20-30% | 30192 | 25,3% | 25,4% | +0,2 |
| 30-40% | 30937 | 34,9% | 34,5% | -0,4 |
| 40-50% | 26764 | 44,8% | 44,5% | -0,3 |
| 50-60% | 22628 | 55,0% | 55,2% | +0,2 |
| 60-70% | 22551 | 65,1% | 65,6% | +0,5 |
| 70-80% | 24261 | 74,8% | 74,8% | -0,0 |
| 80-90% | 12935 | 84,2% | 84,5% | +0,3 |
| 90-100% | 3662 | 93,4% | 93,9% | +0,5 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| 1X2 | 14595 | 0,9 | 103 | 84,4% | 85,4% |
| handicap | 29190 | 1,1 | 7024 | 88,5% | 89,2% |
| obie strzelą | 9730 | 2,9 | 0 | nan% | nan% |
| podwójna szansa | 14595 | 0,9 | 2042 | 85,3% | 87,2% |
| połowy: 1X2 | 24660 | 0,6 | 8 | 81,4% | 62,5% |
| połowy: suma | 32880 | 0,5 | 1933 | 83,5% | 83,3% |
| suma | 29190 | 0,4 | 2175 | 84,1% | 82,3% |
| suma drużyny | 38920 | 1,3 | 3312 | 85,2% | 85,6% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| Bundesliga | 2024 | 12838 | 1,7 |
| Bundesliga | 2025 | 12852 | 1,0 |
| Bundesliga | 2026 | 4158 | 0,8 |
| Ekstraklasa | 2024 | 8568 | 1,1 |
| Ekstraklasa | 2025 | 8568 | 1,9 |
| Ekstraklasa | 2026 | 3976 | 1,6 |
| La Liga | 2024 | 15960 | 0,9 |
| La Liga | 2025 | 15960 | 1,3 |
| La Liga | 2026 | 5922 | 2,0 |
| Ligue 1 | 2024 | 12852 | 1,2 |
| Ligue 1 | 2025 | 12852 | 0,8 |
| Ligue 1 | 2026 | 4536 | 2,1 |
| Premier League | 2024 | 15960 | 0,4 |
| Premier League | 2025 | 15960 | 0,6 |
| Premier League | 2026 | 5418 | 1,2 |
| Serie A | 2024 | 15960 | 0,5 |
| Serie A | 2025 | 15960 | 0,7 |
| Serie A | 2026 | 5460 | 2,1 |

## Porównanie z kursami zamknięcia (piłka, 1X2)

Logloss: mniej = lepiej. Rynek zna składy i kontuzje, model na tym etapie nie.

| liga | meczow | logloss_model | logloss_rynek | trafnosc_model | trafnosc_rynek | sr_roznica_pp |
|---|---|---|---|---|---|---|
| Bundesliga | 711 | 0,9967 | 0,9719 | 52,3% | 54,7% | 5,6 |
| Ekstraklasa | 754 | 1,0535 | 1,0365 | 46,3% | 46,8% | 5,8 |
| La Liga | 901 | 0,9733 | 0,9503 | 52,3% | 55,0% | 4,9 |
| Ligue 1 | 720 | 0,9815 | 0,9636 | 51,8% | 54,4% | 5,3 |
| Premier League | 889 | 1,0018 | 0,9940 | 50,4% | 52,0% | 5,4 |
| Serie A | 890 | 0,9639 | 0,9534 | 54,6% | 55,5% | 5,0 |
