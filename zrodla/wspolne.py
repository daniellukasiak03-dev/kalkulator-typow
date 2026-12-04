"""Wspólne narzędzia modułów pobierających."""
from __future__ import annotations

import time
from datetime import date, timedelta

import requests

NAGLOWKI = {"User-Agent": "Mozilla/5.0 (kalkulator-typow; uzytek prywatny)"}


class BladZrodla(RuntimeError):
    """Źródło nie odpowiada lub zwróciło coś nieoczekiwanego. Stare dane zostają w bazie."""


def pobierz(url: str, proby: int = 4, przerwa: float = 1.5, **kw) -> requests.Response:
    ostatni = None
    for i in range(proby):
        try:
            r = requests.get(url, headers=NAGLOWKI, timeout=30, **kw)
            if r.status_code == 200:
                return r
            ostatni = f"HTTP {r.status_code}"
            if r.status_code == 429:    # limit zapytań: czekamy tyle, ile każe serwer (najwyżej minutę)
                try:
                    czekaj = min(float(r.headers.get("Retry-After", 15)), 60.0)
                except ValueError:
                    czekaj = 15.0
                time.sleep(czekaj + 1)
                continue
            if r.status_code in (400, 404):
                break
        except requests.RequestException as e:  # brak sieci, timeout
            ostatni = str(e)
        time.sleep(przerwa * (i + 1))
    raise BladZrodla(f"{url}: {ostatni}")


def dni(od: date, do: date):
    d = od
    while d <= do:
        yield d
        d += timedelta(days=1)
