"""Zusatzinfos für die Nachricht: Stadtteil, Etage/Aufzug, Bezugstermin, Kaution. Sortiert nichts aus."""
import re

from crawler.models import Angebot

# Nur in Adresse und Titel gesucht: Beschreibungen nennen oft andere Viertel ("10 Minuten in die Innenstadt").
_STADTTEILE = ["St. Jürgen", "St. Gertrud", "St. Lorenz Nord", "St. Lorenz Süd", "Innenstadt", "Altstadt",
               "Moisling", "Buntekuh", "Kücknitz", "Schlutup", "Hochschulstadtteil", "Marli", "Eichholz",
               "Karlshof", "Israelsdorf", "Brandenbaum", "Wesloe", "Strecknitz", "Bornkamp", "Vorwerk",
               "Falkenfeld", "Dornbreite", "Herrenwyk", "Siems", "Dänischburg", "Genin", "Niederbüssau",
               "Oberbüssau", "Krummesse", "Kronsforde", "Blankensee", "Wulfsdorf", "Beidendorf"]

# Postleitzahlen decken mehrere Stadtteile ab, daher nur "ca.".
_PLZ_STADTTEIL = {"23552": "Innenstadt", "23554": "Innenstadt/St. Lorenz Nord",
                  "23556": "St. Lorenz Nord/Buntekuh", "23558": "St. Lorenz Süd/Buntekuh",
                  "23560": "Moisling/St. Jürgen", "23562": "St. Jürgen", "23564": "St. Gertrud",
                  "23566": "St. Gertrud/St. Jürgen", "23568": "St. Gertrud/Schlutup", "23569": "Kücknitz"}

_DATUM = r"(sofort|nach vereinbarung|\d{1,2}[.,]\d{1,2}[.,]\d{2,4})"
_FREI = re.compile(r"(?:verfügbar|bezugsfrei|bezugsfertig|frei)\s*(?:ab)?\s*:?\s*(?:dem\s+)?" + _DATUM
                   + r"|\bab dem\s+(\d{1,2}\.\d{1,2}\.\d{2,4})", re.I)
_ETAGE_FELD = re.compile(r"\betage\s*:?\s*(\d{1,2}|eg|dg|erdgeschoss|dachgeschoss)\b", re.I)
_ETAGE_TEXT = re.compile(r"\b(\d{1,2})\.\s*(?:og|obergeschoss|etage|stock)\b", re.I)
_EG = re.compile(r"erdgeschosswohnung|\bim erdgeschoss\b|\bhochparterre\b", re.I)
_DG = re.compile(r"dachgeschosswohnung|\bim dachgeschoss\b", re.I)
_AUFZUG = re.compile(r"aufzug|fahrstuhl|\blift\b", re.I)
_KEIN_AUFZUG = re.compile(r"\b(kein(en)?|ohne)\s+(aufzug|fahrstuhl|lift)", re.I)
_KAUTION = re.compile(r"kaution\s*:?\s*(?:ca\.\s*)?((?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?)\s*(?:€|eur)", re.I)
_KAUTION_MIETEN = re.compile(r"kaution\s*:?\s*(\d|zwei|drei)\s+(kaltmieten|nettokaltmieten|monatsmieten)", re.I)
_ZAHLWORT = {"zwei": "2", "drei": "3"}


def _stadtteil(a: Angebot) -> str | None:
    kopf = f"{a.adresse} {a.titel}"
    for name in _STADTTEILE:
        if re.search(re.escape(name).replace(r"St\.\ ", r"(St\.|Sankt)\s*"), kopf, re.I):
            return name
    return f"ca. {_PLZ_STADTTEIL[a.plz]}" if a.plz in _PLZ_STADTTEIL else None


def _etage(text: str) -> str | None:
    if m := _ETAGE_FELD.search(text):
        wert = m.group(1).lower()
        if wert in ("eg", "erdgeschoss", "0"):
            return "EG"
        if wert in ("dg", "dachgeschoss"):
            return "DG"
        return f"{int(wert)}. OG"
    if m := _ETAGE_TEXT.search(text):
        return f"{int(m.group(1))}. OG" if m.group(1) != "0" else "EG"
    if _EG.search(text):
        return "EG"
    if _DG.search(text):
        return "DG"
    return None


def _aufzug(text: str) -> str | None:
    if _KEIN_AUFZUG.search(text):
        return "kein Aufzug"
    return "Aufzug" if _AUFZUG.search(text) else None


def _frei(text: str) -> str | None:
    m = _FREI.search(text)
    if not m:
        return None
    wert = (m.group(1) or m.group(2)).replace(",", ".")
    if wert.lower() == "nach vereinbarung":
        return "frei nach Vereinbarung"
    return f"frei ab {wert.lower() if wert.lower() == 'sofort' else wert}"


def _kaution(text: str) -> str | None:
    if m := _KAUTION.search(text):
        betrag = round(float(m.group(1).replace(".", "").replace(",", ".")))
        return f"Kaution {betrag:,} €".replace(",", ".")
    if m := _KAUTION_MIETEN.search(text):
        return f"Kaution {_ZAHLWORT.get(m.group(1).lower(), m.group(1))} {m.group(2).capitalize()}"
    return None


def infos(a: Angebot) -> list[str]:
    text = f"{a.titel} {a.text}"
    liste = []
    if stadtteil := _stadtteil(a):
        liste.append(f"📍 {stadtteil}")
    lage = ", ".join(x for x in (_etage(text), _aufzug(text)) if x)
    if lage:
        liste.append(lage)
    liste += [x for x in (_frei(text), _kaution(text)) if x]
    return liste
