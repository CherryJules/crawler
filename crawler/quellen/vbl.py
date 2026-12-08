"""VBL: Angebote kommen aus dem immosolve-Widget als JSON."""
import hashlib

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import TIMEOUT, USER_AGENT, LayoutFehler

NAME = "VBL"
LISTE_URL = "https://asp2.immosolve.eu/immosolve2/api/rest/hpm/estates/list"
SEITE = "https://www.vbl-wohnen.de/aktuelle-wohnungsangebote.html"
ANFRAGE = {"presentationId": "e6fc8ce107f2bdf0955f021a391514ce",
           "mandatorId": "86d27b232f18eba692737d5c89d7bd46",
           "objectIdentifier": 2, "allowedObjectIdentifiers": [2],
           "elementsPerPage": 2000, "currentPage": 1, "specialties": []}


def _text(wert) -> str:
    return "" if wert is None else str(wert).strip()


def _wert(wert) -> float | None:
    """immosolve liefert Zahlen mal als deutschen Text ("3,5"), mal als JSON-Zahl (3.5)."""
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    return zahl(_text(wert))


def _objekt_id(obj: dict) -> str:
    for feld in ("id", "objectId", "immoObjectId", "uuid", "objectCode"):
        if obj.get(feld) not in (None, ""):
            return str(obj[feld])
    return hashlib.sha1(repr(sorted(obj.get("labels", {}).items())).encode()).hexdigest()[:12]


def liste_parsen(daten: dict) -> list[Angebot]:
    if "totalObjects" not in daten or "immoObjects" not in daten:
        raise LayoutFehler("Antwort von immosolve ohne totalObjects/immoObjects")
    angebote = []
    for obj in daten["immoObjects"]:
        l = obj.get("labels") or {}
        strasse = " ".join(x for x in (_text(l.get("strasse")), _text(l.get("hausnummer"))) if x)
        ort = " ".join(x for x in (_text(l.get("plz")), _text(l.get("ort"))) if x)
        angebote.append(Angebot(
            quelle=NAME,
            id=f"vbl:{_objekt_id(obj)}",
            titel=_text(l.get("titel")),
            url=SEITE,
            adresse=", ".join(x for x in (strasse, ort) if x),
            plz=plz_aus(_text(l.get("plz"))),
            zimmer=_wert(l.get("anzahlZimmer")),
            flaeche=_wert(l.get("wohnflaeche")),
            kaltmiete=_wert(l.get("grundmiete") or l.get("nettokaltmiete")),
            nebenkosten=_wert(l.get("betriebskosten") or l.get("nebenkosten")),
            heizkosten=_wert(l.get("heizkosten")),
            gesamtmiete=_wert(l.get("monatlGesamtkosten") or l.get("infoPreis")),
            anteile=_wert(l.get("anteile")),
            text=" ".join(_text(v) for v in l.values() if isinstance(v, str)),
        ))
    return angebote


def details_parsen(a: Angebot, html: str) -> Angebot:
    return a


def abrufen(session) -> list[Angebot]:
    antwort = session.post(LISTE_URL, json=ANFRAGE, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    antwort.raise_for_status()
    try:
        daten = antwort.json()
    except ValueError as fehler:
        raise LayoutFehler("immosolve liefert kein JSON") from fehler
    return liste_parsen(daten)


def details_abrufen(session, a: Angebot) -> Angebot:
    return a
