# Kalkulator typów

Podajesz mecz, aplikacja liczy szansę każdego typu i pokazuje wszystkie od najwyższej.
Niczego nie odsiewa i nie poleca. Dyscypliny: koszykówka, hokej, piłka nożna.

**Stan: etap 5 z 5** (model, test na prawdziwych wynikach, pobieranie danych, strona w przeglądarce,
dziennik typów z kalibracją i bilansem po podatku, tryb live, kupon z cash-outem, rynki zawodników NBA,
kursy ze zrzutu ekranu, pogoda w meczach piłkarskich jako informacja).

## Start od zera

Wymagania: Windows, Python 3.11 lub nowszy, PowerShell, git.

```powershell
.\skrypty\instaluj.ps1      # środowisko i zależności
.\skrypty\odswiez.ps1       # pobranie danych (pierwszy raz ok. 40 minut, z czego Euroliga ok. 25)
.\skrypty\test.ps1          # testy + test na prawdziwych wynikach + tabela czynników
.\skrypty\start.ps1         # uruchamia aplikację i otwiera ją w przeglądarce
```

## Aplikacja w przeglądarce

`.\skrypty\start.ps1` uruchamia serwer i otwiera stronę `http://localhost:8000`. Okno PowerShella zostaw otwarte;
zatrzymanie: Ctrl+C. Po starcie skrypt wypisuje też adres dla telefonu (np. `http://192.168.1.20:8000`):
telefon musi być w tej samej sieci Wi-Fi co komputer. Przy pierwszym uruchomieniu Windows zapyta,
czy pozwolić Pythonowi na połączenia w sieci prywatnej: bez zgody strona działa tylko na komputerze.

- **Mecze**: terminarz na najbliższe dni, godziny w czasie lokalnym. Kliknięcie meczu liczy go.
- **Widok meczu**: prognoza wyniku, ostrzeżenia, braki zawodników, kursy z szansą modelu dla tego samego typu,
  własna linia (wpisujesz linię bukmachera, dostajesz szansę obu stron) i wszystkie typy od najwyższej szansy
  z przedziałem niepewności. Wybór rynku, okresu gry i wyszukiwanie tylko zawężają widok, niczego nie odrzucają.
- **Ręczne wpisy**: brak zawodnika i kurs dodajesz w widoku meczu; ręczny wpis wygrywa z pobranym, usuwasz go
  w sekcji „Twoje ręczne wpisy". Kurs można zapisać tylko dla meczu z terminarza.
- **Mecz trwa (tryb live)**: w widoku meczu podajesz część gry, czas i wynik, a wszystkie typy przeliczają się
  na resztę meczu (opis niżej).
- **Kupon**: przycisk K przy typie dodaje go do kuponu; zakładka Kupon liczy szansę całości, wypłatę i cash-out.
- **Rynki zawodników** (NBA): oczekiwane punkty, zbiórki, asysty i trójki oraz szansa dla wpisanej linii.
- **Kursy ze zrzutu ekranu**: w sekcji Kursy; rozpoznane kursy zapisują się dopiero po zaznaczeniu.
- **Tabele**: tabele lig piłkarskich; we własnej lidze także wpisywanie wyników.
- **Własny mecz**: dowolna para drużyn z ligi, która jest w bazie.
- **Dziennik**: twoje typy, trafność, bilans po podatku i kalibracja (opis niżej).
- **Dane**: stan każdej ligi i przycisk odświeżania (to samo co `odswiez.ps1`).

Strona nie ma hasła i jest widoczna dla każdego urządzenia w sieci domowej. Żeby działała tylko na komputerze,
ustaw w `config.toml` w sekcji `[serwer]` `adres = "127.0.0.1"`. Tam też zmienisz port.
Strona nie korzysta z niczego z internetu, więc bez sieci działa na ostatnich danych i pokazuje ich datę.
Ten sam mecz na tych samych danych daje zawsze te same procenty (stałe ziarno symulacji).

## Dziennik typów i kalibracja

- **Zapis**: przycisk + przy typie w widoku meczu (także przy własnej linii i przy kursie). Razem z typem zapisuje się
  szansa modelu z tej chwili i już się nie zmienia. Kurs, stawka i bukmacher są nieobowiązkowe: bez kursu i stawki
  typ liczy się do trafności i kalibracji, ale nie do bilansu.
- **Rozliczenie**: samo, gdy wynik meczu trafi do bazy przy odświeżaniu. Rozlicza ten sam kod, który liczy szansę typu,
  także typy na połowy, tercje i kwarty. Gdy źródło nie podało wyniku części gry (Ekstraklasa), typ czeka na wynik
  wpisany ręcznie. Wynik ustawiony ręcznie zawsze wygrywa z automatycznym.
- **Typ po fakcie**: gdy mecz ma już wynik w bazie, typu nie da się zapisać, bo szansa modelu byłaby policzona
  ze znajomością wyniku.
- **Bilans**: przy trafieniu wypłata to stawka x 0,88 x kurs (12% podatku od stawki), przy zwrocie wraca cała stawka.
  Nie jest liczony podatek 10% od pojedynczej wygranej powyżej 2280 zł.
- **Kalibracja twoich typów**: w koszykach co 10 punktów procentowych porównanie średniej szansy modelu z tym,
  ile typów weszło; osobno podział na dyscypliny, ligi i rynki. To typy wybrane przez ciebie, więc przy małej liczbie
  różnice mogą być przypadkiem.
- **Kalibracja wszystkich prognoz modelu**: przy każdym odświeżaniu (krok `prognozy`) aplikacja zapisuje szanse
  wszystkich typów dla meczów z terminarza zaczynających się w ciągu 36 godzin, a po meczu je rozlicza.
  To sprawdzian na żywo niezależny od twoich wyborów. Typy z jednego meczu zależą od siebie, dlatego obok liczby typów
  pokazana jest liczba meczów. Archiwum rośnie tylko wtedy, gdy dane są odświeżane codziennie.

## Tryb live, kupon i cash-out

**Tryb live.** To, co już się stało, jest stałe; losowana jest tylko reszta meczu z prognozy sprzed meczu.
Na starcie meczu procenty są takie same jak przed meczem. Podajesz: część gry, czas (piłka: minuta meczu,
hokej: minuta tercji, koszykówka: ile minut do końca kwarty), wynik i, jeśli chcesz typy na bieżącą część gry,
wynik z jej początku. Typy już rozstrzygnięte i typy na zakończone części gry znikają z listy.
Typ zapisany w dzienniku w trybie live dostaje notatkę ze stanem meczu.

Sprawdzian na historii (`python -m sprawdzenie.live`, wynik w `sprawdzenie\live.md`): stan po każdej zakończonej
części gry, a w NHL także w połowie tercji (z minut goli).

- Błąd kalibracji wynosi zwykle 1-3 pp, w koszykówce po poprawce niżej 0,5-3,4 pp.
- **Koszykówka**: suma punktów za mało ufała temu, co już padło. Wliczona poprawka z sezonu 2024/25
  (`live_przeniesienie` w `config.toml`): po trzech kwartach ok. 14% dotychczasowej nadwyżki tempa zostaje do końca.
  W późniejszych sezonach po poprawce nic nie zostało (nachylenie +0,02 ± 0,04). Dla różnicy punktów nic się nie obroniło.
- **Hokej, 3. tercja**: sumy nad obecnym wynikiem mylą się o 4-6 pp, a prowadzący wygrywa częściej, niż liczy model
  (gole do pustej bramki). To znana słabość, niepoprawiona.
- **Piłka**: prowadzący po 1. połowie wypada w 2. połowie nieco słabiej, niż liczy model (-0,05 ± 0,02 w późniejszych
  sezonach, w sezonie decyzji poniżej progu), więc poprawki nie ma.
- W połowie kwarty i połowy sprawdzić się nie da (w danych nie ma minut punktów i goli): tam czas jest po prostu
  dzielony proporcjonalnie.
- Tryb live nie zna czerwonych kartek, kar, fauli taktycznych, doliczonego czasu ani dogrywki w toku.

**Kupon.** Typy z jednego meczu liczone są razem na jednej symulacji (zależą od siebie), różne mecze mnożone
jak niezależne. Typ ze zwrotem liczy się jak kurs 1,00. Kurs kuponu to iloczyn kursów wpisanych przy typach
albo kurs łączny wpisany z kuponu bukmachera (przy kilku typach z jednego meczu bukmacher podaje własny).
Kupon pamięta przeglądarka, w której go ułożono (telefon i komputer mają osobne).

**Cash-out.** Wartość kuponu = szansa razy wypłata po podatku, także gdy mecze trwają (podajesz ich stan)
albo część typów jest już rozstrzygnięta (oznaczasz je ręcznie). Obok oferty bukmachera widać, ile procent tej
wartości stanowi. Aplikacja nie podpowiada, czy ofertę przyjąć.

## Rynki zawodników (NBA)

Oczekiwana wartość to średnia zawodnika z sezonu, w której nowsze mecze ważą więcej (waga spada o połowę po
10 meczach), poprawiona o dwie okoliczności, które obroniły się na sezonie 2024/25:

- **braki kolegów**: każde 10 punktów nieobecnych zawodników rotacji to ok. +5% punktów, +3% zbiórek, +4% asyst,
- **prognoza punktów drużyny** w tym meczu względem jej średniej z 20 meczów.

Gra u siebie i mecz dzień po dniu nie obroniły się, gdy liczyć je razem z powyższymi. Rozrzut wokół oczekiwanej
wartości jest zmierzony osobno dla każdej statystyki (przy punktach gwiazdy są względnie stabilniejsze niż rezerwowi).

Sprawdzian (`python -m sprawdzenie.zawodnicy`, wynik w `sprawdzenie\zawodnicy.md`), późniejsze sezony, ponad 22 tysiące
występów: błąd kalibracji punkty 1,2 pp, zbiórki 0,2, asysty 0,3, trójki 0,5, suma P+Z+A 1,1.

Zastrzeżenia:

- Szansa jest **warunkowa: zakłada, że zawodnik zagra w zwykłym wymiarze**. Gdy gra 8+ minut krócej niż zwykle,
  zdobywa średnio 5,8 pkt mniej od oczekiwań; tego przed meczem nie wiadomo.
- Test zna prawdziwe składy; aplikacja zna zgłoszone braki i to, kto nie grał w 8 ostatnich meczach drużyny.
- Zawodnik potrzebuje 8 meczów w sezonie i średnio 15 minut. Na początku sezonu rynków nie ma.
- Typów zawodników nie da się jeszcze zapisać w dzienniku ani dodać do kuponu.
- Tylko NBA: Euroliga ma w danych same punkty i minuty, NHL i piłka nie mają statystyk zawodników.

## Kursy ze zrzutu ekranu

W sekcji Kursy wybierasz obraz albo wklejasz tekst skopiowany ze strony bukmachera. Aplikacja pokazuje rozpoznane
kursy z szansą modelu i wierszem, z którego je odczytała; zapisuje tylko zaznaczone, jako twoje ręczne kursy.
Rozpoznaje proste zapisy: 1X2, zwycięzca, suma (powyżej / poniżej z linią) i handicap.

Obraz czyta **Tesseract**, osobny darmowy program. Instalacja raz:

```powershell
winget install UB-Mannheim.TesseractOCR
```

Gdy `tesseract.exe` jest w nietypowym miejscu, wpisz ścieżkę w `config.toml`, sekcja `[ocr]`. Bez Tesseracta działa
wklejanie tekstu. Instalacja z winget ma tylko język angielski: polskie litery wychodzą bez ogonków („Powyzej"),
co rozpoznawaniu kursów nie przeszkadza.

**Odczyt sprawdzony tylko na obrazie testowym** (tekst narysowany na jasnym i ciemnym tle), nie na prawdziwym zrzucie
od bukmachera. Sumy i handicapy odczytały się poprawnie. W wierszu „1 1,65 X 4,10 2 5,25" Tesseract zgubił
przecinki („1165 X 410"): taki wiersz aplikacja odtwarza jako propozycję niepewną, domyślnie niezaznaczoną.
Układy stron bukmacherów różnią się, więc część kursów trzeba będzie wpisać ręcznie.

## Pogoda i dodawanie lig piłkarskich

**Pogoda** pokazuje się w widoku meczu piłkarskiego pod prognozą: temperatura, opad i wiatr na czas meczu, z datą
pobrania. To tylko informacja: zmierzony wpływ na wyniki jest w granicach przypadku (liczby w części o czynnikach),
więc procentów nie zmienia. Pierwsze pobranie historii trwa kilkadziesiąt minut (`.\skrypty\odswiez.ps1 pogoda`),
potem codzienne odświeżanie dociąga tylko nowe mecze i prognozy.

**Nowa liga piłkarska z football-data.co.uk**: dopisz jej kod w `config.toml` w `[pilka] ligi` (np. `E1`
Championship, `N1` Eredivisie, `D2`, `I2`, `SP2`, `F2`, `B1`, `P1`, `SC0`, `T1`, `G1`) i kod ESPN w `[pilka.espn]`
(terminarz, kursy, miejsca meczów), potem uruchom odświeżanie i `python -m sprawdzenie.test_kroczacy "Nazwa ligi"`.
Championship i Eredivisie są dodane; błąd kalibracji w teście: 0,6-1,0 pp i 0,6-2,0 pp, jak w pozostałych ligach.

## Ligi hokejowe i koszykarskie poza NHL, NBA i Euroligą

Lista meczów ma zakładki **Piłka nożna / Hokej / Koszykówka**. Dodane są wszystkie ligi, dla których znalazłem
darmowe źródło z historią wyników: hokej AHL, ECHL, OHL, WHL, QMJHL, PWHL, Liiga, SHL; koszykówka EuroCup, WNBA, G League.

Liczy je ten sam model co NHL i NBA, z tymi samymi ustawieniami (dobranymi na NHL i NBA w sezonie 2024/25).
Błąd kalibracji w teście kroczącym (pp; sezony 2024/25, 2025/26, bieżący):

| Liga | Meczów | 2024/25 | 2025/26 | 2026/27 |
|---|---|---|---|---|
| NHL (porównanie) | 3063 | 0,4 | 0,4 | 1,0 |
| AHL | 2664 | 0,9 | 0,9 | 1,8 |
| ECHL | 2395 | 0,6 | 0,8 | 1,0 |
| Liiga | 1190 | 0,6 | 0,5 | 1,6 |
| SHL | 878 | 2,3 | 1,3 | 1,9 |
| OHL | 1627 | 1,1 | 1,7 | 1,3 |
| WHL | 1818 | 0,3 | 0,7 | 3,9 |
| QMJHL | 1375 | 1,4 | 0,3 | 3,3 |
| PWHL | 210 | 1,5 | 1,0 | sezon nie ruszył |
| NBA (porównanie) | 2787 | 0,2 | 0,3 | 1,4 |
| WNBA (sezony 2024, 2025, 2026) | 859 | 0,2 | 0,4 | 0,8 |
| G League | 1697 | 0,4 | 1,1 | 1,0 |
| EuroCup | 488 | 0,9 | 1,3 | 1,0 |

Czego w tych ligach nie ma:

- **Czynniki** (mecz dzień po dniu, forma, braki zawodników) są wyłączone: obroniły się w NHL / NBA, a w nowych ligach
  nie były mierzone. Braków zawodników i kursów aplikacja dla tych lig nie pobiera (kurs wpiszesz ręcznie lub ze zrzutu).
- **Tercje**: tylko w Lidze. W ligach z HockeyTech i w SHL źródło podaje sam wynik końcowy, więc typów na tercje nie ma.
- **Rynki zawodników**: nadal tylko NBA.
- **G League** ma własne przepisy (jeden rzut wolny wart 2 lub 3 punkty, dogrywka do określonej liczby punktów);
  model ich nie zna. Kalibracja wyszła dobrze, ale rynków na rzuty wolne i dogrywkę nie należy z niego brać.
- **WNBA i G League**: suma punktów zaniżona średnio o 1,0-1,4 pkt (jak w Eurolidze: punktów przybywa z sezonu na sezon).
- **PWHL**: 210 meczów w teście, więc jej kalibracja jest niepewna.
- Drużyny pokazane są skrótami ze źródeł (np. CLE, GR), jak w NBA i NHL.

**Czego nie udało się dodać** (brak darmowego źródła z historią, które umiałbym sprawdzić): KHL, czeska Extraliga,
DEL, liga szwajcarska, polska PHL; w koszykówce ACB, BBL, liga włoska, polska PLK, australijska NBL, NCAA
(ESPN ma NCAA, ale to ponad 350 drużyn i mecze na dwie połowy: wymaga osobnej pracy). Takie ligi hokejowe można
prowadzić ręcznie z listy wyników (`python -m zrodla.wlasne`).

## Liga bez źródeł: start z tabeli

Dla ligi piłkarskiej, której nie ma w żadnym źródle, wystarczą trzy rzeczy:

1. **Tabela u siebie i na wyjeździe** ze stanem na konkretny dzień (mecze, zwycięstwa, remisy, porażki, gole).
2. **Terminarz** pozostałych meczów (data, opcjonalnie godzina czasu polskiego, gospodarz, gość).
3. **Wyniki** wpisywane potem w zakładce **Tabele**: mecz przechodzi do historii, tabela i siła drużyn przeliczają się same.
   Wpisany wynik można cofnąć (mecz wraca na listę czekających).

Pliki CSV (średnik, przecinek albo tabulator):

```
druzyna;m_dom;z_dom;r_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;r_wyj;p_wyj;gz_wyj;gs_wyj
Orzeł;3;3;0;0;9;1;3;2;1;0;6;3
```

```
data;godzina;gospodarz;gosc
2026-12-12;15:00;Orzeł;Sokół
```

```powershell
.\.venv\Scripts\python.exe -m zrodla.wlasne tabela.csv --liga "IV liga" --dyscyplina pilka --tabela 2026-12-01
```

```powershell
.\.venv\Scripts\python.exe -m zrodla.wlasne terminarz.csv --liga "IV liga" --dyscyplina pilka --terminarz
```

Tabela z pomyłką nie zostanie zapisana: gole strzelone u siebie muszą się równać golom straconym na wyjeździe,
tak samo zwycięstwa, remisy i liczba meczów. Terminarz odrzuca nazwę drużyny, której nie ma w tabeli.

**Jak to liczy.** Z tabeli model zna gole i liczbę meczów każdej drużyny u siebie i na wyjeździe, ale nie zna rywali,
więc każdy mecz z tabeli traktuje jak mecz z przeciętną resztą ligi. Wyniki wpisane po dniu tabeli liczą się
normalnie (z rywalem i datą). Mecze sprzed dnia tabeli nie liczą się drugi raz.

**Ile się traci** (`python -m sprawdzenie.tabela_start`, wynik w `sprawdzenie\tabela_start.md`): na siedmiu ligach
z pełnymi danymi, sezony 2024/25 i 2025/26, udawałem ligę z samą tabelą po 1/4 i po 1/2 sezonu i prognozowałem resztę.

| | Logloss 1X2 | Trafność faworyta |
|---|---|---|
| pełna historia meczów | 1,001 - 1,005 | 50,6 - 50,9% |
| sama tabela + późniejsze wyniki | 1,012 - 1,013 | 50,0 - 50,4% |
| bez wiedzy o drużynach | 1,076 - 1,078 | 42,1 - 42,9% |

Tabela daje więc większość tego, co pełna historia. Błąd kalibracji jest taki sam (2,2 - 2,3 pp w tym sprawdzianie).
To sprawdzian na dużych ligach: w lidze niszowej może być inaczej (większe różnice między drużynami, częstsze
zmiany składów), a **kalibracji samej ligi niszowej nie da się sprawdzić**, bo nie ma jej historii. Aplikacja
ostrzega o tym przy każdym meczu takiej ligi.

Ograniczenia: tylko piłka (tabela hokejowa miesza gole z dogrywek i karnych z regulaminowymi; hokej wymaga listy
wyników); typy na połowy dopiero od 30 meczów z wpisanym wynikiem do przerwy; bez kursów, braków i pogody
(kursy wpisujesz ręcznie albo ze zrzutu); tabela nie stosuje meczów bezpośrednich przy równej liczbie punktów.

Zakładka **Tabele** pokazuje też tabele wszystkich pobieranych lig piłkarskich (ogółem, u siebie, na wyjeździe).

## Wiersz poleceń

Liczenie meczu (gospodarz pierwszy; wystarczy fragment nazwy):

```powershell
.\.venv\Scripts\python.exe licz.py NBA BOS LAL
.\.venv\Scripts\python.exe licz.py "Premier League" Arsenal Chelsea --ile 60
.\.venv\Scripts\python.exe licz.py NHL TOR MTL --grupa suma
.\.venv\Scripts\python.exe licz.py NBA BOS LAL --data 2026-12-06
```

Gdy mecz jest w pobranym terminarzu, data, braki zawodników i kursy pokażą się same.
`--data` podajesz tylko dla meczu spoza terminarza (domyślnie dziś): od dnia zależy, czy któraś drużyna gra dzień po dniu.
Pierwsze liczenie meczu NBA trwa dłużej, bo forma i składy odtwarzane są z całej historii; potem liczą się tylko nowe dni.

Pozostałe polecenia:

| Co | Polecenie |
|---|---|
| Codzienne odświeżanie w Harmonogramie zadań | `.\skrypty\harmonogram.ps1 -Godzina 07:30` |
| Odświeżenie jednego źródła | `.\skrypty\odswiez.ps1 nhl` (pilka / nhl / hokej / nba / koszykowka / euroliga / terminarz / braki / pogoda / prognozy) |
| Własna liga z pliku | `.\.venv\Scripts\python.exe -m zrodla.wlasne wyniki.csv --liga "III liga" --dyscyplina pilka` |
| Liga z tabeli i terminarz | `-m zrodla.wlasne tabela.csv --liga ... --tabela 2026-12-01` oraz `... terminarz.csv --terminarz` (opis wyżej) |
| Własna liga wklejona | to samo z `--wklej` zamiast pliku (wklej wiersze, zakończ Ctrl+Z i Enter) |
| Ręczna poprawka braku | `.\.venv\Scripts\python.exe -m dane.reczne brak NBA BOS "Jayson Tatum" "nie gra"` |
| Ręczny kurs | `.\.venv\Scripts\python.exe -m dane.reczne kurs <id meczu> suma powyzej 215.5 1.85` |
| Lista ręcznych poprawek | `.\.venv\Scripts\python.exe -m dane.reczne lista` |
| Kopia bazy | `.\skrypty\kopia.ps1` (plik w `dane\kopie\`) |
| Tylko szybkie testy | `.\skrypty\test.ps1 -TylkoSzybkie` |
| Dobór ustawień modelu | `.\.venv\Scripts\python.exe -m sprawdzenie.strojenie NHL k_prior=10,30` |

Bez internetu wszystko działa na ostatnich danych z bazy. `licz.py` pokazuje, do kiedy sięgają dane,
i ostrzega, gdy są starsze niż 3 dni.

## Struktura

```
model/        silnik: sila.py (siła drużyn), symulacja.py, rynki.py (typy, kombinacje, podatek),
              terminarz.py (mecz dzień po dniu), forma.py (forma z 5 meczów), braki.py (braki zawodników),
              online.py (współczynniki formy i braków uczone z prognoz sprzed meczu),
              live.py (mecz w trakcie), zawodnicy.py (rynki zawodników), podroze.py (odległości i strefy czasowe)
zrodla/       jedno źródło = jeden plik: pilka_csv.py, pilka_espn.py, nhl.py, nba_espn.py, euroliga.py,
              kontuzje_espn.py, wlasne.py (import CSV); odswiez.py uruchamia wszystkie
dane/         baza.py (SQLite, każda linia ma datę pobrania), reczne.py (ręczne poprawki), kopia.py;
              plik bazy nie trafia do repozytorium
sprawdzenie/  test_kroczacy.py, raport.py, czynniki.py, strojenie.py, live.py, zawodnicy.py;
              wyniki: raport.md, czynniki.md, live.md, zawodnicy.md
tests/        pytest: model, parsery źródeł i serwer strony (bez internetu)
dziennik/     wpisy.py (dziennik typów, rozliczanie, bilans, kalibracja), archiwum.py (prognozy przed meczem)
aplikacja/    serwer.py (FastAPI), obliczenia.py (liczy mecz raz i pamięta; live, kupon, zawodnicy),
              zrzut.py (kursy z obrazu lub tekstu), strona/ (HTML, CSS, JS bez bibliotek)
skrypty/      PowerShell: start, instalacja, odświeżanie, harmonogram, testy, kopia
config.toml   ustawienia; klucze API (gdy będą potrzebne) w pliku .env poza repozytorium
licz.py       szanse wszystkich typów dla jednego meczu
```

## Jak liczy silnik

- **Siła drużyn** z wyników czasu regulaminowego, z poprawką na rywali, większą wagą nowszych meczów
  i ściąganiem do średniej ligi przy małej liczbie danych. Dogrywki nie są doliczane drugi raz.
- **Piłka i hokej**: gole z rozkładu Poissona, poprawka na remisy dopasowywana do danych ligi.
  W piłce siła liczona z mieszanki goli i strzałów celnych.
- **Hokej**: osobno 60 minut, osobno dogrywka i karne (szansa w dogrywce zależy od siły drużyn tylko tyle,
  ile widać w danych).
- **Koszykówka**: posiadania i skuteczność obu drużyn, każde posiadanie kończy się 3, 2, 1 lub 0 punktami,
  więc więcej trójek daje większy rozrzut. Z danych brane są: profil kwart, rozrzut w kwarcie,
  oddawanie przewagi przez prowadzącego w kolejnych kwartach i częstość dogrywek.
- **Czynniki zmieniające procenty** (tylko te, które obroniły się na danych; lista w `config.toml`):
  - *mecz dzień po dniu* (NBA, NHL): drużyna grająca drugi dzień z rzędu przeciw wypoczętej traci
    ok. 2,4 pkt w NBA i ok. 0,3 gola w NHL. Wielkość uczy się z danych przy każdym liczeniu.
    Różnica dni odpoczynku i liczba meczów w 4 dni to ta sama informacja, więc nie są doliczane drugi raz.
  - *forma z 5 meczów* (NBA): o ile drużyna ostatnio grała lepiej lub gorzej, niż model przewidywał przed meczem.
  - *braki zawodników* (NBA): opis niżej.
  - Wszystkie przesuwają tylko różnicę. Wpływu b2b i formy na sumę w danych nie widać; wpływ braków na sumę
    nie był jeszcze mierzony.
  - Pozostałe czynniki z `sprawdzenie\czynniki.md` są tylko informacją.
- **Braki zawodników (NBA)**. Ze statystyk meczów aplikacja wie, kto w tym sezonie grał i ile zdobywał.
  Rotacja drużyny to zawodnicy z jej ostatnich 20 meczów grający średnio co najmniej 12 minut.
  Dla każdego liczone jest: średnia punktów, gdy gra (`m`), i część meczów, w których grał (`a`).
  Ocena siły drużyny już zawiera go w `a` meczów, więc gdy nie gra, drużynie ubywa `m x a`, a gdy gra, przybywa
  `m x (1 - a)`. Dlatego zawodnik nieobecny od dawna prawie nic nie zmienia (model już to wie), a powrót ważnego
  gracza działa na plus. Ile punktów różnicy daje jeden taki punkt, uczy się z danych (obecnie ok. 0,09),
  razem z formą w jednej regresji, żeby nie liczyć tej samej informacji dwa razy.
  - Decyzja na sezonie 2024/25: błąd prognozy różnicy 14,07 -> 13,87 pkt, strata logarytmiczna zwycięzcy
    0,6030 -> 0,5954. Późniejsze sezony (ocena): 14,57 -> 14,25 i 0,6070 -> 0,5952. Trafność zwycięzcy 67,0% -> 68,0%.
  - Forma po dodaniu braków waży o ok. jedną piątą mniej, ale nadal coś dodaje, więc zostaje.
  - **Zastrzeżenie**: w teście „nie gra" znaczy „naprawdę nie zagrał", łącznie z decyzjami ogłoszonymi tuż przed
    meczem. Na żywo aplikacja zna tylko zgłoszone braki z porannego pobrania, więc zysk będzie mniejszy niż w teście.
    Ile mniejszy, pokaże archiwum prognoz (zakładka Dziennik) i rosnąca historia pobranych list braków.
  - Liczy się tylko status „nie gra". „Niepewny" nie zmienia procentów, bo nie ma jeszcze danych, jak często tacy
    zawodnicy grają; jeśli wiesz, że nie zagra, zmień status ręcznie. Ręczny wpis rozpoznawany jest po nazwisku
    takim jak w statystykach meczów.
  - Miara nie odróżnia obrońcy od strzelca o tej samej średniej punktów i nie wie, kto wchodzi w zastępstwie.
  - **Euroliga**: ta sama miara nie dała nic (współczynnik bliski zera, 833 mecze), więc braki są tam tylko informacją.
    **NHL i piłka**: w bazie nie ma statystyk zawodników, więc wpływu nie da się zmierzyć; braki są tylko informacją.
- **Symulacja**: 20 tysięcy przebiegów meczu. Każdy typ to zbiór przebiegów, w których wchodzi,
  więc kombinacje z jednego meczu liczone są wspólnie, a nie przez mnożenie.
- **Przedział niepewności 80%** przy każdej szansie: jak bardzo szansa zmienia się w granicach niepewności
  oceny drużyn. Szerszy przy małej liczbie meczów.

## Sprawdzenie

`.\skrypty\test.ps1` liczy każdy mecz wyłącznie z meczów sprzed jego dnia i zapisuje:

- `sprawdzenie\raport.md`: kalibracja w przedziałach, błąd sumy i różnicy, skuteczność zwycięzców,
  porównanie z kursami zamknięcia (piłka),
- `sprawdzenie\czynniki.md`: tabela czynnik, wpływ, liczba meczów, werdykt.

Osobno uruchamiane (trwają kilkanaście minut): `python -m sprawdzenie.live` i `python -m sprawdzenie.zawodnicy`.

**Czynniki z etapu 5** (wszystkie zostały tylko informacją, żaden nie zmienia procentów):

- *Podróże* (NBA, NHL; odległości między miastami): podróż gościa dłuższa o 1000 km to w NBA +0,47 ± 0,25 pkt
  dla gospodarza, w NHL -0,04 ± 0,04 gola. Kilometry z 7 dni i gra 2+ strefy czasowe od domu: bez efektu.
- *Zmęczenie* poza meczem dzień po dniu (dni odpoczynku, mecze w 4 i 7 dni, długi wyjazd): bez efektu, zmierzone wcześniej.
- *Sędzia* (tylko Premier League, bo tylko tam jest w danych): sędzia, u którego dotąd padało więcej goli, niż liczył
  model, nie zapowiada kolejnych (+0,17 ± 0,20, 550 meczów).
- *Pogoda* (piłka, ligi z ESPN; pogoda miasta w godzinie meczu i dwóch następnych; 5528 meczów, z tego 2609
  z sezonu decyzji 2024/25): nic się nie obroniło. W sezonie 2024/25 najbliżej progu było „mokro przed meczem"
  (3 mm lub więcej w 6 godzin): -0,25 ± 0,13 gola dla gospodarza, ale w późniejszych sezonach efektu nie ma
  (-0,03 ± 0,12). Deszcz w czasie meczu (1 mm lub więcej) to więcej goli o +0,18 ± 0,11 w 2024/25 i +0,15 ± 0,10
  później, razem +0,17 ± 0,07 na 492 meczach: kierunek się powtarza, ale to nadal poniżej progu 2,5 błędu,
  więc sumy nie zmienia. Wiatr, zimno i upał: bez mierzalnego wpływu.
  Aplikacja nie wie, czy stadion ma zamykany dach, a pogoda jest dla miasta, nie dla stadionu.

Ustawienia modelu dobrane są tylko na sezonie 2024/25. Sezony 2025/26 i 2026/27 służą do oceny.

## Co pobiera się samo, co ręcznie, czego nie ma

**Samo:**

| Źródło | Ligi | Co | Ograniczenia |
|---|---|---|---|
| football-data.co.uk (CSV) | Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1, Eredivisie | wyniki, połowy, strzały, rożne, kartki, sędzia, kursy z zamknięciem | aktualizowane 2 razy w tygodniu |
| football-data.co.uk (CSV) | Ekstraklasa | wynik końcowy i kursy zamknięcia; terminarz tylko najbliższej kolejki, gdy jest w pliku | bez połów i statystyk |
| ESPN (nieoficjalne JSON) | ligi piłkarskie poza Ekstraklasą | terminarz na 14 dni, kursy 1X2 i sumy (DraftKings); miasto stadionu każdego meczu | nazwy drużyn dopasowywane z rozegranych meczów (patrz niżej) |
| Open-Meteo (bez klucza) | ligi piłkarskie poza Ekstraklasą | pogoda w czasie meczu: archiwum dla rozegranych, prognoza na 14 dni dla nadchodzących (w mieście, w którym gospodarz zwykle gra) | archiwum ma ok. 6 dni opóźnienia; przy dużym pobraniu serwer zrywa połączenia i reszta dociąga się przy następnym odświeżaniu |
| api-web.nhle.com | NHL | wyniki z tercjami, dogrywki i karne, strzały, każdy gol; terminarz na 2 tygodnie | kursów brak |
| ESPN (nieoficjalne JSON) | NBA | wyniki z kwartami, statystyki drużyn i zawodników; terminarz na 10 dni; kursy: zwycięzca, handicap, suma (DraftKings) | kursy pojawiają się 1-2 dni przed meczem |
| ESPN (nieoficjalne JSON) | NBA, NHL | lista kontuzji i zawieszeń: status, uraz, przewidywany powrót | to ogłoszone braki, nie potwierdzony skład |
| api-live.euroleague.net (oficjalne, publiczne) | Euroliga | wyniki z kwartami i dogrywkami, statystyki drużyn i zawodników, terminarz do końca sezonu | limit zapytań: jedno na sekundę, pierwsze pobranie ok. 25 minut |
| api-live.euroleague.net | EuroCup | to samo co Euroliga (to samo API, kod rozgrywek U) | jak Euroliga |
| ESPN (nieoficjalne JSON) | WNBA, G League | wyniki z kwartami, statystyki drużyn i zawodników, terminarz na 10 dni | kursów zwykle brak; WNBA gra od maja do października |
| HockeyTech (API stron lig, publiczne klucze) | AHL, ECHL, OHL, WHL, QMJHL, PWHL | wynik końcowy, dogrywka / karne, terminarz na 14 dni | **bez goli w tercjach i bez strzałów**, kursów brak |
| liiga.fi (API strony ligi) | Liiga (Finlandia) | wynik, dogrywka / karne, gole w tercjach, terminarz na 14 dni | kursów brak |
| shl.se (API strony ligi) | SHL (Szwecja) | wynik końcowy, dogrywka / karne, terminarz na 14 dni | bez tercji, kursów brak |

Żadne z tych źródeł nie wymaga klucza. API NHL i ESPN są nieudokumentowane: mogą się zmienić bez zapowiedzi,
a ich regulaminów dla takiego użycia nie da się jednoznacznie potwierdzić. Aplikacja pyta je rzadko
(raz dziennie, jedno zapytanie na dzień lub mecz). Gdy źródło padnie, odświeżanie pokaże błąd, a w bazie zostaną stare dane.

Każde pobranie braków i każda zmiana kursu zostaje w bazie z datą. Po kilku tygodniach będzie z tego historia
potrzebna do zmierzenia, ile naprawdę znaczą kontuzje, i do porównań z kursem zamknięcia.

**Nazwy drużyn w piłce.** ESPN i football-data nazywają drużyny inaczej („Manchester United" / „Man United").
Aplikacja nie zgaduje: paruje nazwy na podstawie meczów rozegranych tego samego dnia tym samym wynikiem.
Drużynę, której nie udało się tak rozpoznać, odświeżanie wypisze jako nierozpoznaną, a jej mecze nie trafią
do terminarza, dopóki nie pojawi się wynik albo nie dopiszesz nazwy ręcznie
(`python -m dane.reczne nazwa "Premier League" "Nazwa ESPN" "Nazwa w bazie"`).

**Ręcznie:**

- braki zawodników (także w ligach bez pobieranej listy) i kursy: `python -m dane.reczne ...`;
  ręczny wpis zawsze wygrywa z pobranym i zostaje do usunięcia,
- własne ligi piłkarskie i hokejowe z pliku CSV albo wklejone: `python -m zrodla.wlasne ...`.

**Nie ma i za darmo, legalnie nie będzie (zostaje wpisywanie ręczne):** kursy polskich bukmacherów,
kursy NHL i Euroligi, przewidywane składy piłkarskie i kontuzje w piłce i Eurolidze, potwierdzony bramkarz
w hokeju, statystyki live, linie na zawodników.

**Jeszcze nie ma:** pogoda dla Ekstraklasy (nie ma jej w ESPN, więc nie znamy miejsc meczów), kupon i typy zawodników
w dzienniku, wpływ braków poza NBA, wpływ statusu „niepewny", pełne nazwy drużyn w NBA, NHL i Eurolidze
(strona pokazuje skróty ze źródeł), import własnej ligi ze strony, ściąganie prognozy do linii bukmachera,
własne ligi koszykarskie (potrzebne statystyki meczu), linie ćwiartkowe, rynki rożnych i kartek.

## Gdzie model jest najsłabszy

- Braki zawodników zmieniają procenty tylko w NBA i tylko przy statusie „nie gra". W pozostałych ligach są
  informacją. Rynek uwzględnia je wszędzie, dlatego kursy zamknięcia są w piłce dokładniejsze od modelu
  (patrz porównanie w raporcie).
- Braki w NBA: test zna prawdziwe składy, aplikacja na żywo tylko zgłoszenia z porannego pobrania.
  Przy pojedynczym gwiazdorze poprawka (ok. 1,5-2,5 pkt) jest zwykle mniejsza niż ruch linii u bukmachera.
- Początek sezonu i drużyny po awansie: mało danych, prognoza bliska średniej ligi, szeroki przedział.
- Ekstraklasa: brak strzałów i połów w danych, więc słabsza ocena siły i brak rynków na połowy w teście.
- Euroliga: model zaniża sumę punktów średnio o 1,7 (punktów w lidze przybywa z sezonu na sezon, a model
  goni tę zmianę z opóźnieniem). Mniej meczów niż w NBA, więc szersze przedziały. Czynniki jeszcze niewliczone.
- Hokej: końcówka z wycofanym bramkarzem nie jest osobno modelowana. Przed meczem zawyża to pewność handicapów,
  w trybie live w 3. tercji daje błąd 4-6 pp na sumach nad obecnym wynikiem.
- Tryb live w środku części gry (poza NHL) nie ma sprawdzianu na danych i nie zna zdarzeń meczu (kartki, kary, faule).
- Rynki zawodników zakładają zwykłe minuty; największy błąd bierze się z minut, których przed meczem nie znamy.
- Odczyt zrzutów ekranu sprawdzony tylko na obrazie testowym, nie na prawdziwych zrzutach od bukmachera.
- Strzały w NHL: w sezonie 2024/25 nie pomagały, w późniejszych tak. Nierozstrzygnięte, więc nie są wliczone.
- Rożne i kartki: nie ma takich rynków.
