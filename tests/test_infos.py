import pytest

from crawler.filter import extras
from crawler.infos import infos
from crawler.models import Angebot
from crawler.quellen import bergerhoff, neueluebecker, trave, wentzel
from crawler.telegram import nachricht_formatieren
from tests.hilfe import fixture


def w(text="", **kw):
    basis = dict(quelle="Q", id="q:1", titel="3-Zimmer-Wohnung", url="u", plz=None, text=text)
    basis.update(kw)
    return Angebot(**basis)


# --- Bezugsfrei ---

@pytest.mark.parametrize("text, erwartet", [
    ("Verfügbar ab 01,02.2027 Kaution", "frei ab 01.02.2027"),
    ("Bezugsfrei ab 15.12.2026", "frei ab 15.12.2026"),
    ("Verfügbar ab: 01.11.2026 Kosten", "frei ab 01.11.2026"),
    ("frei ab sofort", "frei ab sofort"),
    ("bezugsfrei: nach Vereinbarung", "frei nach Vereinbarung"),
])
def test_bezugsfrei(text, erwartet):
    assert erwartet in infos(w(text))


# --- Etage und Aufzug ---

@pytest.mark.parametrize("text, erwartet", [
    ("Anzahl Zimmer: 3 Etage: 5 Wohnfläche", "5. OG"),
    ("Etage: 1. OG Zimmer: 2", "1. OG"),
    ("Etage 1 Wohnfläche ca. 45 m² ... Dachgeschoss vorhanden Ja", "1. OG"),
    ("schöne Wohnung im 2. Obergeschoss", "2. OG"),
    ("Etage: EG", "EG"),
    ("helle Erdgeschosswohnung mit Terrasse", "EG"),
    ("Etage: 0", "EG"),
    ("gemütliche Wohnung im Dachgeschoss", "DG"),
])
def test_etage(text, erwartet):
    assert erwartet in " · ".join(infos(w(text)))


def test_erdgeschoss_im_fliesstext_ist_keine_etage():
    assert infos(w("Ein Aufzug erschließt alle Etagen direkt vom Erdgeschoss aus.")) == ["Aufzug"]


@pytest.mark.parametrize("text, erwartet", [
    ("Etage: 3 ... Aufzug Balkon", "3. OG, Aufzug"),
    ("Etage: 3, kein Aufzug", "3. OG, kein Aufzug"),
    ("Etage: 3, Fahrstuhl vorhanden", "3. OG, Aufzug"),
    ("Etage: 2, ohne Aufzug", "2. OG, kein Aufzug"),
])
def test_aufzug(text, erwartet):
    assert erwartet in infos(w(text))


# --- Kaution ---

@pytest.mark.parametrize("text, erwartet", [
    ("Kaution: 1302,00 €", "Kaution 1.302 €"),
    ("Kaution 1.590,00 EUR Kaltmiete", "Kaution 1.590 €"),
    ("Kaution 1.704,84 € Diese", "Kaution 1.705 €"),
    ("Kaution: 3 Kaltmieten", "Kaution 3 Kaltmieten"),
    ("Kaution: drei Monatsmieten", "Kaution 3 Monatsmieten"),
])
def test_kaution(text, erwartet):
    assert erwartet in infos(w(text))


# --- Stadtteil ---

def test_stadtteil_aus_adresse():
    assert infos(w(adresse="Rumpelstilzchenweg 11, 23560 Lübeck (Moisling)", plz="23560"))[0] == "📍 Moisling"


def test_stadtteil_aus_titel():
    assert infos(w(titel="3 Zimmer in St. Jürgen", plz="23562"))[0] == "📍 St. Jürgen"


def test_stadtteil_ungefaehr_aus_plz():
    assert infos(w(plz="23560"))[0] == "📍 ca. Moisling/St. Jürgen"
    assert infos(w(plz="23564"))[0] == "📍 ca. St. Gertrud"


def test_stadtteil_nicht_aus_beschreibung():
    # "10 Minuten in die Innenstadt" sagt nichts über die Lage der Wohnung
    assert infos(w("nur 10 Minuten in die Innenstadt", plz="23562"))[0] == "📍 ca. St. Jürgen"


def test_ohne_angaben_keine_infos():
    assert infos(w("Schöne Wohnung.", plz="235xx")) == []


# --- Balkon, Garten, Terrasse (Pluspunkt) ---

@pytest.mark.parametrize("text, erwartet", [
    ("verfügt über einen Balkon in Südausrichtung", "🌿 Balkon"),
    ("Balkon/Terrasse: Ja", "🌿 Balkon/Terrasse"),
    ("mit Terrasse und Gartenanteil", "🌿 Terrasse, Garten"),
    ("Die einladende Loggia", "🌿 Loggia"),
    ("Gartennutzung möglich", "🌿 Garten"),
])
def test_draussen(text, erwartet):
    assert erwartet in extras(w(text))


@pytest.mark.parametrize("text", ["Balkon/Terrasse: Nein", "leider kein Balkon", "Stadtgarten Residenz",
                                  "Wohnung ohne Balkon"])
def test_kein_draussen(text):
    assert not any(x.startswith("🌿") for x in extras(w(text)))


# --- echte Seiten ---

def test_echte_seiten():
    leer = lambda: w()
    t = infos(trave.details_parsen(leer(), fixture("traved.html")))
    assert "5. OG, Aufzug" in t and "Kaution 1.302 €" in t and "frei ab 01.04.2027" in t
    b = infos(bergerhoff.details_parsen(leer(), fixture("bergerhoffd.html")))
    assert "frei ab 01.02.2027" in b and "Kaution 1.590 €" in b
    z = infos(wentzel.details_parsen(leer(), fixture("wentzeld.html")))
    assert "1. OG" in z and "frei ab 15.12.2026" in z and "Kaution 1.705 €" in z
    n = neueluebecker.details_parsen(leer(), fixture("nld.html"))
    assert "1. OG" in infos(n) and "🌿 Balkon/Terrasse" in extras(n)


def test_nachricht_zeigt_infos():
    text = nachricht_formatieren(w(kaltmiete=800, nebenkosten=200), [], ["🌿 Balkon"], ["📍 St. Jürgen", "2. OG"])
    zeilen = text.split("\n")
    assert "ℹ️ 📍 St. Jürgen · 2. OG" not in zeilen  # kein doppeltes Symbol
    assert "📍 St. Jürgen · 2. OG" in zeilen
    assert zeilen.index("📍 St. Jürgen · 2. OG") < zeilen.index("🌿 Balkon")
