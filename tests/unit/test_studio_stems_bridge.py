from mantekaseek.studio.editor import count_operations_by_kind
from mantekaseek.studio.stems_bridge import StemClip, send_stems_to_studio


def test_send_stems_to_studio_builds_cut_paste_and_merge() -> None:
    stems = [
        StemClip(stem_id="drums_loop", start_sec=0.0, end_sec=8.0, repeat=2, paste_at_sec=8.0),
        StemClip(stem_id="bass_stem", start_sec=4.0, end_sec=12.0, repeat=1),
    ]
    proj = send_stems_to_studio(
        stems,
        project_name="club_stems",
        output_format="wav",
        tempo_bpm=128.0,
        crossfade_sec=1.5,
    )
    assert proj.name == "club_stems"
    assert proj.tempo_bpm == 128.0
    counts = count_operations_by_kind(proj)
    assert counts["cut"] == 2
    assert counts["paste"] == 1
    assert counts["merge"] == 1
