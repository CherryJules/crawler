from crawler.models import Angebot
from crawler.quellen import contao, holen

NAME = "NEUE LÜBECKER"
LISTE_URL = "https://www.neueluebecker.de/mieten/immobilienangebote/"


def liste_parsen(html: str) -> list[Angebot]:
    return contao.liste_parsen(html, quelle=NAME, kuerzel="nl", basis_url=LISTE_URL,
                               link_muster=r"/objektdetails/", wohn_kategorien=("Wohnen", "Wohnung"))


def details_parsen(a: Angebot, html: str) -> Angebot:
    return contao.details_parsen(a, html)


def abrufen(session) -> list[Angebot]:
    return liste_parsen(holen(session, LISTE_URL))


def details_abrufen(session, a: Angebot) -> Angebot:
    return details_parsen(a, holen(session, a.url))
