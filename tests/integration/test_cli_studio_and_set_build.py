"""Pruebas de integracion CLI para set-build, studio-stems y servidor /studio."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from pathlib import Path

from typer.testing import CliRunner

from mantekaseek.cli.app import app
from mantekaseek.core.database import Database

runner = CliRunner()


def _seed_tracks_db(db_path: Path, tmp_path: Path) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    sample_tracks = [
        ("t1", "Astur Lab", "Midnight Pulse", 124.0, "8A", -11.5),
        ("t2", "Nordic Wire", "Cantabrian Drift", 125.0, "8A", -10.2),
        ("t3", "Cabina Sur", "Iron Coast", 126.5, "9A", -9.4),
        ("t4", "Sideral", "Peak Horizon", 128.0, "9A", -8.8),
    ]
    db = Database(db_path)
    db.initialize()
    for track_id, artist, title, bpm, camelot, lufs in sample_tracks:
        file_path = audio_dir / f"{track_id}.mp3"
        file_path.write_bytes(b"ID3-TEST-AUDIO")
        db.upsert_analyzed_track(
            track_id=track_id,
            artist=artist,
            title=title,
            file_path=str(file_path),
            bpm=bpm,
            camelot=camelot,
            lufs=lufs,
        )


def test_set_build_cli_exports_json_and_m3u(tmp_path: Path) -> None:
    db_path = tmp_path / "library.sqlite3"
    json_out = tmp_path / "set_export.json"
    m3u_out = tmp_path / "set_export.m3u8"
    _seed_tracks_db(db_path, tmp_path)

    result = runner.invoke(
        app,
        [
            "set-build",
            "--db",
            str(db_path),
            "--length",
            "4",
            "--curve",
            "journey",
            "--start-bpm",
            "124.0",
            "--start-camelot",
            "8A",
            "--max-bpm-delta",
            "4.0",
            "--export-json",
            str(json_out),
            "--export-m3u",
            str(m3u_out),
        ],
    )

    assert result.exit_code == 0, result.output
    assert json_out.exists()
    assert m3u_out.exists()

    payload = json.loads(json_out.read_text(encoding="utf-8"))
    tracks = payload["tracks"] if isinstance(payload, dict) and "tracks" in payload else payload
    assert len(tracks) == 4

    m3u_text = m3u_out.read_text(encoding="utf-8")
    assert "#EXTM3U" in m3u_text
    assert "Midnight Pulse" in m3u_text


def test_studio_stems_dry_run_resolves_stem_dir(tmp_path: Path) -> None:
    stem_dir = tmp_path / "stems"
    stem_dir.mkdir()
    drums_file = stem_dir / "drums.wav"
    bass_file = stem_dir / "bass.wav"
    drums_file.write_bytes(b"RIFF-DRUMS")
    bass_file.write_bytes(b"RIFF-BASS")

    out_dir = tmp_path / "studio_out"
    result = runner.invoke(
        app,
        [
            "studio-stems",
            "club_test",
            "--stem",
            "drums:0:8:2",
            "--stem",
            "bass:4:12:1",
            "--stem-dir",
            str(stem_dir),
            "--format",
            "wav",
            "--tempo-bpm",
            "128.0",
            "--crossfade",
            "0.5",
            "--output-dir",
            str(out_dir),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "proyecto=club_test" in result.output
    assert str(drums_file) in result.output
    assert str(bass_file) in result.output
    assert "ffmpeg" in result.output.lower()


def test_studio_serve_http_endpoints() -> None:
    from mantekaseek.studio.templates import serve_preset_viewer

    port = 18765
    server_thread = threading.Thread(
        target=serve_preset_viewer,
        kwargs={
            "host": "127.0.0.1",
            "port": port,
            "default_template": "club-peak",
            "default_title": "Integration Studio Test",
            "default_bpm": 130.0,
            "default_tracks": [],
        },
        daemon=True,
    )
    server_thread.start()
    time.sleep(0.25)

    with urllib.request.urlopen(f"http://127.0.0.1:{port}/studio", timeout=3) as resp_html:
        assert resp_html.status == 200
        html_body = resp_html.read().decode("utf-8")
        assert "dj. hammer" in html_body or "MARTILLOHAMER" in html_body or "<html" in html_body

    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/preset", timeout=3) as resp_api:
        assert resp_api.status == 200
        api_data = json.loads(resp_api.read().decode("utf-8"))
        assert isinstance(api_data, dict)


def test_studio_stems_dry_run_warns_missing_stem_and_quotes_filter(tmp_path: Path) -> None:
    stem_dir = tmp_path / "stems"
    stem_dir.mkdir()
    drums_file = stem_dir / "drums.wav"
    drums_file.write_bytes(b"RIFF-DRUMS")

    out_dir = tmp_path / "studio_out"
    result = runner.invoke(
        app,
        [
            "studio-stems",
            "warn_test",
            "--stem",
            "drums:0:8:1",
            "--stem",
            "synth:4:12:1",
            "--stem-dir",
            str(stem_dir),
            "--format",
            "wav",
            "--tempo-bpm",
            "128.0",
            "--crossfade",
            "0.5",
            "--output-dir",
            str(out_dir),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "aviso_stems_faltantes: synth" in result.output
    assert "loudnorm=" in result.output
