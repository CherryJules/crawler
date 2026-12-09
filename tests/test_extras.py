import pytest

from crawler.filter import endfilter, extras
from crawler.models import Angebot


def w(text="", **kw):
    basis = dict(quelle="Q", id="q:1", titel="3-Zimmer-Wohnung", url="u", plz="23558",
                 zimmer=3, flaeche=75, kaltmiete=800, nebenkosten=200, text=text)
    basis.update(kw)
    return Angebot(**basis)


@pytest.mark.parametrize("text", ["Keine Haustiere.", "Tierhaltung ist nicht gestattet",
                                  "Haustiere: nein", "Haustiere sind leider nicht erlaubt", "keine Tiere"])
def test_tierverbot_wird_aussortiert(text):
    assert not endfilter(w(text))


@pytest.mark.parametrize("text", ["Haustiere erlaubt", "Tierhaltung nach Absprache möglich",
                                  "Haustiere: ja", "Katzen willkommen"])
def test_tiere_erlaubt_markiert(text):
    assert endfilter(w(text)) and "🐾 Haustiere erlaubt" in extras(w(text))


def test_tiere_nicht_erwaehnt_bleibt_drin():
    assert endfilter(w("Schöne helle Wohnung mit Balkon")) and extras(w("Schöne helle Wohnung")) == []


@pytest.mark.parametrize("text", ["Ein Stellplatz ist vorhanden", "inkl. Tiefgaragenstellplatz",
                                  "Stellplatz kann für 40 € angemietet werden", "mit Carport", "Stellplatz: ja"])
def test_stellplatz_markiert(text):
    assert "🚗 Stellplatz möglich" in extras(w(text))


@pytest.mark.parametrize("text", ["Wohnungswunschbogen Stellplatzwunschbogen Neubauprojekte",
                                  "Objekt-Art Gewerbe (4) Stellplatz (7) Wohnen (16)",
                                  "Parken · Außenstellplatz · Tiefgarage", "Kein Stellplatz vorhanden"])
def test_menue_text_ist_kein_stellplatz(text):
    assert "🚗 Stellplatz möglich" not in extras(w(text))


def test_extras_in_nachricht():
    from crawler.telegram import nachricht_formatieren
    text = nachricht_formatieren(w(), [], ["🐾 Haustiere erlaubt", "🚗 Stellplatz möglich"])
    assert "🐾 Haustiere erlaubt · 🚗 Stellplatz möglich" in text
