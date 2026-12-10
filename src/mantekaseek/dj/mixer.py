from dataclasses import dataclass

from mantekaseek.dj.controller import harmonic_compatible


@dataclass(slots=True, frozen=True)
class TrackCandidateDJ:
    track_id: str
    title: str
    bpm: float
    camelot: str


def suggest_next_tracks(
    current_bpm: float,
    current_camelot: str,
    candidates: list[TrackCandidateDJ],
    max_bpm_delta: float = 4.0,
) -> list[TrackCandidateDJ]:
    compatible: list[tuple[float, TrackCandidateDJ]] = []
    for cand in candidates:
        bpm_diff = abs(cand.bpm - current_bpm)
        if bpm_diff > max_bpm_delta:
            continue
        if not harmonic_compatible(current_camelot, cand.camelot):
            continue
        is_exact_key = cand.camelot.strip().upper() == current_camelot.strip().upper()
        exact_key_bonus = 0.0 if is_exact_key else 0.5
        compatible.append((bpm_diff + exact_key_bonus, cand))

    compatible.sort(key=lambda item: item[0])
    return [item[1] for item in compatible]


@dataclass(frozen=True)
class MixSuggestion:
    track_id: str
    bpm_diff: float
    harmonic_score: float


def rank_mix_suggestions(suggestions: list[MixSuggestion]) -> list[MixSuggestion]:
    return sorted(
        suggestions,
        key=lambda item: (-item.harmonic_score, item.bpm_diff),
    )


def filter_mix_suggestions(
    suggestions: list[MixSuggestion],
    min_harmonic_score: float = 0.5,
    max_bpm_diff: float = 4.0,
) -> list[MixSuggestion]:
    bpm_limit = max(0.0, max_bpm_diff)
    return [
        item
        for item in suggestions
        if item.harmonic_score >= min_harmonic_score and item.bpm_diff <= bpm_limit
    ]


def select_best_mix_suggestions(
    suggestions: list[MixSuggestion],
    min_harmonic_score: float = 0.5,
    max_bpm_diff: float = 4.0,
    limit: int | None = None,
) -> list[MixSuggestion]:
    filtered = filter_mix_suggestions(
        suggestions,
        min_harmonic_score=min_harmonic_score,
        max_bpm_diff=max_bpm_diff,
    )
    ranked = rank_mix_suggestions(filtered)
    if limit is not None and limit >= 0:
        return ranked[:limit]
    return ranked


def format_mix_suggestion(suggestion: MixSuggestion) -> str:
    return (
        f"{suggestion.track_id} | "
        f"armonia={suggestion.harmonic_score:.1f} | "
        f"diff_bpm={suggestion.bpm_diff:.1f}"
    )


def dig_contextual_candidates(
    candidates: list[TrackCandidateDJ],
    *,
    current_track: TrackCandidateDJ,
    target_bpm: float | None = None,
    curve: str = "journey",
    max_bpm_delta: float = 5.0,
    used_ids: set[str] | frozenset[str] | None = None,
    limit: int = 5,
) -> list[TrackCandidateDJ]:
    """Filtra y ordena candidatos segun contexto armonico, BPM, curva y pistas usadas."""
    from mantekaseek.dj.controller import harmonic_compatible

    if limit <= 0 or not candidates:
        return []

    excluded = set(used_ids or ())
    excluded.add(current_track.track_id)
    desired_bpm = target_bpm if target_bpm is not None else current_track.bpm
    curve_norm = curve.strip().lower()
    curr_key = current_track.camelot.strip().upper()

    pool = [c for c in candidates if c.track_id not in excluded]
    if not pool:
        return []

    in_window = [c for c in pool if abs(c.bpm - current_track.bpm) <= max_bpm_delta]
    ranked_pool = in_window if in_window else pool

    def _score(cand: TrackCandidateDJ) -> tuple[float, float, str]:
        compat = harmonic_compatible(current_track.camelot, cand.camelot)
        harmonic_penalty = 0.0 if compat else 4.0
        same_key_bonus = -0.35 if cand.camelot.strip().upper() == curr_key else 0.0
        bpm_penalty = abs(cand.bpm - desired_bpm) + 0.4 * abs(cand.bpm - current_track.bpm)

        curve_penalty = 0.0
        bpm_diff = cand.bpm - current_track.bpm
        if curve_norm == "warm-up" and bpm_diff < -0.5:
            curve_penalty = 1.5
        elif curve_norm == "cooldown" and bpm_diff > 0.5:
            curve_penalty = 1.5
        elif curve_norm == "peak" and bpm_diff < 0.0:
            curve_penalty = 0.8

        return (
            harmonic_penalty + same_key_bonus + bpm_penalty + curve_penalty,
            cand.bpm,
            cand.track_id,
        )

    return sorted(ranked_pool, key=_score)[:limit]


def format_dig_candidate(candidate: TrackCandidateDJ, current_track: TrackCandidateDJ) -> str:
    from mantekaseek.dj.controller import harmonic_compatible

    delta = candidate.bpm - current_track.bpm
    sign = "+" if delta > 0 else ""
    compat_label = (
        "armonica" if harmonic_compatible(current_track.camelot, candidate.camelot) else "salto"
    )
    return (
        f"crate {current_track.track_id}->{candidate.track_id} ({candidate.title}): "
        f"{candidate.camelot} | {candidate.bpm:.1f} BPM ({sign}{delta:.1f}) | {compat_label}"
    )
