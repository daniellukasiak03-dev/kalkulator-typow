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
- **Zakładki w widoku meczu** (wszystkie dyscypliny): „Typy i wyliczenia", „Ostatnie mecze i H2H" (ostatnie mecze obu
  drużyn, wszystkie albo tylko u siebie / na wyjeździe, mecze bezpośrednie; od razu bilans Z-R-P, średnie gole lub
  punkty, w piłce także „powyżej 2,5" i „obie strzelą") oraz „Tabela" (ogółem / u siebie / na wyjeździe, obie drużyny
  podświetlone). To same wyniki z bazy, bez modelu; w piłce razem z Ligą Mistrzów, Ligą Europy i Ligą Konferencji
  (bez pucharów krajowych). Liga założona z tabeli pokazuje tylko wyniki wpisane później.
  - **Starsze sezony do H2H** (`python -m zrodla.archiwum`, pobierane raz): piłka od 2010/11 (ligi „dodatkowe",
    m.in. Ekstraklasa, od 2012), Liga Mistrzów i Liga Europy od 2015/16, Liga Konferencji od 2021/22 (od fazy
    grupowej; tu także mecze rozstrzygnięte w dogrywce lub karnych, z dopiskiem i wynikiem z golami z dogrywki),
    NHL, AHL, ECHL, OHL, WHL, QMJHL, SHL, Liiga, NBA, NCAA, WNBA, Euroliga, EuroCup i ACB od 2015/16, NBL od 2022/23. Leżą w osobnej tabeli `mecze_dawne`
    i **model ich nie czyta**: siła drużyn, strojenie i test kroczący zostają na sezonach od 2023/24, więc żaden
    procent się przez to nie zmienił. PWHL gra dopiero od 2023/24, a OHL nie
    rozegrała sezonu 2020/21. W ligach HockeyTech i SHL archiwum to sam sezon zasadniczy, bez play-off.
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
- **Tabele**: tabele lig piłkarskich oraz własnych lig hokejowych i koszykarskich; we własnej lidze także wpisywanie wyników.
- **Własny mecz**: dowolna para drużyn z ligi, która jest w bazie.
- **Dziennik**: twoje typy, trafność, bilans po podatku i kalibracja (opis niżej).
- **Dane**: stan każdej ligi i przycisk odświeżania (to samo co `odswiez.ps1`).

Strona nie ma hasła i jest widoczna dla każdego urządzenia w sieci domowej. Żeby działała tylko na komputerze,
ustaw w `config.toml` w sekcji `[serwer]` `adres = "127.0.0.1"`. Tam też zmienisz port.
Strona nie korzysta z niczego z internetu, więc bez sieci działa na ostatnich danych i pokazuje ich datę.
Ten sam mecz na tych samych danych daje zawsze te same procenty (stałe ziarno symulacji).

## Na telefonie, także poza domem

Kalkulator nie liczy na telefonie: obliczenia i baza meczów są na komputerze w domu, telefon tylko otwiera stronę.
**Komputer musi być włączony i nie może być uśpiony**, a kalkulator uruchomiony (`.\skrypty\start.ps1`).

- **W domu (to samo Wi-Fi):** przy starcie kalkulator wypisuje adres w sieci domowej, np. `http://192.168.1.20:8000`.
  Otwórz go w przeglądarce telefonu. Jeśli się nie otwiera, zapora Windows blokuje port 8000.
- **Poza domem (np. w pracy):** potrzebny jest prywatny tunel między telefonem a komputerem. Opisany niżej sposób
  to Tailscale (darmowy do użytku własnego, wymaga konta). Kalkulatora nie widać wtedy w internecie: dostęp mają
  tylko urządzenia zalogowane na Twoje konto Tailscale. **Ta droga nie była sprawdzona w tym projekcie** (konto
  zakłada i loguje użytkownik), kroki są według dokumentacji Tailscale:
  1. Zainstaluj Tailscale na komputerze (tailscale.com/download) i na telefonie (sklep z aplikacjami), zaloguj się
     na obu tym samym kontem.
  2. Na komputerze w PowerShell: `tailscale serve --bg 8000`. Polecenie wypisze adres `https://nazwa-komputera.….ts.net`
     (przy pierwszym razie poprosi o włączenie HTTPS w panelu Tailscale).
  3. Na telefonie, z włączonym Tailscale, otwórz ten adres.
- **Ikona jak aplikacja:** Android (Chrome): menu ⋮ → „Dodaj do ekranu głównego" / „Zainstaluj aplikację".
  iPhone (Safari): przycisk udostępniania → „Do ekranu początkowego". Kalkulator otwiera się potem na pełnym ekranie,
  bez paska przeglądarki. Ikona pamięta adres, z którego została dodana, więc do używania poza domem dodaj ją
  z adresu `…ts.net`.
- Nie wystawiaj portu 8000 wprost do internetu (przekierowanie na routerze): strona nie ma logowania.

## Wersja bez komputera (GitHub)

Druga, uboższa wersja kalkulatora, która działa przy wyłączonym komputerze: GitHub dwa razy dziennie sam pobiera dane,
liczy mecze z terminarza na najbliższe 3 dni i publikuje gotowe prognozy jako zwykłą stronę (GitHub Pages).

- **Co pokazuje:** listę meczów, wszystkie typy z procentami i przedziałami, kursy pobrane ze źródeł, braki, ostatnie
  mecze i H2H, tabele. Dokładnie to, co aplikacja policzyłaby w chwili przeliczenia.
- **Czego nie ma:** trybu live, własnego meczu i własnej linii, kuponu, dziennika, rynków zawodników, wczytywania
  zrzutów, ręcznych poprawek i lig założonych ręcznie. Te rzeczy liczy na bieżąco komputer.
- **Świeżość:** procenty są z ostatniego przeliczenia (start ok. 6:20 i 15:20 czasu polskiego zimą, gotowe zwykle po godzinie lub później); godzina jest na pasku
  u góry strony. Skład podany godzinę przed meczem tu nie trafi.
- **Strona jest publiczna:** zobaczy ją każdy, kto zna adres (wyszukiwarkom strona mówi, by jej nie indeksowały).
  Na darmowym koncie publiczne musi być też repozytorium z kodem. Bazy meczów, dziennika i ręcznych poprawek
  w repozytorium nie ma.
- **Jak to działa:** `.github/workflows/prognozy.yml` uruchamia `python -m zrodla.odswiez` i
  `python -m aplikacja.eksport _strona 3`. Baza meczów jest trzymana w pamięci podręcznej GitHuba między
  przebiegami; gdy jej nie ma (pierwszy raz albo po 7 dniach bez przebiegu), jest budowana od zera ze źródeł,
  co trwa dłużej.
- **Sprawdzone 16 grudnia 2026:** pierwszy przebieg (baza od zera) trwał 4,5 godziny, następny 35 minut. Działają 102 ligi.
  GitHub spóźnił start z 6:20 na 6:58, więc poranne prognozy były gotowe o 7:33.
- **Czego brakuje względem komputera:** słowackiej Extraligi (strona ligi odrzuca serwery GitHuba, HTTP 403) i sezonów
  2023-2025 francuskiej Ligue Magnus (strona ligi ich teraz nie oddaje; program ponawia próbę przy każdym przebiegu).
  Ligi, które na komputerze startują z ręcznie wpisanej tabeli, tu liczą się z pobranych meczów, więc procenty będą inne.

Uruchomienie (jednorazowo): konto na github.com → nowe puste repozytorium (Public) → wysłanie kodu (`git push`) →
w repozytorium Settings → Pages → Source: „GitHub Actions" → zakładka Actions → „Prognozy" → „Run workflow".
Adres strony: `https://<nazwa-konta>.github.io/<nazwa-repozytorium>/`. Na telefonie dodaje się ją do ekranu
początkowego tak samo jak wersję z komputera.

Próba na własnym komputerze: `python -m aplikacja.eksport <katalog> 1 10` (10 pierwszych meczów).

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

**Ligi piłkarskie z football-data.co.uk.** Dodane są wszystkie, które źródło ma i które umiałem sprawdzić: 30 lig.

- **Pliki główne** (wynik, połowy, strzały, rożne, kartki, kursy): Premier League, Championship, La Liga, La Liga 2,
  Bundesliga, 2. Bundesliga, Serie A, Serie B, Ligue 1, Ligue 2, Eredivisie, Belgia, Portugalia, Szkocja, Turcja, Grecja.
- **Pliki „nowych lig"** (tylko wynik końcowy i kursy, **bez połów i statystyk**, więc bez typów na połowy):
  Ekstraklasa, Austria, Dania, Norwegia, Szwecja, Finlandia, Irlandia, Rumunia, Argentyna, Brazylia, Meksyk, Japonia,
  Chiny, MLS. Ligi grane wiosna-jesień mają sezon równy rokowi kalendarzowemu (`[pilka] kalendarzowe`).
- **Terminarz** na 14 dni z ESPN; Finlandia, Irlandia, Rumunia i Ekstraklasa (nie ma ich w ESPN) mają tylko
  najbliższą kolejkę z football-data.
- **Ligi szwajcarskiej źródło nie ma** (plik nie istnieje), więc jej nie dodałem.
- **Pogoda** pobierana jest tylko dla 7 lig z listy `[pilka] pogoda`; w pozostałych jej nie ma.

Model i ustawienia te same co w głównych ligach (dobrane na sezonie 2024/25 pięciu lig). Test kroczący nowych lig,
błąd kalibracji w pp (sezony 2024/25, 2025/26, bieżący; w ligach wiosna-jesień lata 2024, 2025, 2026):

| Liga | Meczów w teście | Trafność faworyta | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| 2. Bundesliga | 729 | 44,6% | 1,3 | 0,9 | 1,3 |
| Serie B | 900 | 41,2% | 1,8 | 1,0 | 2,1 |
| La Liga 2 | 1097 | 48,5% | 0,7 | 1,0 | 1,1 |
| Ligue 2 | 728 | 45,9% | 0,8 | 1,6 | 1,6 |
| Belgia Pro League | 740 | 50,4% | 1,1 | 0,8 | 1,9 |
| Portugalia Primeira Liga | 719 | 55,4% | 1,1 | 0,7 | 1,3 |
| Szkocja Premiership | 551 | 53,7% | 1,1 | 1,0 | 2,5 |
| Turcja Süper Lig | 765 | 53,7% | 1,3 | 1,3 | 1,7 |
| Grecja Super League | 552 | 53,8% | 1,0 | 1,9 | 1,7 |
| Austria Bundesliga | 468 | 46,8% | 1,4 | 2,6 | 2,7 |
| Dania Superliga | 480 | 51,7% | 2,1 | 1,0 | 0,8 |
| Norwegia Eliteserien | 706 | 54,0% | 1,0 | 1,1 | 1,7 |
| Szwecja Allsvenskan | 722 | 47,9% | 1,9 | 1,8 | 1,7 |
| Finlandia Veikkausliiga | 525 | 50,1% | 2,2 | 1,3 | 1,1 |
| Irlandia Premier Division | 542 | 43,4% | 1,9 | 1,0 | 0,9 |
| Rumunia Superliga | 772 | 47,3% | 1,5 | 0,3 | 1,8 |
| Argentyna Liga Profesional | 1597 | 44,2% | 1,3 | 1,0 | 0,6 |
| Brazylia Serie A | 1140 | 51,1% | 1,4 | 1,0 | 1,4 |
| Meksyk Liga MX | 839 | 50,3% | 1,5 | 1,2 | 5,6 |
| Japonia J1 League | 927 | 45,7% | 1,1 | 1,2 | 2,1 |
| Chiny Super League | 720 | 53,2% | 1,0 | 1,7 | 0,9 |
| MLS | 1593 | 47,1% | 1,6 | 0,7 | 1,3 |

Dla porównania pięć głównych lig: 0,4-1,7 pp w pełnych sezonach. Uwagi:

- **Meksyk, sezon bieżący: 5,6 pp** na 163 meczach. To mała próba, ale wynik jest wyraźnie gorszy od reszty:
  do procentów Ligi MX w tym sezonie podchodź ostrożnie.
- **Austria**: 2,6-2,7 pp w dwóch ostatnich sezonach (liga 12 drużyn, po 22 kolejkach dzielona na dwie grupy).
- **Serie B, Argentyna, Irlandia, 2. Bundesliga**: faworyt modelu wygrywa w 41-45% meczów. To ligi wyrównane;
  procenty są skalibrowane, ale rzadko wysokie.
- Ligi z play-off albo podziałem na grupy (MLS, Meksyk, Argentyna, Belgia, Szkocja, Austria, Dania, Rumunia):
  źródło podaje wszystkie mecze jednym ciągiem i model liczy je jednakowo.
- W ligach obu Ameryk mecz rozegrany późnym wieczorem bywa w ESPN i w football-data pod sąsiednimi datami.

Kolejną ligę ze źródła dopisuje się w `config.toml`: kod w `[pilka.ligi]` albo `[pilka.dodatkowe]`, kod ESPN
w `[pilka.espn]` (albo kraj w `[pilka.kraje]`), potem odświeżanie i `python -m sprawdzenie.test_kroczacy "Nazwa ligi"`.

## Braki zawodników w piłce (kontuzje i zawieszenia)

Dodane 11 grudnia 2026. `python -m zrodla.odswiez braki` pobiera teraz, oprócz NBA i NHL, listy kontuzji i zawieszeń
dla 25 lig piłkarskich i pucharów ze stron sportsgambler.com (ESPN dla piłki takich list nie podaje). Przy meczu
widać: zawodnika, pozycję, status, uraz albo powód zawieszenia, przewidywany powrót oraz ile meczów zagrał i ile
goli strzelił w sezonie (żebyś sam ocenił, czy to ważny zawodnik).

- **Braki w piłce niczego nie zmieniają w procentach.** W bazie nie ma składów ani statystyk piłkarzy, więc wpływu
  nieobecności nie da się zmierzyć, a bez pomiaru niczego nie wliczam. To informacja dla ciebie.
- Status: plus na stronie = „nie gra", znak zapytania = „niepewny", kartka = „nie gra" (zawieszenie). Twój ręczny
  wpis wygrywa z pobranym, także „gra" przy zawodniku z listy.
- To lista ogłoszonych braków z jednej strony, nie potwierdzony skład. Nie sprawdzałem, jak często się myli.
  Historia zbiera się od dziś (każde pobranie zostaje w bazie z datą).
- **Ligi bez pobieranej listy** (strona ich nie prowadzi): Ekstraklasa, Ligue 2, Grecja, Rumunia, Finlandia,
  Japonia, Chiny, Boliwia. Austria: strona ligi istnieje, ale 11 grudnia nie miała ani jednego wpisu.
  Tam zostają wpisy ręczne.
- Nazwy drużyn ze strony aplikacja dopasowuje do nazw w bazie po podobieństwie; pary nieoczywiste są w
  `[pilka.braki_nazwy]` w `config.toml`. Drużyna, której nie da się dopasować pewnie albo której na stronie nie ma
  (np. połowa MLS po sezonie), ma przy meczu napis „dla tej drużyny nie ma pobranej listy", a nie „nikt nie jest
  zgłoszony". Raport z odświeżania wypisuje takie drużyny.
- Strona jest czytana z HTML (nie ma API), więc zmiana jej wyglądu zepsuje pobieranie: zobaczysz wtedy błąd
  w raporcie, a w aplikacji zostanie ostatnia lista z datą.

## Europejskie puchary: Liga Mistrzów, Liga Europy, Liga Konferencji

Dodane 9 grudnia 2026. Mecze z ESPN od sezonu 2023/24: faza ligowa (grupowa) i pucharowa, bez eliminacji.
Odświeżanie: `python -m zrodla.odswiez puchary` (jest też w pełnym odświeżaniu).

**Jak liczone.** Sam puchar to 8-15 meczów drużyny w sezonie, za mało na ocenę siły. Dlatego do meczu pucharowego
model bierze **wszystkie ligi krajowe z bazy i wszystkie trzy puchary razem** i liczy jedną wspólną skalę siły:
drużyna jest oceniana głównie z ligi krajowej, a mecze pucharowe wiążą ligi między sobą. Poprawka na remisy jest
liczona **tylko z meczów pucharowych**, bo remisów jest tam wyraźnie mniej niż w ligach.

**Co wyszło w teście kroczącym** (1297 meczów, sezony 2024/25, 2025/26 i bieżący; każdy mecz policzony z danych
sprzed jego dnia):

| | Meczów | Faworyt 1X2: zapowiadane / trafione | Remisy: zapowiadane / było | Błąd kalibracji 2024/25, 2025/26, 2026/27 |
|---|---|---|---|---|
| Liga Mistrzów | 470 | 55,6% / 61,5% | 18,9% / 15,7% | 0,9 / 1,6 / 3,2 pp |
| Liga Europy | 458 | 51,5% / 53,7% | 20,7% / 19,4% | 0,9 / 0,9 / 2,3 pp |
| Liga Konferencji | 369 | 52,0% / 50,4% | 21,2% / 20,6% | 0,8 / 0,6 / 2,2 pp |

- Poprawka na remisy z samych pucharów: bez niej model zapowiadał 25,2% remisów przy 18,4% faktycznych. Strata
  logarytmiczna 1X2 0,9702 → 0,9584 (t 3,7 na mecz; w sezonach osobno 2,0 / 3,0 / 1,4, kierunek zawsze ten sam).
- Łączenie z ligami krajowymi wobec liczenia z samych pucharów: strata 1X2 ok. 0,958 wobec 0,969. Różnicy nie
  mierzyłem mecz po meczu w tym samym przebiegu, więc traktuj ją jako orientacyjną.
- Próba „rozciągania" różnic sił i osobnego poziomu goli na puchar (dopasowane na meczach pucharowych) nie obroniła
  się: faworyci z szansą 60%+ zaczynali wchodzić rzadziej, niż zapowiadano (71,6% zapowiadane, 67,4% trafione).

**Gdzie puchary są najsłabsze:**
- **Liga Mistrzów: prognozy są zbyt ostrożne.** Faworyci z szansą 60%+ wygrywali w 78,0% przy zapowiadanych 70,5%
  (150 meczów), a goli padało 3,45 na mecz przy zapowiadanych 3,13.
- **Liga Europy: odwrotnie**, faworyci 60%+ wygrywali w 63,9% przy zapowiadanych 67,9% (83 mecze, mała próba).
  W Lidze Konferencji 67,5% przy 66,4%.
- **Drużyny z lig, których nie ma w bazie** (Czechy, Szwajcaria, Serbia, Chorwacja, Ukraina, Cypr i inne; w sezonach
  2025/26-2026/27 ok. 25% występów): oceniane z samych meczów pucharowych. Aplikacja pisze to przy meczu.
  Polskie, rumuńskie, fińskie i irlandzkie drużyny są powiązane z ligą krajową (słownik `[pilka.puchary_nazwy]`
  w `config.toml`; nową drużynę z tych lig trzeba tam dopisać).
- Mecze rozstrzygnięte w dogrywce lub karnych (ok. 10 na sezon w każdym pucharze) nie wchodzą do danych: ESPN
  podaje ich wynik z golami z dogrywki, a model liczy 90 minut.
- Typy na połowy korzystają z podziału goli z lig krajowych; w pucharach nie da się ich sprawdzić (brak wyników połów).
- Bieżący sezon ma po 70-100 meczów na puchar, stąd błąd kalibracji 2-3 pp: to mała próba, nie wiem, czy coś więcej.
- Dwumecze: model nie wie, że drużyna broni zaliczki z pierwszego meczu. Awansu nie liczy, tylko wynik meczu.

## Ligi hokejowe i koszykarskie poza NHL, NBA i Euroligą

Lista meczów ma zakładki **Piłka nożna / Hokej / Koszykówka**. Dodane są wszystkie ligi, dla których znalazłem
darmowe źródło z historią wyników: hokej AHL, ECHL, OHL, WHL, QMJHL, PWHL, Liiga, SHL; koszykówka EuroCup, WNBA, NCAA (od 9 grudnia 2026; G League usunięta, bo nie da się jej obstawiać).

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
| NCAA (własne ściąganie, opis niżej) | 13283 | 0,4 | 0,5 | 0,3 |
| EuroCup | 488 | 0,9 | 1,3 | 1,0 |

Czego w tych ligach nie ma:

- **Czynniki** (mecz dzień po dniu, forma, braki zawodników) są wyłączone: obroniły się w NHL / NBA, a w nowych ligach
  nie były mierzone. Braków zawodników i kursów aplikacja dla tych lig nie pobiera (kurs wpiszesz ręcznie lub ze zrzutu).
- **Tercje**: we wszystkich ligach poza SHL (tam źródło podaje sam wynik końcowy, więc typów na tercje nie ma,
  a tryb live zakłada, że w każdej tercji pada jedna trzecia goli).
- **Ligi HockeyTech z tercjami** (od 12 grudnia 2026): gole w tercjach podaje podsumowanie meczu na stronie ligi,
  jedno zapytanie na mecz, pobierane raz (`tercje = true` przy lidze w `config.toml`). Tercje ma 14 534 z 14 541
  meczów; 7 źródło podaje niezgodnie z wynikiem i te zostały bez tercji. Powód zmiany: przy równych tercjach tryb
  live zaniżał gole, bo w 1. tercji pada ich mniej (w OHL 29%, w 2. i 3. po ok. 35%). Sprawdzian trybu live
  (`python -m sprawdzenie.live`), linia „jeszcze co najmniej 4 gole" po 1. tercji:

  | Liga | Meczów | Przed zmianą | Po zmianie | Faktycznie | Reszta goli ponad model: przed → po (t) |
  |---|---|---|---|---|---|
  | OHL | 1656 | 67,7% | 71,7% | 72,5% | +0,20 (3,7) → −0,08 (−1,5) |
  | AHL | 2706 | 54,0% | 57,8% | 60,1% | +0,23 (6,2) → +0,03 (0,8) |
  | ECHL | 2440 | 55,2% | 59,5% | 60,9% | +0,20 (4,9) → −0,03 (−0,8) |
  | QMJHL | 1401 | 63,1% | 66,5% | 67,9% | +0,20 (3,6) → 0,00 (−0,1) |
  | WHL | 1847 | 66,7% | 69,4% | 69,1% | +0,07 (1,5) → −0,09 (−2,0) |
  | PWHL | 220 | 36,5% | 39,6% | 40,0% | +0,15 (1,3) → +0,01 (0,1) |

  W WHL równe tercje nie były złe i po zmianie model jest lekko za wysoko (po 2. tercji „jeszcze 3 gole": 42,6%
  przy 40,5% faktycznie); zostawiłem jedno ustawienie dla wszystkich lig. W AHL linie po 1. tercji są nadal o ok.
  2 pp za nisko. Typy na tercje w teście kroczącym: błąd kalibracji 0,2–2,2 pp (PWHL w bieżącym sezonie ma
  10 meczów, więc tam liczba nic nie znaczy).
- **Rynki zawodników**: nadal tylko NBA.
- **NCAA** (koszykówka uczelniana mężczyzn, Division I; ponad 360 drużyn, ok. 5800 meczów w sezonie):
  - Źródło podaje wynik, połowy i dogrywki. Statystyk meczowych nie pobieram (ok. 6 tys. meczów na sezon), więc
    prognoza jest liczona z samych wyników, tak jak w ligach własnych: tempo wszystkich drużyn przyjęte jako równe.
  - **Tylko typy na cały mecz.** Mecz ma dwie połowy po 20 minut; wyniki połów są w bazie, ale model zna tylko
    podział na kwarty, więc typów na połowy na razie nie liczy.
  - Ściąganie do średniej dobrane osobno na sezonie 2024/25 (`grzbiet = 0.5` w `[model.liga."NCAA"]`): strata
    logarytmiczna 0,5394 wobec 0,5436 przy ustawieniu NBA (3); wartości 0,03-0,5 nie różnią się między sobą,
    10 i 30 są gorsze. Okres ważenia 120 dni jak w NBA (60, 200 i 365 dni gorsze).
  - Test kroczący na 13 283 meczach: błąd kalibracji 0,4 / 0,5 / 0,3 pp; faworyt wygrywał w 72,9% / 72,4% / 74,8%
    przy zapowiadanych 72,3% / 72,4% / 75,9%; średni błąd sumy punktów +0,5 / -0,4 / +0,1. Typy z szansą 90%+
    wchodziły w 90,6% przy zapowiadanych 91,7%, handicapy o 1,1-1,5 pp częściej niż zapowiadane.
  - Drużyny mają nazwy uczelni (Duke, North Carolina). Mecze z uczelniami spoza Division I są pomijane: w wynikach
    (drużyna z 1-2 meczami w sezonie nie wchodzi do modelu) i w terminarzu.
  - Czego nie ma: braków zawodników, formy, meczu dzień po dniu, rynków zawodników. Na początku sezonu (listopad)
    model zna drużyny tylko z poprzedniego sezonu, a składy uczelni zmieniają się co roku bardziej niż w ligach
    zawodowych; tego okresu osobno nie mierzyłem.
- **WNBA**: suma punktów zaniżona średnio o 1,0-1,4 pkt (jak w Eurolidze: punktów przybywa z sezonu na sezon).
- **PWHL**: 210 meczów w teście, więc jej kalibracja jest niepewna.
- Drużyny pokazane są skrótami ze źródeł (np. CLE, GR), jak w NBA i NHL.

**Czego nie udało się dodać** (brak darmowego źródła z historią, które umiałbym sprawdzić): polska liga hokejowa, Norwegia,
druga liga szwajcarska, VHL (szczegóły w sekcji niżej); w koszykówce niemiecka BBL (oficjalne API wymaga klucza, a bez niego są tylko dwa ostatnie sezony), EASL (30–40 meczów
na sezon) oraz chińska liga rezerw i tajwańska liga uniwersytecka (brak źródła). Takie ligi hokejowe
i koszykarskie można prowadzić ręcznie z listy wyników (`python -m zrodla.wlasne`).

### Ligi dodane 12–13 grudnia 2026: hokej (15), koszykówka (2), piłka (21)

Wszystkie liczone domyślnymi ustawieniami dyscypliny, z czynnikami wyłączonymi (`poprawki = []`); nic nie było strojone
pod te ligi. Kursów (poza terminarzem ESPN w piłce) i braków zawodników nie ma. Test kroczący: 2024/25, 2025/26 i bieżący sezon.

**Hokej** (`zrodla/hokej_ligi.py`, `[hokej.ligi]`). Tylko sezon zasadniczy, jak w pozostałych ligach hokejowych.

| Liga | Źródło | Mecze od 2023/24 | Tercje | Mecze w teście | Trafność | Błąd kalibracji wg sezonów (pp) | Remisy po 60 min: prognoza → fakt |
|---|---|---|---|---|---|---|---|
| KHL | API aplikacji ligi (khl.api.webcaster.pro) | 2682 | tak | 1902 | 62,7% | 0,5 / 0,2 / 0,2 | 21,2% → 21,9% |
| Czechy Extraliga | plik sezonu (zasób S3 hokejovyzapis.cz) | 1273 | tak | 909 | 57,8% | 0,6 / 0,5 / 1,0 | 20,1% → 21,6% |
| Niemcy DEL | plik sezonu (de.hokejovyzapis.cz) | 1270 | tak | 906 | 63,4% | 0,4 / 1,2 / 0,6 | 18,6% → 19,3% |
| Niemcy DEL2 | strona del-2.org | 1260 | tak | 897 | 63,3% | 0,3 / 1,0 / 0,5 | 20,8% → 22,7% |
| Austria ICE | plik sezonu (icehl.hokejovyzapis.cz) | 1131 | tak | 819 | 65,1% | 0,6 / 1,1 / 1,1 | 18,0% → 18,9% |
| Szwajcaria NL | nationalleague.ch | 1283 | nie | 919 | 60,4% | 0,5 / 0,9 / 1,9 | 21,2% → 22,7% |
| Szwecja HockeyAllsvenskan | hockeyallsvenskan.se | 1290 | tak | 926 | 62,9% | 0,9 / 0,4 / 0,6 | 20,3% → 22,6% |
| Szwecja SDHL (kobiety) | sdhl.se (to samo API co SHL) | 619 | nie | 439 | 70,4% | 1,5 / 1,6 / 2,9 | 18,2% → 18,9% |
| Słowacja Extraliga | strona hockeyslovakia.sk | 1099 | nie | 800 | 62,4% | 0,7 / 0,5 / 1,5 | 19,3% → 22,2% |
| Finlandia Mestis | strona mestis.fi | 912 | nie | 600 | 61,2% | 1,6 / 0,5 / 0,8 | 19,5% → 21,8% |
| Francja Ligue Magnus | liguemagnus.com | 921 | nie | 657 | 67,3% | 1,6 / 1,4 / 1,3 | 16,5% → 19,8% |
| Wielka Brytania EIHL | plik sezonu (eihl.hokejovyzapis.cz) | 898 | tak | 628 | 68,3% | 1,5 / 0,9 / 2,4 | 18,2% → 19,7% |
| Dania Metal Ligaen | plik sezonu (den.hokejovyzapis.cz) | 333 (od 2025/26) | tak | 333 | 64,9% | 1,4 / 2,1 | 16,3% → 17,4% |
| USHL | HockeyTech | 1688 | tak | 1192 | 58,9% | 0,3 / 0,4 / 0,6 | 16,9% → 16,4% |
| SPHL | HockeyTech | 959 | tak | 679 | 57,4% | 0,8 / 0,8 / 0,9 | 19,7% → 21,5% |

- **Remisy po 60 minutach** są w większości tych lig o 1–3 pp częstsze, niż zapowiada kalkulator (najmocniej Francja i Słowacja):
  typ „remis" jest tam zaniżony, a zwycięstwa w regulaminowym czasie lekko zawyżone.
- **Szwajcaria**: źródło nie oznacza play-off, więc sezon zasadniczy to pierwsze 364 mecze ligowe według daty (każdy z każdym
  cztery razy); przy zmianie liczby drużyn liczba ta przelicza się sama.
- **DEL2 i Słowacja**: numer rozgrywek nowego sezonu trzeba co roku dopisać do `sezony` w `config.toml` (bez niego odświeżanie
  pokaże błąd i zostawi stare dane). Na Słowacji drużynę rozpoznaje się po trzyliterowym skrócie; dwa kluby zmieniły i nazwę,
  i skrót, więc są powiązane ręcznie (`nazwy` w `config.toml`).
- **KHL**: nazwy drużyn są po rosyjsku, angielskie wpisane w kodzie (`KHL_NAZWY`); nowa drużyna pokaże się pod nazwą ze źródła.
  Mecze Gwiazd są odrzucane. Bieżący sezon odświeża się oknem dat (kilka zapytań zamiast 50).
- **Dania**: źródło ma dane dopiero od 2025/26, więc test obejmuje półtora sezonu i jest najmniej pewny.
- **USHL, SPHL**: drużyny pod skrótami, jak w pozostałych ligach HockeyTech.
- **Nie weszły**: BCHL (część sezonu 2023/24 ma w źródle sztuczne wyniki 1:0 z drużyną-zaślepką), Polska (lista wyników
  polskihokej.eu nie oznacza dogrywek i nie ma sezonu 2023/24), Norwegia (dogrywkę trzeba by wyciągać osobnym zapytaniem
  na każdy mecz), druga liga szwajcarska i rosyjskie VHL / MHL (brak otwartego źródła).

**Koszykówka** (`zrodla/europa.py`, `[europa.ligi]`): obie ligi z kwartami i dogrywkami.

| Liga | Źródło | Mecze od 2023/24 | Faworyt: zapowiadane → faktyczne | Błąd kalibracji wg sezonów (pp) | Przesunięcie sumy |
|---|---|---|---|---|---|
| Liga Adriatycka ABA | aba-liga.com (kalendarz + strona meczu) | 797 | 70,5% → 75,6% (558 meczów) | 0,8 / 0,5 / 1,1 | −1,0 |
| Grecja GBL | esake.gr (strony kolejek) | 473 | 69,3% → 72,2% (288) | 2,0 / 1,3 / 2,5 | −1,3 |

- **Liga Adriatycka**: faworyci wygrywają wyraźnie częściej, niż zapowiada kalkulator (typy 80–90% wchodziły w 95%), czyli
  procenty faworytów są zaniżone. Drużyna jest rozpoznawana po trzyliterowym skrócie.
- **Grecja**: mała liga i największy błąd kalibracji z nowych lig. Nazwy drużyn są zapisane alfabetem łacińskim litera po literze
  (ΠΑΟΚ → PAOK, ΟΛΥΜΠΙΑΚΟΣ → OLYMPIAKOS). Numer rozgrywek nowego sezonu trzeba dopisać w `GBL.SEZONY`.
- **Nie weszły**: ligi, których źródło podaje sam wynik końcowy bez informacji o dogrywce (Brazylia NBB, Litwa LKL, Niemcy ProA,
  Hiszpania Primera FEB, Włochy A2): nie da się uczciwie odtworzyć wyniku po 40 minutach. Koreańska WKBL podaje tylko łączne punkty
  dogrywek bez ich liczby. Francja nie ma w otwartym źródle bieżącego sezonu. Turcja, Czechy, VTB, Finlandia: brak źródła.

**Piłka**: 7 lig z football-data.co.uk (jak dotychczasowe) i 14 z ESPN (`zrodla/pilka_puchary.py`, `odswiez_ligi`, `[pilka.espn_ligi]`:
sam wynik po 90 minutach, terminarz na 14 dni i kursy z ESPN, gdy są).

| Liga | Źródło | Mecze w teście | Trafność 1X2 | Błąd kalibracji wg sezonów (pp) | Remisy: prognoza → fakt |
|---|---|---|---|---|---|
| Anglia League One | football-data (pełne statystyki) | 1308 | 48,9% | 1,0 / 1,2 / 0,9 | 24,6% → 25,5% |
| Anglia League Two | football-data (pełne statystyki) | 1317 | 44,4% | 0,5 / 1,0 / 1,2 | 26,2% → 27,5% |
| Anglia National League | football-data (pełne statystyki) | 1359 | 49,4% | 0,7 / 1,2 / 2,0 | 25,5% → 24,4% |
| Szkocja Championship | football-data (pełne statystyki) | 443 | 46,3% | 1,5 / 2,9 / 2,2 | 26,9% → 27,5% |
| Szkocja League One | football-data (pełne statystyki) | 444 | 46,4% | 1,5 / 0,8 / 2,0 | 25,1% → 25,5% |
| Szkocja League Two | football-data (pełne statystyki) | 439 | 44,6% | 1,1 / 0,5 / 1,1 | 25,7% → 23,2% |
| Szwajcaria Super League | football-data (wynik i kursy) | 552 | 47,3% | 0,9 / 1,9 / 1,6 | 24,5% → 25,7% |
| Holandia Eerste Divisie | ESPN | 948 | 49,1% | 0,9 / 0,8 / 1,1 | 22,9% → 21,2% |
| Brazylia Serie B | ESPN | 1144 | 48,2% | 1,0 / 1,4 / 1,1 | 28,7% → 27,3% |
| Argentyna Primera Nacional | ESPN | 2042 | 45,1% | 0,9 / 0,9 / 0,8 | 32,6% → 33,0% |
| Kolumbia Primera A | ESPN | 1299 | 48,7% | 0,9 / 1,3 / 1,7 | 28,1% → 28,6% |
| Chile Primera | ESPN | 720 | 50,1% | 2,3 / 1,6 / 1,1 | 22,9% → 21,4% |
| Peru Liga 1 | ESPN | 946 | 53,9% | 1,5 / 0,6 / 1,6 | 25,4% → 24,9% |
| Urugwaj Primera | ESPN | 893 | 47,7% | 0,4 / 1,1 / 1,1 | 26,9% → 27,2% |
| Ekwador Liga Pro | ESPN | 861 | 48,2% | 0,8 / 2,0 / 0,8 | 27,9% → 26,5% |
| Paragwaj Primera | ESPN | 791 | 44,1% | 0,7 / 0,3 / 1,7 | 29,2% → 29,6% |
| Australia A-League | ESPN | 375 | 43,7% | 2,2 / 1,2 / 2,1 | 24,1% → 26,9% |
| Arabia Saudyjska Pro League | ESPN | 745 | 55,8% | 2,6 / 2,0 / 1,9 | 22,4% → 21,9% |
| RPA Premiership | ESPN | 543 | 48,4% | 1,6 / 1,6 / 1,7 | 29,0% → 30,2% |
| USL Championship | ESPN | 1170 | 47,6% | 1,1 / 0,7 / 0,7 | 24,5% → 25,7% |
| Rosja Premier Liga | ESPN | 616 | 53,4% | 1,8 / 2,9 / 1,4 | 26,5% → 28,2% |

- Najsłabiej skalibrowane: Arabia Saudyjska, Szkocja Championship, Rosja i Australia (błąd 2–3 pp w co najmniej jednym sezonie).
- Ligi z ESPN nie mają połów, rożnych, kartek ani strzałów: typy tylko na wynik i gole całego meczu. Mecz rozstrzygnięty
  w dogrywce lub karnych (baraże) jest pomijany. Braków zawodników dla nowych lig nie ma.
- Ligi obu Ameryk grane rokiem kalendarzowym mają w bazie rok 2023 tylko od lipca (początek danych aplikacji).
- Rosyjski plik football-data kończy się na sierpniu 2026, dlatego Rosja jest brana z ESPN.
- Odświeżanie: `python -m zrodla.odswiez hokej europa pilka pilka-espn` (wszystko jest też w pełnym odświeżaniu).

### Dziewięć lig koszykówki dodanych 12 grudnia 2026

Wszystkie liczone wariantem „z samych wyników", z czynnikami wyłączonymi i domyślnymi ustawieniami koszykówki
(wyjątek: NCAA kobiet ma `grzbiet = 0,5` jak NCAA mężczyzn). Nic nie było strojone pod te ligi. Kursów i braków
zawodników dla żadnej z nich nie ma. Test kroczący: sezony 2024/25, 2025/26 i bieżący.

| Liga | Źródło | Mecze od 2023/24 | Kwarty | Faworyt: zapowiadane → faktyczne | Błąd kalibracji wg sezonów (pp) | Przesunięcie sumy |
|---|---|---|---|---|---|---|
| NCAA kobiet | ESPN | 19 966 | tak | 77,0% → 77,1% (12 794 mecze) | 0,4 / 0,3 / 0,4 | +0,1 |
| G League | ESPN | 2558 | tak | 60,7% → 59,9% (1740) | 0,5 / 1,3 / 0,6 | −1,5 |
| Japonia B2 | bleague.jp | 1620 | tak | 68,3% → 71,4% (1144) | 0,9 / 0,5 / 1,1 | −0,6 |
| Chiny CBA | JSON serwisu Tencent | 570 (od 2025/26) | tak | 70,3% → 70,8% (537) | 1,2 / 0,9 | −1,9 |
| Korea KBL | api.kbl.or.kr | 966 | tak | 61,0% → 62,0% (635) | 0,8 / 0,5 / 3,1 | +0,1 |
| Japonia W League (kobiety) | api.wjbl.01core.app | 489 | tak | 69,8% → 71,3% (275) | 1,3 / 0,7 / 1,4 | +0,9 |
| Tajwan TPBL | api.tpbl.basketball | 312 (od 2024/25) | nie | 61,1% → 60,3% (277) | 2,3 / 1,0 / 2,6 | −3,7 |
| Polska PLK | plk.pl | 901 | tak | 62,8% → 62,9% (555) | 0,8 / 1,0 / 1,2 | −0,7 |
| Włochy Serie A | legabasket.it | 854 | tak | 66,3% → 68,1% (530) | 0,7 / 0,5 / 1,6 | −1,5 |

Uwagi do poszczególnych lig:

- **G League** (`[koszykowka.espn]`): jesienny turniej (typ 5 w ESPN) liczy się jak sezon zasadniczy. Dogrywka jest tam
  krótsza niż w NBA, a model liczy ją jak 5 minut, więc sumy z dogrywką mogą być lekko zawyżone. Składy zmieniają się
  z dnia na dzień (zawodnicy wędrują do NBA i z powrotem), stąd niska przewidywalność: faworyt wygrywa w 60%.
- **NCAA kobiet**: 4 kwarty po 10 minut; z terminarza wypadają mecze z uczelniami spoza Division I, jak u mężczyzn.
- **Japonia B2** (`zrodla/bleague.py`, zakładka 2 terminarza; od 2026/27 liga nazywa się B.ONE i ma 25 drużyn zamiast 14).
  Faworyci wygrywają ok. 3 pp częściej, niż zapowiada kalkulator, we wszystkich przedziałach.
- **Chiny CBA** (`zrodla/azja.py`): to główna liga, nie liga rezerw. **Od 2025/26 CBA gra kwarty po 10 minut zamiast 12**
  (średnia suma punktów spadła z 208 do 179), więc sezony 2023/24 i 2024/25 leżą tylko w archiwum do historii spotkań
  (1057 meczów) i model ich nie czyta. W terminarzu gospodarzem jest drużyna podana w źródle po lewej; dla meczu
  rozegranego potwierdza to strona meczu.
- **Korea KBL**: w bieżącym sezonie liczba punktów skoczyła (156 → 169 w meczu) i prognoza sumy jest **zaniżona o 6,8 pkt**
  (95 meczów), więc typom „poniżej" w KBL nie należy teraz ufać. Mecze ligi rezerw, pucharu i EASL są odrzucane.
- **Japonia W League**: tylko najwyższa dywizja (od 2024/25 „Premier", 8 drużyn), bez drugiej dywizji i baraży. Mała próba.
- **Tajwan TPBL**: 7 drużyn, kwarty po 12 minut. **Bez kwart** (są tylko w pełnych statystykach meczu, 600 kB na mecz),
  więc typy tylko na cały mecz, a po dogrywce wynik po 4 kwartach zostaje pusty. Typy „powyżej" wchodziły w 55% przy
  zapowiadanych 49%.
- **Polska PLK** (`zrodla/europa.py`): jedna strona terminarza na sezon, z kwartami i dogrywkami. Drużyna jest rozpoznawana
  po numerze klubu; trzy kluby dostały na stronie nowy numer (Stal Ostrów, GTK Gliwice, Dziki Warszawa) i są powiązane
  ręcznie w `PLK.TEN_SAM_KLUB`. Kolejna taka zmiana pokaże się jako nowa drużyna, dopóki się jej tam nie dopisze.
- **Włochy Serie A**: kalendarz i strona każdego meczu (kwarty). Serwer jest wolny: pierwsze pobranie trwało godzinę.
  Drużyna jest rozpoznawana po kodzie klubu (Cantù i Trieste zmieniły kod, powiązane w `LBA.TEN_SAM_KLUB`).
- Nazwy drużyn w ligach azjatyckich są wpisane po angielsku w `zrodla/azja.py` (źródła podają je po koreańsku, japońsku
  i chińsku); drużyna, której tam nie ma (nowa w lidze), pokaże się pod nazwą ze źródła.
- Odświeżanie: `python -m zrodla.odswiez koszykowka japonia azja europa` (wszystko jest też w pełnym odświeżaniu).

### Australia NBL i Japonia B.League

Dodane 12 grudnia 2026. Obie liczone są wariantem „z samych wyników" (opis niżej), z czynnikami wyłączonymi
i domyślnymi ustawieniami koszykówki (nic nie było strojone pod te ligi).

**Australia NBL** (ESPN, to samo źródło co NBA; `[koszykowka.espn]` w `config.toml`).

- Wyniki z kwartami i dogrywkami od 2023/24 (580 meczów), terminarz na 10 dni; sezon 2022/23 do H2H
  (`python -m zrodla.archiwum nbl`, 152 mecze). Starszych sezonów ESPN nie ma.
- **Statystyk meczowych nie używam.** ESPN ma je tylko dla części meczów NBL (w sezonie 2025/26 prawie wcale),
  a w kilku są puste. Z nimi pierwszy test dał sumy zawyżone o 67 pkt, więc zostały wyrzucone z bazy.
- Test kroczący na 398 meczach: błąd kalibracji wszystkich rynków 1,4 / 0,4 / 1,5 pp (2024/25, 2025/26, bieżący).
  Faworyt wygrywał w 67,8% / 63,0% / 51,7% przy zapowiadanych 62,4% / 65,1% / 63,9%.
- **Najsłabszy punkt:** faworyci z zapowiedzią 70–80% wygrywali w 58,8% (68 meczów), a w bieżącym sezonie faworyci
  trafiają o 12 pp rzadziej, niż wynika z procentów (87 meczów). Liga ma 10 drużyn i ok. 150 meczów w sezonie, więc
  to może być przypadek, ale wysokim procentom na zwycięzcę w NBL trzeba ufać mniej niż w innych ligach.
- Sumy punktów zaniżone średnio o 2,6 pkt; typy „powyżej" na cały mecz wchodziły w 53,2% przy zapowiadanych 49,4%.
- Kursów ESPN dla NBL nie podaje, braki zawodników nie są pobierane.

**Japonia B.League** (`zrodla/bleague.py`, źródło: oficjalna strona bleague.jp). Najwyższa liga: B1, od 2026/27
pod nazwą B.PREMIER (26 drużyn).

- Lista meczów pochodzi z terminarza dnia, a wynik z kwartami, dogrywki, angielskie nazwy i numery klubów ze strony
  meczu (1 MB na mecz, pierwsze pobranie ok. 30 minut; potem tylko nowe mecze). 2535 meczów od 2023/24, wszystkie
  z kwartami oprócz jednego. Mecze Gwiazd i pokazowe są odrzucane po nazwie rozgrywek.
- Drużyna jest rozpoznawana po numerze klubu i nosi ostatnią nazwę (np. Sunrockers Shibuya to dziś Tokyo Sunrockers).
  Nazwy są po angielsku, pisownia bukmachera może się różnić („Alvark Tokio").
- Test kroczący na 1763 meczach: błąd kalibracji wszystkich rynków 0,5 / 0,8 / 1,3 pp. Faworyt wygrywał w 69,3% /
  67,4% / 68,9% przy zapowiadanych 67,4% / 66,9% / 64,9%; średni błąd różnicy punktów 10,6.
- Faworyci z zapowiedzią 70–80% wygrywali w 80,0% (426 meczów), czyli procent jest tu **zaniżony o ok. 5 pp**;
  w pozostałych przedziałach zgadza się do 2 pp.
- Sumy punktów zaniżone średnio o 1,6 pkt, w bieżącym sezonie o 4,8 pkt (punktów przybywa: średnio 157, 163 i 169
  w meczu w kolejnych sezonach); typy „powyżej" wchodziły w 52,0% przy zapowiadanych 49,4%.
- Terminarz na 10 dni; drużyna bez żadnego meczu w bazie (nowa w lidze) pojawi się po pierwszym rozegranym meczu.
  Starszych sezonów do H2H nie pobierałem. Kursów i braków zawodników nie ma.
- Odświeżanie: `python -m zrodla.odswiez japonia` (jest też w pełnym odświeżaniu); NBL w części `koszykowka`.

### Hiszpania ACB i ligi portugalskie

Dodane 12 grudnia 2026. Obie liczone są wariantem „z samych wyników" (opis niżej), z czynnikami wyłączonymi.

**Hiszpania ACB** (`zrodla/acb.py`, źródło: strona kalendarza acb.com, jedno zapytanie na sezon).

- Źródło podaje wynik końcowy, liczbę dogrywek i terminarz do końca sezonu. **Kwart nie podaje**, więc są tylko typy
  na cały mecz, a w meczu z dogrywką wynik po 4 kwartach zostaje pusty (wiadomo tylko, że był remis).
- Drużyna jest rozpoznawana po numerze klubu i nosi ostatnią nazwę (sponsor w nazwie zmienia się co sezon).
- Test kroczący na 711 meczach (2024/25, 2025/26, bieżący): błąd kalibracji 2,0 / 0,7 / 1,9 pp. Faworyt wygrywał
  w 67,3% / 69,0% / 65,7% przy zapowiadanych 67,1% / 68,5% / 67,1%; średni błąd różnicy punktów 9,7.
- **Sumy punktów są zaniżone średnio o 3,0 pkt** (2,8 / 2,6 / 4,9 w kolejnych sezonach): w ACB punktów przybywa
  z roku na rok (średnio 166 w meczu w 2023/24, 172, 176, a w bieżącym sezonie 185). Typy „powyżej" na cały mecz
  wchodziły w 54,9% przy zapowiadanych 49,5%, „poniżej" w 45,1% przy 50,5%. Doganianie poziomu ligi, które działa
  w NBA, sprawdziłem w dwóch ustawieniach (10 dni / 50 meczów i 30 dni / 15 meczów): zmniejsza przesunięcie do 2,5
  i 1,8 pkt, ale poprawa błędu ma t = 2,0 i 2,3, poniżej progu 2,5, więc zostało wyłączone.
- Starsze sezony do H2H od 2015/16 (`python -m zrodla.archiwum acb`, 2525 meczów).

**Portugalia** (`zrodla/fpb.py`, źródło: strona federacji fpb.pt): LPB, Proliga, 1. i 2. Divisão mężczyzn, LFB oraz
1. i 2. Divisão kobiet.

- Lista meczów z wynikiem końcowym to kilka zapytań na sezon; **kwarty, dogrywki i fazę rozgrywek podaje karta
  meczu: jedno zapytanie na mecz**, pobierane raz. Pierwsze pobranie (7,7 tys. meczów od 2023/24) trwa ok. godziny.
  Karta, która nie zgadza się z wynikiem, jest odrzucana, a mecz zostaje z samym wynikiem końcowym.
- Terminarz obejmuje najbliższe tygodnie (tyle pokazuje strona kalendarza rozgrywek).
- Nazwy drużyn zawierają sponsora. Dwie nazwy łączę w jedną drużynę tylko wtedy, gdy mają ten sam herb, wspólne
  słowo w nazwie, tę samą końcówkę rezerw („B") i nie grały w tym samym czasie; inaczej zostają osobno, a drużyna
  po zmianie nazwy zaczyna bez historii.
- 2. ligi mają kilkadziesiąt drużyn w seriach regionalnych: drużyny z różnych serii prawie ze sobą nie grają,
  więc porównanie ich siły jest słabe (jak w NCAA), a wiele drużyn to rezerwy o zmiennym składzie.
- Starszych sezonów do H2H nie pobierałem (tysiące kart meczów).

Test kroczący (2024/25, 2025/26 i bieżący sezon), mecze od 2023/24:

| Liga | Meczów | Błąd kalibracji (pp) | Faworyt: zapowiadane → faktyczne | Przesunięcie sumy (pkt) |
|---|---|---|---|---|
| LPB | 317 | 1,2 / 1,5 / 1,5 | 72,7% → 73,8% | −1,7 |
| Proliga | 527 | 1,6 / 0,7 / 1,8 | 68,0% → 70,8% | −1,8 |
| 1. Divisão | 831 | 0,6 / 0,1 / 1,3 | 70,5% → 70,6% | −0,4 |
| 2. Divisão | 1655 | 0,8 / 0,7 / 0,8 | 75,7% → 76,4% | −1,0 |
| LFB (kobiety) | 324 | 0,6 / 1,1 / 2,4 | 74,0% → 77,5% | −2,8 |
| 1. Divisão kobiet | 577 | 0,8 / 0,5 / 0,9 | 74,6% → 76,9% | −1,1 |
| 2. Divisão kobiet | 1113 | 0,7 / 0,5 / 0,7 | 79,4% → 79,8% | −0,4 |

- **Ściąganie drużyn do średniej ligi jest słabsze niż domyślne** (`grzbiet = 1.0` zamiast 3,0). Przy domyślnym
  faworyci wygrywali o 3–6 pp częściej, niż zapowiadał model (70,7% zapowiadane, 74,1% faktycznie w 2024/25).
  Wybór na sezonie 2024/25 spośród 3 / 1 / 0,3 / 0,1 / 0,03: tylko wariant 1,0 poprawił trafność procentów
  powyżej progu (t = 3,1), a faworyt wyszedł 73,9% przy 73,9%. Na późniejszych sezonach poprawa się potwierdziła
  (t = 4,7 w 2025/26 i 2,8 w 2026/27), ale **zaniżenie nie znikło całkiem**: 74,9% → 76,6% i 75,0% → 77,8%.
  W bieżącym sezonie najgorzej wypada przedział 50–60% (55% zapowiadane, 64% faktycznie, 207 meczów).
  Pamięć 240 dni zamiast 120 pogarszała wynik, 60 dni nie pomogło w sezonie wyboru. Koszt: średni błąd sumy
  punktów większy o 0,2–0,3 pkt, bez wpływu na kalibrację typów na sumy.
- Typy „powyżej" na sumy wchodziły w 51,1% przy zapowiadanych 49,4%.
- Przy okazji poprawiony błąd symulacji koszykówki: liczba posiadań miała sztywną dolną granicę 60, co w ligach
  z małą liczbą punktów (umowne tempo 52–57 w ligach kobiet) zawyżało sumy o 7–17 pkt. Teraz granica to 60 tylko
  przy tempie od 62 w górę, niżej 80% tempa; dotychczasowe ligi liczą się bez zmian.
- 944 karty meczów federacja zostawiła puste (prawie wszystkie z 2023/24): te mecze mają sam wynik końcowy
  i liczą się jak bez dogrywki, choć tego nie wiadomo.

### Koszykówka z samych wyników

Liga koszykarska bez statystyk meczowych (rzuty, zbiórki, straty) jest liczona z samych wyników. Liczby posiadań
wtedy nie znamy, więc model przyjmuje jedno tempo dla całej ligi, a siłę ataku i obrony liczy w punktach.
Udział trójek i wolnych (potrzebny tylko do kształtu rozrzutu) to wartości typowe: 33% i 16% punktów.

```
.\.venv\Scripts\python.exe -m zrodla.wlasne wyniki.csv --liga "I liga kosz" --dyscyplina koszykowka --minuty 40
.\.venv\Scripts\python.exe -m zrodla.wlasne terminarz.csv --liga "I liga kosz" --dyscyplina koszykowka --terminarz
```

Kolumny pliku wyników: `data;gospodarz;gosc;wynik` (wynik końcowy, z dogrywką) i opcjonalnie `kwarty`
(np. `20:18 25:22 19:24 21:20`, dogrywki dopisane na końcu). Mecz z dogrywką bez kwart wymaga kolumny `po4`
(wynik po 4 kwartach, np. `80:80`). Wiersz, w którym kwarty nie sumują się do wyniku, jest odrzucany.

Ile się traci, zmierzone na NBA i Eurolidze (te same mecze, test kroczący, czynniki wyłączone;
`python -m sprawdzenie.kosz_wyniki`):

| Liga | Dane | Trafność zwycięzcy | Logloss | Błąd sumy | Błąd różnicy | Kalibracja 2024/25 | 2025/26 | 2026/27 |
|---|---|---|---|---|---|---|---|---|
| NBA (2787 meczów) | pełne statystyki | 66,7% | 0,6096 | 14,90 | 11,26 | 0,7 | 0,4 | 1,6 |
| NBA | wyniki z kwartami | 67,0% | 0,6100 | 14,91 | 11,25 | 0,7 | 0,6 | 1,6 |
| NBA | same wyniki końcowe | 67,0% | 0,6101 | 14,91 | 11,25 | 1,0 | 0,6 | 1,4 |
| Euroliga (833 mecze) | pełne statystyki | 62,8% | 0,6299 | 13,63 | 9,25 | 1,9 | 0,6 | 1,8 |
| Euroliga | wyniki z kwartami | 62,7% | 0,6297 | 13,63 | 9,25 | 2,3 | 0,7 | 1,7 |
| Euroliga | same wyniki końcowe | 62,9% | 0,6297 | 13,63 | 9,25 | 1,9 | 0,9 | 1,7 |

Wniosek: na rynkach całego meczu (zwycięzca, handicap, suma) statystyki meczowe nie dają mierzalnej przewagi nad
samym wynikiem; różnice są w granicach przypadku. Co naprawdę się traci:

- **bez kwart nie ma typów na połowy i kwarty** (pojawią się, gdy liga ma co najmniej 100 meczów z kwartami);
- **czynniki** (mecz dzień po dniu, forma, braki zawodników) są wyłączone, jak we wszystkich ligach poza NBA i NHL;
- **rynków zawodników nie ma**;
- sprawdzian zrobiono na ligach z ponad 1000 meczów historii. Liga z kilkudziesięcioma wpisanymi wynikami ma
  procenty mocno ściągnięte do średniej i szerokie: to nie jest zmierzone osobno;
- wyniki własnej ligi koszykarskiej wpisuje się też na stronie: zakładka **Tabele**, przełącznik „Koszykówka”. Mecz musi być
  w terminarzu ligi (plik z `--terminarz`); pola to wynik końcowy, opcjonalnie kwarty, a po dogrywce bez kwart wynik
  po 4 kwartach. Czas gry (40 albo 48 minut) bierze się z meczów ligi już zapisanych w bazie, a w lidze bez meczów to 40.
  Tabela koszykarska liczy wynik końcowy z dogrywką, kolejność według odsetka zwycięstw i różnicy punktów
  (bez meczów bezpośrednich i bez podziału na grupy).
- wyniki własnej ligi hokejowej wpisuje się tak samo (przełącznik „Hokej”): wynik końcowy i zakończenie (regulaminowy czas,
  dogrywka, karne; po dogrywce i karnych różnica to jedna bramka). Tercji się nie wpisuje, więc typów na tercje nie ma.
  Tabela hokejowa: 3 punkty za zwycięstwo w regulaminowym czasie, 2 po dogrywce lub karnych, 1 za porażkę po dogrywce
  lub karnych; ligę z 2 punktami za każde zwycięstwo (jak NHL) dopisz w `config.toml`, `[tabele] hokej_2pkt`.
  To punktacja przyjęta domyślnie, nie sprawdzona dla Twojej ligi: porównaj tabelę z oficjalną.

## Nowa liga zakładana na stronie

Zakładka **Tabele**, na dole „Załóż nową ligę": nazwa, dyscyplina (w koszykówce także czas gry) i pola na wklejone dane
albo plik CSV: tabela u siebie i na wyjeździe z dniem, na który jest aktualna (tylko piłka), rozegrane mecze z wynikami,
terminarz. Wystarczy jedno z nich. Formaty są te same co w plikach dla `python -m zrodla.wlasne` (wzór nagłówka widać
w pustym polu). Zasada: **wszystko albo nic**. Przy jakimkolwiek błędzie (tabela, która się nie sumuje, nieczytelny wiersz,
drużyna z terminarza, której nie ma w tabeli ani w wynikach, dwie nazwy różniące się tylko wielkością liter, mecz
w terminarzu i w wynikach naraz) nic się nie zapisuje, a strona pokazuje listę błędów. Nazwa nie może się pokrywać
z istniejącą ligą. Własną ligę można tam też usunąć w całości („Usuń tę ligę", z potwierdzeniem przez wpisanie nazwy);
lig pobieranych ze źródeł usunąć się nie da. Uwaga: liga hokejowa albo koszykarska założona z samym terminarzem nie ma
z czego liczyć, dopóki nie wpiszesz wyników.

### Tabela ze zdjęcia

W formularzu nowej ligi piłkarskiej jest część „Tabela ze zdjęcia". Potrzebne są **dwie** tabele: u siebie i na wyjeździe
(z samej tabeli ogólnej podziału nie da się odtworzyć). Dla każdej wybierasz zdjęcie albo zrzut ekranu, albo wklejasz
tekst skopiowany ze strony, i naciskasz „Odczytaj". Gdy odczytane są obie, aplikacja łączy je po nazwach drużyn
i wypełnia pole tabeli. **Niczego nie zapisuje**: liga powstaje dopiero po „Załóż ligę", po zwykłych sprawdzeniach.

- Obraz czyta Tesseract (ten sam program co przy kursach ze zrzutu, patrz „Kursy ze zrzutu ekranu").
- Wiersz jest przyjęty tylko wtedy, gdy mecze są sumą zwycięstw, remisów i porażek. Pozostałe wiersze strona
  wypisuje jako nieodczytane: trzeba je dopisać ręcznie.
- Rozumiane układy kolumn: mecze, potem zwycięstwa, remisy, porażki (punkty mogą stać przed nimi albo na końcu),
  gole jako `14:6`, `14-6` albo dwie liczby.
- Nazwy różniące się w obu tabelach pojedynczymi literami są łączone, a strona pokazuje, które połączyła.
- Błędu w liczbie goli pojedynczy wiersz nie zdradzi; wyłapuje go dopiero sprawdzenie całej tabeli przy zakładaniu
  ligi (gole strzelone u siebie = gole stracone na wyjeździe). **Każdy wiersz porównaj z oryginałem.**
- **Język polski.** Tesseract z winget ma tylko angielski i polskie litery wychodzą źle („Orzeł" jako „Orzet").
  Język polski nie wymaga uprawnień administratora: utwórz katalog `dane/tessdata`, skopiuj do niego
  `eng.traineddata` z `C:\Program Files\Tesseract-OCR\tessdata` i dołóż `pol.traineddata`
  z https://github.com/tesseract-ocr/tessdata_fast. Gdy w `dane/tessdata` jest `eng.traineddata`, aplikacja czyta
  języki tylko stamtąd (inny katalog: `config.toml`, `[ocr] tessdata`). Katalog nie jest w repozytorium.
- Sprawdzone na dwóch obrazach wygenerowanych (jasny i ciemny, po 6 drużyn): wszystkie liczby odczytane dobrze.
  Nazwy: z samym angielskim 4 z 6 źle; z polskim 10 z 12 dobrze (zostało „Orzet", „tysica" zamiast „Łysica"
  i „Il" zamiast „II"). **Na prawdziwych zdjęciach z telefonu nie było sprawdzane**; krzywe, nieostre
  albo ciemne zdjęcie da gorszy odczyt. Zrzut ekranu jest dużo pewniejszy niż zdjęcie monitora.

### Wyniki i terminarz ze zdjęcia

Pod polami „Rozegrane mecze" i „Terminarz" jest rozwijana część „Odczytaj … ze zdjęcia albo z tekstu skopiowanego
ze strony". Działa we wszystkich trzech dyscyplinach. Odczyt **dopisuje wiersze do pola** (bez powtórek) i niczego
nie zapisuje; kolejne zdjęcia, np. następne kolejki, odczytuje się po jednym.

- **Trzy układy do wyboru** (lista „Układ" przy przycisku; aplikacja nie zgaduje go sama):
  - *data między drużynami*: gospodarz, pod nim wiersz z datą i godziną, pod nim gość (tak pokazują mecze strony
    z wynikami na żywo). Z wiersza z datą zostaje tylko data i godzina, reszta (ikony) jest pomijana; z wierszy
    drużyn znikają resztki herbu z przodu i pojedyncze znaki z tyłu. Dalej działa jak „drużyna pod drużyną",
    z tymi samymi zastrzeżeniami;
  - *mecz w jednym wierszu*: „28.11.2026 Unia - Orzeł 2:1 (1:0)", „Unia 2:1 Orzeł", w terminarzu
    „12.12.2026 18:30 Orzeł - Unia";
  - *drużyna pod drużyną*: gospodarz w jednym wierszu, gość w następnym. W wynikach zaraz po nazwie stoi wynik,
    a za nim ewentualnie części gry („Unia 2 (1)" i pod spodem „Orzeł 1 (0)"; w koszykówce „Astoria 88 20 25 19 24").
    Data i godzina mogą stać w osobnym wierszu nad parą albo w lewej kolumnie obok drużyn. „Po dogrywce" /
    „po karnych" może być przy drużynie albo w osobnym wierszu.
- **Układ „drużyna pod drużyną" jest mniej pewny**: pary powstają z kolejnych wierszy, więc zgubiony wiersz przesuwa
  następne pary aż do najbliższego wiersza z samą datą albo godziną (wtedy niesparowana drużyna wraca jako
  nieodczytana). Sprawdź, kto jest gospodarzem. Liczba na końcu nazwy („Sokół 11") zostanie wzięta za wynik;
  zostają w nazwie tylko liczby z zerem na początku („Schalke 04") i dłuższe niż trzy cyfry.
- **Data** w wierszu meczu albo w osobnym wierszu nad meczami (nagłówek kolejki): `28.11.2026`, `2026-11-28`,
  `28 listopada 2026`. Przy dacie bez roku dopisywany jest rok, w którym dzień wypada najbliżej dzisiejszego,
  i strona to zaznacza. Mecz bez żadnej daty nad sobą wraca jako nieodczytany.
- **Piłka**: wynik w nawiasie to wynik do przerwy. **Hokej**: „pd.", „po dogr.", „OT" to dogrywka, „k.", „po karnych",
  „SO" to karne. **Koszykówka**: cztery lub więcej wyników w nawiasie to kwarty (przyjęte tylko, gdy sumują się
  do wyniku); mecz z dogrywką bez kwart dostaje oznaczenie OT i puste `po4`, które trzeba dopisać.
- **Nazwy drużyn** to najsłabsze miejsce: literówka odczytu tworzy osobną drużynę. Po każdym odczycie strona wypisuje
  drużyny z liczbą meczów i liczbę drużyn w całym polu: **porównaj ją z liczbą drużyn w lidze**. Nazwę odczytaną
  rzadziej aplikacja zamienia na bardzo podobną odczytaną częściej (i mówi o tym); podobnych nazw o tej samej
  liczbie wystąpień nie łączy, tylko je wskazuje. Końcowe „Il" poprawia na „II".
- Wiersz, w którym odczyt zgubił dwukropek wyniku („21" zamiast „2:1"), wraca jako nieodczytany.
  Wyniku przekręconego na inny poprawny wynik (np. 3:1 zamiast 8:1) nic nie wykryje.
- Sprawdzone na trzech obrazach wygenerowanych (18 meczów): 17 wierszy odczytanych z dobrymi wynikami, datami
  i godzinami, 1 odrzucony (zgubiony dwukropek), 2 nazwy z 36 z literówką (obie wskazane jako podobne).
  Układ „drużyna pod drużyną": dwa obrazy (6 wyników, 4 mecze terminarza): wszystkie pary, wyniki, daty i godziny
  dobrze, 1 nazwa z literówką (wskazana), ale **1 z 6 wyników do przerwy odczytany źle** (0:0 zamiast 0:1)
  i tego nic nie wykryło.
  **Na prawdziwych zdjęciach z telefonu ani na zrzutach konkretnych stron nie było sprawdzane**
  (narzędzie do tego: niżej).

### Sprawdzian odczytu ze zdjęć

Porównuje to, co aplikacja odczytała z obrazu, z wzorcem przepisanym ręcznie:

    python -m sprawdzenie.odczyt_zdjec

- **Twoje zdjęcia**: włóż je do `sprawdzenie/zdjecia` (katalog poza repozytorium; mogą być podkatalogi). Do każdego
  zdjęcia dopisz plik `.txt` o tej samej nazwie. Pierwszy wiersz mówi, co jest na zdjęciu: `tabela` albo
  `wyniki;pilka;jeden` albo `terminarz;hokej;dwa` (rodzaj; dyscyplina; układ: `jeden` = mecz w jednym wierszu,
  `dwa` = drużyna pod drużyną). Kolejne wiersze to to, co POWINNO się odczytać, w zapisie pól formularza:
  tabela `druzyna;m;z;r;p;gz;gs`, wyniki `data;gospodarz;gosc;wynik;polowa` (w hokeju i koszykówce kolumny jak
  w polu „Rozegrane mecze"), terminarz `data;godzina;gospodarz;gosc`. Wiersz zaczynający się od `#` to komentarz.
  Przykłady plików: `sprawdzenie/zdjecia_probne/czyste`.
- **Wynik**: `sprawdzenie/odczyt_zdjec.md`. Dla każdego obrazu: ile wierszy wzorca odczytano bezbłędnie, ile z samą
  literówką w nazwie drużyny (liczby dobre), ile źle albo wcale, ile wierszy odczyt dodał od siebie; pod tabelą
  wypisane są konkretne wiersze.
- **Prawdziwych zdjęć z telefonu w projekcie nie ma, więc na nich sprawdzian jeszcze nie był uruchomiony.**
  To, co jest w `sprawdzenie/zdjecia_probne`, to 7 obrazów wygenerowanych (40 wierszy) i ich dwie przeróbki
  **udające** zdjęcie (obrót, rozmycie, cień, kompresja JPG). Przeróbka to nie zdjęcie: nie ma w niej mory
  z monitora, odblasków ani perspektywy, więc liczby niżej są tylko wskazówką.

  | obrazy | wierszy | bezbłędnie | sama literówka w nazwie | źle albo brak | dodane przez odczyt |
  |---|---|---|---|---|---|
  | wygenerowane (jak zrzut ekranu) | 40 | 33 | 6 | 1 | 1 |
  | lekko zepsute (obrót 1,5°, lekkie rozmycie, cień) | 40 | 24 | 12 | 4 | 0 |
  | mocno zepsute (obrót 4°, rozmycie, mocny cień) | 40 | 0 | 0 | 40 | 4 |

  Przed dodaniem podwójnego odczytu (niżej) było odpowiednio 32/6/2, 17/9/14 i 0/0/40.
- **Prawdziwe zrzuty ekranu ze strony z wynikami** (liga boliwijska, 5 grudnia 2026; to zrzuty, nie zdjęcia
  z telefonu): dwie tabele po 16 drużyn i terminarz 14 meczów, w `sprawdzenie/zdjecia/boliwia` (poza repozytorium).

  | obraz | wierszy | bezbłędnie | sama literówka w nazwie | źle albo brak | dodane przez odczyt |
  |---|---|---|---|---|---|
  | tabela u siebie (508 pikseli szerokości) | 16 | 9 | 5 | 2 | 0 |
  | tabela na wyjeździe | 16 | 9 | 5 | 2 | 0 |
  | terminarz (układ „data między drużynami") | 14 | 8 | 6 | 0 | 0 |

  Przed poprawkami z obu tabel nie wchodził ani jeden wiersz. Teraz wchodzi po 14 z 16, wszystkie z dobrymi
  liczbami; „literówka" to sklejone słowa („AlwaysReady", „SABulo Bulo") i resztki herbu przed nazwą
  („JĄ Independiente"), które trzeba poprawić ręcznie. Odrzucone wiersze to zgubiona cyfra („11" zwycięstw
  odczytane jako „1") albo sklejone kolumny („145" zamiast „14 5"): aplikacja ich nie zgaduje.
  Terminarz: wszystkie 14 par, dat i godzin dobrze; 6 nazw do poprawki („Always Read", „Bloomin", „Tomaya"
  z uciętą końcówką, „SABulo Bulo", „f3 Nacional Potosi", „WY Always Ready"), wszystkie wskazane w uwagach jako
  podobne do innych. Przed dodaniem układu „data między drużynami" wychodziło z tego zrzutu 0 dobrych wierszy
  i 16 śmieciowych.

- **Wniosek na dziś**: odczyt jest zrobiony pod zrzut ekranu. Już lekko krzywy i nieostry obraz gubi co trzeci
  wiersz, a mocno zepsuty jest nie do odczytania. Większość strat to wiersze odrzucone (widać je w „nieodczytane"),
  ale zdarzają się wiersze przyjęte z błędem: wynik do przerwy 0:0 zamiast 0:1 na czystym obrazie. Wiersz tabeli
  „8 2 2 4 812 4" (zlepione gole) sprawdzian wyłapał: teraz jest rozdzielany według różnicy bramek (8:12).
- **Podwójny odczyt**: tabela, wyniki i terminarz są czytane dwa razy, w oryginalnej wielkości i po trzykrotnym
  powiększeniu, a zostaje odczyt, z którego wychodzi więcej przyjętych wierszy (przy remisie oryginalny).
  W wynikach i terminarzu najpierw liczą się mecze, w których obie nazwy składają się z samych liter: zły odczyt
  potrafi dać więcej wierszy, ale ze śmieci.
  Drobne litery ze zrzutów stron czytają się po powiększeniu dużo lepiej, duże bywają gorzej, a po samej
  szerokości obrazu nie da się tego poznać, stąd dwa odczyty. Powiększa Windows (System.Drawing przez PowerShell),
  bez dodatkowych bibliotek; gdzie się nie da, zostaje sam odczyt oryginału. Odczyt trwa przez to około dwa razy
  dłużej. „Więcej wierszy" nie zawsze znaczy „lepiej": na mocno zepsutych obrazach wybór dodał 3 śmieciowe wiersze.
  Kursów ze zrzutu to nie dotyczy (czytane jak dotąd, raz).
- **Zlepione gole w tabeli**: gdy odczyt zgubi dwukropek („41:9" → „419"), aplikacja rozdziela gole według kolumny
  różnicy bramek (41 − 9 = 32) i przyjmuje wiersz tylko wtedy, gdy pasuje dokładnie jeden podział. Bez kolumny
  różnicy wiersz wraca jako nieodczytany. Dodatkowo każdy wiersz tabeli musi być możliwy: najwyżej 10 goli na mecz,
  goli strzelonych nie mniej niż zwycięstw, straconych nie mniej niż porażek.
- **Resztki herbu przed nazwą** („@", „($)", pojedyncza litera) są obcinane. Dwuliterowych („YJ", „JĄ") nie da się
  odróżnić od prawdziwych skrótów („KS", „GV"), więc zostają do ręcznej poprawki.
- Aplikacja nadal **nie prostuje obrazu i nie wyrównuje jasności**. Inne tryby Tesseracta nie pomogły: `--psm 4` na czystych 34 bezbłędnie, ale na lekko zepsutych 6
  (zamiast 17); `--psm 3` i `11` gorsze wszędzie. Został `--psm 6`.

## Liga bez źródeł: start z tabeli

Dla ligi piłkarskiej, której nie ma w żadnym źródle, wystarczą trzy rzeczy:

1. **Tabela u siebie i na wyjeździe** ze stanem na konkretny dzień (mecze, zwycięstwa, remisy, porażki, gole).
2. **Terminarz** pozostałych meczów (data, opcjonalnie godzina czasu polskiego, gospodarz, gość).
3. **Wyniki** wpisywane potem w zakładce **Tabele**: mecz przechodzi do historii, tabela i siła drużyn przeliczają się same.
   Mecz, którego nie ma w terminarzu (zaległy, przełożony, pominięty w pliku), dopisuje się tam samo w „Dodaj mecz spoza
   terminarza": data, opcjonalnie godzina i dwie drużyny z listy. Nową drużynę dodaje się tam samo: pozycja „nowa drużyna…”
   i nazwa (nazwa różniąca się od istniejącej tylko wielkością liter albo odstępami jest odrzucana). Drużyna bez żadnego
   wyniku nie da się policzyć, a przy kilku pierwszych wynikach widok meczu ostrzega o małej próbie. Mecz bez wyniku można też usunąć z terminarza. Uwaga: wczytanie terminarza z pliku zastępuje cały terminarz,
   razem z meczami dopisanymi na stronie.
   Wpisany wynik można cofnąć (mecz wraca na listę czekających).

Pliki CSV (średnik, przecinek albo tabulator):

```
druzyna;m_dom;z_dom;r_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;r_wyj;p_wyj;gz_wyj;gs_wyj
Orzeł;3;3;0;0;9;1;3;2;1;0;6;3
```

**Hokej** (od 6 grudnia 2026; w formularzu „Załóż nową ligę” na stronie i z wiersza poleceń; formularz odczyta tabelę ze zdjęcia
albo wklejonego tekstu, a gdy podasz tabelę ogólną i jedną z dwóch pozostałych, trzecią policzy z różnicy, także w piłce):
zamiast remisów kolumny `zd` i `pd`, czyli zwycięstwa i porażki po dogrywce lub karnych, a gole takie jak w tabeli ligi:

```
druzyna;m_dom;z_dom;zd_dom;pd_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;zd_wyj;pd_wyj;p_wyj;gz_wyj;gs_wyj
Orzeł;13;8;2;0;3;59;34;12;9;0;1;2;38;24
```

Zwycięzca po dogrywce lub karnych ma w tabeli zawsze dokładnie jeden gol więcej, więc aplikacja odejmuje te gole
(`gz - zd`, `gs - pd`) i liczy siłę z samych 60 minut, a mecze z dogrywką traktuje jak remisy po 60 minutach.
Czego w takiej lidze nie ma: szansa w dogrywce to 50/50 (brak danych, kto wygrywa dogrywki), udział karnych przyjęty
jak przeciętnie (30%), typów na tercje nie ma. Tak założona jest liga „Czechy Extraliga".

Częstość remisów (w piłce i w hokeju) jest dopasowywana także do remisów z tabeli startowej: mecze u siebie każdej
drużyny liczone są jak mecze z przeciętnym rywalem. Przy małej tabeli poprawka jest ściągana do zera.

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
  W piłce siła liczona z mieszanki goli i strzałów celnych. W piłce dodatkowo (od 5 grudnia 2026):
  poprawka na remisy podnosi 1:1, 2:2 itd., ale nie 0:0 (`remis_bez_00`), a prognozowana suma goli meczu
  jest ściągana do średniej ligi (`sciaganie_sumy = 0.7`); uzasadnienie w „Sprawdzenie".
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

**Wybrany okres na tle wcześniejszych**: `python -m sprawdzenie.okres NBA NHL --od 2026-11-05 --do 2026-12-05`
(najpierw `python -m sprawdzenie.test_kroczacy NHL NBA`). Wynik w `sprawdzenie\okres.md`: zwycięzcy, suma
i różnica w okresie, w tym sezonie wcześniej i w poprzednim sezonie, kalibracja typów, działanie poprawek,
największe niespodzianki. Sprawdzian z 5 grudnia 2026 (NBA 206 meczów, NHL 215):

- **NHL**: nic nie odstaje. Faworyt wygrał 56,3% meczów, model zapowiadał 57,1%; suma goli i wszystkie grupy typów
  w granicach zwykłego rozrzutu.
- **NBA, zwycięzcy i różnica**: w granicach rozrzutu (faworyt 63,6% przy zapowiadanych 67,8%, z = -1,3; średni błąd
  różnicy +0,2 pkt). Poprawki (mecz dzień po dniu, forma, braki) w tym jednym miesiącu nie pomogły (błąd różnicy
  11,14 z nimi, 10,82 bez), choć w całych sezonach pomagają (10,78 wobec 11,07 i 11,12 wobec 11,47).
- **NBA, suma punktów: model zawyżał**. W okresie średnio o 4,5 pkt (z = +3,5), od początku sezonu o 4,2. W poprzednim
  sezonie zaniżał o 0,9, a miesiąc do miesiąca błąd wędruje od -6 do +6: poziom punktów w lidze zmienia się
  szybciej, niż model go dogania (mecz waży połowę dopiero po 120 dniach, więc na początku sezonu liczy się
  głównie poprzedni). Skutek: typy „poniżej" wchodzą częściej, niż mówi procent (typy z szansą 50-60%: weszło
  56,9% przy zapowiadanych 52,4%).
- **Doganianie poziomu ligi** (włączone w NBA od 5 grudnia 2026; `poziom_dni = 10`, `poziom_k = 50`
  w `config.toml`, `[model.liga."NBA"]`): do średniej skuteczności i tempa ligi dodawana jest średnia reszt
  z ostatnich meczów (waga maleje o połowę co 10 dni, ściąganie do zera wagą 50 meczów). Zmienia sumę punktów,
  różnicy praktycznie nie rusza. Przy meczu aplikacja pokazuje, o ile punktów suma jest przesunięta.
  - **Decyzja**: na samym sezonie 2024/25 efekt był poniżej progu (t = 2,1). Ponieważ trwa już sezon 2026/27,
    decyzja zapadła na dwóch zakończonych sezonach 2024/25 i 2025/26 razem (t = 4,4; ustawienie wybrane tam),
    a oceną jest sezon 2026/27 (t = 3,8). **To odstępstwo od reguły „decyzje tylko na 2024/25" i dotyczy tylko
    tego czynnika**; pozostałe czynniki i ustawienia nie były na nowo rozstrzygane.
  - **Pełny test kroczący przed i po** (błąd sumy: prognoza minus wynik):

    | okres | meczów | przed | po | typ „powyżej" na sumę meczu: zapowiadane → weszło, przed | po |
    |---|---|---|---|---|---|
    | 2024/25 | 1231 | -0,49 | -0,17 | 49,4% → 50,4% | 49,4% → 49,8% |
    | 2025/26 | 1231 | -0,90 | -0,43 | 49,5% → 50,6% | 49,5% → 49,9% |
    | 2026/27 | 327 | +4,15 | +2,57 | 49,5% → 42,3% | 49,5% → 45,1% |
    | 5.11 – 5.12.2026 | 206 | +4,53 | +2,57 | 49,4% → 41,1% | 49,5% → 44,6% |

  - **Poprawka usuwa mniej więcej połowę zawyżenia, nie całość**: w sezonie 2026/27 typy „powyżej" nadal wchodzą
    o ok. 4-5 pp rzadziej, niż mówi procent, a „poniżej" o tyle częściej. Sumy połów i kwart prawie się nie
    poprawiły (połowa: +3,3 → +3,2 pp w ostatnim miesiącu). Zwycięzcy, handicapy i różnica: bez zmian.
  - W innych ligach koszykarskich wyłączone (niesprawdzone; w Eurolidze próba na błędach sprzed meczu nic nie dała).

**Piłka nożna w ostatnim miesiącu**: `python -m sprawdzenie.okres pilka --od 2026-11-05 --do 2026-12-05`
(wszystkie ligi piłkarskie razem, wynik w `sprawdzenie\okres_pilka.md`). Sprawdzian z 5 grudnia 2026
(797 meczów, 30 lig):

- **Sam miesiąc mieści się w zwykłym rozrzucie.** Najbardziej prawdopodobny wynik 1X2 według modelu wszedł
  w 52,1% meczów przy zapowiadanych 49,4%; remisów było 22,7% przy zapowiadanych 25,2% (z = -1,6); suma goli
  bez przesunięcia (-0,03). Kursy zamknięcia były dokładniejsze od modelu (strata log. 0,97 wobec 1,00), jak zawsze.
  W pojedynczych ligach są odchylenia powyżej progu (La Liga, Serie A, Ligue 2, Szkocja), ale to po 20-40 meczów
  na ligę i przy 30 ligach kilka takich trafia się z samego przypadku.
- **Przy okazji wyszły dwie stałe wady typów bramkowych**, widoczne we wszystkich sezonach, także 2024/25:
  1. Nadwyżka remisów ponad rozkład Poissona to wyniki 1:1 i 2:2 (o 8% i 21% częstsze, z = +3,9 i +6,4
     w sezonach 2024/25-2025/26), a nie 0:0 (o 3% rzadsze). Model mnożył całą przekątną, więc zawyżał 0:0,
     a przez to zaniżał „obie strzelą" i „powyżej 1,5".
  2. Prognozowane sumy goli były zbyt rozstrzelone: gdy model zapowiadał o 1 gola więcej niż średnia ligi,
     naprawdę padało o 0,67 gola więcej (±0,02; w każdym sezonie podobnie).
- **Poprawki** (`[model.pilka]` w `config.toml`): `remis_bez_00 = true` i `sciaganie_sumy = 0.7`. Pełny test
  kroczący przed i po, strata logarytmiczna (mniej = lepiej) i różnica „weszło minus zapowiadane":

    | | 2024/25 | 2025/26 | 2026/27 |
    |---|---|---|---|
    | typy na sumę goli, strata przed → po | 0,6111 → 0,6078 | 0,6094 → 0,6062 | 0,6100 → 0,6072 |
    | obie strzelą, strata przed → po | 0,6914 → 0,6880 | 0,6889 → 0,6858 | 0,6896 → 0,6864 |
    | suma drużyny, strata przed → po | 0,5980 → 0,5960 | 0,5977 → 0,5957 | 0,5939 → 0,5922 |
    | 1X2, strata przed → po | 0,5940 → 0,5938 | 0,5943 → 0,5942 | 0,5922 → 0,5922 |
    | „obie strzelą": różnica przed → po | +3,8 → +2,7 pp | +3,6 → +2,7 pp | +4,8 → +4,1 pp |
    | „powyżej 1,5": różnica przed → po | +1,9 → +0,6 pp | +2,1 → +1,1 pp | +3,9 → +3,0 pp |
    | „powyżej 2,5": różnica przed → po | +2,1 → +1,6 pp | +2,5 → +2,2 pp | +4,7 → +4,5 pp |

  Zysk liczony mecz po meczu: t = +9,6 (suma), +8,9 (obie strzelą), +10,5 (suma drużyny) w sezonach 2024/25-2025/26
  i +4,9 / +5,4 / +5,4 w 2026/27. Ustawienie 0,7 wybrane na 2024/25 (tam najlepsze było 0,5-0,7, różnice małe).
  Typy 1X2 i handicapy praktycznie bez zmian. Żadna grupa typów się nie pogorszyła.
- **Co zostało, uczciwie**: typy bramkowe nadal wchodzą częściej, niż mówi procent. „Obie strzelą" o ok. 2,7 pp
  (w sezonie 2026/27 o 4,1), „powyżej 2,5" o ok. 2 pp (2026/27: 4,5). Dwie przyczyny:
  - gole obu drużyn w meczu nie są niezależne (za dużo 2:1 i 1:2, za mało 0:1, 2:0, 0:2), czego model nie opisuje;
  - od maja 2026 w ligach pada o 0,15-0,25 gola na mecz więcej, niż model zapowiada (w listopadzie 0,03-0,09).
    Doganianie poziomu ligi, takie jak w NBA, pomogłoby w 2026/27, ale na zakończonych sezonach 2024/25-2025/26
    nie poprawiało prognoz (t = 2,5-2,7 przy pogorszeniu straty), więc nie jest wprowadzone.
- **Hokej: siła ściągania do średniej ligi zostaje jedna dla wszystkich lig** (`k_prior = 30`; sprawdzone
  6 grudnia 2026). Pytanie: czy w ligach europejskich, a zwłaszcza w ligach założonych z samej tabeli (Czechy, Niemcy,
  Austria, Słowacja, Szwajcaria), słabsze ściąganie nie byłoby lepsze. Sprawdzone wartości 5, 10, 15, 20, 30, 45
  na Liidze i SHL, dobór na 2024/25, ocena na 2025/26 i 2026/27, strata logarytmiczna 1X2, t liczone mecz po meczu:
  - pełna historia meczów: słabsze ściąganie jest gorsze w 2024/25 (k = 10 wobec 30: t -3,0), w późniejszych
    sezonach bez różnicy (|t| < 1);
  - start z tabeli po ok. 45% sezonu, potem dopisywane wyniki (tak działają nowe ligi): k = 10 wobec 30 gorsze
    w 2024/25 (t -2,9) i w późniejszych sezonach (t -1,2); k = 45 nie jest pewnie lepsze (t +2,2 i +0,1).

  W pozostałych ligach z pełną historią (NHL, AHL, ECHL, OHL, WHL, QMJHL) obraz ten sam: żadna wartość nie jest
  pewnie lepsza od 30, a słabsze ściąganie bywa wyraźnie gorsze. Jedyny ślad w drugą stronę to ligi juniorskie
  WHL i QMJHL w wariancie z tabelą (k = 10-20 lepsze, t od +1,0 do +1,9), poniżej progu, więc bez zmiany.
  Przypuszczenie, że model spłaszcza różnice w nierównych ligach europejskich, nie potwierdziło się.
- **Hokej: ściąganie sumy goli włączone** (`sciaganie_sumy = 0.6` w `[model.hokej]`, od 5 grudnia 2026).
  Sumy goli były zbyt rozstrzelone tak jak w piłce (nachylenie wynik do prognozy 0,54 w 2024/25, 0,67 w 2025/26,
  0,52 w 2026/27; po poprawce 0,85 / 1,06 / 0,83). Ustawienie 0,6 wybrane na 2024/25. Pełny test kroczący
  dziewięciu lig (15 238 meczów), strata logarytmiczna przed → po i t zysku liczone mecz po meczu:

    | | 2024/25 | 2025/26 | 2026/27 |
    |---|---|---|---|
    | suma goli (60 min) | 0,6339 → 0,6320 (t +3,2) | 0,6363 → 0,6357 (t +1,0) | 0,6377 → 0,6362 (t +1,6) |
    | suma z dogrywką | 0,6179 → 0,6160 (t +3,4) | 0,6168 → 0,6161 (t +1,1) | 0,6180 → 0,6169 (t +1,3) |
    | suma drużyny | 0,5997 → 0,5986 (t +4,0) | 0,6015 → 0,6009 (t +2,1) | 0,6083 → 0,6075 (t +1,9) |
    | sumy tercji | 0,5580 → 0,5570 (t +3,5) | 0,5561 → 0,5561 (t -0,1) | 0,5520 → 0,5518 (t +0,4) |

  **Zysk jest mały** (trzy razy mniejszy niż w piłce) i pewny tylko na 2024/25 oraz na dwóch sezonach razem
  (t od +2,4 do +4,3); w 2025/26 i 2026/27 osobno kierunek ten sam, ale poniżej progu. Najwięcej zyskują AHL i NHL,
  w Liidze, QMJHL i PWHL zysku nie widać. Zwycięzca, 1X2 i handicapy bez zmian (|t| < 2). Typy bramkowe
  z zapowiadaną szansą 60-90% wchodziły o 0,3-0,4 pp rzadziej, teraz o 0,1-0,2 pp częściej. Błąd średniej sumy
  się nie zmienia: „powyżej 4,5" nadal wchodzi o ok. 1 pp częściej, „powyżej 6,5" o ok. 1 pp rzadziej, niż mówi procent.

**Poprawki z 14 grudnia 2026** (po porównaniu zapisanych prognoz i testu kroczącego z wynikami; dobór na 2024/25,
ocena na późniejszych sezonach, próg |t| ≥ 2,5 w obu okresach):

- *Piłka, rozrzut wyniku* (`skala_niepewnosci = 0.5`). Przy trafionej średniej goli „obie strzelą", „powyżej 2,5"
  i „drużyna strzeli" wchodziły częściej, niż mówił procent, a zwycięstwa dwiema bramkami rzadziej, czyli rozkład
  wyniku był za szeroki. Niepewność oceny drużyn jest teraz mieszana do macierzy wyników w połowie.
  Dobór (17 346 meczów): t = 2,95; ocena (27 912 meczów): t = 10,4. Na okresie oceny „obie strzelą" 50,7% zamiast 49,9%
  (faktycznie 53,4%), „powyżej 2,5" 48,7% zamiast 48,5% (faktycznie 50,9%). **Błąd maleje o ok. 1/3, nie znika.**
  `python -m sprawdzenie.rozrzut pilka`.
- *Hokej, remis po 60 minutach* (`remis_prior_n = 300`, `remis_prior_f = 1.3`). Mnożnik remisów był ściągany do 1,0,
  więc remisy były zaniżane (19,9% przy faktycznych 21,1%). Teraz jest ściągany do 1,3 wagą 300 meczów: 20,4%.
  Dobór (11 418 meczów): t = 4,7; ocena (16 870 meczów): t = 2,8. Mocniejsze warianty (do 1,4-1,5) dawały większy zysk
  na doborze, ale na ocenie nie przekroczyły progu (t = 1,4-2,2), więc nie są włączone; remisy są nadal zaniżone
  o ok. 0,6 pp. `python -m sprawdzenie.remisy_hokej`.
- *Koszykówka, doganianie poziomu ligi* włączone dodatkowo w Australii NBL (t = 3,4 / 2,6) i Korei KBL (t = 2,9 / 2,9).
  Sprawdzone w 19 ligach; w NCAA (t = 0,0 / 0,7), NCAA kobiet (-0,2 / 1,2), G League, B.League, ACB, Eurolidze
  i pozostałych próg nie został przekroczony w obu okresach, więc zostaje wyłączone. Chiny CBA: na ocenie t = 3,4,
  ale ligi nie ma w danych za 2024/25, więc nie ma doboru i poprawka nie jest włączona. `python -m sprawdzenie.poziom <liga>`.
- *Hokej, gole do pustej bramki* (`pusta_bramka = 0.20`). Handicap -1,5 wchodził o ok. 3,5 pp częściej, niż mówił
  procent (gospodarz 30,2% zapowiadane, 34,1% faktycznie), a +1,5 o tyle rzadziej, w każdym sezonie: prowadzący jednym
  golem często dobija do pustej bramki. Teraz 20% wyników z przewagą jednego gola przechodzi w przewagę dwóch, a średnie
  goli są o tyle niższe, by suma meczu została bez zmian. Dobór (11 418 meczów): t = 9,4; ocena (16 870): t = 12,6.
  Handicap -1,5 gospodarza: 33,0% przy 34,1%, gościa 24,7% przy 25,6% - **zostaje ok. 1 pp zaniżenia**.
  Skutek uboczny: „powyżej 4,5" jest zaniżone o ok. 2 pp (przedtem o 1,3 pp); „powyżej 5,5" 54,5% przy 53,9%, „powyżej 6,5"
  zgadza się lepiej niż przedtem. Tryb live tej poprawki nie ma. `python -m sprawdzenie.pusta_bramka`.
- *Sprawdzone i odrzucone*: doganianie poziomu goli w piłce (pomaga tylko w sezonie 2026/27, t = 4,6; na doborze
  2024/25 t = 0,5, w 2025/26 t = -1,6; `python -m sprawdzenie.poziom_gole pilka`) oraz zwężenie rozrzutu wyniku
  w hokeju (szkodzi, t = -4,7; `python -m sprawdzenie.rozrzut hokej`). Zaniżenie goli w piłce w sezonie 2026/27
  (średnio o 0,12 na mecz) zostaje.
- *Sprawdzone i bez zmian*: faworyci w koszykówce i hokeju oraz „powyżej 5,5" w hokeju zgadzają się z procentami
  (hokej 52,4% zapowiadane, 53,0% faktycznie).

## Co pobiera się samo, co ręcznie, czego nie ma

**Samo:**

| Źródło | Ligi | Co | Ograniczenia |
|---|---|---|---|
| football-data.co.uk (CSV) | 16 lig z plików głównych (Premier League, Championship, La Liga i La Liga 2, Bundesliga i 2. Bundesliga, Serie A i B, Ligue 1 i 2, Eredivisie, Belgia, Portugalia, Szkocja, Turcja, Grecja) | wyniki, połowy, strzały, rożne, kartki, sędzia, kursy z zamknięciem | aktualizowane 2 razy w tygodniu |
| football-data.co.uk (CSV) | Ekstraklasa i 13 lig „nowych" (Austria, Dania, Norwegia, Szwecja, Finlandia, Irlandia, Rumunia, Argentyna, Brazylia, Meksyk, Japonia, Chiny, MLS) | wynik końcowy i kursy zamknięcia; terminarz tylko najbliższej kolejki, gdy jest w pliku | bez połów i statystyk |
| ESPN (nieoficjalne JSON) | ligi piłkarskie poza Ekstraklasą, Finlandią, Irlandią i Rumunią | terminarz na 14 dni, kursy 1X2 i sumy (DraftKings); miasto stadionu każdego meczu | nazwy drużyn dopasowywane z rozegranych meczów (patrz niżej) |
| Open-Meteo (bez klucza) | ligi piłkarskie poza Ekstraklasą | pogoda w czasie meczu: archiwum dla rozegranych, prognoza na 14 dni dla nadchodzących (w mieście, w którym gospodarz zwykle gra) | archiwum ma ok. 6 dni opóźnienia; przy dużym pobraniu serwer zrywa połączenia i reszta dociąga się przy następnym odświeżaniu |
| api-web.nhle.com | NHL | wyniki z tercjami, dogrywki i karne, strzały, każdy gol; terminarz na 2 tygodnie | kursów brak |
| ESPN (nieoficjalne JSON) | NBA | wyniki z kwartami, statystyki drużyn i zawodników; terminarz na 10 dni; kursy: zwycięzca, handicap, suma (DraftKings) | kursy pojawiają się 1-2 dni przed meczem |
| ESPN (nieoficjalne JSON) | NBA, NHL | lista kontuzji i zawieszeń: status, uraz, przewidywany powrót | to ogłoszone braki, nie potwierdzony skład |
| sportsgambler.com (HTML) | 25 lig piłkarskich i pucharów | kontuzje i zawieszenia: status, uraz, powrót, mecze i gole zawodnika | bez Ekstraklasy i 7 innych lig; czytane ze strony, może się zepsuć |
| api-live.euroleague.net (oficjalne, publiczne) | Euroliga | wyniki z kwartami i dogrywkami, statystyki drużyn i zawodników, terminarz do końca sezonu | limit zapytań: jedno na sekundę, pierwsze pobranie ok. 25 minut |
| api-live.euroleague.net | EuroCup | to samo co Euroliga (to samo API, kod rozgrywek U) | jak Euroliga |
| acb.com (strona kalendarza, czytana z kodu strony) | Hiszpania ACB | wynik końcowy, liczba dogrywek, terminarz do końca sezonu | **bez kwart**, statystyk i kursów; może się zepsuć po zmianie strony |
| fpb.pt (strona federacji) | Portugalia: LPB, Proliga, 1. i 2. Divisão, LFB, 1. i 2. Divisão kobiet | wynik, kwarty i dogrywki (z karty meczu), terminarz na najbliższe tygodnie | bez statystyk i kursów; kwarty świeżego meczu pojawiają się z opóźnieniem; może się zepsuć po zmianie strony |
| ESPN (nieoficjalne JSON) | Australia NBL | wyniki z kwartami i dogrywkami od 2022/23, terminarz na 10 dni | statystyki meczowe niepełne (nieużywane), bez kursów |
| bleague.jp (oficjalna strona, czytana z kodu strony) | Japonia B.League | wynik, kwarty, dogrywki, terminarz na 10 dni | bez statystyk i kursów; strona meczu waży 1 MB; może się zepsuć po zmianie strony |
| ESPN (nieoficjalne JSON) | G League, NCAA kobiet | wyniki z kwartami i dogrywkami, terminarz na 10 dni | bez statystyk i kursów |
| bleague.jp | Japonia B2 | jak B.League | jak B.League |
| api.kbl.or.kr (oficjalne, publiczne) | Korea KBL | wynik, kwarty, dogrywki, terminarz | nazwy po koreańsku (angielskie wpisane w kodzie) |
| api.wjbl.01core.app (API strony wjbl.org) | Japonia W League (kobiety) | wynik, kwarty, dogrywki, terminarz | nazwy po japońsku (angielskie wpisane w kodzie) |
| matchweb.sports.qq.com, app.sports.qq.com (Tencent) | Chiny CBA | wynik, kwarty, dogrywki, terminarz | serwis nieoficjalny; oficjalne API ligi jest szyfrowane |
| api.tpbl.basketball (oficjalne, publiczne) | Tajwan TPBL | wynik końcowy, liczba dogrywek, terminarz | **bez kwart** |
| plk.pl (strona terminarza, czytana z kodu strony) | Polska PLK | wynik, kwarty, dogrywki, terminarz do końca sezonu | może się zepsuć po zmianie strony |
| legabasket.it (API strony) | Włochy Serie A | wynik, kwarty, dogrywki, terminarz | wolny serwer, jedno zapytanie na mecz |
| ESPN (nieoficjalne JSON) | WNBA | wyniki z kwartami, statystyki drużyn i zawodników, terminarz na 10 dni | kursów zwykle brak; WNBA gra od maja do października |
| ESPN (nieoficjalne JSON) | NCAA | wynik, połowy, dogrywki; terminarz na 10 dni; kursy: zwycięzca, handicap, suma (DraftKings), gdy ESPN je podaje | bez statystyk meczowych i zawodników; pierwsze pobranie ok. 2 minut |
| HockeyTech (API stron lig, publiczne klucze) | AHL, ECHL, OHL, WHL, QMJHL, PWHL | wynik końcowy, dogrywka / karne, terminarz na 14 dni, gole w tercjach (osobne zapytanie na mecz) | **bez strzałów**, kursów brak |
| HockeyTech (publiczne klucze) | USHL, SPHL | jak wyżej | jak wyżej |
| zasób S3 „hokejovyzapis" (pliki sezonów) | Czechy, DEL, Austria ICE, EIHL, Dania | wynik, dogrywka / karne, gole w tercjach, terminarz | Dania tylko od 2025/26 |
| khl.api.webcaster.pro (API aplikacji KHL) | KHL | wynik, dogrywka / karne, gole w tercjach, terminarz | nazwy po rosyjsku (angielskie w kodzie) |
| nationalleague.ch, hockeyallsvenskan.se, sdhl.se, liguemagnus.com (API stron lig) | Szwajcaria NL, HockeyAllsvenskan, SDHL, Ligue Magnus | wynik, dogrywka / karne, terminarz; tercje tylko w HockeyAllsvenskan | Szwajcaria bez oznaczenia play-off |
| del-2.org, hockeyslovakia.sk, mestis.fi (strony HTML) | DEL2, Słowacja, Mestis | wynik, dogrywka / karne, terminarz; tercje tylko w DEL2 | mogą się zepsuć po zmianie strony; DEL2 i Słowacja: numer sezonu wpisywany ręcznie |
| aba-liga.com, esake.gr (strony HTML) | Liga Adriatycka, Grecja GBL | wynik, kwarty, dogrywki, terminarz | mogą się zepsuć po zmianie strony |
| ESPN (nieoficjalne JSON) | 14 lig piłkarskich z `[pilka.espn_ligi]` | wynik po 90 minutach, terminarz, kursy gdy są | bez połów i statystyk |
| football-data.co.uk (CSV) | League One, League Two, National League, 3 niższe ligi szkockie, Szwajcaria | jak pozostałe ligi z tego źródła | Szwajcaria bez połów i statystyk |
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
- własne ligi piłkarskie, hokejowe i koszykarskie z pliku CSV albo wklejone: `python -m zrodla.wlasne ...`.

**Nie ma i za darmo, legalnie nie będzie (zostaje wpisywanie ręczne):** kursy polskich bukmacherów,
kursy NHL i Euroligi, przewidywane składy piłkarskie i kontuzje w piłce i Eurolidze, potwierdzony bramkarz
w hokeju, statystyki live, linie na zawodników.

**Jeszcze nie ma:** pogoda dla Ekstraklasy (nie ma jej w ESPN, więc nie znamy miejsc meczów), kupon i typy zawodników
w dzienniku, wpływ braków poza NBA, wpływ statusu „niepewny", pełne nazwy drużyn w NBA, NHL i Eurolidze
(strona pokazuje skróty ze źródeł), ściąganie prognozy do linii bukmachera,
wynik sprawdzianu odczytu na prawdziwych zdjęciach z telefonu (narzędzie jest, zdjęć nie ma),
prostowanie i wyrównywanie jasności zdjęcia przed odczytem, liga szwajcarska w piłce, linie ćwiartkowe, rynki rożnych i kartek.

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
- Suma punktów w NBA: model goni zmiany poziomu ligi z opóźnieniem. Po włączeniu doganiania poziomu w sezonie
  2026/27 nadal zawyża sumę średnio o 2,6 pkt (przed: 4,2), więc „powyżej" wchodzi rzadziej, niż mówi procent
  (patrz „Sprawdzenie").
- Piłka, typy bramkowe: „obie strzelą", „powyżej 1,5 / 2,5" i „drużyna strzeli" wchodzą o 1-3 pp częściej,
  niż mówi procent (w sezonie 2026/27 o 3-4,5 pp), a „poniżej" i „nie strzelą obie" o tyle rzadziej.
  Handicap -1,5 wchodzi o 1-1,7 pp rzadziej. Poprawki z grudnia 2026 zmniejszyły to, nie usunęły (patrz „Sprawdzenie").
- Hokej, handicap -1,5: po poprawce na pustą bramkę nadal wchodzi o ok. 1 pp częściej, niż mówi procent, a „powyżej 4,5"
  o ok. 2 pp częściej.
- Hokej, remis po 60 minutach: nadal zaniżony o ok. 0,6 pp (20,4% przy faktycznych 21,1%), więc „X" i dogrywka
  wchodzą nieco częściej, niż mówi procent.
- Strzały w NHL: w sezonie 2024/25 nie pomagały, w późniejszych tak. Nierozstrzygnięte, więc nie są wliczone.
- Rożne i kartki: nie ma takich rynków.
