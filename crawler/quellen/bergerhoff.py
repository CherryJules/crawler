"""Bergerhoff Immobilien (Lübecker Makler), WP-ImmoMakler-Seite."""
import re
from dataclasses import replace

from bs4 import BeautifulSoup

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import LayoutFehler, holen, sauber, seitentext

NAME = "Bergerhoff Immobilien"
LISTE_URL = "https://bergerhoff-immobilien.de/angebote/"
_ID = re.compile(r"/angebote/[^/]+-(\d+)/?$")


def liste_parsen(html: str) -> list[Angebot]:
    suppe = BeautifulSoup(html, "html.parser")
    karten = suppe.select("div.property-container")
    if not karten and not suppe.select_one(".immomakler, .immomakler-archive, [class*=immomakler]"):
        raise LayoutFehler("keine ImmoMakler-Struktur gefunden")
    angebote = []
    for karte in karten:
        link = karte.select_one("h3.property-title a") or karte.find("a", href=_ID)
        if not link or not _ID.search(link["href"]):
            continue

        def feld(klasse: str) -> str:
            el = karte.select_one(f".data-{klasse}")
            return sauber(el.get_text(" ")) if el else ""

        ort = karte.select_one(".property-subtitle")
        ort = sauber(ort.get_text(" ")) if ort else ""
        objektart = ort.rsplit(",", 1)[-1].lower()
        if "kaufen" in link["href"] or re.search(r"stellplatz|garage|büro|gewerbe|laden|praxis", objektart):
            continue
        angebote.append(Angebot(
            quelle=NAME,
            id=f"bh:{_ID.search(link['href']).group(1)}",
            titel=sauber(link.get_text(" ")),
            url=link["href"],
            adresse=ort,
            plz=plz_aus(ort),
            zimmer=zahl(feld("anzahl_zimmer")),
            flaeche=zahl(feld("wohnflaeche")),
            kaltmiete=zahl(feld("kaltmiete")),
            gesamtmiete=zahl(feld("warmmiete")),
            text=ort,  # enthält z. B. "Etagenwohnung" oder "Stellplatz"
        ))
    return angebote


def details_parsen(a: Angebot, html: str) -> Angebot:
    werte = {}
    for li in BeautifulSoup(html, "html.parser").select("li.list-group-item"):
        teile = sauber(li.get_text(" ")).split(" ", 1)
        if len(teile) == 2:
            werte[teile[0].lower()] = teile[1]
    adresse = werte.get("adresse")
    return replace(
        a,
        adresse=adresse or a.adresse,
        plz=plz_aus(adresse) if adresse else a.plz,
        nebenkosten=zahl(werte.get("nebenkosten")) if werte.get("nebenkosten") else a.nebenkosten,
        heizkosten=zahl(werte.get("heizkosten")) if werte.get("heizkosten") else a.heizkosten,
        text=f"{a.text} {seitentext(html)}",
    )


def abrufen(session) -> list[Angebot]:
    return liste_parsen(holen(session, LISTE_URL))


def details_abrufen(session, a: Angebot) -> Angebot:
    return details_parsen(a, holen(session, a.url))
