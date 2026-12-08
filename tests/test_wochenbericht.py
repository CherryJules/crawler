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
    z = Zustand(set(), {"TRAVE": 0}, set(), "", False, treffer_woche=0)
    t = bericht(z, ["TRAVE", "VBL"])
    assert "läuft" in t and "0 neue passende Wohnungen" in t and "TRAVE ✅" in t and "VBL ✅" in t


def test_bericht_mit_treffer_und_fehler():
    z = Zustand(set(), {"VBL": 3}, {"VBL"}, "", False, treffer_woche=1)
    t = bericht(z, ["TRAVE", "VBL"])
    assert "1 neue passende Wohnung" in t and "Wohnungen" not in t.split("\n")[1]
    assert "VBL ⚠️" in t


def test_einzelner_fehler_noch_kein_warnzeichen():
    z = Zustand(set(), {"VBL": 1}, set(), "", False)
    assert "VBL ✅" in bericht(z, ["VBL"])
