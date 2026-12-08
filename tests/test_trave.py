import pytest

from crawler.quellen import LayoutFehler
from crawler.quellen.trave import liste_parsen, details_parsen
from tests.hilfe import fixture


def test_liste():
    a = liste_parsen(fixture("trave.html"))
    assert sorted(x.id for x in a) == ["trave:641", "trave:642"]
    r = next(x for x in a if "Rumpelstilzchenweg" in x.adresse)
    assert r.plz == "23560" and r.flaeche == 63.87 and r.wbs is True
    assert r.kaltmiete == 434.32 and r.zimmer == 3
    assert r.titel.startswith("Erstbezug nach Modernisierung")
    assert r.url.startswith("https://www.trave.de/") and "record%5D=642" in r.url
    assert all(x.quelle == "TRAVE" for x in a)


def test_layout_fehler():
    with pytest.raises(LayoutFehler):
        liste_parsen("<html><body>Wartung</body></html>")


def test_details_ergaenzt_kosten():
    html = ("<html><body><table><tr><th>Betriebskosten:</th><td>150,00 €</td></tr>"
            "<tr><th>Heizkosten:</th><td>90,00 €</td></tr></table>"
            "<p>Schöne Wohnung</p></body></html>")
    a = liste_parsen(fixture("trave.html"))[0]
    b = details_parsen(a, html)
    assert b.nebenkosten == 150 and b.heizkosten == 90 and "Schöne Wohnung" in b.text
    assert b.kaltmiete == a.kaltmiete


def test_details_ohne_felder_bleibt():
    a = liste_parsen(fixture("trave.html"))[0]
    b = details_parsen(a, "<html><body>nichts</body></html>")
    assert b.nebenkosten is None and b.kaltmiete == a.kaltmiete


def test_details_echte_seite():
    a = next(x for x in liste_parsen(fixture("trave.html")) if "Rumpelstilzchenweg" in x.adresse)
    b = details_parsen(a, fixture("traved.html"))
    assert b.nebenkosten == 111.77 and b.bruttokalt == 546.09 and b.wbs is True


def test_eine_wohnung_gefunden():
    html = fixture("trave.html").replace("2 Wohnungen gefunden", "Eine Wohnung gefunden")
    html = html.replace('id="data-list-item-641"', 'id="weg-641"')
    assert [x.id for x in liste_parsen(html)] == ["trave:642"]


def test_keine_wohnung_gefunden():
    assert liste_parsen('<h2 class="result">Keine Wohnungen gefunden</h2>') == []
