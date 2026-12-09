import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from mantekaseek.core.config import AppConfig, load_config
from mantekaseek.core.database import Database
from mantekaseek.core.logging import setup_logging


def test_load_default_config(tmp_path: Path) -> None:
    cfg_file = tmp_path / "config.toml"
    cfg = load_config(cfg_file)
    assert isinstance(cfg, AppConfig)
    assert cfg.bitrate_kbps == 320
    assert cfg.slskd_url == "http://localhost:5030"


def test_load_config_toml_frozen_and_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        'bitrate_kbps = 256\nslskd_url = "http://toml-host:5030"\noutput_dir = "toml_out"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("BITRATE_KBPS", "192")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "custom.sqlite3"))

    cfg = load_config(cfg_file)
    assert cfg.bitrate_kbps == 192
    assert cfg.slskd_url == "http://toml-host:5030"
    assert cfg.output_dir == Path("toml_out")
    assert cfg.db_path == tmp_path / "custom.sqlite3"

    with pytest.raises(FrozenInstanceError):
        cfg.bitrate_kbps = 320  # type: ignore[misc]


def test_setup_logging_creates_log_file(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "mantekaseek.log"
    logger = setup_logging(log_file, name="mantekaseek.test.plain")
    logger.info("Arranque de prueba")
    for handler in logger.handlers:
        handler.flush()
    assert log_file.exists()
    assert "Arranque de prueba" in log_file.read_text(encoding="utf-8")


def test_setup_logging_structured_json(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "structured.log"
    logger = setup_logging(log_file, name="mantekaseek.test.json", structured=True)
    logger.info("Evento estructurado", extra={"track_id": "trk-42", "bpm": 128.0})
    for handler in logger.handlers:
        handler.flush()

    lines = [line for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) >= 1
    payload = json.loads(lines[-1])
    assert payload["level"] == "INFO"
    assert payload["logger"] == "mantekaseek.test.json"
    assert payload["message"] == "Evento estructurado"
    assert payload["track_id"] == "trk-42"
    assert payload["bpm"] == 128.0


def test_database_initializes_schema_and_tracks(tmp_path: Path) -> None:
    db_file = tmp_path / "mantekaseek.sqlite3"
    db = Database(db_file)
    db.initialize()
    assert db.is_track_downloaded("spotify:track:123") is False
    db.mark_track_downloaded(
        track_id="spotify:track:123",
        artist="Daft Punk",
        title="Around the World",
        file_path="/music/daft_punk.mp3",
    )
    assert db.is_track_downloaded("spotify:track:123") is True


def test_database_analyzed_candidates_for_dj(tmp_path: Path) -> None:
    db_file = tmp_path / "mantekaseek.sqlite3"
    db = Database(db_file)
    db.initialize()
    db.upsert_analyzed_track(
        track_id="trk-1",
        artist="Bicep",
        title="Glue",
        file_path="/music/glue.flac",
        bpm=127.0,
        camelot="8A",
        lufs=-9.5,
    )
    db.mark_track_downloaded(
        track_id="trk-unanalyzed",
        artist="Unknown",
        title="Raw",
        file_path="/music/raw.mp3",
    )
    candidates = db.list_dj_candidates()
    assert len(candidates) == 1
    assert candidates[0].track_id == "trk-1"
    assert candidates[0].bpm == 127.0
    assert candidates[0].camelot == "8A"
