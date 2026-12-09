"""Steuerbefehle per Telegram: /pause, /weiter, /status.
Der Bot liest sie bei jedem Lauf (alle 15 Minuten) und antwortet dann."""
from crawler.state import Zustand
from crawler.wochenbericht import WARN_AB

HILFE = ("Ich verstehe diese Befehle:\n"
         "/pause – keine Wohnungen mehr schicken\n"
         "/weiter – wieder Wohnungen schicken\n"
         "/status – zeigt, ob ich laufe")


def _status(z: Zustand, quellen_namen: list[str]) -> str:
    zustand = "⏸️ pausiert (mit /weiter wieder einschalten)" if z.pausiert else "▶️ aktiv"
    n = z.treffer_woche
    quellen = ", ".join(f"{name} {'⚠️' if z.fehler.get(name, 0) >= WARN_AB else '✅'}" for name in quellen_namen)
    return f"Crawler: {zustand}\nDiese Woche: {n} neue passende Wohnung{'' if n == 1 else 'en'}.\nQuellen: {quellen}"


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
        elif befehl == "/status":
            antworten.append(_status(z, quellen_namen))
        else:
            antworten.append(HILFE)
    return antworten
