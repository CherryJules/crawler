"""Wentzel Dr. (Hausverwaltung mit Lübecker Büro), WordPress-API."""
import html as html_lib
import re
import time
from dataclasses import replace

from bs4 import BeautifulSoup

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import TIMEOUT, USER_AGENT, LayoutFehler, holen, sauber

NAME = "Wentzel Dr."
LISTE_URL = "https://wentzel-dr.de/wp-json/wp/v2/immobilie?search=L%C3%BCbeck&per_page=100"
PFLICHT_KLASSEN = ("immobilie_marketing_type-miete", "immobilie_status-verfuegbar",
                   "immobilie_use_type-wohnen", "immobilie_location-luebeck")
WARTEN = 10  # Sekunden vor dem zweiten Versuch


def liste_parsen(daten) -> list[Angebot]:
    if not isinstance(daten, list):
        raise LayoutFehler("WordPress-API liefert keine Liste")
    angebote = []
    for obj in daten:
        klassen = obj.get("class_list") or []
        if not all(k in klassen for k in PFLICHT_KLASSEN):
            continue
        titel = html_lib.unescape((obj.get("title") or {}).get("rendered", ""))
        titel = re.sub(r"\s*[–-]\s*Wentzel Dr\.?\s*$", "", titel)
        angebote.append(Angebot(quelle=NAME, id=f"wz:{obj['id']}", titel=sauber(titel), url=obj["link"]))
    return angebote


def _nach(text: str, label: str, wert: str = r"([\d.,]+)") -> str | None:
    treffer = re.search(rf"{label}\s+(?:ca\.\s*)?{wert}", text)
    return treffer.group(1) if treffer else None


def details_parsen(a: Angebot, html: str) -> Angebot:
    text = sauber(BeautifulSoup(html, "html.parser").get_text(" "))
    blick = text.split("Auf einen Blick", 1)[-1]  # Steckbrief-Bereich der Detailseite
    plz_ort = re.search(r"Standort\s+(\d{5}\s+[^\d]+?)\s+Adresse", blick)
    strasse = re.search(r"Adresse\s+(.+?)\s+(?:Etage|Wohnfläche)", blick)
    ort = plz_ort.group(1).strip() if plz_ort else ""
    adresse = ", ".join(x for x in ((strasse.group(1) if strasse else ""), ort) if x)
    return replace(
        a,
        adresse=adresse or a.adresse,
        plz=plz_aus(ort) or a.plz,
        zimmer=zahl(_nach(blick, "Anzahl Zimmer")),
        flaeche=zahl(_nach(blick, "Wohnfläche")),
        kaltmiete=zahl(_nach(blick, "Kaltmiete")),
        nebenkosten=zahl(_nach(blick, "Nebenkosten")),
        gesamtmiete=zahl(_nach(blick, "Gesamtmiete")),
        text=text,
    )


def abrufen(session) -> list[Angebot]:
    """Die API liefert gelegentlich kurz etwas anderes als JSON; dann einmal kurz warten und neu fragen."""
    for versuch in range(2):
        antwort = session.get(LISTE_URL, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        antwort.raise_for_status()
        try:
            daten = antwort.json()
        except ValueError:
            if versuch == 0:
                time.sleep(WARTEN)
                continue
            raise LayoutFehler(f"WordPress-API liefert kein JSON ({antwort.headers.get('content-type')}): "
                               f"{sauber(antwort.text[:200])}") from None
        return liste_parsen(daten)


def details_abrufen(session, a: Angebot) -> Angebot:
    return details_parsen(a, holen(session, a.url))
