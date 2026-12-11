"""Pruebas unitarias para timeline multipista, exportacion por lotes y perfiles de cabina."""

import xml.etree.ElementTree as ET
from pathlib import Path

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.studio.multitrack import (
    MultitrackStemTimeline,
    build_preview_slice_plan,
    export_set_bundle,
    get_booth_profile,
    list_booth_profiles,
)


def test_multitrack_timeline_edit_repeat_and_preview() -> None:
    tracks = [
        TrackCandidateDJ("t1", "Intro Groove", 126.0, "8A"),
        TrackCandidateDJ("t2", "Peak Vocal", 128.0, "9A"),
    ]
    tl = MultitrackStemTimeline.from_tracks("Set Oviedo", tracks, bpm=127.0, segment_sec=16.0)
    assert len(tl.clips) == 8

    updated = tl.update_clip("t1_drums", repeat=2, crossfade_sec=4.0, eq_low_db=-3.0)
    assert updated.repeat == 2
    assert updated.total_duration_sec == 32.0
    assert updated.eq_low_db == -3.0

    preview = build_preview_slice_plan(tl, start_sec=14.0, window_sec=4.0, layer_filter="drums")
    assert "t1_drums" in preview.matching_clip_ids
    assert "t2_drums" in preview.matching_clip_ids


def test_booth_profiles_and_multiformat_bundle_export(tmp_path: Path) -> None:
    profiles = list_booth_profiles()
    assert len(profiles) >= 3
    club = get_booth_profile("martillohamer-club")
    assert club.target_lufs == -9.5

    tracks = [
        TrackCandidateDJ("t1", "Track One", 126.0, "8A"),
        TrackCandidateDJ("t2", "Track Two", 128.0, "9A"),
    ]
    tl = MultitrackStemTimeline.from_tracks("Martillohamer Live", tracks, bpm=127.0)
    exported = export_set_bundle(tl, tracks, tmp_path, profile=club)

    assert set(exported.keys()) == {"wav", "mp3", "m3u8", "json", "xml"}
    for file_path in exported.values():
        assert file_path.exists()
        assert file_path.stat().st_size > 0

    xml_root = ET.parse(exported["xml"]).getroot()
    assert xml_root.tag == "DJ_PLAYLISTS"
    assert len(xml_root.findall("./COLLECTION/TRACK")) == 2
