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
