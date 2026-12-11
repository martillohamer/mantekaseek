"""Pruebas unitarias para mashup_engine (stems, energia/fraseo y loops)."""

from mantekaseek.dj.mashup_engine import (
    StemProfile,
    evaluate_stem_mashup,
    simulate_energy_and_phrasing,
    suggest_rhythmic_loops,
)
from mantekaseek.dj.mixer import TrackCandidateDJ


def test_evaluate_stem_mashup_recipes_and_clashes() -> None:
    t_vocal = TrackCandidateDJ("v1", "Vocal Anthem", 126.0, "8A")
    t_inst = TrackCandidateDJ("i1", "Percussive Dub", 126.0, "8A")
    suggestion = evaluate_stem_mashup(
        t_vocal,
        t_inst,
        StemProfile(vocals=0.85, drums=0.5, bass=0.4, other=0.3),
        StemProfile(vocals=0.1, drums=0.85, bass=0.5, other=0.4),
    )
    assert suggestion.recipe == "acapella + instrumental"
    assert suggestion.clash_score == 0

    t_bass_a = TrackCandidateDJ("b1", "Sub Heavy A", 128.0, "8A")
    t_bass_b = TrackCandidateDJ("b2", "Sub Heavy B", 128.0, "8A")
    bass_clash = evaluate_stem_mashup(
        t_bass_a,
        t_bass_b,
        StemProfile(vocals=0.2, drums=0.6, bass=0.9, other=0.4),
        StemProfile(vocals=0.2, drums=0.6, bass=0.85, other=0.4),
    )
    assert bass_clash.recipe == "bass swap"
    assert "bass" in bass_clash.clashing_stems
    assert bass_clash.clash_score >= 30


def test_simulate_energy_and_phrasing_alerts() -> None:
    tracks = [
        TrackCandidateDJ("1", "Warm Intro", 112.0, "8A"),
        TrackCandidateDJ("2", "Peak Blaster", 158.0, "9A"),
    ]
    points = simulate_energy_and_phrasing(tracks, spike_threshold=10.0)
    assert len(points) == 2
    assert points[0].cumulative_energy == points[0].energy_level
    assert points[1].cumulative_energy > points[0].cumulative_energy
    assert points[1].phrase_bars == 32
    assert points[1].alert is not None
    assert "subida rapida" in points[1].alert


def test_suggest_rhythmic_loops_for_wide_bpm_gap() -> None:
    tracks = [
        TrackCandidateDJ("1", "Track 120", 120.0, "8A"),
        TrackCandidateDJ("2", "Track 129", 129.0, "8A"),
    ]
    loops = suggest_rhythmic_loops(tracks, min_bpm_gap=3.0)
    assert len(loops) == 1
    assert loops[0].bpm_gap == 9.0
    assert loops[0].loop_beats == 0.5
    assert loops[0].beat_ms == 465.12
    assert loops[0].loop_duration_ms == 232.56
