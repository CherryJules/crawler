import pytest

from crawler.models import Angebot
from crawler.quellen import LayoutFehler
from crawler.quellen.neueluebecker import liste_parsen, details_parsen
from tests.hilfe import fixture


def test_liste_nur_wohnungen():
    a = liste_parsen(fixture("nl.html"))
    assert len(a) == 16
    ids = {x.id for x in a}
    assert "nl:3-zimmer-wohnung-mit-raum-fur-ihre-ideen" in ids
    assert not any("stellplatz" in i or "garage" in i or "buroflache" in i for i in ids)
    assert any(x.plz == "23569" and x.zimmer == 3 and x.kaltmiete == 497 for x in a)
    x = next(x for x in a if x.id == "nl:3-zimmer-wohnung-mit-raum-fur-ihre-ideen")
    assert x.plz == "21481" and x.adresse == "Am Schüsselteich 5, 21481 Lauenburg"
    assert x.url == "https://www.neueluebecker.de/mieten/immobilienangebote/objektdetails/3-zimmer-wohnung-mit-raum-fur-ihre-ideen/"


def test_details():
    a = Angebot("NEUE LÜBECKER", "nl:modernisierte-wohnung-mit-balkon-1177988", "t", "u")
    b = details_parsen(a, fixture("nld.html"))
    assert (b.kaltmiete, b.nebenkosten, b.heizkosten, b.gesamtmiete) == (344, 95, 88, 527)
    assert b.zimmer == 2 and b.flaeche == 54


def test_layout_fehler():
    with pytest.raises(LayoutFehler):
        liste_parsen("<html><body>Wartung</body></html>")
