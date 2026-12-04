# Raport z testu na prawdziwych wynikach

Każdy mecz liczony wyłącznie z meczów rozegranych przed jego dniem. Bez kursów, braków i składów:
to test samego silnika (siła drużyn + symulacja).
Okres: 2024-07-19 do 2026-12-03. Meczów: 13606, typów: 817065.

## Ligi: skuteczność zwycięzców, błąd sumy i różnicy

Piłka: najbardziej prawdopodobny wynik 1X2. Hokej i koszykówka: zwycięzca z dogrywką.
Błąd = średni błąd bezwzględny (MAE); przesunięcie = prognoza minus wynik (0 = brak stałego błędu).

| dyscyplina | liga | meczow | trafnosc | blad_sumy | przes_sumy | blad_roznicy | przes_roznicy | remisy_prognoza | remisy_fakt |
|---|---|---|---|---|---|---|---|---|---|
| hokej | NHL | 3063 | 56,4% | 1,87 | -0,06 | 2,01 | +0,03 | 21,2% | 22,6% |
| koszykowka | Euroliga | 833 | 62,8% | 13,63 | -1,73 | 9,25 | +0,14 | 3,3% | 4,1% |
| koszykowka | NBA | 2787 | 68,0% | 14,90 | -0,13 | 10,99 | +0,19 | 4,3% | 4,6% |
| pilka | Bundesliga | 711 | 52,3% | 1,44 | -0,02 | 1,42 | -0,04 | 24,2% | 24,6% |
| pilka | Championship | 1320 | 46,0% | 1,23 | -0,02 | 1,22 | -0,00 | 26,6% | 27,2% |
| pilka | Ekstraklasa | 754 | 46,3% | 1,32 | -0,09 | 1,24 | +0,00 | 26,6% | 25,5% |
| pilka | Eredivisie | 738 | 52,3% | 1,38 | -0,06 | 1,39 | +0,04 | 24,3% | 25,9% |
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
| 0-10% | 5671 | 6,7% | 6,4% | -0,3 |
| 10-20% | 22198 | 15,9% | 15,7% | -0,2 |
| 20-30% | 44584 | 25,3% | 25,4% | +0,1 |
| 30-40% | 45641 | 34,9% | 34,5% | -0,4 |
| 40-50% | 38443 | 44,7% | 44,5% | -0,3 |
| 50-60% | 32005 | 55,0% | 55,0% | +0,1 |
| 60-70% | 32943 | 65,1% | 65,6% | +0,5 |
| 70-80% | 35474 | 74,7% | 74,8% | +0,1 |
| 80-90% | 18015 | 84,2% | 84,5% | +0,3 |
| 90-100% | 5222 | 93,4% | 94,0% | +0,5 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| 1X2 | 20769 | 0,8 | 148 | 84,8% | 83,8% |
| handicap | 41538 | 1,0 | 10076 | 88,4% | 89,2% |
| obie strzelą | 13846 | 2,6 | 0 | nan% | nan% |
| podwójna szansa | 20769 | 0,8 | 2798 | 85,3% | 86,5% |
| połowy: 1X2 | 37008 | 0,8 | 14 | 82,0% | 64,3% |
| połowy: suma | 49344 | 0,4 | 2661 | 83,5% | 83,4% |
| suma | 41538 | 0,6 | 3018 | 84,1% | 82,2% |
| suma drużyny | 55384 | 1,4 | 4522 | 85,3% | 86,1% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| Bundesliga | 2024 | 12838 | 1,7 |
| Bundesliga | 2025 | 12852 | 1,0 |
| Bundesliga | 2026 | 4158 | 0,8 |
| Championship | 2024 | 23184 | 0,7 |
| Championship | 2025 | 23184 | 0,6 |
| Championship | 2026 | 9072 | 1,0 |
| Ekstraklasa | 2024 | 8568 | 1,1 |
| Ekstraklasa | 2025 | 8568 | 1,9 |
| Ekstraklasa | 2026 | 3976 | 1,6 |
| Eredivisie | 2024 | 12852 | 0,6 |
| Eredivisie | 2025 | 12852 | 0,9 |
| Eredivisie | 2026 | 5292 | 2,0 |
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
| Championship | 1320 | 1,0491 | 1,0348 | 46,0% | 47,9% | 5,3 |
| Ekstraklasa | 754 | 1,0535 | 1,0365 | 46,3% | 46,8% | 5,8 |
| Eredivisie | 738 | 0,9819 | 0,9680 | 52,3% | 53,8% | 5,4 |
| La Liga | 901 | 0,9733 | 0,9503 | 52,3% | 55,0% | 4,9 |
| Ligue 1 | 720 | 0,9815 | 0,9636 | 51,8% | 54,4% | 5,3 |
| Premier League | 889 | 1,0018 | 0,9940 | 50,4% | 52,0% | 5,4 |
| Serie A | 890 | 0,9639 | 0,9534 | 54,6% | 55,5% | 5,0 |
