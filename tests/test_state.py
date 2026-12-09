from datetime import date

import pytest

from crawler.state import Zustand, ZustandKaputt, laden, speichern


def test_fehlt(tmp_path):
    z = laden(tmp_path / "state.json")
    assert z.erster_lauf and z.gesehen == set() and z.fehler == {} and z.gewarnt == set()


def test_kaputt(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{nicht json", encoding="utf-8")
    with pytest.raises(ZustandKaputt):
        laden(p)


def test_rundreise(tmp_path):
    p = tmp_path / "state.json"
    z = Zustand(gesehen={"a:1", "b:2"}, fehler={"TRAVE": 1}, gewarnt={"VBL"}, zuletzt_aktiv="", erster_lauf=True)
    speichern(z, p, date(2026, 12, 8))
    neu = laden(p)
    assert neu.gesehen == {"a:1", "b:2"} and neu.fehler == {"TRAVE": 1} and neu.gewarnt == {"VBL"}
    assert neu.zuletzt_aktiv == "2026-12-08" and not neu.erster_lauf


def test_zuletzt_aktiv_taeglich(tmp_path):
    p = tmp_path / "state.json"
    z = Zustand(gesehen={"a:1"}, fehler={}, gewarnt=set(), zuletzt_aktiv="", erster_lauf=False)
    speichern(z, p, date(2026, 12, 8))
    erster = p.read_bytes()
    speichern(laden(p), p, date(2026, 12, 8))
    assert p.read_bytes() == erster
    speichern(laden(p), p, date(2026, 12, 9))
    assert p.read_bytes() != erster


def test_neue_felder_rundreise(tmp_path):
    p = tmp_path / "state.json"
    z = Zustand({"a"}, {}, set(), "", False, treffer_woche=2, letzte_wochenmeldung="2026-12-06")
    speichern(z, p, date(2026, 12, 8))
    neu = laden(p)
    assert neu.treffer_woche == 2 and neu.letzte_wochenmeldung == "2026-12-06"


def test_alte_datei_ohne_neue_felder(tmp_path):
    p = tmp_path / "state.json"
    p.write_text('{"gesehen": ["a"], "fehler": {}, "gewarnt": [], "zuletzt_aktiv": "2026-12-08"}', encoding="utf-8")
    neu = laden(p)
    assert neu.treffer_woche == 0 and neu.letzte_wochenmeldung == ""


def test_adressen_rundreise(tmp_path):
    p = tmp_path / "state.json"
    z = Zustand({"a"}, {}, set(), "", False, adressen={"moislingerallee12|72": "q:1"})
    speichern(z, p, date(2026, 12, 8))
    assert laden(p).adressen == {"moislingerallee12|72": "q:1"}


def test_pause_rundreise(tmp_path):
    p = tmp_path / "state.json"
    z = Zustand({"a"}, {}, set(), "", False, pausiert=True, telegram_offset=42)
    speichern(z, p, date(2026, 12, 9))
    neu = laden(p)
    assert neu.pausiert and neu.telegram_offset == 42
