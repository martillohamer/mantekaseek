from dataclasses import dataclass

from mantekaseek.studio.editor import (
    StudioProject,
    cut_segment,
    merge_tracks,
    paste_segment,
)


@dataclass(frozen=True)
class StemClip:
    stem_id: str
    start_sec: float = 0.0
    end_sec: float = 4.0
    repeat: int = 1
    paste_at_sec: float = 0.0


def send_stems_to_studio(
    stems: list[StemClip],
    *,
    project_name: str = "stems_session",
    output_format: str = "wav",
    tempo_bpm: float = 126.0,
    crossfade_sec: float = 0.0,
) -> StudioProject:
    project = StudioProject(
        name=project_name,
        output_format=output_format,
        tempo_bpm=tempo_bpm,
    )
    if not stems:
        return project

    for stem in stems:
        project = cut_segment(
            project,
            source_id=stem.stem_id,
            start_sec=stem.start_sec,
            end_sec=stem.end_sec,
        )
        if stem.repeat > 1:
            project = paste_segment(
                project,
                source_id=stem.stem_id,
                at_sec=stem.paste_at_sec,
                repeat=stem.repeat,
            )

    if len(stems) >= 2:
        project = merge_tracks(
            project,
            track_ids=tuple(stem.stem_id for stem in stems),
            crossfade_sec=crossfade_sec,
        )

    return project


@dataclass(frozen=True)
class MashupBlueprint:
    instrumental_id: str
    vocal_id: str
    harmonic_ok: bool
    pitch_shift_pct: float
    intro_bars: int
    stem_recipe: tuple[str, ...]
    summary: str


def plan_mashup_blueprint(
    instrumental_track: object,
    vocal_track: object,
    *,
    intro_bars: int = 16,
) -> MashupBlueprint:
    from mantekaseek.dj.controller import harmonic_compatible

    inst_id = str(getattr(instrumental_track, "track_id", "inst_a"))
    voc_id = str(getattr(vocal_track, "track_id", "voc_b"))
    k1 = str(getattr(instrumental_track, "camelot", "8A")).strip().upper()
    k2 = str(getattr(vocal_track, "camelot", "8A")).strip().upper()
    b1 = max(60.0, float(getattr(instrumental_track, "bpm", 126.0)))
    b2 = max(60.0, float(getattr(vocal_track, "bpm", 126.0)))
    compat = harmonic_compatible(k1, k2)
    pitch_pct = round(((b1 - b2) / b2) * 100.0, 2)
    bars = max(4, int(intro_bars))
    recipe = (f"{inst_id}:drums", f"{inst_id}:bass", f"{inst_id}:melody", f"{voc_id}:vocals")
    note = (
        f"mashup {inst_id}+{voc_id}: armonia={k1}/{k2} ({'OK' if compat else 'SHIFT'}) | "
        f"pitch_vocal={pitch_pct:+.2f}% | entrada={bars}c"
    )
    return MashupBlueprint(
        instrumental_id=inst_id,
        vocal_id=voc_id,
        harmonic_ok=compat,
        pitch_shift_pct=pitch_pct,
        intro_bars=bars,
        stem_recipe=recipe,
        summary=note,
    )


def format_mashup_blueprint(bp: MashupBlueprint) -> str:
    return f"{bp.summary} | stems={','.join(bp.stem_recipe)}"
