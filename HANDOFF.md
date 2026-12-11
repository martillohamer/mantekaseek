# HANDOFF - MantekaSeek

## Estado actual

- **Rama:** `dev`
- **Suite de pruebas:** `242 passed` (`pytest --tb=short`)
- **Calidad de codigo:** `ruff check` y `ruff format --check` aprobados

## Cambios consolidados

- **Cliente web `/studio` y plantillas (`studio/templates.py`, `cli/app.py`):** servidor `studio-serve` con auditoría Camelot en vivo (`limpia` vs `atencion`), selector rápido de compases (`8`, `16`, `32`), presets de sesión, contador dinámico de transiciones, exportación Markdown con columnas `Δ BPM` y `Armonía`, alerta visual de desfase de BPM (`>= 3.0` BPM) y botón **Copiar Tracklist**.
- **Arquitecto de sets Camelot (`dj/set_builder.py`):** `SetTransitionReport` con `phrase_bars`, `energy_delta`, `compatibility_score`, soporte nativo de coincidencia *half-time / double-time* (`_effective_bpm_delta`) y resumen ejecutivo `SetSummaryReport` (`summarize_set_report` / `format_set_summary`).
- **Ranking de descargas y puente de stems (`downloads/ranking.py`, `studio/stems_bridge.py`):** penalización automática de variantes no solicitadas (`live`, `bootleg`, `sped up`, `slowed`, `nightcore`, `acapella`, `instrumental`), bono *lossless*, desglose `explain_candidate_score` y cálculo de *pitch* *half-time / double-time* en `plan_mashup_blueprint`.
- **Sonda y render (`library/analyzer.py`, `studio/editor.py`):** `AudioProbeInfo`, `probe_audio_metadata`, `probe_lufs_with_ffmpeg` y `render_studio_audio` con `source_files` conectado a `build_ffmpeg_studio_command`.
- **Hybrid Booth, HUD y exportación (`dj/booth.py`, `dj/exporter.py`, `cli/interactive.py`):** `detect_sub_bass_clash`, `plan_narrative_arc`, `build_booth_cue_sheet`, `plan_loop_rescue`, `build_stem_aware_automix`, `build_live_set_hud`, `dig_contextual_candidates` y exportación XML/M3U/JSON.

- **Motor de mashups, energía y loops (`dj/mashup_engine.py`):** detección de choque de capas (`vocals`, `bass`, `drums`, `other`), recetas de transición, simulación de energía acumulada en compases (`8`, `16`, `32`) y loops rítmicos (`0.5` a `4.0` beats).
- **Multipista de stems, exportación y perfiles de cabina (`studio/multitrack.py`, `studio/templates.py`):** bloques `StemClipBlock`, preescucha rápida, exportación multiformato (`WAV`, `MP3`, `M3U8`, `JSON`, `XML`), perfiles **MARTILLOHAMER** (`-9.5` / `-11.5` / `-14.0` LUFS) y panel `#martillohamer-booth-panel` en `/studio`.
- **Salud de biblioteca, cola unificada y snapshots (`library/workflow.py`, `cli/app.py`):** `audit_library_health`, `UnifiedDownloadPipeline`, `SessionHistoryStore` y comandos CLI `studio-bundle-export` y `library-health`.

## MARTILLOHAMER Booth & Studio Suite
- **242/242 tests** passing (`pytest --tb=short`), `ruff check` & `ruff format --check` clean.
- **Visual Assets:** `assets/martillohamer-banner.svg`, `assets/martillohamer-architecture.svg`, `assets/martillohamer-telemetry.svg`.
