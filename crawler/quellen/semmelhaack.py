"""Semmelhaack: alle Mietangebote stecken als JSON (ddata) in der Seite."""
import json
import re

from crawler.models import Angebot, plz_aus, zahl
from crawler.quellen import LayoutFehler, holen

NAME = "Semmelhaack"
LISTE_URL = "https://semmelhaack.de/mietangebote/"
_DDATA = re.compile(r"ddata\s*=\s*(\[.*?\]);\s*\n", re.S)


def _text(wert) -> str:
    return "" if wert is None else str(wert).strip()


def liste_parsen(html: str) -> list[Angebot]:
    treffer = _DDATA.search(html)
    if not treffer:
        raise LayoutFehler("ddata-Liste fehlt")
    try:
        objekte = json.loads(treffer.group(1))
    except ValueError as fehler:
        raise LayoutFehler("ddata ist kein gültiges JSON") from fehler
    angebote = []
    for obj in objekte:
        strasse = " ".join(x for x in (_text(obj.get("strasse")), _text(obj.get("hausnummer"))) if x)
        ort = " ".join(x for x in (_text(obj.get("plz")), _text(obj.get("ort"))) if x)
        titel = _text(obj.get("titel"))
        gesamt = obj.get("gesamtmiete")
        miete = obj.get("mietpreis")
        zimmer = re.search(r"(\d+(?:,\d)?)\s*-?\s*Zi", titel)
        angebote.append(Angebot(
            quelle=NAME,
            id=f"sh:{obj.get('id')}",
            titel=titel,
            url=LISTE_URL,
            adresse=", ".join(x for x in (strasse, ort) if x),
            plz=plz_aus(_text(obj.get("plz"))),
            zimmer=zahl(zimmer.group(1)) if zimmer else None,
            # mietpreis ist nur sicher die Kaltmiete, wenn er unter der Gesamtmiete liegt
            kaltmiete=float(miete) if isinstance(miete, (int, float)) and gesamt and miete < gesamt else None,
            gesamtmiete=float(gesamt) if isinstance(gesamt, (int, float)) else None,
            text=titel,
        ))
    return angebote


def details_parsen(a: Angebot, html: str) -> Angebot:
    return a


def abrufen(session) -> list[Angebot]:
    return liste_parsen(holen(session, LISTE_URL))


def details_abrufen(session, a: Angebot) -> Angebot:
    return a
