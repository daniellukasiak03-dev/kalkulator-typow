# Raport z testu na prawdziwych wynikach

Każdy mecz liczony wyłącznie z meczów rozegranych przed jego dniem. Bez kursów, braków i składów:
to test samego silnika (siła drużyn + symulacja).
Okres: 2024-07-19 do 2026-12-02. Meczów: 4865, typów: 193760.

## Ligi: skuteczność zwycięzców, błąd sumy i różnicy

Piłka: najbardziej prawdopodobny wynik 1X2. Hokej i koszykówka: zwycięzca z dogrywką.
Błąd = średni błąd bezwzględny (MAE); przesunięcie = prognoza minus wynik (0 = brak stałego błędu).

| dyscyplina | liga | meczow | trafnosc | blad_sumy | przes_sumy | blad_roznicy | przes_roznicy | remisy_prognoza | remisy_fakt |
|---|---|---|---|---|---|---|---|---|---|
| pilka | Bundesliga | 711 | 52,3% | 1,44 | -0,08 | 1,42 | -0,04 | 24,3% | 24,6% |
| pilka | Ekstraklasa | 754 | 45,9% | 1,32 | -0,09 | 1,24 | +0,00 | 26,4% | 25,5% |
| pilka | La Liga | 901 | 52,4% | 1,24 | -0,07 | 1,14 | -0,00 | 25,9% | 25,0% |
| pilka | Ligue 1 | 720 | 53,8% | 1,40 | -0,03 | 1,36 | -0,03 | 22,9% | 22,2% |
| pilka | Premier League | 889 | 49,7% | 1,30 | +0,11 | 1,27 | -0,01 | 24,3% | 26,2% |
| pilka | Serie A | 890 | 54,3% | 1,27 | -0,06 | 1,17 | +0,01 | 27,8% | 25,8% |

## Kalibracja: czy typy pokazane jako X% wchodzą w X%

### pilka (wszystkie rynki, błąd kalibracji 0,3 pp)

| p | typow | prognoza | weszlo | roznica_pp |
|---|---|---|---|---|
| 0-10% | 3157 | 7,0% | 6,3% | -0,7 |
| 10-20% | 14982 | 16,0% | 15,5% | -0,5 |
| 20-30% | 31183 | 25,2% | 25,1% | -0,1 |
| 30-40% | 31851 | 35,0% | 34,7% | -0,3 |
| 40-50% | 26875 | 44,8% | 44,5% | -0,3 |
| 50-60% | 22525 | 54,9% | 55,1% | +0,2 |
| 60-70% | 22909 | 65,1% | 65,6% | +0,6 |
| 70-80% | 24909 | 74,8% | 75,0% | +0,2 |
| 80-90% | 12343 | 84,1% | 84,6% | +0,5 |
| 90-100% | 3026 | 93,1% | 93,9% | +0,8 |

Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):

| grupa | typow | blad_kalibracji_pp | typy_80plus | prognoza_80plus | weszlo_80plus |
|---|---|---|---|---|---|
| 1X2 | 14595 | 1,3 | 40 | 83,5% | 77,5% |
| handicap | 29190 | 1,0 | 6927 | 88,0% | 89,0% |
| obie strzelą | 9730 | 2,4 | 0 | nan% | nan% |
| podwójna szansa | 14595 | 1,3 | 1655 | 84,5% | 86,9% |
| połowy: 1X2 | 24660 | 0,6 | 0 | nan% | nan% |
| połowy: suma | 32880 | 0,5 | 1764 | 83,2% | 83,3% |
| suma | 29190 | 0,6 | 2063 | 83,8% | 81,2% |
| suma drużyny | 38920 | 0,8 | 2920 | 84,8% | 85,7% |

Według ligi i sezonu:

| liga | sezon | typow | blad_kalibracji_pp |
|---|---|---|---|
| Bundesliga | 2024 | 12838 | 1,1 |
| Bundesliga | 2025 | 12852 | 1,1 |
| Bundesliga | 2026 | 4158 | 1,0 |
| Ekstraklasa | 2024 | 8568 | 0,9 |
| Ekstraklasa | 2025 | 8568 | 2,2 |
| Ekstraklasa | 2026 | 3976 | 1,7 |
| La Liga | 2024 | 15960 | 1,4 |
| La Liga | 2025 | 15960 | 1,7 |
| La Liga | 2026 | 5922 | 1,5 |
| Ligue 1 | 2024 | 12852 | 0,5 |
| Ligue 1 | 2025 | 12852 | 1,4 |
| Ligue 1 | 2026 | 4536 | 1,5 |
| Premier League | 2024 | 15960 | 0,6 |
| Premier League | 2025 | 15960 | 0,6 |
| Premier League | 2026 | 5418 | 0,4 |
| Serie A | 2024 | 15960 | 1,1 |
| Serie A | 2025 | 15960 | 0,4 |
| Serie A | 2026 | 5460 | 2,1 |

## Porównanie z kursami zamknięcia (piłka, 1X2)

Logloss: mniej = lepiej. Rynek zna składy i kontuzje, model na tym etapie nie.

| liga | meczow | logloss_model | logloss_rynek | trafnosc_model | trafnosc_rynek | sr_roznica_pp |
|---|---|---|---|---|---|---|
| Bundesliga | 711 | 1,0047 | 0,9719 | 52,3% | 54,7% | 5,8 |
| Ekstraklasa | 754 | 1,0549 | 1,0365 | 45,9% | 46,8% | 5,8 |
| La Liga | 901 | 0,9819 | 0,9503 | 52,4% | 55,0% | 5,5 |
| Ligue 1 | 720 | 0,9882 | 0,9636 | 53,8% | 54,4% | 5,9 |
| Premier League | 889 | 1,0089 | 0,9940 | 49,7% | 52,0% | 6,1 |
| Serie A | 890 | 0,9776 | 0,9534 | 54,3% | 55,5% | 6,0 |
