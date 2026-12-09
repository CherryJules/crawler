"""Knopf-Klicks aus Telegram (✅ Angefragt, 📅 Besichtigung, 👎 Passt nicht, ↩️ Rückgängig).

Der Pförtner startet pro Klick den Workflow markieren.yml; der ruft dieses Modul auf.
Jeder Klick wird eine eigene kleine Datei, damit sich gleichzeitige Klicks nie in die Quere kommen.
Es zählt pro Wohnung der zeitlich letzte Klick."""
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ORDNER = Path("data/markierungen")
AKTIONEN = {"angefragt", "besichtigung", "passt_nicht", "zurueck"}


def speichern(ordner: Path, aktion: str, id: str, titel: str, url: str, wer: str, zeit: str) -> Path:
    if aktion not in AKTIONEN:
        raise ValueError(f"unbekannte Aktion: {aktion}")
    if not re.fullmatch(r"[\w.:-]{1,64}", id) or ".." in id:
        raise ValueError("ungültige Wohnungs-ID")
    if url and not url.startswith("https://"):
        raise ValueError("ungültiger Link")
    datetime.fromisoformat(zeit.replace("Z", "+00:00"))  # ValueError, wenn keine Zeit
    ordner.mkdir(parents=True, exist_ok=True)
    name = f"{hashlib.sha1(id.encode()).hexdigest()[:12]}-{re.sub(r'[^0-9]', '', zeit)}.json"
    pfad = ordner / name
    pfad.write_text(json.dumps({"aktion": aktion, "id": id, "titel": titel[:200], "url": url[:500],
                                "wer": wer[:40], "zeit": zeit}, ensure_ascii=False), encoding="utf-8")
    return pfad


def laden(ordner: Path = ORDNER) -> dict[str, dict]:
    """Letzter Stand pro Wohnung; zurückgenommene fehlen."""
    letzte: dict[str, dict] = {}
    for pfad in sorted(ordner.glob("*.json")) if ordner.exists() else []:
        try:
            m = json.loads(pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if m.get("id") and (m["id"] not in letzte or m["zeit"] >= letzte[m["id"]]["zeit"]):
            letzte[m["id"]] = m
    return {id: m for id, m in letzte.items() if m["aktion"] != "zurueck"}


def ausgeblendet(markierungen: dict[str, dict]) -> set[str]:
    return {id for id, m in markierungen.items() if m["aktion"] == "passt_nicht"}


if __name__ == "__main__":  # aufgerufen von .github/workflows/markieren.yml
    e = os.environ
    try:
        print(speichern(ORDNER, e.get("MARK_AKTION", ""), e.get("MARK_ID", ""), e.get("MARK_TITEL", ""),
                        e.get("MARK_URL", ""), e.get("MARK_WER", ""), e.get("MARK_ZEIT", "")))
    except ValueError as fehler:
        print(f"Abgelehnt: {fehler}", file=sys.stderr)
        sys.exit(1)
