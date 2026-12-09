# Guia rapida - MantekaSeek

## 1. Analizar biblioteca de audio (analyze)

Escanea una carpeta de audio (BPM, tonalidad Camelot, LUFS y metadatos) y persiste los resultados en SQLite:

    .venv/bin/mantekaseek analyze /ruta/a/musica --db mantekaseek.sqlite3

## 2. Construir sesion DJ armonica y energetica (set-build)

Genera un set a partir de los candidatos guardados en SQLite eligiendo curva energetica (warm-up, peak, cooldown, journey):

    .venv/bin/mantekaseek set-build --db mantekaseek.sqlite3 --length 6 --curve journey --start-bpm 124.0 --start-camelot 8A --max-bpm-delta 4.0

## 3. Montar stems y loops en Mini Studio (studio-stems)

Combina stems o loops con formato id[:start[:end[:repeat]]] y genera el plan de exportacion:

    .venv/bin/mantekaseek studio-stems sesion_club --stem drums:0:8:2 --stem bass:4:12:1 --format wav --tempo-bpm 128.0 --crossfade 0.5 --output-dir out

## 4. Calidad, formato y pruebas

    .venv/bin/ruff check src tests
    .venv/bin/ruff format --check src tests
    .venv/bin/pytest --tb=short
