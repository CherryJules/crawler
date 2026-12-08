from crawler.models import Angebot
from crawler.telegram import nachricht_formatieren


def a(**kw):
    basis = dict(quelle="NEUE LÜBECKER", id="nl:x", titel="Helle Wohnung", url="https://x.de/1",
                 adresse="Luisenhof 12, 23569 Lübeck", zimmer=3, flaeche=74, kaltmiete=790,
                 nebenkosten=190, heizkosten=95, anteile=2400)
    basis.update(kw)
    return Angebot(**basis)


def test_format_vollstaendig():
    t = nachricht_formatieren(a(), [])
    assert "NEUE LÜBECKER – 3 Zimmer, 74 m²" in t
    assert "Bruttokalt 980 € (Kalt 790 € + NK 190 €) · Heizung 95 €" in t
    assert "Anteile: 2.400 €" in t and "Luisenhof 12" in t and t.strip().endswith("https://x.de/1")
    assert "⚠️" not in t


def test_format_hinweis():
    t = nachricht_formatieren(a(nebenkosten=None), ["Nebenkosten unbekannt"])
    assert "⚠️ Nebenkosten unbekannt" in t and "Kalt 790 €" in t


def test_format_kommazahlen():
    t = nachricht_formatieren(a(kaltmiete=434.32, nebenkosten=111.77, zimmer=2.5, flaeche=63.87), [])
    assert "2,5 Zimmer, 63,87 m²" in t and "Bruttokalt 546,09 €" in t


def test_format_nur_warm():
    t = nachricht_formatieren(a(kaltmiete=None, nebenkosten=None, heizkosten=None, gesamtmiete=890, anteile=None),
                              ["nur Warmmiete bekannt"])
    assert "Gesamtmiete 890 €" in t and "Anteile" not in t
