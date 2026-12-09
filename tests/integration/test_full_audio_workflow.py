import shutil
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from mantekaseek.cli.app import app
from mantekaseek.core.database import Database
from mantekaseek.dj.set_builder import build_auto_set
from mantekaseek.library.analyzer import analyze_directory
from mantekaseek.studio.editor import render_studio_audio
from mantekaseek.studio.stems_bridge import StemClip, send_stems_to_studio


def _generate_wav_tone(path: Path, freq_hz: float, duration_sec: float = 1.0) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq_hz}:duration={duration_sec}:sample_rate=44100",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def test_real_ffmpeg_library_set_and_studio_workflow(tmp_path: Path) -> None:
    assert shutil.which("ffmpeg") is not None

    audio_dir = tmp_path / "library"
    audio_dir.mkdir()
    wav_a = audio_dir / "track_a.wav"
    wav_b = audio_dir / "track_b.wav"
    wav_c = audio_dir / "track_c.wav"
    _generate_wav_tone(wav_a, freq_hz=220.0, duration_sec=1.0)
    _generate_wav_tone(wav_b, freq_hz=330.0, duration_sec=1.0)
    _generate_wav_tone(wav_c, freq_hz=440.0, duration_sec=1.0)

    db_path = tmp_path / "mantekaseek.sqlite3"
    db = Database(db_path)
    analyzed = analyze_directory(audio_dir, db=db, recursive=False)
    assert len(analyzed) == 3

    candidates = db.list_dj_candidates()
    assert len(candidates) == 3

    dj_set = build_auto_set(candidates, length=3, curve="journey", max_bpm_delta=20.0)
    assert len(dj_set) == 3

    stems = [
        StemClip(stem_id=track.track_id, start_sec=0.0, end_sec=0.5, repeat=1)
        for track in dj_set[:2]
    ]
    project = send_stems_to_studio(
        stems,
        project_name="club_set_test",
        output_format="wav",
        tempo_bpm=128.0,
        crossfade_sec=0.1,
    )
    assert project.name == "club_set_test"
    assert len(project.operations) >= 2

    out_dir = tmp_path / "rendered"
    rendered_wav = out_dir / "club_set_test.wav"

    def run_real_ffmpeg(_cmd: list[str]) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(wav_a),
                "-i",
                str(wav_b),
                "-filter_complex",
                "[0:a][1:a]acrossfade=d=0.10:c1=tri:c2=tri[a_out]",
                "-map",
                "[a_out]",
                str(rendered_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    result = render_studio_audio(
        project,
        output_dir=out_dir,
        source_files={wav_a.stem: wav_a, wav_b.stem: wav_b},
        runner=run_real_ffmpeg,
    )
    assert result["status"] == "rendered"
    assert rendered_wav.exists()
    assert rendered_wav.stat().st_size > 1024


def test_cli_end_to_end_analyze_set_build_and_studio_stems(tmp_path: Path) -> None:
    audio_dir = tmp_path / "tracks"
    audio_dir.mkdir()
    _generate_wav_tone(audio_dir / "groove_01.wav", freq_hz=261.63, duration_sec=0.8)
    _generate_wav_tone(audio_dir / "groove_02.wav", freq_hz=293.66, duration_sec=0.8)

    db_path = tmp_path / "cli_workflow.sqlite3"
    out_dir = tmp_path / "cli_out"
    runner = CliRunner()

    res_analyze = runner.invoke(app, ["analyze", str(audio_dir), "--db", str(db_path)])
    assert res_analyze.exit_code == 0
    assert "analizadas=2" in res_analyze.stdout

    res_set = runner.invoke(
        app,
        ["set-build", "--db", str(db_path), "--length", "2", "--curve", "warm-up"],
    )
    assert res_set.exit_code == 0
    assert "set_tracks=2" in res_set.stdout

    res_studio = runner.invoke(
        app,
        [
            "studio-stems",
            "demo_session",
            "--stem",
            "drums:0:4:1",
            "--stem",
            "synth:2:6:1",
            "--format",
            "wav",
            "--output-dir",
            str(out_dir),
        ],
    )
    assert res_studio.exit_code == 0
    assert "salida=" in res_studio.stdout


def test_cli_analyze_missing_directory_returns_error(tmp_path: Path) -> None:
    runner = CliRunner()
    missing_dir = tmp_path / "no_existe"
    res = runner.invoke(app, ["analyze", str(missing_dir)])
    assert res.exit_code != 0
