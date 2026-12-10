"""Pruebas unitarias para el renderizador offline de transiciones con FFmpeg."""

import shutil
import subprocess
from pathlib import Path

import pytest

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.studio.mix_renderer import (
    build_stem_transition_plan,
    format_render_plan,
    render_stem_transition,
)


def test_build_stem_transition_plan_sub_bass_cut() -> None:
    ta = TrackCandidateDJ("a", "Kick Heavy", 128.0, "8A")
    tb = TrackCandidateDJ("b", "Sub Heavy", 128.0, "8A")
    plan = build_stem_transition_plan(
        ta, tb, "a.wav", "b.wav", "out.wav", bpm=120.0, transition_bars=4
    )
    # 4 compases a 120 BPM = 8.0 segundos exactos
    assert plan.transition_seconds == 8.0
    assert plan.bass_cut_hz >= 95
    assert f"highpass=f={plan.bass_cut_hz}" in plan.filter_complex
    assert "acrossfade=d=8.000" in plan.filter_complex


def test_render_stem_transition_dry_run_and_real_ffmpeg(tmp_path: Path) -> None:
    ta = TrackCandidateDJ("a", "Deck A", 128.0, "8A")
    tb = TrackCandidateDJ("b", "Deck B", 128.0, "9A")
    wav_a = tmp_path / "a.wav"
    wav_b = tmp_path / "b.wav"
    out_wav = tmp_path / "mix.wav"

    plan = build_stem_transition_plan(ta, tb, wav_a, wav_b, out_wav, bpm=128.0, transition_bars=2)
    dry = render_stem_transition(plan, execute=False)
    assert not dry.executed
    assert "DRY-RUN" in format_render_plan(dry)

    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg no instalado en el entorno")

    # Generamos dos tonos WAV limpios de 5s con FFmpeg y ejecutamos el render real
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:duration=5",
            str(wav_a),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=5",
            str(wav_b),
        ],
        check=True,
    )
    real = render_stem_transition(plan, execute=True)
    assert real.executed
    assert real.output_exists
    assert out_wav.stat().st_size > 1000
