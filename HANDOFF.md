# HANDOFF - MantekaSeek

## Estado actual

- **Rama:** `dev`
- **Suite de pruebas:** `195 passed` (`pytest --tb=short`)
- **Calidad de codigo:** `ruff check` y `ruff format --check` aprobados

## Cambios consolidados

- **Sonda y render (`library/analyzer.py`, `studio/editor.py`):** `AudioProbeInfo`, `probe_audio_metadata`, `probe_lufs_with_ffmpeg` y `render_studio_audio` con `source_files` conectado a `build_ffmpeg_studio_command`.
- **Transiciones DJ, crate digging y automix por stems (`dj/set_builder.py`, `dj/mixer.py`, `dj/booth.py`, `cli/app.py`):** `SetTransitionReport` con `phrase_bars`, `energy_delta`, `compatibility_score` y `reason`, `dig_contextual_candidates`, `StemAutomixPlan` (`build_stem_aware_automix`), reporte en `set-build` y exportacion `--export-json` y `--export-m3u`.
- **Puente DJ-to-Studio y HUD en vivo (`studio/editor.py`, `cli/interactive.py`):** `build_studio_project_from_set`, `summarize_dj_arrangement`, `build_live_set_hud` y `format_live_set_hud`.
- **CLI e interactivo (`cli/app.py`, `cli/interactive.py`):** validacion estricta de `--stem`, `--stem-dir` para resolver stems reales, duracion estimada, `--dry-run` en `studio-stems`, `--summary` con deteccion de huecos en `analyze` y helpers interactivos.
- **Pruebas y docs:** pruebas unitarias y de integracion con `FFmpeg` y SQLite, `README.md`, `HANDOFF.md` y `docs/QUICKSTART.md`.

## MARTILLOHAMER Booth & Studio Suite (`f12229c`)
- **200/200 tests** passing (`pytest --tb=short`), `ruff check` & `ruff format --check` clean.
- **Booth & Set Modules**: `detect_sub_bass_clash`, `plan_narrative_arc`, `build_booth_cue_sheet`, `plan_loop_rescue`, `build_stem_aware_automix`, `build_live_set_hud`, `dig_contextual_candidates`.
- **Studio Bridge & Audit**: `build_studio_project_from_set`, `audit_stem_readiness`.
- **Visual Assets**: `assets/martillohamer-banner.svg`, `assets/martillohamer-architecture.svg`, `assets/martillohamer-telemetry.svg`.
