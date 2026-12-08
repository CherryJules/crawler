"""Sonntagabends ein kurzes Lebenszeichen, damit Stille nicht nach Ausfall aussieht."""
from datetime import datetime

from crawler.state import Zustand

WARN_AB = 2  # wie in main.py: erst ab zwei Fehlschlägen in Folge

STUNDE_UTC = 17  # 18 Uhr (Winter) bzw. 19 Uhr (Sommer) deutscher Zeit


def faellig(jetzt: datetime, letzte_meldung: str) -> bool:
    return (jetzt.weekday() == 6 and jetzt.hour >= STUNDE_UTC
            and letzte_meldung != jetzt.date().isoformat())


def bericht(z: Zustand, quellen_namen: list[str]) -> str:
    n = z.treffer_woche
    wohnungen = "neue passende Wohnung" if n == 1 else "neue passende Wohnungen"
    status = ", ".join(f"{name} {'⚠️' if z.fehler.get(name, 0) >= WARN_AB else '✅'}" for name in quellen_namen)
    return f"💚 Wochenbericht: Der Crawler läuft.\nDiese Woche: {n} {wohnungen}.\nVermieter: {status}"
