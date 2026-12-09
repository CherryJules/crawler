import pytest
from email.message import EmailMessage

from crawler.quellen.postfach import aus_mail


def mail(absender, betreff, html):
    m = EmailMessage()
    m["From"] = absender
    m["Subject"] = betreff
    m["Message-ID"] = "<abc123@portal>"
    m.set_content("Text-Version")
    m.add_alternative(html, subtype="html")
    return m


def test_immoscout_direktlink():
    html = """<table><tr><td>
      <a href="https://www.immobilienscout24.de/expose/151234567?referrer=mail">Helle 3-Zimmer-Wohnung</a>
      <p>Moislinger Allee 5, 23558 Lübeck</p><p>750 € Kaltmiete · 72,5 m² · 3 Zi.</p>
    </td></tr></table>"""
    a = aus_mail(mail("ImmoScout24 <noreply@immobilienscout24.de>", "1 neues Objekt", html))
    assert len(a) == 1
    x = a[0]
    assert x.id == "is24:151234567" and x.quelle == "ImmoScout24"
    assert x.url == "https://www.immobilienscout24.de/expose/151234567"
    assert (x.plz, x.zimmer, x.flaeche, x.kaltmiete) == ("23558", 3, 72.5, 750)
    assert "Helle 3-Zimmer-Wohnung" in x.titel


def test_kleinanzeigen_mehrere_und_tracking_link():
    ziel = "https%3A%2F%2Fwww.kleinanzeigen.de%2Fs-anzeige%2Fschoene-3-zimmer%2F2987654321-203-1234"
    html = f"""<div><a href="https://click.kleinanzeigen.de/r?u={ziel}">Schöne 3 Zimmer</a>
      <span>23562 Lübeck</span><span>900 €</span></div>
      <div><a href="https://www.kleinanzeigen.de/s-anzeige/wg-zimmer/1111111111-199-1234">WG-Zimmer</a>
      <span>350 € · Lübeck</span></div>"""
    a = aus_mail(mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Neue Anzeigen", html))
    assert [x.id for x in a] == ["ka:2987654321", "ka:1111111111"]
    assert a[0].url == "https://www.kleinanzeigen.de/s-anzeige/schoene-3-zimmer/2987654321-203-1234"
    assert a[0].plz == "23562"


def test_preis_warm_wird_gesamtmiete():
    html = """<div><a href="https://www.immowelt.de/expose/2abcd3e">Wohnung</a>
      <p>Warmmiete 1.150 € · 3 Zimmer · 80 m² · Lübeck</p></div>"""
    x = aus_mail(mail("immowelt <service@immowelt.de>", "Neu", html))[0]
    assert x.id == "iw:2abcd3e" and x.gesamtmiete == 1150 and x.kaltmiete is None


def test_wg_gesucht():
    html = """<div><a href="https://www.wg-gesucht.de/wohnungen-in-Luebeck.73.2.1.0.html">Liste</a></div>
      <div><a href="https://www.wg-gesucht.de/wohnungen-in-Luebeck-St-Lorenz-Nord.12345678.html">3-Zi-Whg</a>
      <p>1.000 € · 75 m² · Lübeck</p></div>"""
    a = aus_mail(mail("WG-Gesucht <mail@wg-gesucht.de>", "Neu", html))
    assert [x.id for x in a] == ["wgg:12345678"]


def test_unbekanntes_format_wird_trotzdem_gemeldet():
    html = "<p>Es gibt neue Treffer für Ihre Suche. <a href='https://www.immobilienscout24.de/login'>Ansehen</a></p>"
    a = aus_mail(mail("ImmoScout24 <noreply@immobilienscout24.de>", "3 neue Objekte", html))
    assert len(a) == 1 and a[0].id.startswith("mail:") and a[0].titel == "3 neue Objekte"


def test_fremde_absender_ignoriert():
    html = "<a href='https://www.immobilienscout24.de/expose/1'>x</a>"
    assert aus_mail(mail("Google <no-reply@accounts.google.com>", "Sicherheitswarnung", html)) == []


def test_is24_push_links_und_dedupe():
    html = """<div><a href="https://push.search.is24.de/email/expose/168629678?PID=1&savedSearchId=2">Bild</a>
      <a href="https://push.search.is24.de/email/expose/168629678?PID=1">Helle Wohnung</a>
      <p>1.050 € 77 m² 3 Zi. St. Jürgen, Lübeck</p></div>
      <a href="https://push.search.is24.de/email/Suche/controller/executeSavedSearch/1">Suche</a>
      <p>Deine aktuelle Suche im Überblick: Lübeck, bis 1.000 € Kaltmiete</p>"""
    a = aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "1 Angebot: Mietwohnung in Lübeck", html))
    assert [x.id for x in a] == ["is24:168629678"]
    assert a[0].url == "https://www.immobilienscout24.de/expose/168629678"


def test_unbeschrifteter_preis_wirft_nicht_raus():
    from crawler.filter import endfilter
    html = """<div><a href="https://www.kleinanzeigen.de/s-anzeige/x/123456789-203-1">3 Zimmer</a>
      <p>1.300 € · 80 m² · 3 Zimmer · Lübeck</p></div>"""
    x = aus_mail(mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Neu", html))[0]
    assert x.kaltmiete is None and x.gesamtmiete == 1300 and endfilter(x)


def test_kalt_und_warm_beschriftet():
    html = """<div><a href="https://www.immowelt.de/expose/256Q14GY2JL7">W</a>
      <p>Kaltmiete 1.100 € Warmmiete 1.350 € Kaution 3.300 € Lübeck</p></div>"""
    x = aus_mail(mail("immowelt <service@immowelt.de>", "Neu", html))[0]
    assert x.id == "iw:256Q14GY2JL7" and x.kaltmiete == 1100 and x.gesamtmiete == 1350


def test_immowelt_uuid():
    html = '<div><a href="https://www.immowelt.de/expose/65de0309-bf41-48ce-86fd-6a3441fd0487">W</a> Lübeck</div>'
    x = aus_mail(mail("immowelt <service@immowelt.de>", "Neu", html))[0]
    assert x.id == "iw:65de0309-bf41-48ce-86fd-6a3441fd0487"


def test_wg_gesucht_mit_ziffern_und_sprache():
    html = """<div><a href="https://www.wg-gesucht.de/en/1-zimmer-wohnungen-in-Luebeck-Altstadt.87654321.html">A</a> Lübeck</div>"""
    a = aus_mail(mail("WG-Gesucht <mail@wg-gesucht.de>", "Neu", html))
    assert [x.id for x in a] == ["wgg:87654321"]


def test_plz_nur_luebeck():
    html = """<div><a href="https://www.kleinanzeigen.de/s-anzeige/x/123456789-203-1">W</a>
      <p>Tel. 0451 12345 · 3 Zimmer · Lübeck</p></div>"""
    x = aus_mail(mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Neu", html))[0]
    assert x.plz == "235xx"


def test_fallback_id_gehasht_und_eindeutig():
    m1 = mail("ImmoScout24 <noreply@immobilienscout24.de>", "Neue Angebote", "<p>nichts</p>")
    del m1["Message-ID"]; m1["Date"] = "Mon, 7 Dec 2026 10:00:00 +0000"
    m2 = mail("ImmoScout24 <noreply@immobilienscout24.de>", "Neue Angebote", "<p>nichts</p>")
    del m2["Message-ID"]; m2["Date"] = "Tue, 8 Dec 2026 10:00:00 +0000"
    a, b = aus_mail(m1)[0], aus_mail(m2)[0]
    assert a.id != b.id and a.id.startswith("mail:") and "@" not in a.id


def test_kaputte_mail_blockiert_nichts(monkeypatch):
    from crawler.quellen import postfach
    gut = mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Neu",
               '<div><a href="https://www.kleinanzeigen.de/s-anzeige/x/123456789-203-1">W</a> Lübeck</div>')
    schlecht = mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Kaputt", "<p>x</p>")
    schlecht.get_body = lambda preferencelist: (_ for _ in ()).throw(LookupError("unknown charset"))
    a = postfach.alle_aus_mails([schlecht, gut])
    assert {x.id.split(":")[0] for x in a} == {"mail", "ka"}


@pytest.mark.parametrize("betreff", [
    "Bitte bestätige deine E-Mail-Adresse", "Willkommen bei Immowelt!", "Dein Passwort wurde geändert",
    "Aktiviere dein Konto", "Deine Registrierung bei WG-Gesucht", "Neue Anmeldung in deinem Konto",
])
def test_konto_mails_ohne_angebote_werden_ignoriert(betreff):
    assert aus_mail(mail("WG-Gesucht <mail@wg-gesucht.de>", betreff, "<p>Hallo</p>")) == []


def test_konto_mail_mit_angeboten_zaehlt_trotzdem():
    html = '<div><a href="https://push.search.is24.de/email/expose/168629678">W</a> Lübeck</div>'
    a = aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "Willkommen! Deine Suche wurde gespeichert", html))
    assert [x.id for x in a] == ["is24:168629678"]


def test_nur_luebeck_aus_mails():
    html = """<div><a href="https://push.search.is24.de/email/expose/100000001">A</a><p>1.000 € 70 m² 3 Zi. Mitte, Berlin</p></div>
      <div><a href="https://push.search.is24.de/email/expose/100000002">B</a><p>900 € 75 m² 3 Zi. St. Jürgen, Lübeck</p></div>
      <div><a href="https://push.search.is24.de/email/expose/100000003">C</a><p>800 € 3 Zi. Travemünde</p></div>"""
    a = aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "3 Angebote", html))
    assert [x.id for x in a] == ["is24:100000002", "is24:100000003"]
    assert all(x.plz and x.plz.startswith("235") for x in a)


def test_nur_fremde_orte_keine_ersatzmeldung():
    html = '<div><a href="https://push.search.is24.de/email/expose/100000001">A</a><p>3 Zi. Mitte, Berlin</p></div>'
    assert aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "1 Angebot", html)) == []


def test_is24_unbeschrifteter_preis_ist_kalt():
    from crawler.filter import endfilter
    html = """<div><a href="https://push.search.is24.de/email/expose/100000005">A</a>
      <p>1.050 € 77 m² 3 Zi. St. Jürgen, Lübeck</p></div>
      <div><a href="https://push.search.is24.de/email/expose/100000006">B</a>
      <p>1.400 € 90 m² 4 Zi. Moisling, Lübeck</p></div>"""
    a, b = aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "2 Angebote", html))
    assert (a.kaltmiete, a.gesamtmiete) == (1050, None) and endfilter(a)
    assert b.kaltmiete == 1400 and not endfilter(b)


@pytest.mark.parametrize("betreff", ["Neue Nachricht von Max zu: Fahrrad", "Dein Artikel wurde verkauft",
                                     "Zahlung eingegangen"])
def test_kleinanzeigen_alltagsmails_ignoriert(betreff):
    assert aus_mail(mail("Kleinanzeigen <noreply@kleinanzeigen.de>", betreff, "<p>Hallo</p>")) == []


def test_kleinanzeigen_suchauftrag_ohne_lesbare_links_meldet_trotzdem():
    a = aus_mail(mail("Kleinanzeigen <noreply@kleinanzeigen.de>", "Neu: 2 Treffer für Wohnung Lübeck", "<p>…</p>"))
    assert len(a) == 1 and a[0].id.startswith("mail:")


def test_travemuende_bekommt_eigene_plz():
    html = '<div><a href="https://push.search.is24.de/email/expose/100000009">A</a><p>800 € 3 Zi. Travemünde</p></div>'
    (a,) = aus_mail(mail("ImmoScout24 <myscout@immobilienscout24.de>", "1 Angebot", html))
    assert a.plz == "23570"


@pytest.mark.parametrize("betreff", ["Entspricht deine gespeicherte Suche bisher deinen Erwartungen?",
                                     "Kurze Umfrage: Wie zufrieden bist du?", "Dein Feedback ist gefragt"])
def test_umfrage_mails_sind_keine_wohnung(betreff):
    html = "<p>Bitte bewerte uns. <a href='https://www.immobilienscout24.de/umfrage'>Los</a></p>"
    assert aus_mail(mail("ImmoScout24 <noreply@immobilienscout24.de>", betreff, html)) == []


def test_titel_aus_textlink_statt_betreff():
    html = """<table><tr><td>
      <a href="https://www.immobilienscout24.de/expose/151234567"><img src="x.jpg"></a>
      <a href="https://www.immobilienscout24.de/expose/151234567">Altbau mit Balkon</a>
      <p>23558 Lübeck · 750 € · 72 m² · 3 Zi.</p></td></tr></table>"""
    a = aus_mail(mail("ImmoScout24 <noreply@immobilienscout24.de>", "29 Angebote: Mietwohnung, in Lübeck", html))
    assert a[0].titel == "Altbau mit Balkon"


def test_ohne_textlink_kein_betreff_als_titel():
    html = """<table><tr><td>
      <a href="https://www.immobilienscout24.de/expose/151234567"><img src="x.jpg"></a>
      <p>23558 Lübeck · 750 € · 72 m² · 3 Zi.</p></td></tr></table>"""
    a = aus_mail(mail("ImmoScout24 <noreply@immobilienscout24.de>", "29 Angebote: Mietwohnung, in Lübeck", html))
    assert a[0].titel == ""
