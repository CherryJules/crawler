import pytest

from crawler.models import Angebot
from crawler.quellen import LayoutFehler
from crawler.quellen.bauverein import liste_parsen, details_parsen
from tests.hilfe import fixture


def test_liste_nur_wohnungen():
    a = liste_parsen(fixture("lbv.html"))
    assert len(a) == 6
    ids = {x.id for x in a}
    assert "lbv:3-zimmer-wohnung-im-2-og" in ids and "lbv:object-2291" not in ids
    assert any(x.flaeche == 98.47 for x in a)
    assert all(x.gesamtmiete is not None for x in a)
    assert all(x.url.startswith("https://www.luebecker-bauverein.de/angebotsfinder/objekt/") for x in a)


def test_details():
    a = Angebot("Lübecker Bauverein", "lbv:object-2291", "t", "u")
    b = details_parsen(a, fixture("lbvd.html"))
    assert b.kaltmiete == 30 and b.anteile == 25 and b.gesamtmiete == 30


def test_layout_fehler():
    with pytest.raises(LayoutFehler):
        liste_parsen("<html><body>Wartung</body></html>")
