from io import StringIO
from pathlib import Path
from typing import Any

from mantekaseek.cli.interactive import run_interactive_app


class _FakeYtdlpRunner:
    def run_json_lines(self, args: list[str]) -> list[dict[str, Any]]:
        return [
            {
                "id": "abc123XYZ",
                "title": "Daft Punk - Around the World",
                "webpage_url": "https://www.youtube.com/watch?v=abc123XYZ",
                "duration": 429,
                "abr": 256,
            }
        ]


def test_interactive_app_presentation_and_exit() -> None:
    inputs = StringIO("1\n0\n")
    out = StringIO()
    run_interactive_app(input_stream=inputs, output_stream=out)
    text = out.getvalue()
    assert "mantekaseek" in text
    assert "MartilloDJ" in text


def test_interactive_app_spotify_youtube_mix_and_studio(tmp_path: Path) -> None:
    user_script = (
        "\n".join(
            [
                "2",
                "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT",
                "3",
                "Daft Punk",
                "Around the World",
                "4",
                "126.0",
                "8A",
                "5",
                "sesion_vivo",
                "128.0",
                "wav",
                str(tmp_path),
                "0",
            ]
        )
        + "\n"
    )
    out = StringIO()
    run_interactive_app(
        input_stream=StringIO(user_script),
        output_stream=out,
        ytdlp_runner=_FakeYtdlpRunner(),
    )
    text = out.getvalue()
    assert "4cOdK2wGLETKBW3PvgPWqT" in text
    assert "Around the World" in text
    assert "128.0 BPM" in text
    assert "sesion_vivo" in text
    assert "estado=None" not in text
    assert "salida=None" not in text
    assert str(tmp_path) in text


def test_interactive_app_uses_sqlite_dj_candidates(tmp_path: Path) -> None:
    from mantekaseek.core.config import AppConfig
    from mantekaseek.core.database import Database

    db_path = tmp_path / "library.sqlite3"
    db = Database(db_path)
    db.initialize()
    db.upsert_analyzed_track(
        track_id="custom-99",
        artist="Peggy Gou",
        title="It Goes Like Nanana",
        file_path="/music/nanana.wav",
        bpm=129.0,
        camelot="8A",
        lufs=-8.8,
    )
    cfg = AppConfig(db_path=db_path)
    out = StringIO()
    run_interactive_app(
        input_stream=StringIO("4\n127.0\n8A\n0\n"),
        output_stream=out,
        config=cfg,
    )
    text = out.getvalue()
    assert "biblioteca SQLite" in text
    assert "custom-99" in text


def test_interactive_flows_analyze_set_and_stems(tmp_path) -> None:
    from mantekaseek.cli.interactive import (
        run_interactive_analyze,
        run_interactive_set_build,
        run_interactive_studio_stems,
    )

    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    (audio_dir / "01 - Artist - Track One [124BPM] [8A].mp3").write_bytes(b"MP3")
    (audio_dir / "02 - Artist - Track Two [125BPM] [9A].mp3").write_bytes(b"MP3")
    db_file = tmp_path / "inter.sqlite3"

    res_a = run_interactive_analyze(audio_dir, db_path=db_file)
    assert res_a["analyzed_count"] == 2

    dj_set = run_interactive_set_build(db_path=db_file, length=2, curve="warm-up")
    assert len(dj_set) == 2

    res_s = run_interactive_studio_stems(
        "live_loops",
        [("drums", 0.0, 4.0, 2), ("synth", 4.0, 8.0, 1)],
        output_format="wav",
        output_dir=tmp_path / "out",
    )
    assert "proyecto=live_loops" in str(res_s["summary"])


def test_build_and_format_live_set_hud() -> None:
    from mantekaseek.cli.interactive import build_live_set_hud, format_live_set_hud
    from mantekaseek.dj.mixer import TrackCandidateDJ

    dj_set = [
        TrackCandidateDJ("s1", "Warm Intro", 123.0, "8A"),
        TrackCandidateDJ("s2", "Groove Lift", 124.5, "9A"),
        TrackCandidateDJ("s3", "Peak Roller", 126.0, "9A"),
    ]
    hud = build_live_set_hud(dj_set, current_index=0, curve="journey")
    assert hud["index"] == 0
    assert hud["total"] == 3
    assert hud["now_playing"]["track_id"] == "s1"
    assert hud["next_up"]["track_id"] == "s2"
    assert "123.0(8A) -> 124.5(9A)" in hud["bpm_map"]

    rendered = format_live_set_hud(hud)
    assert "HUD [1/3]" in rendered
    assert "NOW: s1" in rendered
    assert "NEXT: s2" in rendered
    assert "frase=" in rendered
