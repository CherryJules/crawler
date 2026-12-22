from datetime import datetime as _dt, timezone as _tz
_JETZT = _dt.now(_tz.utc).isoformat(timespec="seconds")
from datetime import datetime, timezone

from crawler.state import Zustand
from crawler.wochenbericht import bericht, faellig


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def test_faellig_sonntagabend_einmal():
    assert faellig(utc(2026, 12, 13, 17, 5), "")              # Sonntag 17:05 UTC
    assert not faellig(utc(2026, 12, 13, 17, 35), "2026-12-13")  # schon gemeldet
    assert not faellig(utc(2026, 12, 13, 16, 55), "")          # zu früh
    assert not faellig(utc(2026, 12, 14, 17, 5), "")           # Montag


def test_faellig_holt_verpassten_sonntag_nicht_nach():
    assert not faellig(utc(2026, 12, 14, 9, 0), "2026-12-06")


def test_bericht_alles_gut():
    z = Zustand(set(), {"TRAVE": 0}, set(), "", False, treffer_zeiten=[_JETZT] * 0)
    t = bericht(z, ["TRAVE", "VBL"])
    assert "läuft" in t and "0 neue passende Wohnungen" in t and "TRAVE ✅" in t and "VBL ✅" in t


def test_bericht_mit_treffer_und_fehler():
    z = Zustand(set(), {"VBL": 12}, {"VBL"}, "", False, treffer_zeiten=[_JETZT] * 1)
    t = bericht(z, ["TRAVE", "VBL"])
    assert "1 neue passende Wohnung" in t and "Wohnungen" not in t.split("\n")[1]
    assert "VBL ⚠️" in t


def test_einzelner_fehler_noch_kein_warnzeichen():
    z = Zustand(set(), {"VBL": 1}, set(), "", False)
    assert "VBL ✅" in bericht(z, ["VBL"])


def test_bericht_listet_anfragen_der_woche():
    z = Zustand(set(), {}, set(), "", False, treffer_zeiten=[_JETZT] * 2)
    m = {"a:1": {"aktion": "angefragt", "titel": "3 Zimmer Moisling", "url": "https://a", "wer": "Julia",
                 "zeit": "2026-12-10T10:00:00Z"},
         "b:1": {"aktion": "besichtigung", "titel": "Altbau St. Jürgen", "url": "https://b", "wer": "Sophie",
                 "zeit": "2026-12-11T10:00:00Z"},
         "c:1": {"aktion": "angefragt", "titel": "Alt", "url": "https://c", "wer": "Julia",
                 "zeit": "2026-11-01T10:00:00Z"},
         "d:1": {"aktion": "passt_nicht", "titel": "Nein", "url": "https://d", "wer": "Julia",
                 "zeit": "2026-12-10T10:00:00Z"}}
    t = bericht(z, ["TRAVE"], m, utc(2026, 12, 13, 17, 5))
    assert "✅ 3 Zimmer Moisling (Julia)\nhttps://a" in t
    assert "📅 Altbau St. Jürgen (Sophie)\nhttps://b" in t
    assert "https://c" not in t and "https://d" not in t


def test_bericht_ohne_anfragen_unveraendert():
    z = Zustand(set(), {}, set(), "", False, treffer_zeiten=[_JETZT] * 0)
    assert bericht(z, ["TRAVE"], {}, utc(2026, 12, 13, 17, 5)) == bericht(z, ["TRAVE"])
