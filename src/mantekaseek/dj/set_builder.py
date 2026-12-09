from mantekaseek.dj.controller import harmonic_compatible
from mantekaseek.dj.mixer import TrackCandidateDJ

SUPPORTED_CURVES = ("warm-up", "peak", "cooldown", "journey")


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
    # journey: sube hasta el pico y baja suave al final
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
