"""Pruebas unitarias para el dashboard / HUD en vivo de cabina."""

from mantekaseek.dj.live_hud import (
    build_live_booth_snapshot,
    format_live_booth_dashboard,
    run_live_booth_loop,
)
from mantekaseek.dj.mixer import TrackCandidateDJ


def test_build_and_format_live_booth_dashboard() -> None:
    ta = TrackCandidateDJ("1", "Track One", 128.0, "8A")
    tb = TrackCandidateDJ("2", "Track Two", 128.0, "8A")
    snap = build_live_booth_snapshot(ta, tb, bpm=128.0, slot=2)
    rendered = format_live_booth_dashboard(snap)
    assert "MARTILLOHAMER LIVE BOOTH HUD" in rendered
    assert "ALERTA SUB-BASS" in rendered
    assert "Track One" in rendered
    assert "Track Two" in rendered


def test_run_live_booth_loop_cycles() -> None:
    ta = TrackCandidateDJ("1", "A", 126.0, "7A")
    tb = TrackCandidateDJ("2", "B", 127.0, "8A")
    snap = build_live_booth_snapshot(ta, tb, bpm=126.5, slot=1)
    frames = run_live_booth_loop(snap, iterations=3, interval_sec=0.0)
    assert len(frames) == 3
    assert "LIMPIO" in frames[0]
