import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


class ZustandKaputt(Exception):
    """state.json lässt sich nicht lesen."""


@dataclass
class Zustand:
    gesehen: set[str]
    fehler: dict[str, int]
    gewarnt: set[str]
    zuletzt_aktiv: str
    erster_lauf: bool
    treffer_woche: int = 0
    letzte_wochenmeldung: str = ""
    adressen: dict[str, str] = field(default_factory=dict)  # Adresse+Fläche -> erste ID
    pausiert: bool = False        # per Telegram /pause
    telegram_offset: int = 0      # letzte gelesene Telegram-Nachricht
    # Nur für den laufenden Durchgang, wird nicht gespeichert:
    alle_schicken: bool = False   # per /alle: alle passenden Wohnungen nochmal schicken
    gesendet_jetzt: int = 0       # in diesem Lauf verschickte Wohnungen


def laden(pfad: Path) -> Zustand:
    if not pfad.exists():
        return Zustand(set(), {}, set(), "", True)
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        return Zustand(
            gesehen=set(daten["gesehen"]),
            fehler={k: int(v) for k, v in daten.get("fehler", {}).items()},
            gewarnt=set(daten.get("gewarnt", [])),
            zuletzt_aktiv=daten.get("zuletzt_aktiv", ""),
            erster_lauf=False,
            treffer_woche=int(daten.get("treffer_woche", 0)),
            letzte_wochenmeldung=daten.get("letzte_wochenmeldung", ""),
            adressen=dict(daten.get("adressen", {})),
            pausiert=bool(daten.get("pausiert", False)),
            telegram_offset=int(daten.get("telegram_offset", 0)),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as fehler:
        raise ZustandKaputt(str(fehler)) from fehler


def speichern(z: Zustand, pfad: Path, heute: date) -> None:
    """Schreibt sortiert, damit sich die Datei nur bei echten Änderungen ändert.
    zuletzt_aktiv sorgt für höchstens einen Commit pro Tag (GitHub schaltet
    geplante Abläufe nach 60 Tagen ohne Repo-Aktivität ab)."""
    daten = {
        "gesehen": sorted(z.gesehen),
        "fehler": {k: v for k, v in sorted(z.fehler.items()) if v},
        "gewarnt": sorted(z.gewarnt),
        "zuletzt_aktiv": heute.isoformat(),
        "treffer_woche": z.treffer_woche,
        "letzte_wochenmeldung": z.letzte_wochenmeldung,
        "adressen": dict(sorted(z.adressen.items())),
        "pausiert": z.pausiert,
        "telegram_offset": z.telegram_offset,
    }
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
