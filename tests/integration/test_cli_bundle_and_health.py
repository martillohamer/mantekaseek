"""Pruebas CLI para studio-bundle-export y library-health."""

from pathlib import Path

from typer.testing import CliRunner

from mantekaseek.cli.app import app

runner = CliRunner()


def test_cli_studio_bundle_export_and_library_health(tmp_path: Path) -> None:
    out_dir = tmp_path / "bundle_out"
    res_export = runner.invoke(
        app,
        [
            "studio-bundle-export",
            "--name",
            "Oviedo Club Test",
            "--out",
            str(out_dir),
            "--profile",
            "martillohamer-club",
            "--formats",
            "wav,m3u8,json,xml",
            "--bpm",
            "127.0",
        ],
    )
    assert res_export.exit_code == 0, res_export.output
    assert (out_dir / "Oviedo_Club_Test.json").exists()
    assert (out_dir / "Oviedo_Club_Test.m3u8").exists()
    assert (out_dir / "Oviedo_Club_Test.xml").exists()
    assert (out_dir / "Oviedo_Club_Test.wav").exists()

    res_health = runner.invoke(
        app,
        [
            "library-health",
            "--track",
            "1:Track A:126.0:8A:-1.5",
            "--track",
            "2:Track B::9A:-2.0",
            "--track",
            "3:Track A:126.0:8A:-1.5",
        ],
    )
    assert res_health.exit_code == 0, res_health.output
    assert "healthy=False" in res_health.output
    assert "missing_bpm=['2']" in res_health.output
