# HANDOFF - MantekaSeek

## Estado actual

- **Rama:** `dev`
- **Suite de pruebas:** `181 passed` (`pytest --tb=short`)
- **Calidad de codigo:** `ruff check` y `ruff format --check` aprobados en `src` y `tests`

## Cambios consolidados

1. **Sonda de audio y render con FFmpeg/ffprobe:**
   - `src/mantekaseek/library/analyzer.py`: `AudioProbeInfo`, `probe_audio_metadata` y `probe_lufs_with_ffmpeg` con soporte de runner inyectado y respaldo seguro.
   - `src/mantekaseek/studio/editor.py`: `render_studio_audio` generando salida y comando `FFmpeg` (`wav`, `mp3`, `flac`).
2. **Flujo interactivo:**
   - `src/mantekaseek/cli/interactive.py`: `run_interactive_analyze`, `run_interactive_set_build` y `run_interactive_studio_stems`.
3. **Validaciones CLI y casos borde:**
   - `src/mantekaseek/cli/app.py`: validacion estricta de `--stem` (`repeat >= 1`, `end_sec >= start_sec`, `start_sec >= 0.0`) y pruebas en `tests/unit/`.
4. **Documentacion:**
   - `docs/QUICKSTART.md`, `README.md` y `HANDOFF.md` actualizados.

## Siguientes pasos sugeridos

- Revisar `git status -s` y `git diff` antes de commitear los cambios de las fases 1 a 5 en `dev`.
- Anadir pruebas de integracion adicionales si se incorporan nuevos comandos o adaptadores de audio.
