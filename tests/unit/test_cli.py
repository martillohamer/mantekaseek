from pathlib import Path

from typer.testing import CliRunner

from mantekaseek.cli.app import app

runner = CliRunner()


def test_cli_info_command() -> None:
    result = runner.invoke(app, ["info"])
    assert result.exit_code == 0
    assert "mantekaseek" in result.stdout


def test_cli_db_init_command(tmp_path: Path) -> None:
    db_file = tmp_path / "cli_test.sqlite3"
    log_file = tmp_path / "cli_test.log"
    result = runner.invoke(app, ["db-init", "--db", str(db_file), "--log", str(log_file)])
    assert result.exit_code == 0
    assert db_file.exists()


def test_cli_spotify_inspect_command() -> None:
    result = runner.invoke(
        app,
        ["spotify-inspect", "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"],
    )
    assert result.exit_code == 0
    assert "track" in result.stdout
    assert "4cOdK2wGLETKBW3PvgPWqT" in result.stdout


def test_cli_key_convert_command() -> None:
    result = runner.invoke(app, ["key-convert", "Am"])
    assert result.exit_code == 0
    assert "8A" in result.stdout
    assert "1m" in result.stdout


def test_cli_dj_suggest_command() -> None:
    result = runner.invoke(
        app,
        ["dj-suggest", "--bpm", "126.0", "--camelot", "8A"],
    )
    assert result.exit_code == 0


def test_cli_gain_plan_command() -> None:
    result = runner.invoke(
        app,
        ["gain-plan", "--lufs", "-20.0", "--peak", "-6.0", "--target-lufs", "-14.0"],
    )
    assert result.exit_code == 0
    assert "+5.0dB" in result.stdout or "5.0" in result.stdout


def test_cli_help_lists_descriptions_for_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in (
        "info",
        "db-init",
        "spotify-inspect",
        "key-convert",
        "dj-suggest",
        "gain-plan",
        "gain-probe",
        "booth-status",
        "midi-karaoke",
        "sound-pad",
        "studio-plan",
    ):
        assert cmd in result.stdout
    assert "Revisa niveles de audio" in result.stdout
    assert "Muestra o actualiza el estado de la cabina" in result.stdout
    assert "Inspecciona una pista MIDI" in result.stdout
    assert "Dispara un sound pad" in result.stdout
    assert "Prepara y resume un plan de exportacion" in result.stdout


def test_cli_midi_karaoke_missing_file_clean_error(tmp_path: Path) -> None:
    missing = tmp_path / "no_existe.mid"
    result = runner.invoke(app, ["midi-karaoke", str(missing)])
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "no existe" in result.output.lower()


def test_cli_gain_probe_accepts_max_peak_option() -> None:
    result = runner.invoke(
        app,
        [
            "gain-probe",
            "--track-id",
            "t-1",
            "--loudnorm-output",
            '{"input_i":"-18.0","input_tp":"-6.0"}',
            "--target-lufs",
            "-14.0",
            "--max-peak",
            "-1.0",
        ],
    )
    assert result.exit_code == 0
    assert "t-1" in result.stdout


def test_cli_studio_stems_dry_run_shows_clips_and_ffmpeg_cmd(tmp_path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "studio-stems",
            "preview_set",
            "--stem",
            "drums:0:4:2",
            "--stem",
            "bass:2:6:1",
            "--output-dir",
            str(tmp_path / "out"),
            "--dry-run",
        ],
    )
    assert res.exit_code == 0
    assert "clip 1: drums [0.00s..4.00s] x2" in res.stdout
    assert "clip 2: bass [2.00s..6.00s] x1" in res.stdout
    assert "dry_run_cmd: ffmpeg" in res.stdout


def test_cli_studio_stems_resolves_stem_dir_and_duration(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    stems_dir = tmp_path / "stems"
    stems_dir.mkdir()
    drums_file = stems_dir / "drums.wav"
    bass_file = stems_dir / "bass.flac"
    drums_file.write_bytes(b"RIFF")
    bass_file.write_bytes(b"fLaC")

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "studio-stems",
            "live_set",
            "--stem",
            "drums:0:4:2",
            "--stem",
            "bass:2:6:1",
            "--stem-dir",
            str(stems_dir),
            "--crossfade",
            "0.5",
            "--output-dir",
            str(tmp_path / "out"),
            "--dry-run",
        ],
    )
    assert res.exit_code == 0
    assert "duracion_estimada=11.50s" in res.stdout
    assert str(drums_file) in res.stdout
    assert str(bass_file) in res.stdout


def test_cli_set_build_exports_json_and_m3u(tmp_path: Path) -> None:
    import json

    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    json_out = tmp_path / "set.json"
    m3u_out = tmp_path / "set.m3u8"
    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "set-build",
            "--db",
            str(tmp_path / "missing.sqlite3"),
            "--length",
            "3",
            "--curve",
            "journey",
            "--export-json",
            str(json_out),
            "--export-m3u",
            str(m3u_out),
        ],
    )
    assert res.exit_code == 0
    assert json_out.is_file()
    assert m3u_out.is_file()

    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["curve"] == "journey"
    assert len(data["tracks"]) == 3
    assert len(data["transitions"]) == 2
    assert "mix_suggestion" in data["transitions"][0]

    m3u_text = m3u_out.read_text(encoding="utf-8")
    assert m3u_text.startswith("#EXTM3U\n")
    assert "#EXTINF:-1," in m3u_text


def test_cli_analyze_summary_reports_stats_and_gaps(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    audio_dir = tmp_path / "music"
    audio_dir.mkdir()
    (audio_dir / "Artist One - Track A.mp3").write_bytes(b"ID3")
    (audio_dir / "Artist Two - Track B.mp3").write_bytes(b"ID3")

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "analyze",
            str(audio_dir),
            "--db",
            str(tmp_path / "lib.sqlite3"),
            "--summary",
        ],
    )
    assert res.exit_code == 0
    assert "resumen: pistas=2" in res.stdout
    assert "top_camelot=" in res.stdout
    assert "huecos=" in res.stdout


def test_cli_martillohamer_booth_and_studio_commands(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from mantekaseek.cli.app import app

    runner = CliRunner()

    r1 = runner.invoke(
        app,
        [
            "dj-sub-bass",
            "--from-bpm",
            "126",
            "--from-key",
            "8A",
            "--to-bpm",
            "132",
            "--to-key",
            "2B",
        ],
    )
    assert r1.exit_code == 0
    assert "severity=HIGH" in r1.stdout

    r2 = runner.invoke(
        app, ["dj-loop-rescue", "--bpm", "120", "--remaining", "1.5", "--track-id", "deck_1"]
    )
    assert r2.exit_code == 0
    assert "loop_rescue [deck_1]: 1c (2.00s)" in r2.stdout

    r3 = runner.invoke(app, ["dj-arc", "--length", "6", "--curve", "journey"])
    assert r3.exit_code == 0
    assert "#1:warm-up" in r3.stdout

    for role in ("drums", "bass", "melody", "vocals"):
        (tmp_path / f"mh1_{role}.wav").write_bytes(b"RIFF")
    r4 = runner.invoke(app, ["studio-stem-readiness", "mh1", "--stem-dir", str(tmp_path)])
    assert r4.exit_code == 0
    assert "READY (100%)" in r4.stdout

    r5 = runner.invoke(
        app, ["dj-cue-sheet", "--track", "c1:Intro:126:8A", "--track", "c2:Drop:127:9A"]
    )
    assert r5.exit_code == 0
    assert "#01 [c1] Intro" in r5.stdout

    r6 = runner.invoke(
        app,
        [
            "dj-floor-mix",
            "--from-bpm",
            "128",
            "--from-key",
            "8A",
            "--to-bpm",
            "128",
            "--to-key",
            "9A",
            "--phase",
            "peak",
        ],
    )
    assert r6.exit_code == 0
    assert "stem bass+drums swap" in r6.stdout

    r7 = runner.invoke(
        app,
        [
            "studio-mashup",
            "--inst-id",
            "i1",
            "--inst-bpm",
            "126",
            "--inst-key",
            "8A",
            "--voc-id",
            "v1",
            "--voc-bpm",
            "126",
            "--voc-key",
            "8A",
        ],
    )
    assert r7.exit_code == 0
    assert "mashup i1+v1" in r7.stdout
    r8 = runner.invoke(app, ["dj-set-audit", "--track", "a:A:126:8A", "--track", "b:B:132:9A"])
    assert r8.exit_code == 0
    assert "#1->2 [WARN]" in r8.stdout

    r9 = runner.invoke(
        app,
        ["studio-set-sheet", "--title", "Oviedo", "--track", "a:A:128:8A", "--track", "b:B:129:9A"],
    )
    assert r9.exit_code == 0
    assert "# Oviedo" in r9.stdout


def test_cli_dj_export_xml(tmp_path: Path) -> None:
    out_xml = tmp_path / "booth_export.xml"
    res = runner.invoke(
        app,
        [
            "dj-export-xml",
            "--track",
            "t1:Intro Track:126:8A",
            "--track",
            "t2:Peak Track:128:9A",
            "--format",
            "both",
            "--output",
            str(out_xml),
        ],
    )
    assert res.exit_code == 0
    assert "Exportacion DJ completada" in res.stdout
    assert out_xml.exists()
    assert out_xml.with_suffix(".engine.json").exists()


def test_cli_studio_render_mix_dry_run(tmp_path: Path) -> None:
    out_wav = tmp_path / "render_out.wav"
    res = runner.invoke(
        app,
        [
            "studio-render-mix",
            "--track-a",
            "deck_a.wav",
            "--track-b",
            "deck_b.wav",
            "--bpm",
            "130",
            "--bars",
            "8",
            "--output",
            str(out_wav),
        ],
    )
    assert res.exit_code == 0
    assert "MARTILLOHAMER Studio Mix Renderer" in res.stdout
    assert "DRY-RUN" in res.stdout


def test_cli_dj_live_hud() -> None:
    res = runner.invoke(
        app,
        [
            "dj-live-hud",
            "--deck-a",
            "a1:Opening Groove:126:8A",
            "--deck-b",
            "b1:Floor Roller:127:9A",
            "--slot",
            "2",
        ],
    )
    assert res.exit_code == 0
    assert "MARTILLOHAMER LIVE BOOTH HUD" in res.stdout


def test_cli_studio_template() -> None:
    res_list = runner.invoke(app, ["studio-template", "--list"])
    assert res_list.exit_code == 0
    assert "showcase-card" in res_list.stdout

    res_render = runner.invoke(
        app,
        ["studio-template", "--template", "club-peak", "--title", "Boiler Night"],
    )
    assert res_render.exit_code == 0
    assert "Boiler Night" in res_render.stdout


def test_cli_studio_template_output_file(tmp_path) -> None:
    import json

    out_file = tmp_path / "preset.json"
    res = runner.invoke(
        app,
        [
            "studio-template",
            "--template",
            "showcase-card",
            "--json",
            "--output",
            str(out_file),
        ],
    )
    assert res.exit_code == 0
    assert out_file.exists()
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["template_id"] == "showcase-card"
