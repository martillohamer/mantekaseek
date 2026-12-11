<div align="center">

# MARTILLOHAMER // MANTEKASEEK

<p align="center"><img src="assets/martillohamer-banner.svg" alt="MARTILLOHAMER // MANTEKASEEK Banner" width="100%"/></p>

### Hybrid DJ Booth Engine, Camelot Set Architect & Stem-Aware Studio Bridge

**Signature by [`@martillohamer`](https://github.com/martillohamer)** — *Built for real booths, tight phrasing, and zero-fluff audio workflows.*

![Python](https://img.shields.io/badge/Python-3.12%2B-0f172a?style=for-the-badge&logo=python&logoColor=38bdf8)
![Tests](https://img.shields.io/badge/pytest-242%20passed-064e3b?style=for-the-badge&logo=pytest&logoColor=34d399)
![Lint](https://img.shields.io/badge/ruff-clean-1e1b4b?style=for-the-badge&logo=ruff&logoColor=a5b4fc)
![Branch](https://img.shields.io/badge/branch-dev-7c2d12?style=for-the-badge&logo=git&logoColor=fdba74)
![Engine](https://img.shields.io/badge/FFmpeg-Audio%20Pipeline-111827?style=for-the-badge&logo=ffmpeg&logoColor=f43f5e)

</div>

---

> **MARTILLOHAMER BOOTH STANDARD:** Phrase-locked transitions (`8` / `16` / `32` bars), Camelot harmony scoring (`0-100`), contextual crate digging, live HUD telemetry, stem-aware automix (`drums`, `bass`, `melody`, `vocals`), and direct DJ-to-Studio timeline arrangement.

## Architecture Pipeline

<p align="center"><img src="assets/martillohamer-architecture.svg" alt="MARTILLOHAMER End-to-End Architecture" width="100%"/></p>

## Booth Telemetry

<p align="center"><img src="assets/martillohamer-telemetry.svg" alt="MARTILLOHAMER Booth Telemetry" width="100%"/></p>

## Core Modules

| Layer | Module | Key Capabilities |
| :--- | :--- | :--- |
| **Set & Transitions** | `mantekaseek.dj.set_builder` | `SetTransitionReport`, half-time/double-time matching, `summarize_set_report` & `build_auto_set` |
| **Live Studio UI** | `mantekaseek.studio.templates` | `/studio` (`studio-serve`): live Camelot audit, `8/16/32` bar selector, `Δ BPM` alerts, Markdown & Copy Tracklist |
| **Download Ranking** | `mantekaseek.downloads.ranking` | `rank_candidates`, `explain_candidate_score`, lossless bonus & unwanted variant filtering |
| **Crate Digging** | `mantekaseek.dj.mixer` | `dig_contextual_candidates` & `format_dig_candidate` with curve & used-track filtering |
| **Hybrid Booth & Stems** | `mantekaseek.dj.booth` | `StemAutomixPlan`, `build_stem_aware_automix` & `format_stem_aware_automix` |
| **Live Cabin HUD** | `mantekaseek.cli.interactive` | `build_live_set_hud` & `format_live_set_hud` for real-time booth monitoring |
| **DJ-to-Studio Bridge** | `mantekaseek.studio.editor` | `build_studio_project_from_set`, `summarize_dj_arrangement` & `FFmpeg` rendering |
| **Library Probing** | `mantekaseek.library.analyzer` | `AudioProbeInfo`, `probe_audio_metadata`, `probe_lufs_with_ffmpeg` & `analyze --summary` |

## Quickstart

```bash
.venv/bin/mantekaseek analyze /path/to/music --db mantekaseek.sqlite3 --summary
.venv/bin/mantekaseek set-build --db mantekaseek.sqlite3 --length 6 --curve journey --start-bpm 124.0 --start-camelot 8A --max-bpm-delta 4.0 --export-json set.json --export-m3u set.m3u8
.venv/bin/mantekaseek studio-stems club_session --stem drums:0:8:2 --stem bass:4:12:1 --stem-dir /path/to/stems --format wav --tempo-bpm 128.0 --crossfade 0.5 --output-dir out --dry-run
```


.venv/bin/mantekaseek dj-cue-sheet --track t1:Intro:126:8A --track t2:Peak:128:9A
.venv/bin/mantekaseek dj-floor-mix --from-bpm 128 --from-key 8A --to-bpm 128 --to-key 9A --phase peak
.venv/bin/mantekaseek studio-set-sheet --title "MARTILLOHAMER Club Set" --bpm 128

## Quality

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pytest --tb=short
```

---

<div align="center">

**`MARTILLOHAMER // MANTEKASEEK`** — [`github.com/martillohamer`](https://github.com/martillohamer)

</div>

- `dj-export-xml`: nuevo comando MARTILLOHAMER (ver `--help` en CLI).

- `studio-render-mix`: nuevo comando MARTILLOHAMER (ver `--help` en CLI).

- `dj-live-hud`: nuevo comando MARTILLOHAMER (ver `--help` en CLI).

## MARTILLOHAMER Booth & Studio Commands

| Comando | Rol | Uso rápido |
| :--- | :--- | :--- |
| `dj-export-xml` | Exporta Hot Cues / Memory Cues a Rekordbox XML y Engine DJ | `.venv/bin/mantekaseek dj-export-xml --format both` |
| `studio-render-mix` | Planifica y renderiza transiciones con corte HPF en FFmpeg | `.venv/bin/mantekaseek studio-render-mix --track-a a.wav --track-b b.wav` |
| `dj-live-hud` | Dashboard en vivo de cabina (fase, energía, sub-bass guard, armonía) | `.venv/bin/mantekaseek dj-live-hud --slot 2` |
| `dj-set-audit` | Audita saltos de BPM y energía en el set | `.venv/bin/mantekaseek dj-set-audit` |
| `studio-set-sheet` | Genera hoja Markdown con arco narrativo, pacing y mashup | `.venv/bin/mantekaseek studio-set-sheet` |
| `studio-serve` | Levanta el cliente web `/studio` con auditoría Camelot y exportación Markdown | `.venv/bin/mantekaseek studio-serve --port 8787 --template club-peak --bpm 130.0` |

### Flujo recomendado (Cabina -> Estudio -> Exportación)
1. **Audita y estructura el set** (`dj-set-audit` / `dj-live-hud`) comprobando BPM, tonalidad Camelot y riesgo de choque de subgraves.
2. **Prepara transiciones o stems offline** (`studio-render-mix`) aplicando corte *high-pass* y *crossfade* sincronizado al compás.
3. **Exporta a hardware o documenta la sesión** (`dj-export-xml` para Rekordbox/Engine DJ y `studio-set-sheet` para hoja de sesión).

## MARTILLOHAMER Showcase & Press-Kit

Consulta la tarjeta ejecutiva generada con `studio-template --template showcase-card` en [`showcase.md`](showcase.md), lista para web app, press-kit o presentación de sesión.
## New Modules & CLI Commands (Booth, Multitrack & Library Workflow)

- **Mashup & Phrasing Engine (`mantekaseek.dj.mashup_engine`):** Stem collision checks (`vocals`, `bass`, `drums`, `other`), transition recipes, cumulative energy & phrase simulation (`8` / `16` / `32` bars), and loop suggestions (`0.5` to `4.0` beats).
- **Multitrack Timeline & Booth Profiles (`mantekaseek.studio.multitrack`):** Editable `StemClipBlock` layers, fast preview windows, multi-format batch export (`WAV`, `MP3`, `M3U8`, `JSON`, `XML`), and `MARTILLOHAMER` booth profiles (`martillohamer-club`, `martillohamer-broadcast`, `martillohamer-vinyl-warm`).
- **Library Health, Pipeline & Snapshots (`mantekaseek.library.workflow`):** Metadata & peak/duplicate auditing (`audit_library_health`), unified download-to-studio queue (`UnifiedDownloadPipeline`), and session snapshots with diffs & rollback (`SessionHistoryStore`).
- **CLI Commands:** `studio-bundle-export` and `library-health` alongside `studio-serve`, `studio-mashup`, and `dj-set-audit`.
