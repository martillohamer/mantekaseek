# MantekaSeek

Herramienta en Python para gestion de biblioteca musical, construccion armonica y energetica de sets DJ y composicion de stems/loops en Mini Studio.

## Capacidades principales

- **Analisis de biblioteca (`library/analyzer.py`):** escaneo de directorios, extraccion de BPM, tonalidad Camelot, mediciones LUFS (`probe_lufs_with_ffmpeg`) y metadatos con `ffprobe` (`probe_audio_metadata`) con respaldo determinista y persistencia en SQLite.
- **Auto-Set Builder y transiciones (`dj/set_builder.py`):** armado de sesiones con curvas energeticas (`warm-up`, `peak`, `cooldown`, `journey`), compatibilidad Camelot, control de margen de BPM y reporte de transiciones (`SetTransitionReport`, `build_set_transitions`, `format_set_transition`).
- **Puente a Mini Studio y render (`studio/stems_bridge.py`, `studio/editor.py`):** conversion de clips/stems (`StemClip`, `send_stems_to_studio`) en operaciones de linea de tiempo, plan de exportacion y renderizado (`render_studio_audio`) con soporte para `FFmpeg` y rutas `source_files`.
- **CLI y modo interactivo (`cli/app.py`, `cli/interactive.py`):** comandos `analyze`, `set-build` y `studio-stems` (incluyendo `--dry-run`), ademas de helpers interactivos y reporte de transiciones.

## Documentacion rapida

Consulta [docs/QUICKSTART.md](docs/QUICKSTART.md) para ver ejemplos directos de uso y verificacion.
