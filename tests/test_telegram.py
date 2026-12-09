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


from datetime import datetime, timezone

from crawler.telegram import nachtruhe


def test_nachtruhe_winter():
    # Dezember: Berlin = UTC+1
    assert nachtruhe(datetime(2026, 12, 8, 21, 30, tzinfo=timezone.utc))      # 22:30
    assert nachtruhe(datetime(2026, 12, 9, 5, 59, tzinfo=timezone.utc))       # 06:59
    assert not nachtruhe(datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc))    # 07:00
    assert not nachtruhe(datetime(2026, 12, 8, 20, 59, tzinfo=timezone.utc))  # 21:59


def test_nachtruhe_sommer():
    # Juli: Berlin = UTC+2
    assert nachtruhe(datetime(2027, 7, 1, 20, 0, tzinfo=timezone.utc))        # 22:00
    assert not nachtruhe(datetime(2027, 7, 1, 19, 59, tzinfo=timezone.utc))   # 21:59


def test_senden_still_in_der_nacht(monkeypatch):
    import crawler.telegram as t
    gesendet = {}

    class Antwort:
        ok = True
        status_code = 200
        def json(self): return {"ok": True}

    def post(url, json, timeout):
        gesendet.update(json)
        return Antwort()
    monkeypatch.setattr(t.requests, "post", post)
    t.senden("x", "tok", "1", jetzt=datetime(2026, 12, 8, 23, 0, tzinfo=timezone.utc))
    assert gesendet["disable_notification"] is True
    t.senden("x", "tok", "1", jetzt=datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc))
    assert gesendet["disable_notification"] is False


from crawler.models import Angebot
from crawler.telegram import anfrage_text


def _a(**kw):
    basis = dict(quelle="Q", id="q:1", titel="Schöne Wohnung", url="u", zimmer=3.0,
                 adresse="Moislinger Allee 12, 23558 Lübeck")
    basis.update(kw)
    return Angebot(**basis)


def test_anfrage_platzhalter():
    t = anfrage_text("Interesse an Ihrer {wohnung}. Zimmer: {zimmer}, Ort: {adresse}", _a())
    assert t == ("Interesse an Ihrer 3-Zimmer-Wohnung (Moislinger Allee 12). "
                 "Zimmer: 3, Ort: Moislinger Allee 12, 23558 Lübeck")


def test_anfrage_fehlende_werte():
    assert anfrage_text("Ihre {wohnung}", _a(zimmer=None, adresse="")) == "Ihre Wohnung"
    assert anfrage_text("{zimmer}", _a(zimmer=2.5)) == "2,5"


def test_anfrage_unbekannte_klammern_bleiben_stehen():
    assert anfrage_text("Hallo {name} :-{ {wohnung}", _a(zimmer=None, adresse="")) == "Hallo {name} :-{ Wohnung"


def test_knoepfe():
    from crawler.telegram import knoepfe
    k = knoepfe("is24:123")
    zeile = k["inline_keyboard"][0]
    assert [b["text"] for b in zeile] == ["✅ Angefragt", "📅 Termin", "👎 Nein"]
    assert [b["callback_data"] for b in zeile] == ["a|is24:123", "b|is24:123", "n|is24:123"]


def test_keine_knoepfe_bei_zu_langer_id():
    from crawler.telegram import knoepfe
    assert knoepfe("x" * 70) is None


def test_senden_mit_knoepfen(monkeypatch):
    import crawler.telegram as t
    gesendet = {}

    class Antwort:
        ok = True
        status_code = 200
        def json(self): return {"ok": True}

    def post(url, json, timeout):
        gesendet.clear()
        gesendet.update(json)
        return Antwort()
    monkeypatch.setattr(t.requests, "post", post)
    t.senden("x", "tok", "1", knoepfe={"inline_keyboard": []})
    assert gesendet["reply_markup"] == {"inline_keyboard": []}
    t.senden("x", "tok", "1")
    assert "reply_markup" not in gesendet


def test_knoepfe_farben():
    from crawler.telegram import knoepfe
    assert [b.get("style") for b in knoepfe("q:1")["inline_keyboard"][0]] == ["success", "primary", "danger"]


def test_senden_ohne_knoepfe_wenn_telegram_sie_ablehnt(monkeypatch):
    import crawler.telegram as t
    aufrufe = []

    class Antwort:
        def __init__(self, ok): self.ok, self.status_code = ok, 200 if ok else 400
        def json(self): return {"ok": self.ok}

    def post(url, json, timeout):
        aufrufe.append(dict(json))
        return Antwort("reply_markup" not in json)
    monkeypatch.setattr(t.requests, "post", post)
    t.senden("x", "tok", "1", knoepfe={"inline_keyboard": []})
    assert len(aufrufe) == 2 and "reply_markup" not in aufrufe[1]
