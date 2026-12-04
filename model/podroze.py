"""Podróże drużyn NBA i NHL: odległość między miastami i strefy czasowe.

Współrzędne miast (nie hal) z dokładnością do ok. 0,05 stopnia i czas standardowy względem UTC.
To wystarcza do odległości liczonych w setkach kilometrów. Mecze na obiekcie neutralnym są pomijane,
bo ich miejsca nie ma w danych. Wynik pomiaru: sprawdzenie/czynniki.md.
"""
from __future__ import annotations

from math import asin, cos, radians, sin, sqrt

_WSPOLNE = {"BOS": (42.37, -71.06, -5), "CHI": (41.88, -87.67, -6), "DAL": (32.79, -96.81, -6), "DET": (42.34, -83.06, -5),
            "PHI": (39.90, -75.17, -5), "TOR": (43.64, -79.38, -5), "WSH": (38.90, -77.02, -5)}
MIASTA = {
    "NBA": {**_WSPOLNE, "ATL": (33.76, -84.39, -5), "BKN": (40.68, -73.98, -5), "CHA": (35.23, -80.84, -5),
            "CLE": (41.50, -81.69, -5), "DEN": (39.75, -105.01, -7), "GS": (37.77, -122.39, -8), "HOU": (29.75, -95.36, -6),
            "IND": (39.76, -86.16, -5), "LAC": (33.94, -118.34, -8), "LAL": (34.04, -118.27, -8), "MEM": (35.14, -90.05, -6),
            "MIA": (25.78, -80.19, -5), "MIL": (43.04, -87.92, -6), "MIN": (44.98, -93.28, -6), "NO": (29.95, -90.08, -6),
            "NY": (40.75, -73.99, -5), "OKC": (35.46, -97.52, -6), "ORL": (28.54, -81.38, -5), "PHX": (33.45, -112.07, -7),
            "POR": (45.53, -122.67, -8), "SA": (29.43, -98.44, -6), "SAC": (38.58, -121.50, -8), "UTAH": (40.77, -111.90, -7)},
    "NHL": {**_WSPOLNE, "ANA": (33.81, -117.88, -8), "ARI": (33.43, -111.93, -7), "BUF": (42.88, -78.88, -5),
            "CAR": (35.80, -78.72, -5), "CBJ": (39.97, -83.01, -5), "CGY": (51.04, -114.05, -7), "COL": (39.75, -105.01, -7),
            "EDM": (53.55, -113.50, -7), "FLA": (26.16, -80.33, -5), "LAK": (34.04, -118.27, -8), "MIN": (44.94, -93.10, -6),
            "MTL": (45.50, -73.57, -5), "NJD": (40.73, -74.17, -5), "NSH": (36.16, -86.78, -6), "NYI": (40.71, -73.73, -5),
            "NYR": (40.75, -73.99, -5), "OTT": (45.30, -75.93, -5), "PIT": (40.44, -79.99, -5), "SEA": (47.62, -122.35, -8),
            "SJS": (37.33, -121.90, -8), "STL": (38.63, -90.20, -6), "TBL": (27.94, -82.45, -5), "UTA": (40.77, -111.90, -7),
            "VAN": (49.28, -123.11, -8), "VGK": (36.10, -115.18, -8), "WPG": (49.89, -97.14, -6)},
}


def odleglosc_km(a: tuple, b: tuple) -> float:
    """Odległość po kuli ziemskiej między dwoma punktami (szerokość, długość, ...)."""
    f1, f2 = radians(a[0]), radians(b[0])
    h = sin((f2 - f1) / 2) ** 2 + cos(f1) * cos(f2) * sin(radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(h))
