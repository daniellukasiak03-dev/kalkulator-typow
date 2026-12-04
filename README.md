# Kalkulator typów

Podajesz mecz, aplikacja liczy szansę każdego typu i pokazuje wszystkie od najwyższej.
Niczego nie odsiewa i nie poleca. Dyscypliny: koszykówka, hokej, piłka nożna.

**Stan: etap 1 z 5** (model i test na prawdziwych wynikach). Interfejs w przeglądarce, tryb live,
dziennik i kupon powstaną w kolejnych etapach. Na razie mecz liczysz z wiersza poleceń.

## Start od zera

Wymagania: Windows, Python 3.11 lub nowszy, PowerShell, git.

```powershell
.\skrypty\instaluj.ps1      # środowisko i zależności
.\skrypty\odswiez.ps1       # pobranie danych (pierwszy raz ok. 15-20 minut)
.\skrypty\test.ps1          # testy + test na prawdziwych wynikach + tabela czynników
```

Liczenie meczu (gospodarz pierwszy; wystarczy fragment nazwy):

```powershell
.\.venv\Scripts\python.exe licz.py NBA BOS LAL
.\.venv\Scripts\python.exe licz.py "Premier League" Arsenal Chelsea --ile 60
.\.venv\Scripts\python.exe licz.py NHL TOR MTL --grupa suma
.\.venv\Scripts\python.exe licz.py NBA BOS LAL --data 2026-12-06
```

`--data` to dzień meczu (domyślnie dziś). Od niego zależy, czy któraś drużyna gra dzień po dniu.
Pierwsze liczenie meczu NBA trwa dłużej, bo forma odtwarzana jest z całej historii; potem liczą się tylko nowe dni.

Pozostałe polecenia:

| Co | Polecenie |
|---|---|
| Codzienne odświeżanie w Harmonogramie zadań | `.\skrypty\harmonogram.ps1 -Godzina 07:30` |
| Odświeżenie jednego źródła | `.\skrypty\odswiez.ps1 nhl` (pilka / nhl / nba) |
| Kopia bazy | `.\skrypty\kopia.ps1` (plik w `dane\kopie\`) |
| Tylko szybkie testy | `.\skrypty\test.ps1 -TylkoSzybkie` |
| Dobór ustawień modelu | `.\.venv\Scripts\python.exe -m sprawdzenie.strojenie NHL k_prior=10,30` |

Bez internetu wszystko działa na ostatnich danych z bazy. `licz.py` pokazuje, do kiedy sięgają dane,
i ostrzega, gdy są starsze niż 3 dni.

## Struktura

```
model/        silnik: sila.py (siła drużyn), symulacja.py, rynki.py (typy, kombinacje, podatek),
              terminarz.py (mecz dzień po dniu), forma.py (forma z 5 meczów)
zrodla/       jedno źródło = jeden plik: pilka_csv.py, nhl.py, nba_espn.py; odswiez.py uruchamia wszystkie
dane/         baza.py (SQLite, każda linia ma datę pobrania), kopia.py; plik bazy nie trafia do repozytorium
sprawdzenie/  test_kroczacy.py, raport.py, czynniki.py, strojenie.py; wyniki: raport.md, czynniki.md
tests/        pytest: model i parsery źródeł (bez internetu)
skrypty/      PowerShell: instalacja, odświeżanie, harmonogram, testy, kopia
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
  - Oba przesuwają tylko różnicę. Wpływu na sumę w danych nie widać.
  - Pozostałe czynniki z `sprawdzenie\czynniki.md` są tylko informacją.
- **Symulacja**: 20 tysięcy przebiegów meczu. Każdy typ to zbiór przebiegów, w których wchodzi,
  więc kombinacje z jednego meczu liczone są wspólnie, a nie przez mnożenie.
- **Przedział niepewności 80%** przy każdej szansie: jak bardzo szansa zmienia się w granicach niepewności
  oceny drużyn. Szerszy przy małej liczbie meczów.

## Sprawdzenie

`.\skrypty\test.ps1` liczy każdy mecz wyłącznie z meczów sprzed jego dnia i zapisuje:

- `sprawdzenie\raport.md`: kalibracja w przedziałach, błąd sumy i różnicy, skuteczność zwycięzców,
  porównanie z kursami zamknięcia (piłka),
- `sprawdzenie\czynniki.md`: tabela czynnik, wpływ, liczba meczów, werdykt.

Ustawienia modelu dobrane są tylko na sezonie 2024/25. Sezony 2025/26 i 2026/27 służą do oceny.

## Co pobiera się samo, co ręcznie, czego nie ma

**Samo (etap 1):**

| Źródło | Ligi | Co |
|---|---|---|
| football-data.co.uk (CSV) | Premier League, La Liga, Bundesliga, Serie A, Ligue 1 | wyniki, połowy, strzały, rożne, kartki, sędzia, kursy z zamknięciem |
| football-data.co.uk (CSV) | Ekstraklasa | tylko wynik końcowy i kursy zamknięcia (bez połów i statystyk) |
| api-web.nhle.com | NHL | wyniki z tercjami, dogrywki i karne, strzały, każdy gol z czasem i typem |
| ESPN (nieoficjalne JSON) | NBA | wyniki z kwartami, statystyki drużyn i zawodników z minutami |

API NHL i ESPN są nieudokumentowane: mogą się zmienić bez zapowiedzi. Wtedy odświeżanie pokaże błąd,
a w bazie zostaną stare dane.

**Jeszcze nie ma (kolejne etapy):** terminarz przyszłych meczów, kontuzje i składy, bramkarze,
kursy bieżące, własne ligi z CSV, ręczne poprawki, Euroliga.

**Nie da się pobrać legalnie i za darmo (będzie wpisywane ręcznie):** kursy polskich bukmacherów,
przewidywane składy piłkarskie, potwierdzony bramkarz w hokeju, statystyki live, linie na zawodników.

## Gdzie model jest najsłabszy

- Nie zna składów, kontuzji ani bramkarzy. Rynek je zna, dlatego kursy zamknięcia są w piłce
  dokładniejsze od modelu (patrz porównanie w raporcie).
- Początek sezonu i drużyny po awansie: mało danych, prognoza bliska średniej ligi, szeroki przedział.
- Ekstraklasa: brak strzałów i połów w danych, więc słabsza ocena siły i brak rynków na połowy w teście.
- Hokej: końcówka z wycofanym bramkarzem nie jest jeszcze osobno modelowana.
- Forma w NBA w dużej mierze zastępuje brakującą wiedzę o kontuzjach. Po dodaniu braków zawodników
  trzeba ją zmierzyć od nowa, żeby nie liczyć tego samego dwa razy.
- Strzały w NHL: w sezonie 2024/25 nie pomagały, w późniejszych tak. Nierozstrzygnięte, więc nie są wliczone.
- Rynki zawodników, rożne i kartki: jeszcze nie ma.
