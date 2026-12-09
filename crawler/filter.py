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


_TIER = r"\b(haus)?tier(e|haltung)\b"
_TIERE_VERBOTEN = re.compile(
    r"\bkeine (haus)?tiere\b|\bkeine katzen\b|"
    + _TIER + r"[^.!\n]{0,25}?\b(nicht|nein|untersagt|ausgeschlossen|unerwünscht)\b")
_TIERE_ERLAUBT = re.compile(
    _TIER + r"[^.!\n]{0,25}?\b(erlaubt|gestattet|willkommen|möglich|ja\b|nach (absprache|vereinbarung|rücksprache))"
    r"|\bkatzen (sind )?(erlaubt|gestattet|willkommen)")
# Nur eindeutige Sätze: auf den Vermieter-Seiten steht "Stellplatz" fast immer im Menü.
_STELLPLATZ = re.compile(
    r"stellpl(atz|ätze)\s+(ist |sind )?(vorhanden|verfügbar|inklusive|kann|können|mietbar|anmietbar|optional|zur miete|gegen)"
    r"|stellplatz:\s*(ja|vorhanden)"
    r"|\b(inkl\.?|inklusive|mit|zzgl\.?|zuzüglich|plus)\s+(eigenem |eigener |einem |einer )?"
    r"(tiefgaragen|außen|pkw-?|garagen)?(stellplatz|garage|tiefgarage|carport)")


def extras(a: Angebot) -> list[str]:
    """Pluspunkte für die Nachricht (sortieren nichts aus)."""
    text = f"{a.titel} {a.text}".lower()
    liste = []
    if _TIERE_ERLAUBT.search(text) and not _TIERE_VERBOTEN.search(text):
        liste.append("🐾 Haustiere erlaubt")
    if _STELLPLATZ.search(text) and not re.search(r"\bkein(en)? stellplatz", text):
        liste.append("🚗 Stellplatz möglich")
    draussen = _draussen(text)
    if draussen:
        liste.append("🌿 " + ", ".join(draussen))
    return liste


def _draussen(text: str) -> list[str]:
    """Balkon, Terrasse, Loggia, Garten – gut für Freigänger. text ist schon kleingeschrieben."""
    if re.search(r"balkon\s*/\s*terrasse\s*:\s*ja", text):
        return ["Balkon/Terrasse"]
    if re.search(r"balkon\s*/\s*terrasse\s*:\s*nein", text):
        return []
    funde = []
    for wort, muster in (("Balkon", r"balkon"), ("Loggia", r"loggia"), ("Terrasse", r"terrasse"),
                         ("Garten", r"\bgarten\b|gartenanteil|gartennutzung|mietergarten|\bmit garten")):
        if re.search(muster, text) and not re.search(rf"\b(kein(en)?|ohne)\s+{wort.lower()}", text):
            funde.append(wort)
    return funde


def vorfilter(a: Angebot) -> bool:
    """Prüft nur, was schon in der Liste steht. True = Detailseite lohnt sich."""
    titel = a.titel.lower()
    alles = f"{titel} {a.text.lower()}"
    if a.plz is not None and not a.plz.startswith("235"):
        return False
    # Travemünde ist nicht stadtnah. Nur Adresse/Titel prüfen: der Seitentext enthält oft Ortsfilter.
    if a.plz == "23570" or re.search(r"travem(ü|ue)nde", f"{a.adresse} {titel}".lower()):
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
    if _TIERE_VERBOTEN.search(alles):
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
