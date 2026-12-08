import re
from dataclasses import dataclass

_ZAHL = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?")
_PLZ = re.compile(r"\b(\d{5})\b")


def zahl(text: str | None) -> float | None:
    """Liest die erste Zahl im deutschen Format ("1.050,00 €" -> 1050.0)."""
    if not text:
        return None
    treffer = _ZAHL.search(text)
    if not treffer:
        return None
    return float(treffer.group(0).replace(".", "").replace(",", "."))


def plz_aus(text: str) -> str | None:
    treffer = _PLZ.search(text or "")
    return treffer.group(1) if treffer else None


@dataclass
class Angebot:
    quelle: str
    id: str
    titel: str
    url: str
    adresse: str = ""
    plz: str | None = None
    zimmer: float | None = None
    flaeche: float | None = None
    kaltmiete: float | None = None
    nebenkosten: float | None = None
    heizkosten: float | None = None
    gesamtmiete: float | None = None
    wbs: bool | None = None
    anteile: float | None = None
    text: str = ""

    @property
    def bruttokalt(self) -> float | None:
        if self.kaltmiete is None or self.nebenkosten is None:
            return None
        return self.kaltmiete + self.nebenkosten
