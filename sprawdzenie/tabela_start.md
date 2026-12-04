# Liga z tabeli zamiast z listy meczów

Sezony 2024/25 i 2025/26, ligi z pełnymi danymi. Tabela z dnia po 1/4 albo po 1/2 sezonu, prognozowana reszta sezonu.
Błąd kalibracji liczony razem dla 1, X, 2, powyżej / poniżej 2,5 gola i „obie strzelą” (tak / nie).

| Tabela z | Model | Meczów | Logloss 1X2 | Trafność faworyta | Błąd kalibracji | Średni błąd sumy goli |
|---|---|---|---|---|---|---|
| 1/4 sezonu | pełna historia meczów (jak w dużych ligach) | 3877 | 1,0008 | 50,9% | 2,3 pp | 1,285 |
| 1/4 sezonu | bez wiedzy o drużynach (średnia ligi) | 3877 | 1,0763 | 42,9% | 1,5 pp | 1,297 |
| 1/4 sezonu | sama tabela + późniejsze wyniki | 3877 | 1,0129 | 50,0% | 2,3 pp | 1,295 |
| 1/2 sezonu | pełna historia meczów (jak w dużych ligach) | 2535 | 1,0052 | 50,6% | 2,3 pp | 1,270 |
| 1/2 sezonu | bez wiedzy o drużynach (średnia ligi) | 2535 | 1,0782 | 42,1% | 1,2 pp | 1,281 |
| 1/2 sezonu | sama tabela + późniejsze wyniki | 2535 | 1,0124 | 50,4% | 2,2 pp | 1,279 |
