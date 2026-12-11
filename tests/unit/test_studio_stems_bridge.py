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


def test_cli_studio_stems_command(tmp_path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "studio-stems",
            "stem_pack",
            "--stem",
            "drums:0:8:2",
            "--stem",
            "bass:4:12:1",
            "--format",
            "wav",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 0
    assert "proyecto=stem_pack" in res.stdout
    assert "ops=4" in res.stdout


def test_cli_studio_stems_invalid_range(tmp_path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "studio-stems",
            "bad_pack",
            "--stem",
            "drums:8:4:1",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 1
    assert "Rango temporal invalido" in res.output


def test_audit_and_format_stem_readiness(tmp_path) -> None:
    from mantekaseek.studio.editor import audit_stem_readiness, format_stem_readiness

    for role in ("drums", "bass", "melody"):
        (tmp_path / f"trk1_{role}.wav").write_bytes(b"RIFF")

    partial = audit_stem_readiness("trk1", tmp_path)
    assert partial.readiness_score == 75
    assert partial.ready_for_hybrid_booth is False
    assert partial.missing_stems == ("vocals",)
    assert "PARTIAL (75%)" in format_stem_readiness(partial)

    (tmp_path / "trk1_vocals.wav").write_bytes(b"RIFF")
    full = audit_stem_readiness("trk1", tmp_path)
    assert full.ready_for_hybrid_booth is True
    assert "READY (100%)" in format_stem_readiness(full)


def test_plan_and_format_mashup_blueprint() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.stems_bridge import format_mashup_blueprint, plan_mashup_blueprint

    inst = TrackCandidateDJ("inst1", "Groove Base", 126.0, "8A")
    voc = TrackCandidateDJ("voc1", "Acapella Top", 120.0, "9A")
    bp = plan_mashup_blueprint(inst, voc, intro_bars=16)
    assert bp.harmonic_ok is True
    assert bp.pitch_shift_pct == 5.0
    assert "voc1:vocals" in format_mashup_blueprint(bp)


def test_build_and_format_session_markdown() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.stems_bridge import build_session_markdown, format_session_markdown

    tracks = [
        TrackCandidateDJ("t1", "One", 128.0, "8A"),
        TrackCandidateDJ("t2", "Two", 129.0, "9A"),
    ]
    sheet = build_session_markdown(tracks, title="Club Night", bpm=128.0, mashup_summary="test_bp")
    md = format_session_markdown(sheet)
    assert "# Club Night" in md
    assert "## Arco narrativo" in md
    assert "test_bp" in md


def test_plan_mashup_blueprint_supports_halftime_doubletime_vocal() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.stems_bridge import plan_mashup_blueprint

    inst = TrackCandidateDJ("inst128", "Warehouse 128", 128.0, "8A")
    voc = TrackCandidateDJ("voc64", "Halftime Hook 64", 64.0, "8A")
    bp = plan_mashup_blueprint(inst, voc, intro_bars=16)
    assert bp.harmonic_ok is True
    assert bp.pitch_shift_pct == 0.0
    assert "[2x]" in bp.summary
