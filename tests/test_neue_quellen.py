import json

import pytest

from crawler.quellen import LayoutFehler, bergerhoff, semmelhaack, wentzel
from tests.hilfe import fixture


# --- Bergerhoff ---------------------------------------------------------------
def test_bergerhoff_liste():
    a = bergerhoff.liste_parsen(fixture("bergerhoff.html"))
    k = next(x for x in a if x.id == "bh:157")
    assert k.plz == "23562" and k.zimmer == 2 and k.flaeche == 56
    assert k.kaltmiete == 530 and k.gesamtmiete == 685
    assert k.url == "https://bergerhoff-immobilien.de/angebote/wohnung-etagenwohnung-in-luebeck-mieten-157/"
    assert all(x.id.startswith("bh:") for x in a) and len({x.id for x in a}) == len(a)


def test_bergerhoff_details():
    k = next(x for x in bergerhoff.liste_parsen(fixture("bergerhoff.html")) if x.id == "bh:157")
    d = bergerhoff.details_parsen(k, fixture("bergerhoffd.html"))
    assert (d.nebenkosten, d.heizkosten, d.bruttokalt) == (75, 80, 605)
    assert d.adresse == "Kahlhorststraße 18 23562 Lübeck"


def test_bergerhoff_layout():
    with pytest.raises(LayoutFehler):
        bergerhoff.liste_parsen("<html><body>Wartung</body></html>")


# --- Wentzel Dr. ----------------------------------------------------------------
def test_wentzel_liste():
    a = wentzel.liste_parsen(json.loads(fixture("wentzel.json")))
    assert len(a) == 5 and "wz:92584" in {x.id for x in a}
    x = next(x for x in a if x.id == "wz:92584")
    assert x.url.startswith("https://wentzel-dr.de/immobilie/") and "Travemünde" in x.titel


def test_wentzel_filtert_kauf_und_vergeben():
    roh = json.loads(fixture("wentzel.json"))
    roh[0]["class_list"] = [c.replace("marketing_type-miete", "marketing_type-kauf") for c in roh[0]["class_list"]]
    roh[1]["class_list"] = [c.replace("status-verfuegbar", "status-vermietet") for c in roh[1]["class_list"]]
    assert len(wentzel.liste_parsen(roh)) == 3


def test_wentzel_details():
    x = next(x for x in wentzel.liste_parsen(json.loads(fixture("wentzel.json"))) if x.id == "wz:92584")
    d = wentzel.details_parsen(x, fixture("wentzeld.html"))
    assert (d.plz, d.zimmer, d.flaeche, d.kaltmiete, d.nebenkosten) == ("23570", 2, 45.52, 568.28, 186.72)
    assert d.adresse == "Steenkamp 69, 23570 Lübeck"


def test_wentzel_layout():
    with pytest.raises(LayoutFehler):
        wentzel.liste_parsen({"code": "rest_no_route"})


class _Antwort:
    def __init__(self, text, typ):
        self.text, self.status_code, self.headers = text, 200, {"content-type": typ}

    def raise_for_status(self):
        pass

    def json(self):
        return json.loads(self.text)


class _Sitzung:
    def __init__(self, *antworten):
        self.antworten = list(antworten)

    def get(self, *a, **kw):
        return self.antworten.pop(0)


_HTML = _Antwort("<html>Bitte warten …</html>", "text/html")


def test_wentzel_versucht_es_nach_kurzem_aussetzer_nochmal(monkeypatch):
    monkeypatch.setattr(wentzel, "WARTEN", 0)
    sitzung = _Sitzung(_HTML, _Antwort(fixture("wentzel.json"), "application/json"))
    assert len(wentzel.abrufen(sitzung)) == 5


def test_wentzel_kein_json_nennt_was_stattdessen_kam(monkeypatch):
    monkeypatch.setattr(wentzel, "WARTEN", 0)
    with pytest.raises(LayoutFehler, match="text/html.*Bitte warten"):
        wentzel.abrufen(_Sitzung(_HTML, _HTML))


# --- Semmelhaack ---------------------------------------------------------------
def test_semmelhaack_liste():
    a = semmelhaack.liste_parsen(fixture("semmelhaack.html"))
    assert len(a) == 64
    x = next(x for x in a if x.id == "sh:364")
    assert x.plz == "29221" and x.zimmer == 2 and x.gesamtmiete == 613
    assert x.adresse == "77er-Str. 33, 29221 Celle"


def test_semmelhaack_kalt_nur_wenn_kleiner_als_gesamt():
    html = 'x ddata = [{"titel":"3 Zi.-Whg.","plz":"23558","ort":"Lübeck","id":1,"gesamtmiete":900,"mietpreis":700}];\n'
    x = semmelhaack.liste_parsen(html)[0]
    assert x.kaltmiete == 700 and x.gesamtmiete == 900 and x.zimmer == 3


def test_semmelhaack_layout():
    with pytest.raises(LayoutFehler):
        semmelhaack.liste_parsen("<html>kein ddata</html>")


def test_bergerhoff_ohne_stellplaetze_und_kauf():
    html = fixture("bergerhoff.html")
    a = bergerhoff.liste_parsen(html)
    assert not any("stellplatz" in x.adresse.lower() or "garage" in x.adresse.lower()
                   or "büro" in x.adresse.lower() for x in a)
    assert not any("kaufen" in x.url for x in a)
