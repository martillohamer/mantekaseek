"""Motor inteligente de transiciones, mashups por stems, fraseo y loops."""

from __future__ import annotations

from dataclasses import dataclass

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import (
    _describe_camelot_relation,
    _effective_bpm_delta,
    _parse_camelot,
)


@dataclass(frozen=True)
class StemProfile:
    """Densidad estimada por capa (0.0 a 1.0) para evaluar mashups."""

    vocals: float = 0.0
    drums: float = 0.5
    bass: float = 0.5
    other: float = 0.5

    def normalized(self) -> StemProfile:
        return StemProfile(
            vocals=max(0.0, min(1.0, float(self.vocals))),
            drums=max(0.0, min(1.0, float(self.drums))),
            bass=max(0.0, min(1.0, float(self.bass))),
            other=max(0.0, min(1.0, float(self.other))),
        )


@dataclass(frozen=True)
class MashupSuggestion:
    """Diagnostico de choque de stems y receta recomendada entre dos pistas."""

    from_track_id: str
    to_track_id: str
    clash_score: int
    clashing_stems: tuple[str, ...]
    recipe: str
    notes: str


@dataclass(frozen=True)
class EnergyPhrasePoint:
    """Punto de telemetria energetica y de fraseo dentro del set."""

    index: int
    track_id: str
    title: str
    bpm: float
    camelot: str
    energy_level: float
    cumulative_energy: float
    phrase_bars: int
    alert: str | None = None


@dataclass(frozen=True)
class RhythmicLoopPlan:
    """Sugerencia de loop y corte ritmico para transiciones amplias."""

    from_track_id: str
    to_track_id: str
    bpm_gap: float
    beat_ms: float
    loop_beats: float
    loop_duration_ms: float
    entry_beat: int
    exit_beat: int
    cut_mode: str


def evaluate_stem_mashup(
    from_track: TrackCandidateDJ,
    to_track: TrackCandidateDJ,
    from_stems: StemProfile | None = None,
    to_stems: StemProfile | None = None,
) -> MashupSuggestion:
    """Detecta choques entre capas de stems y propone una receta de mashup."""
    a = (from_stems or StemProfile()).normalized()
    b = (to_stems or StemProfile()).normalized()

    clashes: list[str] = []
    penalty = 0

    if a.vocals >= 0.65 and (b.vocals >= 0.55 or b.other >= 0.75):
        clashes.append("vocals")
        penalty += 35

    if a.bass >= 0.7 and b.bass >= 0.7:
        clashes.append("bass")
        penalty += 30

    if a.drums >= 0.75 and b.drums >= 0.75:
        clashes.append("drums")
        penalty += 20

    if a.other >= 0.75 and b.other >= 0.75:
        clashes.append("other")
        penalty += 15

    _, harmonic_ok = _describe_camelot_relation(from_track.camelot, to_track.camelot)
    if not harmonic_ok:
        penalty += 15

    clash_score = min(100, penalty)

    if a.vocals >= 0.65 and b.drums >= 0.6 and b.vocals < 0.45:
        recipe = "acapella + instrumental"
        notes = (
            f"Usar vocales de {from_track.track_id} ({a.vocals:.0%}) "
            f"sobre base instrumental de {to_track.track_id} reduciendo medios en B."
        )
    elif "bass" in clashes:
        recipe = "bass swap"
        notes = (
            f"Intercambiar subgrave en frase limpia entre {from_track.track_id} "
            f"y {to_track.track_id} para evitar acumulacion de graves."
        )
    elif "drums" in clashes or abs(to_track.bpm - from_track.bpm) >= 4.0:
        recipe = "drum loop"
        notes = (
            f"Aislar loop de percusión de {to_track.track_id} como puente rítmico "
            f"antes de soltar el cuerpo completo."
        )
    else:
        recipe = "mezcla limpia"
        notes = (
            f"Capas complementarias entre {from_track.track_id} y {to_track.track_id}; "
            f"mezcla directa con ecualización progresiva."
        )

    return MashupSuggestion(
        from_track_id=from_track.track_id,
        to_track_id=to_track.track_id,
        clash_score=clash_score,
        clashing_stems=tuple(clashes),
        recipe=recipe,
        notes=notes,
    )


def simulate_energy_and_phrasing(
    tracks: list[TrackCandidateDJ],
    *,
    base_energy: float = 65.0,
    drop_threshold: float = -12.0,
    spike_threshold: float = 14.0,
) -> list[EnergyPhrasePoint]:
    """Calcula curva de energia acumulada, compases de frase y alertas de salto."""
    if not tracks:
        return []

    points: list[EnergyPhrasePoint] = []
    cumulative = 0.0
    prev_energy: float | None = None
    prev_track: TrackCandidateDJ | None = None

    for idx, track in enumerate(tracks, start=1):
        parsed = _parse_camelot(track.camelot)
        modal_bonus = 4.0 if (parsed is not None and parsed[1] == "B") else 0.0
        bpm_factor = max(0.0, (track.bpm - 110.0) * 0.35)
        energy = round(max(10.0, min(100.0, base_energy + modal_bonus + bpm_factor)), 1)

        alert: str | None = None
        phrase_bars = 16
        if prev_track is not None and prev_energy is not None:
            eff_delta, _ = _effective_bpm_delta(prev_track.bpm, track.bpm)
            _, is_compat = _describe_camelot_relation(prev_track.camelot, track.camelot)
            if not is_compat:
                phrase_bars = 8
            elif abs(eff_delta) >= 4.0:
                phrase_bars = 32

            step_diff = round(energy - prev_energy, 1)
            if step_diff <= drop_threshold:
                alert = f"caida brusca de energia ({step_diff:+.1f} pts)"
            elif step_diff >= spike_threshold:
                alert = f"subida rapida de energia ({step_diff:+.1f} pts)"

        cumulative = round(cumulative + energy, 1)
        points.append(
            EnergyPhrasePoint(
                index=idx,
                track_id=track.track_id,
                title=track.title,
                bpm=float(track.bpm),
                camelot=track.camelot.strip().upper(),
                energy_level=energy,
                cumulative_energy=cumulative,
                phrase_bars=phrase_bars,
                alert=alert,
            )
        )
        prev_energy = energy
        prev_track = track

    return points


def suggest_rhythmic_loops(
    tracks: list[TrackCandidateDJ],
    *,
    min_bpm_gap: float = 3.0,
) -> list[RhythmicLoopPlan]:
    """Sugiere loops cortos (1/2, 1, 2, 4 beats) y cortes ritmicos cuando hay salto amplio."""
    if len(tracks) < 2:
        return []

    plans: list[RhythmicLoopPlan] = []
    for prev, curr in zip(tracks, tracks[1:], strict=False):
        eff_delta, tempo_mode = _effective_bpm_delta(prev.bpm, curr.bpm)
        gap = round(abs(eff_delta if tempo_mode is None else curr.bpm - prev.bpm), 2)
        if tempo_mode is None and gap < min_bpm_gap:
            continue

        ref_bpm = curr.bpm if curr.bpm > 0 else 128.0
        beat_ms = round(60000.0 / ref_bpm, 2)
        if gap >= 8.0:
            loop_beats = 0.5
            cut_mode = "corte-ritmico-medio-tiempo"
        elif gap >= 5.0:
            loop_beats = 1.0
            cut_mode = "loop-1-beat-filter"
        elif gap >= 3.0:
            loop_beats = 2.0
            cut_mode = "loop-2-beats-phrase"
        else:
            loop_beats = 4.0
            cut_mode = "loop-4-beats-2to1"

        loop_duration_ms = round(beat_ms * loop_beats, 2)
        plans.append(
            RhythmicLoopPlan(
                from_track_id=prev.track_id,
                to_track_id=curr.track_id,
                bpm_gap=gap,
                beat_ms=beat_ms,
                loop_beats=loop_beats,
                loop_duration_ms=loop_duration_ms,
                entry_beat=1,
                exit_beat=max(1, int(round(16 - loop_beats))),
                cut_mode=cut_mode,
            )
        )

    return plans
