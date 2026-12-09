import re

from crawler.models import Angebot

MAX_BRUTTOKALT = 1212
MIN_ZIMMER = 3
MIN_FLAECHE = 70  # m²
AUSSCHLUSS_WOERTER = ("stellplatz", "garage", "parkplatz", "tiefgarage",
                      "gewerbe", "büro", "buro", "laden", "praxis")
WBS_WOERTER = ("wbs", "wohnberechtigungsschein")


def _kein_wohnraum(titel: str) -> bool:
    """Stellplatz, Garage, Gewerbe ... aber nicht "Wohnung mit Garage"."""
    if "wohnung" in titel:
        return False
    return any(re.search(rf"\b{wort}", titel) for wort in AUSSCHLUSS_WOERTER)


def _wbs_verlangt(text: str) -> bool:
    """WBS erwähnt und nicht verneint ("kein WBS", "WBS: nein", "nicht erforderlich")."""
    for wort in WBS_WOERTER:
        for treffer in re.finditer(rf"\b{wort}", text):
            umfeld = text[max(0, treffer.start() - 15):treffer.end() + 25]
            if not re.search(r"\b(kein|keine|keinen|ohne|nein|nicht)\b", umfeld):
                return True
    return False


def vorfilter(a: Angebot) -> bool:
    """Prüft nur, was schon in der Liste steht. True = Detailseite lohnt sich."""
    titel = a.titel.lower()
    alles = f"{titel} {a.text.lower()}"
    if a.plz is not None and not a.plz.startswith("235"):
        return False
    if a.zimmer is not None and a.zimmer < MIN_ZIMMER:
        return False
    if a.flaeche is not None and a.flaeche < MIN_FLAECHE:
        return False
    if a.wbs is True:
        return False
    if _kein_wohnraum(titel):
        return False
    if "vonovia" in alles:
        return False
    if a.kaltmiete is not None and a.kaltmiete > MAX_BRUTTOKALT:
        return False
    return True


def endfilter(a: Angebot) -> bool:
    """Prüft nach dem Abruf der Detailseite. True = Nachricht schicken."""
    if not vorfilter(a):
        return False
    alles = f"{a.titel} {a.text}".lower()
    if _wbs_verlangt(alles):
        return False
    if a.bruttokalt is not None and a.bruttokalt > MAX_BRUTTOKALT:
        return False
    return True


def hinweise(a: Angebot) -> list[str]:
    liste = []
    if a.kaltmiete is not None and a.nebenkosten is None:
        liste.append("Nebenkosten unbekannt")
    elif a.kaltmiete is None and a.gesamtmiete is not None:
        liste.append("nur Warmmiete bekannt")
    elif a.kaltmiete is None:
        liste.append("Miete unbekannt")
    if a.zimmer is None:
        liste.append("Zimmerzahl unbekannt")
    if a.flaeche is None:
        liste.append("Fläche unbekannt")
    if a.plz is None:
        liste.append("Ort unbekannt")
    return liste
