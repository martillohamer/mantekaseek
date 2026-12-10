"""Renderizador offline de transiciones con stems y proteccion de subgraves via FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from mantekaseek.dj import booth as _booth
from mantekaseek.dj import mixer as _mixer
from mantekaseek.dj import set_builder as _set_builder
from mantekaseek.dj.mixer import TrackCandidateDJ

_detect_sub_bass_clash = (
    getattr(_booth, "detect_sub_bass_clash", None)
    or getattr(_set_builder, "detect_sub_bass_clash", None)
    or getattr(_mixer, "detect_sub_bass_clash", None)
)


@dataclass(frozen=True)
class StemTransitionRenderPlan:
    track_a_path: str
    track_b_path: str
    output_path: str
    bpm: float
    transition_bars: int
    transition_seconds: float
    bass_clash_risk: str
    bass_cut_hz: int
    filter_complex: str
    ffmpeg_command: tuple[str, ...]


@dataclass(frozen=True)
class RenderTransitionResult:
    plan: StemTransitionRenderPlan
    executed: bool
    output_exists: bool


def build_stem_transition_plan(
    track_a: TrackCandidateDJ,
    track_b: TrackCandidateDJ,
    track_a_path: str | Path,
    track_b_path: str | Path,
    output_path: str | Path,
    bpm: float = 128.0,
    transition_bars: int = 8,
    ffmpeg_bin: str = "ffmpeg",
) -> StemTransitionRenderPlan:
    """Calcula el plan de DSP y el comando FFmpeg para mezclar dos pistas sin choque de graves."""
    safe_bpm = max(60.0, float(bpm))
    safe_bars = max(2, int(transition_bars))
    bar_sec = 4.0 * (60.0 / safe_bpm)
    trans_sec = round(safe_bars * bar_sec, 3)

    clash = _detect_sub_bass_clash(track_a, track_b) if callable(_detect_sub_bass_clash) else None
    risk = str(getattr(clash, "risk_level", "LOW")).upper()
    bass_cut_hz = 150 if risk in {"HIGH", "CRITICAL"} else 95

    a_str = str(track_a_path)
    b_str = str(track_b_path)
    out_str = str(output_path)

    filter_complex = (
        f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo[a0];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
        f"highpass=f={bass_cut_hz}[b0];"
        f"[a0][b0]acrossfade=d={trans_sec:.3f}:c1=tri:c2=tri[out]"
    )

    cmd = (
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        a_str,
        "-i",
        b_str,
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        out_str,
    )

    return StemTransitionRenderPlan(
        track_a_path=a_str,
        track_b_path=b_str,
        output_path=out_str,
        bpm=safe_bpm,
        transition_bars=safe_bars,
        transition_seconds=trans_sec,
        bass_clash_risk=risk,
        bass_cut_hz=bass_cut_hz,
        filter_complex=filter_complex,
        ffmpeg_command=cmd,
    )


def render_stem_transition(
    plan: StemTransitionRenderPlan,
    execute: bool = False,
) -> RenderTransitionResult:
    """Ejecuta FFmpeg si execute=True o devuelve el plan inspeccionado en modo dry-run."""
    out = Path(plan.output_path)
    if not execute:
        return RenderTransitionResult(plan=plan, executed=False, output_exists=out.exists())

    if not Path(plan.track_a_path).exists():
        raise FileNotFoundError(f"No existe pista A: {plan.track_a_path}")
    if not Path(plan.track_b_path).exists():
        raise FileNotFoundError(f"No existe pista B: {plan.track_b_path}")
    if shutil.which(plan.ffmpeg_command[0]) is None:
        raise RuntimeError(f"Binario FFmpeg no disponible: {plan.ffmpeg_command[0]}")

    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(plan.ffmpeg_command, check=True)
    return RenderTransitionResult(plan=plan, executed=True, output_exists=out.exists())


def format_render_plan(result: RenderTransitionResult) -> str:
    """Formatea el reporte del render offline de transicion para consola."""
    p = result.plan
    mode = "RENDERIZADO REAL" if result.executed else "DRY-RUN (SIMULACION)"
    return "\n".join(
        [
            f"MARTILLOHAMER Studio Mix Renderer [{mode}]",
            f"BPM: {p.bpm:.1f} | Compases: {p.transition_bars} ({p.transition_seconds:.2f}s)",
            f"Riesgo Sub-Bass: {p.bass_clash_risk} -> High-Pass Cut: {p.bass_cut_hz} Hz",
            f"Salida: {p.output_path} (existe={result.output_exists})",
            f"FFmpeg: {' '.join(p.ffmpeg_command)}",
        ]
    )
