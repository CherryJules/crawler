"""Steuerbefehle per Telegram: /aktualisieren, /alle, /pause, /weiter, /status.
Sie kommen sofort über den Cloudflare-Pförtner (worker/) als Workflow-Eingabe,
oder ohne Pförtner beim nächsten Lauf über getUpdates."""
from datetime import datetime, timezone

from crawler.state import Zustand
from crawler.wochenbericht import WARN_AB

HILFE = ("Ich verstehe diese Befehle:\n"
         "/aktualisieren – jetzt sofort suchen\n"
         "/alle – alle aktuell passenden Wohnungen nochmal schicken\n"
         "/pause – keine Wohnungen mehr schicken\n"
         "/weiter – wieder Wohnungen schicken\n"
         "/status – zeigt, ob ich laufe")


def _status(z: Zustand, quellen_namen: list[str]) -> str:
    zustand = "⏸️ pausiert (mit /weiter wieder einschalten)" if z.pausiert else "▶️ aktiv"
    n = z.treffer_seit(datetime.now(timezone.utc))
    quellen = ", ".join(f"{name} {'⚠️' if z.fehler.get(name, 0) >= WARN_AB else '✅'}" for name in quellen_namen)
    return f"Crawler: {zustand}\nLetzte 7 Tage: {n} neue passende Wohnung{'' if n == 1 else 'en'}.\nQuellen: {quellen}"


def verarbeiten(z: Zustand, updates: list[dict], chat_id: str, quellen_namen: list[str]) -> list[str]:
    """Wendet die Befehle auf den Zustand an und gibt die Antworten zurück.
    Nachrichten aus fremden Chats werden übersprungen (der Bot ist öffentlich auffindbar)."""
    antworten = []
    for update in updates:
        z.telegram_offset = max(z.telegram_offset, int(update["update_id"]))
        nachricht = update.get("message") or {}
        if str(nachricht.get("chat", {}).get("id")) != str(chat_id):
            continue
        befehl = (nachricht.get("text") or "").strip().split(" ")[0].split("@")[0].lower()
        if befehl == "/pause":
            z.pausiert = True
            antworten.append("⏸️ Pausiert. Ich schicke keine Wohnungen mehr, bis du /weiter schreibst.")
        elif befehl == "/weiter":
            z.pausiert = False
            antworten.append("▶️ Geht weiter. Ab dem nächsten Lauf schicke ich wieder neue Wohnungen.")
        elif befehl in ("/aktualisieren", "/alle"):
            if z.pausiert:
                antworten.append("⏸️ Ich bin pausiert. Schreib erst /weiter.")
            elif befehl == "/alle":
                z.alle_schicken = True
                antworten.append("📋 Ich schicke dir gleich alle aktuell passenden Wohnungen.")
            else:
                antworten.append("🔄 Ich suche jetzt.")
        elif befehl == "/status":
            antworten.append(_status(z, quellen_namen))
        else:
            antworten.append(HILFE)
    return antworten


SUCHBEFEHLE = ("/aktualisieren", "/alle")


def pfoertner_befehl(z: Zustand, befehl: str, chat_id: str, quellen_namen: list[str]) -> list[str]:
    """Befehl, den der Cloudflare-Pförtner als Workflow-Eingabe mitgibt.
    Für Suchbefehle hat der Pförtner schon geantwortet, daher keine zweite Antwort."""
    update = {"update_id": 0, "message": {"chat": {"id": chat_id}, "text": befehl}}
    antworten = verarbeiten(z, [update], chat_id, quellen_namen)
    if befehl.split(" ")[0].lower() in SUCHBEFEHLE and not z.pausiert:
        return []
    return antworten


def abschluss(befehl: str, n: int) -> str | None:
    """Rückmeldung am Ende eines per Befehl gestarteten Suchlaufs."""
    if befehl == "/aktualisieren":
        if n == 0:
            return "✅ Suche fertig: keine neuen passenden Wohnungen."
        return f"✅ Suche fertig: {n} neue passende Wohnung{'' if n == 1 else 'en'}."
    if befehl == "/alle":
        if n == 0:
            return "✅ Fertig: gerade keine passenden Wohnungen online."
        return f"✅ Fertig: {n} passende Wohnung{'' if n == 1 else 'en'} geschickt."
    return None
