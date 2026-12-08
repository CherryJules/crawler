from crawler.models import Angebot
from crawler.quellen import contao, holen

NAME = "Lübecker Bauverein"
LISTE_URL = "https://www.luebecker-bauverein.de/angebotsfinder.html"


def liste_parsen(html: str) -> list[Angebot]:
    return contao.liste_parsen(html, quelle=NAME, kuerzel="lbv", basis_url=LISTE_URL,
                               link_muster=r"angebotsfinder/objekt/", wohn_kategorien=("Wohnen", "Wohnung"))


def details_parsen(a: Angebot, html: str) -> Angebot:
    return contao.details_parsen(a, html)


def abrufen(session) -> list[Angebot]:
    return liste_parsen(holen(session, LISTE_URL))


def details_abrufen(session, a: Angebot) -> Angebot:
    return details_parsen(a, holen(session, a.url))
