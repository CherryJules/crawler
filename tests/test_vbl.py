import json

import pytest

from crawler.quellen import LayoutFehler
from crawler.quellen.vbl import liste_parsen
from tests.hilfe import fixture


def test_leer():
    assert liste_parsen(json.loads(fixture("islist.json"))) == []


def test_layout_fehler():
    with pytest.raises(LayoutFehler):
        liste_parsen({"error": "x"})


def test_ein_objekt_minimal():
    a = liste_parsen({"totalObjects": 1, "immoObjects": [{"id": 77}]})
    assert a[0].id == "vbl:77" and a[0].quelle == "VBL"
    assert a[0].url == "https://www.vbl-wohnen.de/aktuelle-wohnungsangebote.html"


def test_ein_objekt_mit_labels():
    obj = {"id": 5, "labels": {"titel": "Helle 3-Zimmer-Wohnung", "strasse": "Moislinger Allee",
                               "hausnummer": "12", "plz": "23558", "ort": "Lübeck",
                               "anzahlZimmer": "3,0", "wohnflaeche": "72,5", "monatlGesamtkosten": "890,00",
                               "anteile": "1.500,00"}}
    a = liste_parsen({"totalObjects": 1, "immoObjects": [obj]})[0]
    assert a.titel == "Helle 3-Zimmer-Wohnung" and a.adresse == "Moislinger Allee 12, 23558 Lübeck"
    assert (a.plz, a.zimmer, a.flaeche, a.gesamtmiete, a.anteile) == ("23558", 3, 72.5, 890, 1500)


def test_ohne_id_stabil():
    obj = {"labels": {"titel": "A", "strasse": "B"}}
    x = liste_parsen({"totalObjects": 1, "immoObjects": [obj]})[0].id
    y = liste_parsen({"totalObjects": 1, "immoObjects": [obj]})[0].id
    assert x == y and x.startswith("vbl:")


def test_json_zahlen_statt_text():
    obj = {"id": 9, "labels": {"anzahlZimmer": 3.5, "wohnflaeche": 63.875, "monatlGesamtkosten": 890}}
    a = liste_parsen({"totalObjects": 1, "immoObjects": [obj]})[0]
    assert (a.zimmer, a.flaeche, a.gesamtmiete) == (3.5, 63.875, 890)
