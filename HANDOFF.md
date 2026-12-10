# HANDOFF - MantekaSeek

## Estado actual

- **Rama:** `dev`
- **Suite de pruebas:** `190 passed` (`pytest --tb=short`)
- **Calidad de codigo:** `ruff check` y `ruff format --check` aprobados

## Cambios consolidados

- **Sonda y render (`library/analyzer.py`, `studio/editor.py`):** `AudioProbeInfo`, `probe_audio_metadata`, `probe_lufs_with_ffmpeg` y `render_studio_audio` con `source_files` conectado a `build_ffmpeg_studio_command`.
- **Transiciones DJ y exportacion (`dj/set_builder.py`, `cli/app.py`):** `SetTransitionReport`, `build_set_transitions`, `format_set_transition`, reporte en `set-build` y exportacion `--export-json` y `--export-m3u`.
- **CLI e interactivo (`cli/app.py`, `cli/interactive.py`):** validacion estricta de `--stem`, `--stem-dir` para resolver stems reales, duracion estimada, `--dry-run` en `studio-stems`, `--summary` con deteccion de huecos en `analyze` y helpers interactivos.
- **Pruebas y docs:** pruebas unitarias y de integracion con `FFmpeg` y SQLite, `README.md`, `HANDOFF.md` y `docs/QUICKSTART.md`.
