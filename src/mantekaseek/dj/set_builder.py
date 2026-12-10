from dataclasses import dataclass

from mantekaseek.dj.controller import harmonic_compatible
from mantekaseek.dj.mixer import TrackCandidateDJ

SUPPORTED_CURVES = ("warm-up", "peak", "cooldown", "journey")


@dataclass(frozen=True)
class SetTransitionReport:
    from_track_id: str
    to_track_id: str
    from_camelot: str
    to_camelot: str
    bpm_delta: float
    harmonic_relation: str
    compatible: bool
    mix_suggestion: str
    phrase_bars: int = 16
    energy_delta: float = 0.0
    compatibility_score: int = 100
    reason: str = ""


def _parse_camelot(code: str) -> tuple[int, str] | None:
    cleaned = code.strip().upper()
    if len(cleaned) < 2:
        return None
    letter = cleaned[-1]
    if letter not in ("A", "B"):
        return None
    digits = cleaned[:-1]
    if not digits.isdigit():
        return None
    number = int(digits)
    if not 1 <= number <= 12:
        return None
    return (number, letter)


def _describe_camelot_relation(from_code: str, to_code: str) -> tuple[str, bool]:
    is_compat = harmonic_compatible(from_code, to_code)
    parsed_from = _parse_camelot(from_code)
    parsed_to = _parse_camelot(to_code)
    if parsed_from is None or parsed_to is None:
        return ("compatible" if is_compat else "salto armonico", is_compat)

    num_a, letter_a = parsed_from
    num_b, letter_b = parsed_to
    if num_a == num_b and letter_a == letter_b:
        return ("misma clave", True)
    if letter_a == letter_b:
        forward_step = (num_b - num_a) % 12
        if forward_step == 1:
            return ("subida de quinta (+1)", True)
        if forward_step == 11:
            return ("bajada de quinta (-1)", True)
    if num_a == num_b and letter_a != letter_b:
        return ("cambio relativo (A/B)", True)
    if is_compat:
        return ("compatible", True)
    return ("salto armonico", False)


def _suggest_mix_action(bpm_delta: float, relation: str, compatible: bool) -> str:
    abs_delta = abs(bpm_delta)
    if not compatible:
        return "corte rapido o eco/filtro en frase de 8 compases para evitar choque armonico"
    if relation == "misma clave" and abs_delta <= 1.5:
        return "mezcla larga con intercambio suave de graves (EQ)"
    if abs_delta <= 2.5:
        return "crossfade limpio en frase y ajuste sutil de pitch"
    if abs_delta <= 5.0:
        return "usar loop de 4 compases y filtro paso-alto/bajo para compensar BPM"
    return "transicion con loop corto o echo-out por diferencia amplia de BPM"


def _compute_phrase_and_energy(
    prev: TrackCandidateDJ,
    curr: TrackCandidateDJ,
    bpm_delta: float,
    relation: str,
    compatible: bool,
) -> tuple[int, float, int, str]:
    abs_delta = abs(bpm_delta)
    if not compatible:
        phrase_bars = 8
    elif abs_delta >= 4.0:
        phrase_bars = 32
    else:
        phrase_bars = 16

    parsed_prev = _parse_camelot(prev.camelot)
    parsed_curr = _parse_camelot(curr.camelot)
    modal_shift = 0.0
    if parsed_prev is not None and parsed_curr is not None and parsed_prev[1] != parsed_curr[1]:
        modal_shift = 0.3 if parsed_curr[1] == "B" else -0.3

    energy_delta = round(max(-3.0, min(3.0, bpm_delta * 0.25 + modal_shift)), 2)

    score = 100
    if not compatible:
        score -= 45
    elif relation != "misma clave":
        score -= 10
    score -= min(35, int(round(abs_delta * 7.0)))
    score -= min(15, int(round(abs(energy_delta) * 5.0)))
    score = max(0, min(100, score))

    if not compatible:
        reason = f"choque armonico ({relation}) con delta {bpm_delta:+.1f} BPM"
    elif abs_delta <= 1.5 and relation in ("misma clave", "subida de quinta (+1)"):
        reason = f"encaje fluido ({relation}) y paso de BPM controlado ({bpm_delta:+.1f})"
    else:
        reason = f"transicion {relation} con variacion energetica {energy_delta:+.2f}"

    return phrase_bars, energy_delta, score, reason


def build_set_transitions(dj_set: list[TrackCandidateDJ]) -> list[SetTransitionReport]:
    if len(dj_set) < 2:
        return []
    reports: list[SetTransitionReport] = []
    for prev, curr in zip(dj_set, dj_set[1:], strict=False):
        delta = round(curr.bpm - prev.bpm, 2)
        relation, is_compat = _describe_camelot_relation(prev.camelot, curr.camelot)
        suggestion = _suggest_mix_action(delta, relation, is_compat)
        phrase_bars, energy_delta, score, reason = _compute_phrase_and_energy(
            prev, curr, delta, relation, is_compat
        )
        reports.append(
            SetTransitionReport(
                from_track_id=prev.track_id,
                to_track_id=curr.track_id,
                from_camelot=prev.camelot.strip().upper(),
                to_camelot=curr.camelot.strip().upper(),
                bpm_delta=delta,
                harmonic_relation=relation,
                compatible=is_compat,
                mix_suggestion=suggestion,
                phrase_bars=phrase_bars,
                energy_delta=energy_delta,
                compatibility_score=score,
                reason=reason,
            )
        )
    return reports


def format_set_transition(report: SetTransitionReport) -> str:
    sign = "+" if report.bpm_delta > 0 else ""
    return (
        f"transicion {report.from_track_id}->{report.to_track_id}: "
        f"{report.from_camelot} -> {report.to_camelot} ({report.harmonic_relation}) | "
        f"delta_bpm={sign}{report.bpm_delta:.1f} | frase={report.phrase_bars}c | "
        f"energia={report.energy_delta:+.2f} | score={report.compatibility_score}/100 | "
        f"sugerencia: {report.mix_suggestion}"
    )


def _target_bpm_for_step(
    step_index: int,
    total_steps: int,
    start_bpm: float,
    curve: str,
    bpm_step: float = 1.0,
) -> float:
    if total_steps <= 1:
        return start_bpm
    progress = step_index / (total_steps - 1)
    if curve == "warm-up":
        return start_bpm + progress * bpm_step * (total_steps - 1)
    if curve == "peak":
        return start_bpm + min(progress * 2.0, 1.0) * bpm_step * max(1, total_steps // 2)
    if curve == "cooldown":
        return max(60.0, start_bpm - progress * bpm_step * (total_steps - 1))
    arch = 1.0 - abs(2.0 * progress - 1.0)
    return start_bpm + arch * bpm_step * max(1, total_steps // 2)


def build_auto_set(
    candidates: list[TrackCandidateDJ],
    *,
    length: int = 4,
    start_bpm: float | None = None,
    start_camelot: str | None = None,
    curve: str = "journey",
    max_bpm_delta: float = 5.0,
) -> list[TrackCandidateDJ]:
    curve_norm = curve.strip().lower()
    if curve_norm not in SUPPORTED_CURVES:
        msg = f"Curva energetica no soportada: {curve}"
        raise ValueError(msg)
    if length <= 0 or not candidates:
        return []

    remaining = list(candidates)
    target_len = min(length, len(remaining))

    if start_camelot:
        seed_pool = [
            c for c in remaining if c.camelot.strip().upper() == start_camelot.strip().upper()
        ]
        if seed_pool:
            if start_bpm is not None:
                seed = min(seed_pool, key=lambda c: abs(c.bpm - start_bpm))
            else:
                seed = min(seed_pool, key=lambda c: c.bpm)
        else:
            seed = (
                min(remaining, key=lambda c: abs(c.bpm - start_bpm)) if start_bpm else remaining[0]
            )
    elif start_bpm is not None:
        seed = min(remaining, key=lambda c: abs(c.bpm - start_bpm))
    else:
        seed = min(remaining, key=lambda c: c.bpm)

    selected: list[TrackCandidateDJ] = [seed]
    remaining.remove(seed)
    base_bpm = start_bpm if start_bpm is not None else seed.bpm

    for step in range(1, target_len):
        prev = selected[-1]
        desired_bpm = _target_bpm_for_step(step, target_len, base_bpm, curve_norm)

        harmonic_matches = [c for c in remaining if harmonic_compatible(prev.camelot, c.camelot)]
        pool = harmonic_matches if harmonic_matches else remaining

        in_window = [c for c in pool if abs(c.bpm - prev.bpm) <= max_bpm_delta]
        search_pool = in_window if in_window else pool

        prev_key = prev.camelot.strip().upper()
        prev_bpm = prev.bpm
        target_bpm = desired_bpm

        chosen = min(
            search_pool,
            key=lambda cand: (
                (0.0 if cand.camelot.strip().upper() == prev_key else 0.35)
                + abs(cand.bpm - target_bpm)
                + 0.5 * abs(cand.bpm - prev_bpm),
                cand.bpm,
                cand.track_id,
            ),
        )
        selected.append(chosen)
        remaining.remove(chosen)

    return selected


@dataclass(frozen=True)
class NarrativeArcSegment:
    step: int
    phase: str
    target_energy: int
    role: str


def plan_narrative_arc(length: int, *, curve: str = "journey") -> list[NarrativeArcSegment]:
    total = max(1, int(length))
    segments: list[NarrativeArcSegment] = []
    for idx in range(total):
        ratio = (idx + 1) / total
        if ratio <= 0.25:
            phase, energy, role = "warm-up", 45 + idx * 5, "establecer groove y calentar pista"
        elif ratio <= 0.55:
            phase, energy, role = "build", 65 + idx * 4, "subir tension y encadenar frases"
        elif ratio <= 0.78:
            phase, energy, role = "peak", 88, "momento de maxima energia en cabina"
        elif ratio <= 0.90 and curve == "journey":
            phase, energy, role = "valley", 62, "respiro controlado antes del cierre"
        elif ratio < 1.0:
            phase, energy, role = "climax", 92, "remate final de alta intensidad"
        else:
            phase, energy, role = "outro", 42, "resolucion limpia y salida de set"
        segments.append(
            NarrativeArcSegment(
                step=idx + 1,
                phase=phase,
                target_energy=min(100, max(10, energy)),
                role=role,
            )
        )
    return segments


def format_narrative_arc(segments: list[NarrativeArcSegment]) -> str:
    if not segments:
        return "arco narrativo: vacio"
    return " -> ".join(f"#{s.step}:{s.phase}({s.target_energy})" for s in segments)


@dataclass(frozen=True)
class BoothCueEntry:
    slot: int
    track_id: str
    title: str
    bpm: float
    camelot: str
    phrase_bars: int
    score: int
    cue_note: str


def build_booth_cue_sheet(
    dj_set: list[object],
    *,
    bpm: float = 128.0,
) -> list[BoothCueEntry]:
    from mantekaseek.dj.booth import build_stem_aware_automix

    if not dj_set:
        return []
    transitions = build_set_transitions(dj_set)
    entries: list[BoothCueEntry] = []
    for idx, track in enumerate(dj_set):
        tid = str(getattr(track, "track_id", f"track_{idx + 1}"))
        title = str(getattr(track, "title", tid))
        t_bpm = float(getattr(track, "bpm", bpm))
        camelot = str(getattr(track, "camelot", "8A")).strip().upper()
        if idx < len(transitions):
            tr = transitions[idx]
            bars = tr.phrase_bars
            score = tr.compatibility_score
            stem_plan = build_stem_aware_automix(
                track, dj_set[idx + 1], phrase_bars=bars, bpm=t_bpm
            )
            stems_txt = ",".join(stem_plan.active_stems_incoming)
            cue_note = f"{tr.mix_suggestion} | stems_in={stems_txt} | {tr.reason}"
        else:
            bars = 16
            score = 100
            cue_note = "cierre de sesion / outro limpio"
        entries.append(
            BoothCueEntry(
                slot=idx + 1,
                track_id=tid,
                title=title,
                bpm=t_bpm,
                camelot=camelot,
                phrase_bars=bars,
                score=score,
                cue_note=cue_note,
            )
        )
    return entries


def format_booth_cue_sheet(entries: list[BoothCueEntry]) -> str:
    if not entries:
        return "CUE SHEET: sin pistas"
    lines = [
        (
            f"#{e.slot:02d} [{e.track_id}] {e.title} | {e.bpm:.1f} BPM | "
            f"{e.camelot} | frase={e.phrase_bars}c | score={e.score} -> {e.cue_note}"
        )
        for e in entries
    ]
    return "\n".join(lines)


@dataclass(frozen=True)
class SetPacingAlert:
    from_slot: int
    to_slot: int
    bpm_delta: float
    energy_delta: int
    verdict: str
    note: str


def audit_set_pacing(dj_set: list[object], *, bpm: float = 128.0) -> list[SetPacingAlert]:
    if len(dj_set) < 2:
        return []
    alerts: list[SetPacingAlert] = []
    for idx in range(len(dj_set) - 1):
        a, b = dj_set[idx], dj_set[idx + 1]
        b1 = float(getattr(a, "bpm", bpm))
        b2 = float(getattr(b, "bpm", bpm))
        e1 = int(getattr(a, "energy", 50 + idx * 5))
        e2 = int(getattr(b, "energy", 50 + (idx + 1) * 5))
        d_bpm = round(b2 - b1, 2)
        d_eng = e2 - e1
        if abs(d_bpm) > 4.0 or abs(d_eng) > 25:
            verdict, note = (
                "WARN",
                "salto brusco de BPM o energia; considera loop o transicion corta",
            )
        else:
            verdict, note = "SMOOTH", "progresion estable en tempo y dinamica"
        alerts.append(SetPacingAlert(idx + 1, idx + 2, d_bpm, d_eng, verdict, note))
    return alerts


def format_set_pacing(alerts: list[SetPacingAlert]) -> str:
    if not alerts:
        return "pacing: sin pares suficientes"
    return "\n".join(
        (
            f"#{a.from_slot}->{a.to_slot} [{a.verdict}]: "
            f"dBPM={a.bpm_delta:+.2f} | dEnergy={a.energy_delta:+d} | {a.note}"
        )
        for a in alerts
    )
