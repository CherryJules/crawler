from crawler.models import Angebot, plz_aus, zahl


def test_zahl_formate():
    assert zahl("1.050,00 €") == 1050.0
    assert zahl("63,87 m²") == 63.87
    assert zahl("ca. 54 m²") == 54.0
    assert zahl("3,5") == 3.5
    assert zahl("790 €") == 790.0
    assert zahl("") is None and zahl(None) is None and zahl("auf Anfrage") is None


def test_plz():
    assert plz_aus("Rumpelstilzchenweg 11, 23560 Lübeck (Moisling)") == "23560"
    assert plz_aus("Hagenow") is None


def test_bruttokalt():
    a = Angebot("X", "x:1", "t", "u", kaltmiete=790, nebenkosten=190)
    assert a.bruttokalt == 980
    assert Angebot("X", "x:2", "t", "u", kaltmiete=790).bruttokalt is None
