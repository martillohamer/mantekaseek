# HANDOFF - MantekaSeek

## Estado actual

- **Rama:** `dev`
- **Suite de pruebas:** `187 passed` (`pytest --tb=short`)
- **Calidad de codigo:** `ruff check` y `ruff format --check` aprobados

## Cambios consolidados

- **Sonda y render (`library/analyzer.py`, `studio/editor.py`):** `AudioProbeInfo`, `probe_audio_metadata`, `probe_lufs_with_ffmpeg` y `render_studio_audio` con `source_files` conectado a `build_ffmpeg_studio_command`.
- **Transiciones DJ (`dj/set_builder.py`):** `SetTransitionReport`, `build_set_transitions` y `format_set_transition` con relacion Camelot, delta de BPM y sugerencias de mezcla.
- **CLI e interactivo (`cli/app.py`, `cli/interactive.py`):** validacion estricta de `--stem`, reporte de transiciones en `set-build`, `--dry-run` en `studio-stems` y helpers interactivos.
- **Pruebas y docs:** pruebas unitarias y de integracion con `FFmpeg` y SQLite, `README.md`, `HANDOFF.md` y `docs/QUICKSTART.md`.
