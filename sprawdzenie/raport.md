# Raport z testu na prawdziwych wynikach

Każdy mecz liczony wyłącznie z meczów rozegranych przed jego dniem. Bez kursów, braków i składów:
to test samego silnika (siła drużyn + symulacja).
Okres: 2024-05-14 do 2026-12-03. Meczów: 28807, typów: 1574191.

## Ligi: skuteczność zwycięzców, błąd sumy i różnicy

Piłka: najbardziej prawdopodobny wynik 1X2. Hokej i koszykówka: zwycięzca z dogrywką.
Błąd = średni błąd bezwzględny (MAE); przesunięcie = prognoza minus wynik (0 = brak stałego błędu).

| dyscyplina | liga | meczow | trafnosc | blad_sumy | przes_sumy | blad_roznicy | przes_roznicy | remisy_prognoza | remisy_fakt |
|---|---|---|---|---|---|---|---|---|---|
| hokej | AHL | 2664 | 56,6% | 1,85 | -0,05 | 2,04 | +0,01 | 21,5% | 21,8% |
| hokej | ECHL | 2395 | 57,9% | 1,87 | +0,05 | 2,03 | +0,01 | 20,4% | 21,5% |
| hokej | Liiga | 1190 | 57,1% | 1,76 | -0,04 | 1,96 | -0,01 | 21,4% | 22,0% |
| hokej | NHL | 3063 | 56,4% | 1,87 | -0,06 | 2,01 | +0,03 | 21,2% | 22,6% |
| hokej | OHL | 1627 | 62,3% | 2,07 | +0,14 | 2,32 | -0,06 | 18,7% | 19,5% |
| hokej | PWHL | 210 | 51,4% | 1,60 | +0,04 | 1,74 | -0,05 | 21,9% | 27,1% |
| hokej | QMJHL | 1375 | 60,9% | 2,05 | -0,02 | 2,30 | +0,04 | 18,8% | 19,7% |
| hokej | SHL | 878 | 60,3% | 1,79 | -0,05 | 1,94 | -0,02 | 19,8% | 20,8% |
| hokej | WHL | 1818 | 62,6% | 2,00 | +0,13 | 2,25 | +0,07 | 17,8% | 20,2% |
| koszykowka | EuroCup | 488 | 67,6% | 13,91 | -1,06 | 10,99 | -0,31 | 3,7% | 4,7% |
| koszykowka | Euroliga | 833 | 62,8% | 13,63 | -1,73 | 9,25 | +0,14 | 3,3% | 4,1% |
| koszykowka | G League | 1697 | 59,8% | 15,92 | -1,03 | 11,39 | +0,07 | 4,8% | 6,1% |
| koszykowka | NBA | 2787 | 68,0% | 14,90 | -0,13 | 10,99 | +0,19 | 4,3% | 4,6% |
| koszykowka | WNBA | 859 | 66,4% | 13,51 | -1,35 | 10,10 | -0,09 | 3,0% | 2,9% |
| pilka | Bundesliga | 711 | 52,3% | 1,44 | -0,02 | 1,42 | -0,04 | 24,2% | 24,6% |
| pilka | Championship | 1320 | 46,0% | 1,23 | -0,02 | 1,22 | -0,00 | 26,6% | 27,2% |
| pilka | Ekstraklasa | 754 | 46,3% | 1,32 | -0,09 | 1,24 | +0,00 | 26,6% | 25,5% |
| pilka | Eredivisie | 738 | 52,3% | 1,38 | -0,06 | 1,39 | +0,04 | 24,3% | 25,9% |
| pilka | La Liga | 901 | 52,3% | 1,25 | -0,03 | 1,12 | -0,00 | 25,9% | 25,0% |
| pilka | Ligue 1 | 720 | 51,8% | 1,40 | -0,02 | 1,35 | -0,04 | 23,1% | 22,2% |
| pilka | Premier League | 889 | 50,4% | 1,30 | +0,15 | 1,27 | -0,00 | 24,3% | 26,2% |
| pilka | Serie A | 890 | 54,6% | 1,27 | +0,00 | 1,15 | +0,02 | 27,8% | 25,8% |

## Kalibracja: czy typy pokazane jako X% wchodzą w X%

### hokej (wszystkie rynki, błąd kalibracji 0,6 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 3543 | 8,0% | 9,1% | +1,1 |
| 10-20% | 49341 | 16,1% | 17,2% | +1,2 |
| 20-30% | 86738 | 25,1% | 26,0% | +0,8 |
| 30-40% | 110833 | 34,9% | 35,4% | +0,5 |
| 40-50% | 98683 | 45,0% | 44,8% | -0,2 |
| 50-60% | 95484 | 54,9% | 55,1% | +0,2 |
| 60-70% | 85568 | 64,8% | 64,2% | -0,6 |
| 70-80% | 77809 | 75,2% | 74,2% | -0,9 |
| 80-90% | 49365 | 83,9% | 82,8% | -1,2 |
| 90-100% | 3551 | 92,0% | 90,9% | -1,1 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| 1X2 | 45660 | 0,8 | 10 | 81,8% | 70,0% |
| handicap | 60880 | 3,8 | 8572 | 84,5% | 80,2% |
| podwójna szansa | 45660 | 0,9 | 7377 | 82,0% | 80,4% |
| suma | 91320 | 0,6 | 2934 | 83,9% | 82,7% |
| suma drużyny | 182640 | 0,8 | 16846 | 85,0% | 83,4% |
| suma z dogrywką | 91320 | 0,8 | 5245 | 84,8% | 84,3% |
| tercje: 1X2 | 37665 | 0,1 | 0 | nan% | nan% |
| tercje: suma | 75330 | 1,3 | 11835 | 85,3% | 87,0% |
| zwycięzca | 30440 | 0,2 | 97 | 82,6% | 86,6% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| AHL | 2024 | 41472 | 0,9 |
| AHL | 2025 | 41472 | 0,9 |
| AHL | 2026 | 12960 | 1,8 |
| ECHL | 2024 | 37584 | 0,6 |
| ECHL | 2025 | 38880 | 0,8 |
| ECHL | 2026 | 9756 | 1,0 |
| Liiga | 2024 | 29538 | 0,6 |
| Liiga | 2025 | 29484 | 0,5 |
| Liiga | 2026 | 14112 | 1,6 |
| NHL | 2024 | 82656 | 0,4 |
| NHL | 2025 | 82656 | 0,4 |
| NHL | 2026 | 27657 | 1,0 |
| OHL | 2024 | 24480 | 1,1 |
| OHL | 2025 | 24408 | 1,7 |
| OHL | 2026 | 9684 | 1,3 |
| PWHL | 2024 | 3240 | 1,5 |
| PWHL | 2025 | 4320 | 1,0 |
| QMJHL | 2024 | 20736 | 1,4 |
| QMJHL | 2025 | 20664 | 0,3 |
| QMJHL | 2026 | 8100 | 3,3 |
| SHL | 2024 | 13104 | 2,3 |
| SHL | 2025 | 13104 | 1,3 |
| SHL | 2026 | 5400 | 1,9 |
| WHL | 2024 | 26928 | 0,3 |
| WHL | 2025 | 28152 | 0,7 |
| WHL | 2026 | 10368 | 3,9 |

### koszykowka (wszystkie rynki, błąd kalibracji 0,3 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 8182 | 5,0% | 5,7% | +0,6 |
| 10-20% | 79780 | 16,2% | 16,3% | +0,1 |
| 20-30% | 83631 | 24,6% | 24,7% | +0,1 |
| 30-40% | 74950 | 34,0% | 33,8% | -0,2 |
| 40-50% | 73160 | 47,5% | 48,3% | +0,8 |
| 50-60% | 73498 | 52,5% | 51,7% | -0,7 |
| 60-70% | 75045 | 66,0% | 66,2% | +0,2 |
| 70-80% | 83427 | 75,4% | 75,3% | -0,0 |
| 80-90% | 79876 | 83,8% | 83,7% | -0,1 |
| 90-100% | 1531 | 90,9% | 90,0% | -0,9 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| handicap | 93296 | 0,9 | 7222 | 82,4% | 83,0% |
| kwarty: handicap | 79968 | 0,6 | 457 | 80,6% | 77,7% |
| kwarty: suma | 79968 | 0,4 | 25386 | 84,1% | 84,1% |
| połowa: handicap | 66640 | 0,5 | 2098 | 81,6% | 80,7% |
| połowa: suma | 66640 | 0,6 | 13228 | 84,6% | 84,7% |
| remis po 4 kwartach | 6664 | 0,6 | 0 | nan% | nan% |
| suma | 93296 | 0,6 | 16357 | 85,7% | 85,1% |
| suma drużyny | 133280 | 0,6 | 16034 | 82,4% | 82,1% |
| zwycięzca | 13328 | 0,4 | 625 | 84,8% | 86,1% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| EuroCup | 2024 | 17100 | 0,9 |
| EuroCup | 2025 | 17100 | 1,3 |
| EuroCup | 2026 | 12160 | 1,0 |
| Euroliga | 2024 | 29070 | 1,4 |
| Euroliga | 2025 | 36100 | 0,7 |
| Euroliga | 2026 | 13965 | 1,0 |
| G League | 2024 | 73720 | 0,4 |
| G League | 2025 | 73720 | 1,1 |
| G League | 2026 | 13775 | 1,0 |
| NBA | 2024 | 116945 | 0,2 |
| NBA | 2025 | 116945 | 0,3 |
| NBA | 2026 | 30875 | 1,4 |
| WNBA | 2024 | 22895 | 0,2 |
| WNBA | 2025 | 27265 | 0,4 |
| WNBA | 2026 | 31445 | 0,8 |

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
