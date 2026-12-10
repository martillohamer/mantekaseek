"""Dashboard / HUD interactivo de cabina en vivo para MARTILLOHAMER."""

from __future__ import annotations

import time
from dataclasses import dataclass

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import plan_narrative_arc


@dataclass(frozen=True)
class LiveBoothSnapshot:
    deck_a: TrackCandidateDJ
    deck_b: TrackCandidateDJ
    bpm: float
    current_phase: str
    target_energy: int
    sub_bass_status: str
    harmonic_tip: str


def build_live_booth_snapshot(
    deck_a: TrackCandidateDJ,
    deck_b: TrackCandidateDJ,
    bpm: float = 128.0,
    slot: int = 1,
) -> LiveBoothSnapshot:
    """Construye una fotografia completa del estado de cabina en tiempo real."""
    arc = plan_narrative_arc(4)
    idx = max(0, min(len(arc) - 1, slot - 1))
    seg = arc[idx]
    phase = str(getattr(seg, "phase", "PEAK"))
    energy = int(getattr(seg, "target_energy", 80))

    same_key = str(deck_a.camelot).strip().upper() == str(deck_b.camelot).strip().upper()
    bpm_diff = abs(float(deck_a.bpm) - float(deck_b.bpm))
    if same_key and bpm_diff <= 2.0:
        bass_status = "ALERTA SUB-BASS (HPF >= 140Hz en Deck B)"
    else:
        bass_status = "LIMPIO (HPF suave 90Hz en Deck B)"

    harmonic_tip = (
        f"Deck A ({deck_a.camelot} @ {deck_a.bpm:.1f}) -> "
        f"Deck B ({deck_b.camelot} @ {deck_b.bpm:.1f}) "
        f"| Dif BPM: {bpm_diff:.1f}"
    )

    return LiveBoothSnapshot(
        deck_a=deck_a,
        deck_b=deck_b,
        bpm=float(bpm),
        current_phase=phase,
        target_energy=energy,
        sub_bass_status=bass_status,
        harmonic_tip=harmonic_tip,
    )


def format_live_booth_dashboard(snap: LiveBoothSnapshot) -> str:
    """Renderiza un tablero visual de cabina listo para terminal."""
    bar_filled = max(1, min(10, snap.target_energy // 10))
    energy_bar = "#" * bar_filled + "-" * (10 - bar_filled)
    border = "=" * 62
    return "\n".join(
        [
            border,
            f"  MARTILLOHAMER LIVE BOOTH HUD  |  BPM: {snap.bpm:.1f}"
            f"  |  FASE: {snap.current_phase}",
            f"  ENERGIA OBJETIVO: [{energy_bar}] {snap.target_energy}%",
            border,
            f"  DECK A (LIVE): {snap.deck_a.title} "
            f"[{snap.deck_a.camelot} | {snap.deck_a.bpm:.1f} BPM]",
            f"  DECK B (NEXT): {snap.deck_b.title} "
            f"[{snap.deck_b.camelot} | {snap.deck_b.bpm:.1f} BPM]",
            f"  SUB-BASS GUARD : {snap.sub_bass_status}",
            f"  CRATE / ARMONIA: {snap.harmonic_tip}",
            border,
        ]
    )


def run_live_booth_loop(
    snap: LiveBoothSnapshot,
    iterations: int = 1,
    interval_sec: float = 0.0,
) -> list[str]:
    """Ejecuta N ciclos de refresco del HUD (util para pruebas y modo --watch)."""
    frames: list[str] = []
    cycles = max(1, int(iterations))
    for i in range(cycles):
        frames.append(format_live_booth_dashboard(snap))
        if i < cycles - 1 and interval_sec > 0:
            time.sleep(interval_sec)
    return frames
