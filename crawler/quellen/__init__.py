import requests
from bs4 import BeautifulSoup

USER_AGENT = "WohnungsCrawler-Luebeck/1.0 (privat, 1 Abruf je 30 min)"
TIMEOUT = 20


class LayoutFehler(Exception):
    """Die Seite sieht nicht mehr so aus wie erwartet."""


def holen(session: requests.Session, url: str) -> str:
    antwort = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    antwort.raise_for_status()
    return antwort.content.decode("utf-8", "replace")


def sauber(text: str) -> str:
    return " ".join(text.replace("\xad", "").replace("\xa0", " ").split())


def tabelle(el) -> dict[str, str]:
    """th/td-Paare als {"grundmiete": "344,00 €"} (Label klein, ohne Doppelpunkt)."""
    werte = {}
    for zeile in el.find_all("tr"):
        zellen = zeile.find_all(["th", "td"])
        if len(zellen) >= 2:
            werte[sauber(zellen[0].get_text()).rstrip(":").lower()] = sauber(zellen[1].get_text())
    return werte


def seitentext(html: str) -> str:
    suppe = BeautifulSoup(html, "html.parser")
    for el in suppe(["script", "style", "nav", "header", "footer"]):
        el.decompose()
    return sauber(suppe.get_text(" "))




def alle_quellen():
    from crawler.quellen import (bauverein, bergerhoff, neueluebecker, postfach, semmelhaack,
                                 trave, vbl, wentzel)
    quellen = [trave, neueluebecker, bauverein, vbl, wentzel, bergerhoff, semmelhaack]
    if postfach.aktiv():  # nur wenn GMAIL_ADRESSE und GMAIL_APP_PASSWORT gesetzt sind
        quellen.append(postfach)
    return quellen
