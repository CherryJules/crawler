"""Sonntagabends ein kurzes Lebenszeichen, damit Stille nicht nach Ausfall aussieht."""
from datetime import datetime, timedelta, timezone

from crawler.state import Zustand

WARN_AB = 12  # Fehlschläge in Folge, ~3 Stunden: kurze Aussetzer der Webseiten sind normal

STUNDE_UTC = 17  # 18 Uhr (Winter) bzw. 19 Uhr (Sommer) deutscher Zeit

_SYMBOL = {"angefragt": "✅", "besichtigung": "📅"}


def faellig(jetzt: datetime, letzte_meldung: str) -> bool:
    return (jetzt.weekday() == 6 and jetzt.hour >= STUNDE_UTC
            and letzte_meldung != jetzt.date().isoformat())


def _anfragen(markierungen: dict[str, dict], jetzt: datetime) -> list[str]:
    """Per Knopf markierte Anfragen und Besichtigungen der letzten 7 Tage, älteste zuerst."""
    seit = jetzt - timedelta(days=7)
    neu = [m for m in markierungen.values() if m["aktion"] in _SYMBOL
           and datetime.fromisoformat(m["zeit"].replace("Z", "+00:00")) >= seit]
    return [f"{_SYMBOL[m['aktion']]} {m['titel']} ({m['wer']})\n{m['url']}"
            for m in sorted(neu, key=lambda m: m["zeit"])]


def bericht(z: Zustand, quellen_namen: list[str], markierungen: dict[str, dict] | None = None,
            jetzt: datetime | None = None) -> str:
    n = z.treffer_seit(jetzt or datetime.now(timezone.utc))
    wohnungen = "neue passende Wohnung" if n == 1 else "neue passende Wohnungen"
    status = ", ".join(f"{name} {'⚠️' if z.fehler.get(name, 0) >= WARN_AB else '✅'}" for name in quellen_namen)
    text = f"💚 Wochenbericht: Der Crawler läuft.\nLetzte 7 Tage: {n} {wohnungen}.\nVermieter: {status}"
    anfragen = _anfragen(markierungen, jetzt) if markierungen and jetzt else []
    if anfragen:
        text += "\n\nAngefragt und Besichtigungen:\n" + "\n".join(anfragen)
    return text
