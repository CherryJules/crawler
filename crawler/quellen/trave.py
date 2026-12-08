import re
from dataclasses import replace
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import LayoutFehler, holen, sauber, seitentext, tabelle

NAME = "TRAVE"
LISTE_URL = "https://www.trave.de/interessenten/wohnung-mieten"


def liste_parsen(html: str) -> list[Angebot]:
    suppe = BeautifulSoup(html, "html.parser")
    kopf = suppe.find(string=re.compile(r"Wohnung(en)? gefunden"))
    if kopf is None:
        raise LayoutFehler("Überschrift 'Wohnungen gefunden' fehlt")
    erwartet = 1 if kopf.strip().lower().startswith("eine ") else int(zahl(kopf) or 0)
    angebote = []
    for karte in suppe.find_all("div", id=re.compile(r"^data-list-item-\d+$")):
        record = karte["id"].rsplit("-", 1)[1]
        link = karte.find("a", href=re.compile(r"action%5D=detail|action\]=detail"))
        werte = {sauber(s.get_text()).lower(): sauber(st.get_text())
                 for st in karte.find_all("strong")
                 if (s := st.find_next_sibling("span"))}
        titel = karte.find("h3")
        adresse = karte.find("p")
        adresse = sauber(adresse.get_text()) if adresse else ""
        wbs = werte.get("wbs")
        angebote.append(Angebot(
            quelle=NAME,
            id=f"trave:{record}",
            titel=sauber(titel.get_text()) if titel else "",
            url=urljoin(LISTE_URL, link["href"]) if link else LISTE_URL,
            adresse=adresse,
            plz=plz_aus(adresse),
            zimmer=zahl(werte.get("zimmer")),
            flaeche=zahl(werte.get("wohnfläche")),
            kaltmiete=zahl(werte.get("nettokaltmiete")),
            wbs=None if wbs is None else wbs.lower() == "ja",
        ))
    if len(angebote) != erwartet:
        raise LayoutFehler(f"{erwartet} Wohnungen angekündigt, {len(angebote)} gefunden")
    return angebote


def details_parsen(a: Angebot, html: str) -> Angebot:
    werte = tabelle(BeautifulSoup(html, "html.parser"))
    nk = (werte.get("betriebskostenvorauszahlung") or werte.get("betriebskosten")
          or werte.get("nebenkosten"))
    wbs = werte.get("wohnberechtigungsschein")
    return replace(
        a,
        wbs=a.wbs if wbs is None else wbs.lower().startswith("ja"),
        nebenkosten=zahl(nk) if nk else a.nebenkosten,
        heizkosten=zahl(werte.get("heizkosten")) or a.heizkosten,
        gesamtmiete=zahl(werte.get("gesamtmiete")) or a.gesamtmiete,
        text=seitentext(html),
    )


def abrufen(session) -> list[Angebot]:
    return liste_parsen(holen(session, LISTE_URL))


def details_abrufen(session, a: Angebot) -> Angebot:
    return details_parsen(a, holen(session, a.url))
