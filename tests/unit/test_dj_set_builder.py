import pytest

from mantekaseek.cli.interactive import run_interactive_set_build_report
from mantekaseek.dj.controller import harmonic_compatible
from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import (
    build_auto_set,
    build_set_transitions,
    format_set_transition,
)


def test_build_auto_set_harmonic_and_curve_progression() -> None:
    pool = [
        TrackCandidateDJ("1", "Intro Smooth", 122.0, "8A"),
        TrackCandidateDJ("2", "Lift Fifth", 124.0, "9A"),
        TrackCandidateDJ("3", "Peak Drive", 126.0, "9A"),
        TrackCandidateDJ("4", "Clash Key", 125.0, "2B"),
        TrackCandidateDJ("5", "Cool Down", 123.0, "8A"),
    ]
    dj_set = build_auto_set(pool, length=4, start_bpm=122.0, start_camelot="8A", curve="journey")
    assert len(dj_set) == 4
    assert len({t.track_id for t in dj_set}) == 4
    assert dj_set[0].track_id == "1"
    for prev, curr in zip(dj_set, dj_set[1:], strict=False):
        assert harmonic_compatible(prev.camelot, curr.camelot)


def test_build_auto_set_rejects_invalid_curve() -> None:
    pool = [TrackCandidateDJ("1", "Track", 125.0, "8A")]
    with pytest.raises(ValueError, match="Curva energetica"):
        build_auto_set(pool, curve="hyperdrive")


def test_build_set_transitions_relations_and_formatting() -> None:
    ordered_set = [
        TrackCandidateDJ("1", "A", 124.0, "8A"),
        TrackCandidateDJ("2", "B", 125.0, "8A"),
        TrackCandidateDJ("3", "C", 126.0, "9A"),
        TrackCandidateDJ("4", "D", 125.0, "8A"),
        TrackCandidateDJ("5", "E", 125.0, "8B"),
    ]
    reports = build_set_transitions(ordered_set)
    assert len(reports) == 4
    assert reports[0].harmonic_relation == "misma clave"
    assert reports[0].bpm_delta == 1.0
    assert reports[0].compatible is True

    assert reports[1].harmonic_relation == "subida de quinta (+1)"
    assert reports[1].bpm_delta == 1.0

    assert reports[2].harmonic_relation == "bajada de quinta (-1)"
    assert reports[2].bpm_delta == -1.0

    assert reports[3].harmonic_relation == "cambio relativo (A/B)"
    assert reports[3].bpm_delta == 0.0

    formatted = format_set_transition(reports[1])
    assert "transicion 2->3:" in formatted
    assert "subida de quinta (+1)" in formatted
    assert "delta_bpm=+1.0" in formatted


def test_cli_set_build_from_sqlite_and_interactive_report(tmp_path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app
    from mantekaseek.core.database import Database

    db_file = tmp_path / "set.sqlite3"
    db = Database(db_file)
    db.initialize()
    db.upsert_analyzed_track("t1", "Artist A", "Track 1", "/a.flac", 124.0, "8A", -10.0)
    db.upsert_analyzed_track("t2", "Artist B", "Track 2", "/b.flac", 125.0, "9A", -9.5)

    runner = CliRunner()
    res = runner.invoke(
        app, ["set-build", "--db", str(db_file), "--length", "2", "--curve", "warm-up"]
    )
    assert res.exit_code == 0
    assert "set_tracks=2" in res.stdout
    assert "Track 1" in res.stdout
    assert "transicion t1->t2:" in res.stdout
    assert "subida de quinta (+1)" in res.stdout

    report_data = run_interactive_set_build_report(
        db_path=db_file,
        length=2,
        curve="warm-up",
    )
    assert len(report_data["tracks"]) == 2
    assert len(report_data["transitions"]) == 1
    assert len(report_data["formatted_transitions"]) == 1


def test_build_set_transitions_phrase_energy_and_score() -> None:
    ordered_set = [
        TrackCandidateDJ("1", "A", 124.0, "8A"),
        TrackCandidateDJ("2", "B", 128.5, "2B"),
    ]
    reports = build_set_transitions(ordered_set)
    assert len(reports) == 1
    rep = reports[0]
    assert rep.compatible is False
    assert rep.phrase_bars == 8
    assert rep.energy_delta > 0.0
    assert 0 <= rep.compatibility_score <= 55
    assert "choque armonico" in rep.reason
    formatted = format_set_transition(rep)
    assert "frase=8c" in formatted
    assert "score=" in formatted


def test_build_studio_project_from_set_and_summary() -> None:
    from mantekaseek.studio.editor import (
        build_studio_project_from_set,
        summarize_dj_arrangement,
    )

    ordered_set = [
        TrackCandidateDJ("t1", "Opener", 124.0, "8A"),
        TrackCandidateDJ("t2", "Build", 125.0, "9A"),
        TrackCandidateDJ("t3", "Peak", 126.0, "9A"),
    ]
    proj = build_studio_project_from_set(ordered_set, project_name="club_set", output_format="flac")
    assert proj.name == "club_set"
    assert proj.output_format == "flac"
    assert proj.tempo_bpm == 125.0
    assert len(proj.operations) >= 6
    summary = summarize_dj_arrangement(proj)
    assert "arreglo=club_set" in summary
    assert "bpm=125.0" in summary


def test_plan_and_format_narrative_arc() -> None:
    from mantekaseek.dj.set_builder import format_narrative_arc, plan_narrative_arc

    arc = plan_narrative_arc(8, curve="journey")
    assert len(arc) == 8
    assert arc[0].phase == "warm-up"
    assert any(seg.phase == "peak" for seg in arc)
    summary = format_narrative_arc(arc)
    assert "#1:warm-up" in summary


def test_build_and_format_booth_cue_sheet() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.dj.set_builder import build_booth_cue_sheet, format_booth_cue_sheet

    dj_set = [
        TrackCandidateDJ("c1", "Cue One", 126.0, "8A"),
        TrackCandidateDJ("c2", "Cue Two", 126.5, "9A"),
    ]
    sheet = build_booth_cue_sheet(dj_set, bpm=126.0)
    assert len(sheet) == 2
    assert sheet[0].slot == 1
    rendered = format_booth_cue_sheet(sheet)
    assert "#01 [c1] Cue One" in rendered
    assert "#02 [c2] Cue Two" in rendered


def test_audit_and_format_set_pacing() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.dj.set_builder import audit_set_pacing, format_set_pacing

    tracks = [
        TrackCandidateDJ("s1", "S1", 126.0, "8A"),
        TrackCandidateDJ("s2", "S2", 126.5, "9A"),
        TrackCandidateDJ("s3", "S3", 133.0, "10A"),
    ]
    alerts = audit_set_pacing(tracks)
    assert len(alerts) == 2
    assert alerts[0].verdict == "SMOOTH"
    assert alerts[1].verdict == "WARN"
    assert "#2->3 [WARN]" in format_set_pacing(alerts)


def test_halftime_doubletime_transitions_and_auto_set() -> None:
    from mantekaseek.dj.set_builder import format_set_summary, summarize_set_report

    pool = [
        TrackCandidateDJ("h1", "Main 128", 128.0, "8A"),
        TrackCandidateDJ("h2", "Halftime Break", 64.0, "8A"),
        TrackCandidateDJ("h3", "Back Up 129", 129.0, "9A"),
    ]
    built = build_auto_set(pool, length=3, start_bpm=128.0, start_camelot="8A", curve="cooldown")
    assert [t.track_id for t in built] == ["h1", "h2", "h3"]

    reports = build_set_transitions(built)
    assert len(reports) == 2
    assert "half-time" in reports[0].mix_suggestion
    assert reports[0].compatibility_score >= 85
    assert "double-time" in reports[1].mix_suggestion

    summary = summarize_set_report(built)
    assert summary.track_count == 3
    assert summary.verdict == "SOLID"
    assert summary.incompatible_transitions == 0
    formatted = format_set_summary(summary)
    assert "SET SUMMARY [SOLID]" in formatted
    assert "tracks=3" in formatted


def test_set_transition_report_exposes_tempo_mode_and_effective_delta() -> None:
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.dj.set_builder import build_set_transitions, format_set_transition

    tracks = [
        TrackCandidateDJ(track_id="t1", title="One", artist="A", bpm=140.0, camelot="8A"),
        TrackCandidateDJ(track_id="t2", title="Two", artist="B", bpm=70.0, camelot="8A"),
        TrackCandidateDJ(track_id="t3", title="Three", artist="C", bpm=140.0, camelot="8A"),
    ]
    reports = build_set_transitions(tracks)
    assert len(reports) == 2
    assert reports[0].tempo_mode == "double-time"
    assert reports[0].effective_bpm_delta == 0.0
    assert "modo=double-time" in format_set_transition(reports[0])

    assert reports[1].tempo_mode == "half-time"
    assert reports[1].effective_bpm_delta == 0.0
    assert "modo=half-time" in format_set_transition(reports[1])
