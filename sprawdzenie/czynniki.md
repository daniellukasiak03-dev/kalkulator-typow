# Czynniki zmierzone na wynikach

Wpływ w punktach / golach, z błędem standardowym. Reszta = wynik minus prognoza modelu.
„BRONI SIĘ" = efekt co najmniej 2.5 raza większy od błędu; reszta zostaje jako informacja.

Już wliczone do procentów (w tabeli widać dla nich tylko to, co zostało po wliczeniu, więc wynik bliski zera jest poprawny):

- piłka (wszystkie ligi): strzały w ocenie siły (waga 0,6)
- Euroliga: nic
- NBA: mecz dzień po dniu, forma z 5 meczów, braki zawodników rotacji
- NHL: mecz dzień po dniu

| Dyscyplina | Czynnik | Miara | Wpływ na różnicę (gosp.) | Wpływ na sumę | Meczów | Werdykt |
|---|---|---|---|---|---|---|
| Euroliga | Gospodarz dzień po dniu, gość wypoczęty | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 0 | tylko informacja |
| Euroliga | Gość dzień po dniu, gospodarz wypoczęty | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 0 | tylko informacja |
| Euroliga | Obie drużyny dzień po dniu | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 0 | tylko informacja |
| Euroliga | Różnica dni odpoczynku (gospodarz minus gość) | na 1 dzień różnicy | +0,24 ± 0,47 | -0,38 ± 0,69 | 829 | tylko informacja |
| Euroliga | Różnica liczby meczów w 4 dni | na 1 mecz różnicy | +3,57 ± 3,55 | +4,68 ± 5,23 | 833 | tylko informacja |
| Euroliga | Różnica liczby meczów w 7 dni | na 1 mecz różnicy | -0,67 ± 0,91 | -0,08 ± 1,34 | 833 | tylko informacja |
| Euroliga | Gość: 3. lub dalszy mecz wyjazdu z rzędu | średnia reszta w meczach z czynnikiem | -0,48 ± 1,36 | +4,37 ± 1,89 | 84 | tylko informacja |
| Euroliga | Gospodarz: pierwszy mecz u siebie po 4+ wyjazdach | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 14 | tylko informacja |
| Euroliga | Wysokość (mecz w Denver / Utah) | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 0 | tylko informacja |
| Euroliga | Braki zawodników rotacji (gospodarz minus gość) | na 1 pkt średniej zdobyczy zawodników, którzy grają ponad to, co model już zna | -0,01 ± 0,03 | +0,03 ± 0,05 | 688 | tylko informacja |
| Euroliga | Mecz bezpośredni z tego sezonu | na 1 pkt/gol niespodzianki w poprzednim meczu | -0,03 ± 0,06 | -0,21 ± 0,08 | 343 | BRONI SIĘ |
| Euroliga | Forma z 5 meczów ponad to, co widzi model | na 1 pkt/gol średniej niespodzianki | -0,07 ± 0,06 | -0,02 ± 0,09 | 760 | tylko informacja |
| Euroliga | Atut własnego obiektu osobno dla drużyny | korelacja sezon do sezonu (0 = brak powtarzalności); liczba = pary sezonów drużyn | -0,01 ± 0,21 | za mało danych | 25 | tylko informacja |
| NBA | Gospodarz dzień po dniu, gość wypoczęty | średnia reszta w meczach z czynnikiem | +0,05 ± 0,81 | +0,64 ± 1,09 | 330 | tylko informacja |
| NBA | Gość dzień po dniu, gospodarz wypoczęty | średnia reszta w meczach z czynnikiem | -0,85 ± 0,76 | +0,62 ± 1,03 | 351 | tylko informacja |
| NBA | Obie drużyny dzień po dniu | średnia reszta w meczach z czynnikiem | +0,23 ± 1,17 | -3,18 ± 1,51 | 161 | tylko informacja |
| NBA | Różnica dni odpoczynku (gospodarz minus gość) | na 1 dzień różnicy | -0,14 ± 0,28 | +0,31 ± 0,38 | 2787 | tylko informacja |
| NBA | Różnica liczby meczów w 4 dni | na 1 mecz różnicy | -0,05 ± 0,42 | -0,29 ± 0,56 | 2787 | tylko informacja |
| NBA | Różnica liczby meczów w 7 dni | na 1 mecz różnicy | -0,28 ± 0,39 | -0,41 ± 0,53 | 2787 | tylko informacja |
| NBA | Gość: 3. lub dalszy mecz wyjazdu z rzędu | średnia reszta w meczach z czynnikiem | -0,29 ± 0,50 | +1,17 ± 0,67 | 788 | tylko informacja |
| NBA | Gospodarz: pierwszy mecz u siebie po 4+ wyjazdach | średnia reszta w meczach z czynnikiem | -1,51 ± 0,98 | -0,67 ± 1,17 | 223 | tylko informacja |
| NBA | Wysokość (mecz w Denver / Utah) | średnia reszta w meczach z czynnikiem | -0,70 ± 1,08 | +2,77 ± 1,54 | 184 | tylko informacja |
| NBA | Podróż na mecz: gość minus gospodarz (od poprzedniego meczu, do 4 dni wstecz) | na 1000 km różnicy | +0,47 ± 0,25 | +0,69 ± 0,33 | 2638 | tylko informacja |
| NBA | Kilometry z ostatnich 7 dni: gość minus gospodarz | na 1000 km różnicy | +0,14 ± 0,11 | +0,05 ± 0,15 | 2726 | tylko informacja |
| NBA | Gość gra 2+ strefy czasowe na wschód od swojego miasta | średnia reszta w meczach z czynnikiem | +0,58 ± 0,72 | -0,53 ± 0,93 | 384 | tylko informacja |
| NBA | Gość gra 2+ strefy czasowe na zachód od swojego miasta | średnia reszta w meczach z czynnikiem | +0,64 ± 0,75 | +0,17 ± 0,93 | 391 | tylko informacja |
| NBA | Gość po podróży ponad 1500 km i dzień po dniu | średnia reszta w meczach z czynnikiem | -0,50 ± 2,09 | -0,58 ± 2,87 | 53 | tylko informacja |
| NBA | Braki zawodników rotacji (gospodarz minus gość) | na 1 pkt średniej zdobyczy zawodników, którzy grają ponad to, co model już zna | +0,03 ± 0,01 | +0,02 ± 0,01 | 2552 | BRONI SIĘ |
| NBA | Mecz bezpośredni z tego sezonu | na 1 pkt/gol niespodzianki w poprzednim meczu | +0,00 ± 0,02 | -0,01 ± 0,03 | 1680 | tylko informacja |
| NBA | Forma z 5 meczów ponad to, co widzi model | na 1 pkt/gol średniej niespodzianki | +0,00 ± 0,03 | -0,09 ± 0,04 | 2671 | tylko informacja |
| NBA | Atut własnego obiektu osobno dla drużyny | korelacja sezon do sezonu (0 = brak powtarzalności); liczba = pary sezonów drużyn | -0,13 ± 0,13 | za mało danych | 59 | tylko informacja |
| NHL | Gospodarz dzień po dniu, gość wypoczęty | średnia reszta w meczach z czynnikiem | +0,05 ± 0,21 | -0,23 ± 0,19 | 162 | tylko informacja |
| NHL | Gość dzień po dniu, gospodarz wypoczęty | średnia reszta w meczach z czynnikiem | +0,04 ± 0,11 | +0,03 ± 0,11 | 476 | tylko informacja |
| NHL | Obie drużyny dzień po dniu | średnia reszta w meczach z czynnikiem | +0,03 ± 0,21 | -0,19 ± 0,20 | 151 | tylko informacja |
| NHL | Różnica dni odpoczynku (gospodarz minus gość) | na 1 dzień różnicy | +0,04 ± 0,04 | +0,06 ± 0,04 | 3062 | tylko informacja |
| NHL | Różnica liczby meczów w 4 dni | na 1 mecz różnicy | -0,08 ± 0,08 | -0,12 ± 0,07 | 3063 | tylko informacja |
| NHL | Różnica liczby meczów w 7 dni | na 1 mecz różnicy | +0,03 ± 0,06 | -0,09 ± 0,06 | 3063 | tylko informacja |
| NHL | Gość: 3. lub dalszy mecz wyjazdu z rzędu | średnia reszta w meczach z czynnikiem | -0,03 ± 0,08 | +0,10 ± 0,08 | 978 | tylko informacja |
| NHL | Gospodarz: pierwszy mecz u siebie po 4+ wyjazdach | średnia reszta w meczach z czynnikiem | +0,03 ± 0,15 | -0,02 ± 0,13 | 281 | tylko informacja |
| NHL | Wysokość (mecz w Denver / Utah) | średnia reszta w meczach z czynnikiem | +0,15 ± 0,18 | +0,04 ± 0,17 | 189 | tylko informacja |
| NHL | Podróż na mecz: gość minus gospodarz (od poprzedniego meczu, do 4 dni wstecz) | na 1000 km różnicy | -0,04 ± 0,04 | -0,02 ± 0,04 | 2873 | tylko informacja |
| NHL | Kilometry z ostatnich 7 dni: gość minus gospodarz | na 1000 km różnicy | -0,04 ± 0,02 | -0,01 ± 0,02 | 3009 | tylko informacja |
| NHL | Gość gra 2+ strefy czasowe na wschód od swojego miasta | średnia reszta w meczach z czynnikiem | +0,03 ± 0,11 | -0,01 ± 0,11 | 509 | tylko informacja |
| NHL | Gość gra 2+ strefy czasowe na zachód od swojego miasta | średnia reszta w meczach z czynnikiem | -0,12 ± 0,11 | +0,11 ± 0,10 | 495 | tylko informacja |
| NHL | Gość po podróży ponad 1500 km i dzień po dniu | średnia reszta w meczach z czynnikiem | za mało danych | za mało danych | 6 | tylko informacja |
| NHL | Mecz bezpośredni z tego sezonu | na 1 pkt/gol niespodzianki w poprzednim meczu | +0,00 ± 0,02 | +0,02 ± 0,02 | 1742 | tylko informacja |
| NHL | Forma z 5 meczów ponad to, co widzi model | na 1 pkt/gol średniej niespodzianki | +0,02 ± 0,03 | +0,02 ± 0,03 | 2933 | tylko informacja |
| NHL | Przewaga strzałów z 10 meczów (w piłce: celnych) | na 1 strzał różnicy na mecz | +0,03 ± 0,01 | +0,00 ± 0,01 | 3058 | BRONI SIĘ |
| NHL | Atut własnego obiektu osobno dla drużyny | korelacja sezon do sezonu (0 = brak powtarzalności); liczba = pary sezonów drużyn | +0,16 ± 0,13 | za mało danych | 64 | tylko informacja |
| piłka (wszystkie ligi) | Różnica dni odpoczynku (tylko mecze ligowe) | na 1 dzień różnicy | -0,04 ± 0,02 | -0,02 ± 0,02 | 6867 | tylko informacja |
| piłka (wszystkie ligi) | Gospodarz grał 3 dni temu lub mniej, gość nie | średnia reszta w meczach z czynnikiem | +0,06 ± 0,10 | +0,10 ± 0,11 | 237 | tylko informacja |
| piłka (wszystkie ligi) | Sędzia: średnia niespodzianka sumy goli w jego wcześniejszych meczach (tylko Premier League) | na 1 gol średniej z co najmniej 15 meczów sędziego | +0,11 ± 0,15 | +0,10 ± 0,15 | 1294 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: deszcz w czasie meczu, 1 mm lub więcej (ligi z ESPN, bez Ekstraklasy; pogoda miasta w godzinie meczu i 2 następnych) | średnia reszta w meczach z czynnikiem | -0,06 ± 0,07 | +0,17 ± 0,07 | 492 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: ulewa w czasie meczu, 5 mm lub więcej | średnia reszta w meczach z czynnikiem | -0,09 ± 0,20 | +0,17 ± 0,22 | 68 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: mokro przed meczem (3 mm lub więcej w 6 godzin przed) | średnia reszta w meczach z czynnikiem | -0,14 ± 0,09 | +0,15 ± 0,08 | 355 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: wiatr | na 10 km/h średniego wiatru | +0,03 ± 0,03 | -0,04 ± 0,03 | 5528 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: mocny wiatr (średnio 30 km/h lub więcej) | średnia reszta w meczach z czynnikiem | +0,02 ± 0,15 | -0,16 ± 0,17 | 92 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: temperatura | na 10 stopni | +0,01 ± 0,03 | +0,05 ± 0,03 | 5528 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: zimno (3 stopnie lub mniej) | średnia reszta w meczach z czynnikiem | -0,15 ± 0,08 | -0,01 ± 0,08 | 388 | tylko informacja |
| piłka (wszystkie ligi) | Pogoda: upał (27 stopni lub więcej) | średnia reszta w meczach z czynnikiem | +0,18 ± 0,12 | +0,08 ± 0,13 | 166 | tylko informacja |
| piłka (wszystkie ligi) | Mecz bezpośredni z tego sezonu | na 1 pkt/gol niespodzianki w poprzednim meczu | +0,02 ± 0,02 | -0,01 ± 0,02 | 2918 | tylko informacja |
| piłka (wszystkie ligi) | Forma z 5 meczów ponad to, co widzi model | na 1 pkt/gol średniej niespodzianki | +0,00 ± 0,02 | -0,01 ± 0,02 | 6562 | tylko informacja |
| piłka (wszystkie ligi) | Przewaga strzałów z 10 meczów (w piłce: celnych) | na 1 strzał różnicy na mecz | -0,01 ± 0,01 | -0,00 ± 0,01 | 5927 | tylko informacja |
| piłka (wszystkie ligi) | Atut własnego obiektu osobno dla drużyny | korelacja sezon do sezonu (0 = brak powtarzalności); liczba = pary sezonów drużyn | +0,07 ± 0,08 | za mało danych | 167 | tylko informacja |
