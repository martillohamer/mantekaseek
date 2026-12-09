from pathlib import Path

from typer.testing import CliRunner

from mantekaseek.cli.app import app
from mantekaseek.core.database import Database
from mantekaseek.library.analyzer import analyze_directory


def test_analyze_directory_persists_to_sqlite(tmp_path: Path) -> None:
    audio_dir = tmp_path / "music"
    sub_dir = audio_dir / "sets"
    sub_dir.mkdir(parents=True)
    (audio_dir / "Bicep - Glue.flac").write_bytes(b"fake-flac")
    (sub_dir / "Peggy Gou - Nanana.wav").write_bytes(b"fake-wav")
    (audio_dir / "ignore.txt").write_text("not audio", encoding="utf-8")

    db = Database(tmp_path / "library.sqlite3")
    results = analyze_directory(
        audio_dir,
        db=db,
        recursive=True,
        bpm_estimator=lambda p: 127.0 if "Glue" in p.stem else 129.0,
        key_estimator=lambda p: "8A" if "Glue" in p.stem else "9A",
        lufs_probe=lambda p: -9.5 if "Glue" in p.stem else -8.8,
    )

    assert len(results) == 2
    candidates = db.list_dj_candidates()
    assert len(candidates) == 2
    assert {r.artist for r in results} == {"Bicep", "Peggy Gou"}
    assert {c.title for c in candidates} == {"Bicep - Glue", "Peggy Gou - Nanana"}


def test_cli_analyze_command(tmp_path: Path) -> None:
    music_dir = tmp_path / "tracks"
    music_dir.mkdir()
    (music_dir / "Daft Punk - Around the World.mp3").write_bytes(b"mp3")
    db_file = tmp_path / "out.sqlite3"

    runner = CliRunner()
    res = runner.invoke(app, ["analyze", str(music_dir), "--db", str(db_file)])
    assert res.exit_code == 0
    assert "analizadas=1" in res.stdout
    assert "Around the World" in res.stdout


def test_probe_lufs_with_ffmpeg_runner(tmp_path: Path) -> None:
    from mantekaseek.library.analyzer import probe_lufs_with_ffmpeg

    class _FakeRunner:
        def run(self, args: list[str]) -> str:
            assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in args
            return '{"input_i": "-11.2", "input_tp": "-1.5"}'

    sample = tmp_path / "track.wav"
    sample.write_bytes(b"RIFF")
    val = probe_lufs_with_ffmpeg(sample, runner=_FakeRunner())
    assert val == -11.2
