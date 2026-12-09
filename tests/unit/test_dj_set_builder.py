import pytest

from mantekaseek.dj.controller import harmonic_compatible
from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import build_auto_set


def test_build_auto_set_harmonic_and_curve_progression() -> None:
    pool = [
        TrackCandidateDJ("1", "Intro Smooth", 122.0, "8A"),
        TrackCandidateDJ("2", "Lift Fifth", 124.0, "9A"),
        TrackCandidateDJ("3", "Peak Drive", 126.0, "9A"),
        TrackCandidateDJ("4", "Clash Key", 125.0, "2B"),
        TrackCandidateDJ("5", "Cool Down", 123.0, "8A"),
    ]
    dj_set = build_auto_set(pool, length=4, start_bpm=122.0, start_camelot="8A", curve="journey")
    assert len(dj_set) == 4
    assert len({t.track_id for t in dj_set}) == 4
    assert dj_set[0].track_id == "1"
    for prev, curr in zip(dj_set, dj_set[1:], strict=False):
        assert harmonic_compatible(prev.camelot, curr.camelot)


def test_build_auto_set_rejects_invalid_curve() -> None:
    pool = [TrackCandidateDJ("1", "Track", 125.0, "8A")]
    with pytest.raises(ValueError, match="Curva energetica"):
        build_auto_set(pool, curve="hyperdrive")
