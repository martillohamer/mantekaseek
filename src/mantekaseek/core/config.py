import os
import tomllib
from dataclasses import dataclass, fields, replace
from pathlib import Path


@dataclass(slots=True, frozen=True)
class AppConfig:
    bitrate_kbps: int = 320
    slskd_url: str = "http://localhost:5030"
    output_dir: Path = Path("downloads")
    db_path: Path = Path("mantekaseek.sqlite3")
    log_path: Path = Path("logs/mantekaseek.log")


def _apply_env_overrides(cfg: AppConfig) -> AppConfig:
    """Aplica overrides de variables de entorno a la configuración frozen usando replace."""
    overrides: dict[str, object] = {}
    for field in fields(AppConfig):
        env_name = field.name.upper()
        env_value = os.getenv(env_name)
        if env_value is not None:
            field_type = field.type
            if field_type is int:
                try:
                    overrides[field.name] = int(env_value)
                except ValueError:
                    continue
            elif field_type is float:
                try:
                    overrides[field.name] = float(env_value)
                except ValueError:
                    continue
            elif field_type is Path:
                overrides[field.name] = Path(env_value)
            else:
                overrides[field.name] = env_value
    if overrides:
        cfg = replace(cfg, **overrides)
    return cfg


def load_config(config_path: Path | None = None) -> AppConfig:
    cfg = AppConfig()
    if config_path is None or not config_path.exists():
        return _apply_env_overrides(cfg)

    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    toml_updates: dict[str, object] = {}
    if "bitrate_kbps" in data:
        toml_updates["bitrate_kbps"] = int(data["bitrate_kbps"])
    if "slskd_url" in data:
        toml_updates["slskd_url"] = str(data["slskd_url"])
    if "output_dir" in data:
        toml_updates["output_dir"] = Path(str(data["output_dir"]))
    if "db_path" in data:
        toml_updates["db_path"] = Path(str(data["db_path"]))
    if "log_path" in data:
        toml_updates["log_path"] = Path(str(data["log_path"]))
    if toml_updates:
        cfg = replace(cfg, **toml_updates)

    # Aplicar overrides de entorno (mayor prioridad que el archivo TOML)
    return _apply_env_overrides(cfg)
