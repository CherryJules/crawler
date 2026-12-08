"""Gemeinsamer Parser für die Contao-Seiten von NEUE LÜBECKER und Lübecker Bauverein."""
import re
from dataclasses import replace
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import LayoutFehler, sauber, seitentext, tabelle


def liste_parsen(html: str, *, quelle: str, kuerzel: str, basis_url: str,
                 link_muster: str, wohn_kategorien: tuple[str, ...]) -> list[Angebot]:
    suppe = BeautifulSoup(html, "html.parser")
    if not suppe.find(id=re.compile("anzahlZimmer")):
        raise LayoutFehler("Suchformular (anzahlZimmer) fehlt")
    angebote = []
    for karte in suppe.find_all("div", class_="card"):
        link = karte.find("a", href=re.compile(link_muster))
        kategorie = karte.find("figcaption")
        if not link or not kategorie:
            continue
        if sauber(kategorie.get_text()) not in wohn_kategorien:
            continue
        slug = re.search(link_muster + r"([^/]+?)(?:\.html|/)?$", link["href"]).group(1)
        kopf = karte.find(class_="card-title")
        strasse = kopf.find("small") if kopf else None
        ort = sauber(kopf.find("a").find(string=True, recursive=False) or "") if kopf else ""
        werte = tabelle(karte)
        strasse = sauber(strasse.get_text()) if strasse else werte.get("straße", "")
        titel = sauber(link.get("title", "")).rsplit(" - ", 1)[0] or kategorie.get_text(strip=True)
        angebote.append(Angebot(
            quelle=quelle,
            id=f"{kuerzel}:{slug}",
            titel=titel,
            url=urljoin(basis_url, link["href"]),
            adresse=", ".join(x for x in (strasse, ort) if x),
            plz=plz_aus(ort),
            zimmer=zahl(werte.get("zimmer")),
            flaeche=zahl(werte.get("größe") or werte.get("fläche") or werte.get("wohnfläche")),
            kaltmiete=zahl(werte.get("grundmiete") or werte.get("netto-kalt-miete")),
            gesamtmiete=zahl(werte.get("gesamtmiete")),
        ))
    return angebote


def details_parsen(a: Angebot, html: str) -> Angebot:
    werte = tabelle(BeautifulSoup(html, "html.parser"))

    def feld(*namen, alt=None):
        for name in namen:
            if name in werte and zahl(werte[name]) is not None:
                return zahl(werte[name])
        return alt

    return replace(
        a,
        zimmer=feld("zimmer", alt=a.zimmer),
        flaeche=feld("größe", "wohnfläche", "fläche", alt=a.flaeche),
        kaltmiete=feld("grundmiete", "netto-kalt-miete", "nettokaltmiete", alt=a.kaltmiete),
        nebenkosten=feld("betriebskosten", "nebenkosten", alt=a.nebenkosten),
        heizkosten=feld("heizkosten", alt=a.heizkosten),
        gesamtmiete=feld("gesamtmiete", alt=a.gesamtmiete),
        anteile=feld("genossenschaftsanteile", "pflichtanteile", alt=a.anteile),
        text=seitentext(html),
    )
