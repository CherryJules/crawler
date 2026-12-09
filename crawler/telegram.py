import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

from crawler.models import Angebot


def _zahl(wert: float) -> str:
    """Deutsches Format ohne überflüssige Nachkommastellen: 2400 -> "2.400", 63.87 -> "63,87"."""
    if float(wert).is_integer():
        return f"{int(wert):,}".replace(",", ".")
    return f"{wert:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").rstrip("0").rstrip(",")


def nachricht_formatieren(a: Angebot, hinweise: list[str], extras: list[str] | None = None,
                          infos: list[str] | None = None) -> str:
    kopf = f"🏠 {a.quelle}"
    details = [f"{_zahl(a.zimmer)} Zimmer" if a.zimmer is not None else "",
               f"{_zahl(a.flaeche)} m²" if a.flaeche is not None else ""]
    details = ", ".join(x for x in details if x)
    zeilen = [f"{kopf} – {details}" if details else kopf]
    if a.titel:
        zeilen.append(a.titel)
    if a.adresse:
        zeilen.append(a.adresse)

    preise = []
    if a.bruttokalt is not None:
        preise.append(f"Bruttokalt {_zahl(a.bruttokalt)} € (Kalt {_zahl(a.kaltmiete)} € + NK {_zahl(a.nebenkosten)} €)")
    elif a.kaltmiete is not None:
        preise.append(f"Kalt {_zahl(a.kaltmiete)} €")
    elif a.gesamtmiete is not None:
        preise.append(f"Gesamtmiete {_zahl(a.gesamtmiete)} €")
    if a.heizkosten is not None:
        preise.append(f"Heizung {_zahl(a.heizkosten)} €")
    if preise:
        zeilen.append(" · ".join(preise))
    if a.anteile is not None:
        zeilen.append(f"Anteile: {_zahl(a.anteile)} €")
    if infos:
        zeilen.append(" · ".join(infos))
    if extras:
        zeilen.append(" · ".join(extras))
    if hinweise:
        zeilen.append("⚠️ " + " · ".join(hinweise))
    zeilen.append(a.url)
    return "\n".join(zeilen)


NACHTRUHE_VON, NACHTRUHE_BIS = 22, 7  # deutsche Zeit
BERLIN = ZoneInfo("Europe/Berlin")


def nachtruhe(jetzt: datetime) -> bool:
    stunde = jetzt.astimezone(BERLIN).hour
    return stunde >= NACHTRUHE_VON or stunde < NACHTRUHE_BIS


def knoepfe(angebot_id: str) -> dict | None:
    """Knöpfe unter einer Wohnung; die Klicks verarbeitet der Pförtner (worker/pfoertner.js).
    Telegram erlaubt höchstens 64 Bytes pro Knopf-Daten."""
    if len(f"n|{angebot_id}".encode()) > 64:
        return None
    return {"inline_keyboard": [[{"text": "✅ Angefragt", "callback_data": f"a|{angebot_id}", "style": "success"},
                                 {"text": "📅 Termin", "callback_data": f"b|{angebot_id}", "style": "primary"},
                                 {"text": "👎 Nein", "callback_data": f"n|{angebot_id}", "style": "danger"}]]}


def senden(text: str, token: str, chat_id: str, jetzt: datetime | None = None,
           knoepfe: dict | None = None) -> None:
    """Nachts kommen Nachrichten trotzdem sofort an, aber ohne Ton."""
    still = nachtruhe(jetzt or datetime.now(timezone.utc))
    daten = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True, "disable_notification": still}
    if knoepfe:
        daten["reply_markup"] = knoepfe
    antwort = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=daten, timeout=20)
    if knoepfe and antwort.status_code == 400:  # Knöpfe abgelehnt: die Wohnung ist wichtiger als die Knöpfe
        daten.pop("reply_markup")
        antwort = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=daten, timeout=20)
    if not antwort.ok or not antwort.json().get("ok"):
        raise RuntimeError(f"Telegram antwortet mit HTTP {antwort.status_code}")


class _Platzhalter(dict):
    def __missing__(self, schluessel: str) -> str:
        return "{" + schluessel + "}"


def anfrage_text(vorlage: str, a) -> str:
    """Füllt die persönliche Anfrage-Vorlage (GitHub-Secret ANFRAGE_VORLAGE) für ein Angebot aus.
    Platzhalter: {wohnung}, {zimmer}, {adresse}, {titel}. Unbekannte bleiben stehen."""
    zimmer = "" if a.zimmer is None else f"{a.zimmer:g}".replace(".", ",")
    strasse = a.adresse.split(",")[0].strip() if a.adresse else ""
    wohnung = f"{zimmer}-Zimmer-Wohnung" if zimmer else "Wohnung"
    if strasse and not strasse[:1].isdigit():  # nicht nur "23558 Lübeck"
        wohnung += f" ({strasse})"
    werte = _Platzhalter(wohnung=wohnung, zimmer=zimmer, adresse=a.adresse, titel=a.titel)
    # Nur {wort} ersetzen, damit einzelne Klammern (z. B. in Smileys) nichts kaputt machen.
    return re.sub(r"\{(\w+)\}", lambda m: werte[m.group(1)], vorlage)


def nachrichten_holen(token: str, offset: int) -> list[dict]:
    """Neue Nachrichten an den Bot seit der zuletzt gelesenen (offset = deren update_id)."""
    antwort = requests.get(f"https://api.telegram.org/bot{token}/getUpdates",
                           params={"offset": offset + 1, "timeout": 0}, timeout=20)
    if antwort.status_code == 409:  # Pförtner (Webhook) ist aktiv und nimmt die Nachrichten an
        return []
    daten = antwort.json()
    if not daten.get("ok"):
        raise RuntimeError(f"Telegram antwortet mit HTTP {antwort.status_code}")
    return daten["result"]
