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
    tempo_candidates = [
        (b2, ""),
        (b2 * 2.0, " [2x]"),
        (b2 * 0.5, " [0.5x]"),
    ]
    effective_b2, tempo_tag = min(tempo_candidates, key=lambda item: abs(b1 - item[0]))
    if abs(b1 - effective_b2) + 15.0 >= abs(b1 - b2):
        effective_b2, tempo_tag = b2, ""
    pitch_pct = round(((b1 - effective_b2) / effective_b2) * 100.0, 2)
    bars = max(4, int(intro_bars))
    recipe = (f"{inst_id}:drums", f"{inst_id}:bass", f"{inst_id}:melody", f"{voc_id}:vocals")
    note = (
        f"mashup {inst_id}+{voc_id}: armonia={k1}/{k2} ({'OK' if compat else 'SHIFT'}) | "
        f"pitch_vocal={pitch_pct:+.2f}%{tempo_tag} | entrada={bars}c"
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


@dataclass(frozen=True)
class SessionMarkdownSheet:
    title: str
    bpm: float
    arc_lines: tuple[str, ...]
    pacing_lines: tuple[str, ...]
    mashup_summary: str


def build_session_markdown(
    tracks: list[object],
    *,
    title: str = "MARTILLOHAMER Session Sheet",
    bpm: float = 128.0,
    mashup_summary: str = "sin mashup asignado",
) -> SessionMarkdownSheet:
    from mantekaseek.dj.set_builder import audit_set_pacing, plan_narrative_arc

    arc = plan_narrative_arc(len(tracks) or 4)
    pacing = audit_set_pacing(tracks, bpm=bpm)
    arc_lines = tuple(
        (
            f"- **{seg.phase}** (slot {getattr(seg, 'slot', 1)}, "
            f"energy {getattr(seg, 'target_energy', 70)}%): "
            f"{getattr(seg, 'focus', getattr(seg, 'note', ''))}"
        )
        for seg in arc
    )
    pacing_lines = tuple(
        (
            f"- `#{a.from_slot}->{a.to_slot}` **{a.verdict}**: "
            f"dBPM={a.bpm_delta:+.2f} | dEnergy={a.energy_delta:+d}"
        )
        for a in pacing
    )
    return SessionMarkdownSheet(
        title=title.strip() or "MARTILLOHAMER Session Sheet",
        bpm=float(bpm),
        arc_lines=arc_lines,
        pacing_lines=pacing_lines,
        mashup_summary=mashup_summary,
    )


def format_session_markdown(sheet: SessionMarkdownSheet) -> str:
    arc_block = "\n".join(sheet.arc_lines) if sheet.arc_lines else "- Sin fases"
    pacing_block = (
        "\n".join(sheet.pacing_lines) if sheet.pacing_lines else "- Sin pares suficientes"
    )
    return (
        f"# {sheet.title}\n\n"
        f"**BPM base:** {sheet.bpm:.1f}\n\n"
        f"## Arco narrativo\n{arc_block}\n\n"
        f"## Pacing del set\n{pacing_block}\n\n"
        f"## Mashup blueprint\n{sheet.mashup_summary}"
    )
