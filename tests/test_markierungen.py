import json

import pytest

from crawler.markierungen import ausgeblendet, laden, speichern


def test_letzte_markierung_gewinnt(tmp_path):
    speichern(tmp_path, "angefragt", "is24:1", "Wohnung A", "https://a", "Julia", "2026-12-09T10:00:00Z")
    speichern(tmp_path, "besichtigung", "is24:1", "Wohnung A", "https://a", "Sophie", "2026-12-09T11:00:00Z")
    m = laden(tmp_path)
    assert m["is24:1"]["aktion"] == "besichtigung" and m["is24:1"]["wer"] == "Sophie"


def test_reihenfolge_nach_zeit_nicht_nach_ankunft(tmp_path):
    speichern(tmp_path, "zurueck", "is24:1", "", "", "Julia", "2026-12-09T11:00:00Z")
    speichern(tmp_path, "angefragt", "is24:1", "A", "https://a", "Julia", "2026-12-09T10:00:00Z")
    assert "is24:1" not in laden(tmp_path)


def test_zurueck_entfernt(tmp_path):
    speichern(tmp_path, "passt_nicht", "sh:9", "B", "https://b", "Julia", "2026-12-09T10:00:00Z")
    assert ausgeblendet(laden(tmp_path)) == {"sh:9"}
    speichern(tmp_path, "zurueck", "sh:9", "B", "https://b", "Julia", "2026-12-09T10:05:00Z")
    assert laden(tmp_path) == {} and ausgeblendet(laden(tmp_path)) == set()


def test_leerer_oder_fehlender_ordner(tmp_path):
    assert laden(tmp_path / "gibtsnicht") == {}


def test_jede_markierung_eigene_datei(tmp_path):
    speichern(tmp_path, "angefragt", "mail:abc", "A", "https://a", "J", "2026-12-09T10:00:00Z")
    speichern(tmp_path, "angefragt", "mail:abc", "A", "https://a", "J", "2026-12-09T10:00:01Z")
    dateien = list(tmp_path.glob("*.json"))
    assert len(dateien) == 2 and all(":" not in d.name for d in dateien)
    assert json.loads(dateien[0].read_text(encoding="utf-8"))["id"] == "mail:abc"


@pytest.mark.parametrize("aktion, id, url, zeit", [
    ("loeschen", "is24:1", "https://a", "2026-12-09T10:00:00Z"),
    ("angefragt", "../../etc", "https://a", "2026-12-09T10:00:00Z"),
    ("angefragt", "is24:1", "javascript:x", "2026-12-09T10:00:00Z"),
    ("angefragt", "is24:1", "https://a", "gestern"),
])
def test_ungueltiges_wird_abgelehnt(tmp_path, aktion, id, url, zeit):
    with pytest.raises(ValueError):
        speichern(tmp_path, aktion, id, "T", url, "J", zeit)
    assert list(tmp_path.glob("*")) == []


def test_lange_titel_werden_gekuerzt(tmp_path):
    speichern(tmp_path, "angefragt", "q:1", "x" * 500, "https://a", "y" * 100, "2026-12-09T10:00:00Z")
    m = laden(tmp_path)["q:1"]
    assert len(m["titel"]) <= 200 and len(m["wer"]) <= 40
