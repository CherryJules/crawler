from crawler.filter import endfilter, hinweise, vorfilter
from crawler.models import Angebot


def w(**kw):
    basis = dict(quelle="X", id="x:1", titel="3-Zimmer-Wohnung", url="u",
                 plz="23558", zimmer=3, kaltmiete=800, nebenkosten=200, wbs=False)
    basis.update(kw)
    return Angebot(**basis)


def test_passend():
    assert vorfilter(w()) and endfilter(w())

def test_grenze_genau():
    assert endfilter(w(kaltmiete=1000, nebenkosten=212))

def test_zu_teuer():
    assert not endfilter(w(kaltmiete=1000, nebenkosten=213))

def test_zwei_zimmer():
    assert not vorfilter(w(zimmer=2))

def test_zweieinhalb():
    assert not vorfilter(w(zimmer=2.5))

def test_ausserhalb():
    assert not vorfilter(w(plz="23611"))

def test_wbs_flag():
    assert not vorfilter(w(wbs=True))

def test_wbs_text():
    assert not endfilter(w(text="Nur mit Wohnberechtigungsschein"))

def test_vonovia():
    assert not vorfilter(w(text="Anbieter: Vonovia SE"))

def test_stellplatz():
    assert not vorfilter(w(titel="Freier Stellplatz nahe Westpreußenring"))

def test_nk_unbekannt():
    a = w(nebenkosten=None, kaltmiete=1100)
    assert endfilter(a) and "Nebenkosten unbekannt" in hinweise(a)

def test_kalt_ueber_grenze_ohne_nk():
    assert not endfilter(w(nebenkosten=None, kaltmiete=1250))

def test_zimmer_unbekannt():
    a = w(zimmer=None)
    assert endfilter(a) and "Zimmerzahl unbekannt" in hinweise(a)

def test_nur_gesamtmiete():
    a = w(kaltmiete=None, nebenkosten=None, gesamtmiete=1400)
    assert endfilter(a) and "Miete unbekannt" not in hinweise(a)
    assert "nur Warmmiete bekannt" in hinweise(a)

def test_ort_unbekannt():
    a = w(plz=None)
    assert endfilter(a) and "Ort unbekannt" in hinweise(a)

def test_vollstaendig_keine_hinweise():
    assert hinweise(w(flaeche=75)) == []

def test_einladend_ist_kein_laden():
    assert vorfilter(w(titel="Einladende 3-Zimmer-Wohnung"))

def test_wohnung_mit_garage_bleibt():
    assert vorfilter(w(titel="3-Zimmer-Wohnung mit Garage"))

def test_wbs_verneint_bleibt():
    assert endfilter(w(text="Wohnberechtigungsschein: nein"))
    assert endfilter(w(text="Kein WBS erforderlich"))
    assert endfilter(w(text="ohne WBS anmietbar"))

def test_wbs_ja_fliegt():
    assert not endfilter(w(text="Wohnberechtigungsschein: ja"))
    assert not endfilter(w(text="WBS erforderlich"))


def test_mindestflaeche_70():
    from crawler.filter import endfilter, hinweise, vorfilter
    from crawler.models import Angebot
    def a(**kw):
        basis = dict(quelle="Q", id="q:1", titel="3-Zimmer-Wohnung", url="u", plz="23558",
                     zimmer=3, kaltmiete=800, nebenkosten=200)
        basis.update(kw)
        return Angebot(**basis)
    assert not vorfilter(a(flaeche=69.5)) and not endfilter(a(flaeche=69.5))
    assert endfilter(a(flaeche=70)) and endfilter(a(flaeche=None))
    assert "Fläche unbekannt" in hinweise(a(flaeche=None))
    assert "Fläche unbekannt" not in hinweise(a(flaeche=75))


def test_travemuende_raus():
    from crawler.filter import vorfilter
    from crawler.models import Angebot
    def a(**kw):
        basis = dict(quelle="Q", id="q:1", titel="3-Zimmer-Wohnung", url="u", plz="23558",
                     zimmer=3, flaeche=75, kaltmiete=800, nebenkosten=200)
        basis.update(kw)
        return Angebot(**basis)
    assert not vorfilter(a(plz="23570"))
    assert not vorfilter(a(adresse="Vorderreihe 5, Lübeck-Travemünde", plz=None))
    assert not vorfilter(a(titel="Wohnung mit Meerblick in Travemuende"))
    # Menütext der Vermieter-Seite (z. B. Ortsfilter) darf nichts aussortieren
    assert vorfilter(a(text="Ort: Lübeck-St. Jürgen (1) Lübeck-Travemünde (2)"))
