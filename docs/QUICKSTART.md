# Guia rapida - MantekaSeek

## 1. Analizar biblioteca y auditar huecos (`analyze --summary`)

    .venv/bin/mantekaseek analyze /ruta/a/musica --db mantekaseek.sqlite3 --summary

## 2. Construir set DJ, ver transiciones y exportar (`set-build`)

    .venv/bin/mantekaseek set-build --db mantekaseek.sqlite3 --length 6 --curve journey --start-bpm 124.0 --start-camelot 8A --max-bpm-delta 4.0 --export-json set.json --export-m3u set.m3u8

## 3. Levantar el estudio web en vivo (`/studio`)

    .venv/bin/mantekaseek studio-serve --port 8787 --template club-peak --bpm 130.0

Abre `http://127.0.0.1:8787/studio` para auditar transiciones Camelot en vivo, ajustar compases (`8`, `16`, `32`), detectar desfases `Δ BPM` y copiar el tracklist o exportar la hoja Markdown.

## 4. Previsualizar stems con rutas reales (`studio-stems --stem-dir --dry-run`)

    .venv/bin/mantekaseek studio-stems sesion_club --stem drums:0:8:2 --stem bass:4:12:1 --stem-dir /ruta/a/stems --format wav --tempo-bpm 128.0 --crossfade 0.5 --output-dir out --dry-run

## 5. Calidad y pruebas

    .venv/bin/ruff check src tests
    .venv/bin/ruff format --check src tests
    .venv/bin/pytest --tb=short
## 6. Exportar bundle multipista y auditar salud de biblioteca

    .venv/bin/mantekaseek studio-bundle-export --name "Martillohamer Set" --out out_bundle --profile martillohamer-club --formats wav,mp3,m3u8,json,xml --bpm 127.0
    .venv/bin/mantekaseek library-health --track "1:Track A:126.0:8A:-1.5" --track "2:Track B::9A:-2.0"
