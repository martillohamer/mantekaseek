"""Pruebas unitarias para el exportador Rekordbox XML y Engine DJ."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from mantekaseek.dj.exporter import (
    build_engine_dj_manifest,
    build_rekordbox_xml,
    compute_phrase_cues,
    export_set_package,
)
from mantekaseek.dj.mixer import TrackCandidateDJ


def test_compute_phrase_cues_at_120_bpm() -> None:
    cues = compute_phrase_cues(120.0)
    assert len(cues) == 4
    # A 120 BPM, 1 compas = 2.0s -> 16 compases = 32.0s, 48 compases = 96.0s
    assert cues[0].seconds == 0.0
    assert cues[1].seconds == 32.0
    assert cues[2].seconds == 96.0
    assert cues[3].slot == -1


def test_build_rekordbox_xml_escapes_and_structures_nodes() -> None:
    tracks = [
        TrackCandidateDJ("t1", "Acid & Bass <VIP>", 128.0, "8A"),
        TrackCandidateDJ("t2", "Night Train", 130.0, "9A"),
    ]
    xml_text = build_rekordbox_xml(tracks, playlist_name="Oviedo Booth")
    root = ET.fromstring(xml_text)
    assert root.tag == "DJ_PLAYLISTS"
    collection = root.find("COLLECTION")
    assert collection is not None
    assert collection.attrib["Entries"] == "2"
    first_track = collection.find("TRACK")
    assert first_track is not None
    assert first_track.attrib["Name"] == "Acid & Bass <VIP>"
    assert first_track.attrib["Tonality"] == "8A"
    marks = first_track.findall("POSITION_MARK")
    assert len(marks) == 4


def test_export_set_package_both_formats(tmp_path: Path) -> None:
    tracks = [TrackCandidateDJ("t1", "Opener", 126.0, "7A")]
    out = tmp_path / "set_out.xml"
    summary = export_set_package(tracks, out, fmt="both", playlist_name="Test Set")
    assert summary.xml_path is not None
    assert summary.engine_path is not None
    assert Path(summary.xml_path).exists()
    assert Path(summary.engine_path).exists()

    manifest = build_engine_dj_manifest(tracks, playlist_name="Test Set")
    assert manifest["track_count"] == 1

    with pytest.raises(ValueError):
        export_set_package(tracks, out, fmt="invalid")
