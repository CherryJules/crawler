from crawler.main import lauf
from crawler.models import Angebot
from crawler.state import Zustand


def angebot(id="q:1", **kw):
    basis = dict(quelle="Q", id=id, titel="3-Zimmer-Wohnung", url="u", plz="23558",
                 zimmer=3, kaltmiete=800, nebenkosten=200)
    basis.update(kw)
    return Angebot(**basis)


class FakeQuelle:
    def __init__(self, name, angebote=None, fehler=None, detail_fehler=False):
        self.NAME, self.angebote, self.fehler = name, angebote or [], fehler
        self.detail_fehler, self.detail_aufrufe = detail_fehler, 0

    def abrufen(self, session):
        if self.fehler:
            raise self.fehler
        return list(self.angebote)

    def details_abrufen(self, session, a):
        self.detail_aufrufe += 1
        if self.detail_fehler:
            raise ConnectionError("weg")
        return a


def leer():
    return Zustand(set(), {}, set(), "", True)


def starte(quellen, z, sende_fehler=False):
    gesendet = []

    def sende(text):
        if sende_fehler:
            raise RuntimeError("telegram down")
        gesendet.append(text)
    z = lauf(quellen, z, sende, session=None, pause=0)
    return z, gesendet


def test_neu_wird_gesendet_und_gemerkt():
    z, s = starte([FakeQuelle("Q", [angebot()])], leer())
    assert len(s) == 1 and "q:1" in z.gesehen


def test_zweiter_lauf_still():
    q = FakeQuelle("Q", [angebot()])
    z, _ = starte([q], leer())
    z, s = starte([q], z)
    assert s == []


def test_unpassend_gemerkt_ohne_nachricht():
    q = FakeQuelle("Q", [angebot(zimmer=2)])
    z, s = starte([q], leer())
    assert s == [] and "q:1" in z.gesehen and q.detail_aufrufe == 0


def test_endfilter_nach_details():
    q = FakeQuelle("Q", [angebot(nebenkosten=None, kaltmiete=1100)])
    q.details_abrufen = lambda session, a: Angebot(**{**a.__dict__, "nebenkosten": 300})
    z, s = starte([q], leer())
    assert s == [] and "q:1" in z.gesehen


def test_senden_scheitert():
    z, _ = starte([FakeQuelle("Q", [angebot()])], leer(), sende_fehler=True)
    assert "q:1" not in z.gesehen


def test_quelle_kaputt_andere_laufen():
    z, s = starte([FakeQuelle("A", fehler=TimeoutError("x")), FakeQuelle("B", [angebot("b:1")])], leer())
    assert len(s) == 1 and "b:1" in z.gesehen and z.fehler["A"] == 1


def test_warnung_nach_zwei_fehlern():
    q = FakeQuelle("A", fehler=TimeoutError("x"))
    z, s1 = starte([q], leer())
    z, s2 = starte([q], z)
    z, s3 = starte([q], z)
    assert s1 == [] and len(s2) == 1 and "A" in s2[0] and "TimeoutError" in s2[0] and s3 == []


def test_quelle_kann_spaeter_warnen():
    q = FakeQuelle("A", fehler=TimeoutError("x"))
    q.WARN_AB = 3
    z, s1 = starte([q], leer())
    z, s2 = starte([q], z)
    z, s3 = starte([q], z)
    assert s1 == s2 == [] and len(s3) == 1 and "seit 3 Läufen" in s3[0]


def test_entwarnung():
    q = FakeQuelle("A", fehler=TimeoutError("x"))
    z, _ = starte([q], leer())
    z, _ = starte([q], z)
    q.fehler = None
    z, s = starte([q], z)
    assert s == ["✅ Crawler: Quelle A läuft wieder."] and z.fehler.get("A", 0) == 0 and "A" not in z.gewarnt


def test_details_fehler_nutzt_listendaten():
    z, s = starte([FakeQuelle("Q", [angebot()], detail_fehler=True)], leer())
    assert len(s) == 1 and "q:1" in z.gesehen


def test_zustand_wird_nach_jedem_senden_gesichert():
    gesichert = []
    z = lauf([FakeQuelle("Q", [angebot("q:1"), angebot("q:2")])], leer(), lambda t: None,
             session=None, pause=0, sichern=lambda z: gesichert.append(set(z.gesehen)))
    assert {"q:1"} in gesichert and {"q:1", "q:2"} in gesichert


def test_treffer_werden_gezaehlt():
    z, _ = starte([FakeQuelle("Q", [angebot("q:1"), angebot("q:2", zimmer=2)])], leer())
    assert len(z.treffer_zeiten) == 1


def test_stumm_merkt_alles_ohne_senden():
    z = lauf([FakeQuelle("Q", [angebot("q:1")])], leer(), lambda t: (_ for _ in ()).throw(AssertionError(t)),
             session=None, pause=0, stumm=True)
    assert "q:1" in z.gesehen and len(z.treffer_zeiten) == 0


def test_main_kaputter_zustand_neustart_still(tmp_path, monkeypatch):
    import crawler.main as m
    (tmp_path / "state.json").write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(m, "STATE_PFAD", tmp_path / "state.json")
    monkeypatch.setattr(m, "KAPUTT_PFAD", tmp_path / "state.kaputt.json")
    monkeypatch.setattr(m, "alle_quellen", lambda: [FakeQuelle("Q", [angebot("q:1")])])
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    gesendet = []
    monkeypatch.setattr(m, "senden", lambda text, token, chat, **kw: gesendet.append(text))
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "c")
    assert m.main() == 0
    assert len([t for t in gesendet if "beschädigt" in t]) == 1
    assert not any("3-Zimmer" in t for t in gesendet)
    assert (tmp_path / "state.kaputt.json").exists()
    assert "q:1" in m.laden(tmp_path / "state.json").gesehen
    gesendet.clear()
    assert m.main() == 0 and not any("beschädigt" in t for t in gesendet)


def test_main_kaputt_und_telegram_down(tmp_path, monkeypatch):
    import crawler.main as m
    (tmp_path / "state.json").write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(m, "STATE_PFAD", tmp_path / "state.json")
    monkeypatch.setattr(m, "KAPUTT_PFAD", tmp_path / "state.kaputt.json")
    monkeypatch.setattr(m, "alle_quellen", lambda: [FakeQuelle("Q", [angebot("q:1")])])
    monkeypatch.setattr(m.time, "sleep", lambda s: None)

    def kaputt(text, token, chat):
        raise RuntimeError("telegram down")
    monkeypatch.setattr(m, "senden", kaputt)
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "c")
    assert m.main() == 0
    assert "q:1" in m.laden(tmp_path / "state.json").gesehen


def test_main_fehlender_zustand_neben_kaputtem_ist_still(tmp_path, monkeypatch):
    import crawler.main as m
    (tmp_path / "state.kaputt.json").write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(m, "STATE_PFAD", tmp_path / "state.json")
    monkeypatch.setattr(m, "KAPUTT_PFAD", tmp_path / "state.kaputt.json")
    monkeypatch.setattr(m, "alle_quellen", lambda: [FakeQuelle("Q", [angebot("q:1")])])
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    gesendet = []
    monkeypatch.setattr(m, "senden", lambda text, token, chat, **kw: gesendet.append(text))
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "c")
    assert m.main() == 0
    assert not any("3-Zimmer" in t for t in gesendet)


from crawler.main import schluessel


def test_schluessel():
    a = angebot(adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72.4)
    b = angebot(adresse="Moislinger Allee 12 23558 Lübeck", flaeche=72.0)
    c = angebot(adresse="Moislinger Allee 14, 23558 Lübeck", flaeche=72.4)
    assert schluessel(a) == schluessel(b) != schluessel(c)
    assert schluessel(angebot(adresse="Fischstraße 28a", flaeche=80)) == schluessel(angebot(adresse="Fischstr. 28 a", flaeche=80))
    assert schluessel(angebot(adresse="23558 Lübeck", flaeche=70)) is None      # keine Hausnummer
    assert schluessel(angebot(adresse="Moislinger Allee 12")) is None          # keine Fläche


def test_doppelte_wohnung_nur_kurzer_hinweis():
    a = angebot("q:1", adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72)
    b = angebot("r:9", quelle="R", url="https://r.de/9", adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72)
    z, s = starte([FakeQuelle("Q", [a]), FakeQuelle("R", [b])], leer())
    assert len(s) == 2 and "Dieselbe Wohnung" in s[1] and "https://r.de/9" in s[1]
    assert len(z.treffer_zeiten) == 1 and {"q:1", "r:9"} <= z.gesehen


def test_anfrage_als_zweite_nachricht():
    gesendet = []
    z = lauf([FakeQuelle("Q", [angebot("q:1")]), FakeQuelle("R", [angebot("r:1", adresse="")])],
             leer(), gesendet.append, None, pause=0, vorlage="Anfrage für {wohnung}")
    assert len(gesendet) == 4 and gesendet[1] == "Anfrage für 3-Zimmer-Wohnung" and len(z.treffer_zeiten) == 2


def test_ohne_vorlage_keine_anfrage():
    z, s = starte([FakeQuelle("Q", [angebot("q:1")])], leer())
    assert len(s) == 1


def test_alle_schickt_bekannte_passende_nochmal():
    q = FakeQuelle("Q", [angebot("q:1"), angebot("q:2", zimmer=2)])
    z, _ = starte([q], leer())
    gesendet = []
    z = lauf([q], z, gesendet.append, None, pause=0, alle=True, vorlage="Anfrage {wohnung}")
    assert len(gesendet) == 1 and "Anfrage" not in gesendet[0]   # q:2 passt nicht, keine Vorlage
    assert z.gesendet_jetzt == 1 and len(z.treffer_zeiten) == 1           # Wochenzähler nicht doppelt


def test_alle_schickt_anzeige_aus_mehreren_mails_nur_einmal():
    q = FakeQuelle("Q", [angebot("q:1"), angebot("q:1")])   # dieselbe Anzeige in zwei Alarm-Mails
    z, _ = starte([q], leer())
    gesendet = []
    lauf([q], z, gesendet.append, None, pause=0, alle=True)
    assert len(gesendet) == 1


def test_alle_kein_doppelt_hinweis_fuer_sich_selbst():
    q = FakeQuelle("Q", [angebot("q:1", adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72)])
    z, _ = starte([q], leer())
    gesendet = []
    lauf([q], z, gesendet.append, None, pause=0, alle=True)
    assert len(gesendet) == 1 and "Dieselbe Wohnung" not in gesendet[0]


def test_gesendet_jetzt_zaehlt_normalen_lauf():
    z, s = starte([FakeQuelle("Q", [angebot("q:1"), angebot("q:2")])], leer())
    assert z.gesendet_jetzt == 2


def test_nachricht_enthaelt_zusatzinfos():
    a = angebot(flaeche=75, text="Etage: 2, kein Aufzug. Kaution: 2400,00 €. Balkon.")
    _, s = starte([FakeQuelle("Q", [a])], leer())
    assert "📍 ca. St. Lorenz Süd/Buntekuh · 2. OG, kein Aufzug · Kaution 2.400 €" in s[0]
    assert "🌿 Balkon" in s[0]


def test_wohnung_bekommt_knoepfe_anfrage_und_doppelt_nicht():
    gesendet = []
    knopf = lambda id: {"id": id}
    q = FakeQuelle("Q", [angebot("q:1", adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72),
                         angebot("q:2", adresse="Moislinger Allee 12, 23558 Lübeck", flaeche=72)])
    lauf([q], leer(), lambda text, k=None: gesendet.append((text, k)), None, pause=0,
         vorlage="Anfrage {wohnung}", knoepfe=knopf)
    assert [k for _, k in gesendet] == [{"id": "q:1"}, None, None]   # Wohnung, Anfrage, Doppelt-Hinweis


def test_alle_ueberspringt_passt_nicht():
    q = FakeQuelle("Q", [angebot("q:1"), angebot("q:2")])
    z, _ = starte([q], leer())
    gesendet = []
    lauf([q], z, gesendet.append, None, pause=0, alle=True, ausblenden={"q:1"})
    assert len(gesendet) == 1 and z.gesendet_jetzt == 1
