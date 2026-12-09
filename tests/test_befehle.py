from datetime import datetime as _dt, timezone as _tz
_JETZT = _dt.now(_tz.utc).isoformat(timespec="seconds")
from crawler.befehle import verarbeiten
from crawler.state import Zustand


def z():
    return Zustand(set(), {}, set(), "", False, treffer_zeiten=[_JETZT] * 4)


def upd(uid, text, chat=111):
    return {"update_id": uid, "message": {"chat": {"id": chat}, "text": text}}


def test_pause_und_weiter():
    zu = z()
    antworten = verarbeiten(zu, [upd(5, "/pause")], "111", ["A", "B"])
    assert zu.pausiert and zu.telegram_offset == 5 and "pausiert" in antworten[0].lower()
    antworten = verarbeiten(zu, [upd(6, "/weiter")], "111", ["A", "B"])
    assert not zu.pausiert and zu.telegram_offset == 6 and "weiter" in antworten[0].lower()


def test_status():
    zu = z()
    (antwort,) = verarbeiten(zu, [upd(1, "/status")], "111", ["A", "B"])
    assert "aktiv" in antwort and "4" in antwort and "A ✅" in antwort
    zu.pausiert = True
    (antwort,) = verarbeiten(zu, [upd(2, "/status")], "111", ["A"])
    assert "pausiert" in antwort


def test_fremder_chat_wird_ignoriert():
    zu = z()
    assert verarbeiten(zu, [upd(9, "/pause", chat=999)], "111", []) == []
    assert not zu.pausiert and zu.telegram_offset == 9


def test_unbekannter_text_bekommt_hilfe():
    zu = z()
    (antwort,) = verarbeiten(zu, [upd(3, "Hallo")], "111", [])
    assert "/pause" in antwort and "/weiter" in antwort and "/status" in antwort


def test_befehl_mit_botnamen_und_grossschreibung():
    zu = z()
    verarbeiten(zu, [upd(3, "/Pause@meinbot")], "111", [])
    assert zu.pausiert


def test_updates_ohne_nachricht():
    zu = z()
    assert verarbeiten(zu, [{"update_id": 7, "edited_message": {}}], "111", []) == []
    assert zu.telegram_offset == 7


def test_alle_setzt_merker():
    zu = z()
    (antwort,) = verarbeiten(zu, [upd(4, "/alle")], "111", [])
    assert zu.alle_schicken and "alle" in antwort.lower()


def test_aktualisieren():
    zu = z()
    (antwort,) = verarbeiten(zu, [upd(4, "/aktualisieren")], "111", [])
    assert not zu.alle_schicken and "such" in antwort.lower()


def test_aktualisieren_im_pausemodus_sagt_bescheid():
    zu = z()
    zu.pausiert = True
    (antwort,) = verarbeiten(zu, [upd(4, "/aktualisieren")], "111", [])
    assert "pausiert" in antwort.lower()


def test_hilfe_nennt_neue_befehle():
    (antwort,) = verarbeiten(z(), [upd(3, "hä?")], "111", [])
    assert "/aktualisieren" in antwort and "/alle" in antwort


def test_abschluss_meldung():
    from crawler.befehle import abschluss
    assert abschluss("/aktualisieren", 0) == "✅ Suche fertig: keine neuen passenden Wohnungen."
    assert abschluss("/aktualisieren", 1) == "✅ Suche fertig: 1 neue passende Wohnung."
    assert abschluss("/alle", 3) == "✅ Fertig: 3 passende Wohnungen geschickt."
    assert abschluss("/alle", 0) == "✅ Fertig: gerade keine passenden Wohnungen online."
    assert abschluss("/status", 2) is None


def test_befehl_vom_pfoertner():
    from crawler.befehle import pfoertner_befehl
    zu = z()
    assert pfoertner_befehl(zu, "/alle", "111", []) == [] and zu.alle_schicken
    assert pfoertner_befehl(zu, "/status", "111", ["A"])[0].startswith("Crawler:")
    zu.pausiert = True
    assert "pausiert" in pfoertner_befehl(zu, "/aktualisieren", "111", [])[0].lower()
    assert zu.telegram_offset == 0
