import requests

from crawler.models import Angebot


def _zahl(wert: float) -> str:
    """Deutsches Format ohne überflüssige Nachkommastellen: 2400 -> "2.400", 63.87 -> "63,87"."""
    if float(wert).is_integer():
        return f"{int(wert):,}".replace(",", ".")
    return f"{wert:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").rstrip("0").rstrip(",")


def nachricht_formatieren(a: Angebot, hinweise: list[str]) -> str:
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
    if hinweise:
        zeilen.append("⚠️ " + " · ".join(hinweise))
    zeilen.append(a.url)
    return "\n".join(zeilen)


def senden(text: str, token: str, chat_id: str) -> None:
    antwort = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        timeout=20,
    )
    if not antwort.ok or not antwort.json().get("ok"):
        raise RuntimeError(f"Telegram antwortet mit HTTP {antwort.status_code}")
