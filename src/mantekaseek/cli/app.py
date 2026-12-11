import json
import shlex
from pathlib import Path
from typing import Annotated

import typer

from mantekaseek import __version__
from mantekaseek.core.config import load_config
from mantekaseek.core.database import Database
from mantekaseek.core.logging import setup_logging
from mantekaseek.dj.mixer import TrackCandidateDJ, suggest_next_tracks
from mantekaseek.library.gain import AudioLevelInfo, calculate_safe_gain_db
from mantekaseek.library.keys import key_to_camelot, key_to_open_key
from mantekaseek.spotify.parser import parse_spotify_url

app = typer.Typer(help="CLI de mantekaseek / martilloseek.", add_completion=False)


@app.command()
def version() -> None:
    """Muestra la versión de mantekaseek y sale."""
    typer.echo(__version__)


@app.command()
def info(config: Path | None = None) -> None:
    """Muestra la version y configuracion cargada."""
    cfg = load_config(config)
    typer.echo(
        f"mantekaseek v{__version__} | bitrate={cfg.bitrate_kbps}kbps | slskd={cfg.slskd_url}"
    )


@app.command("db-init")
def db_init(
    db: Path = Path("mantekaseek.sqlite3"),
    log: Path = Path("logs/mantekaseek.log"),
) -> None:
    """Inicializa la base de datos SQLite y el sistema de logs."""
    logger = setup_logging(log)
    database = Database(db)
    database.initialize()
    logger.info("Base de datos inicializada en %s", db)
    typer.echo(f"OK: SQLite lista en {db}")


@app.command("spotify-inspect")
def spotify_inspect(url: str) -> None:
    """Valida y muestra el tipo e identificador de un enlace de Spotify."""
    try:
        target = parse_spotify_url(url)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"kind={target.kind} | id={target.spotify_id}")


@app.command("key-convert")
def key_convert(musical_key: str) -> None:
    """Convierte una tonalidad musical a notacion Camelot y OpenKey."""
    try:
        camelot = key_to_camelot(musical_key)
        open_key = key_to_open_key(musical_key)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"key={musical_key} | camelot={camelot} | open_key={open_key}")


@app.command("dj-suggest")
def dj_suggest(
    bpm: float = typer.Option(..., "--bpm", help="BPM actual del deck."),
    camelot: str = typer.Option(..., "--camelot", help="Tonalidad Camelot actual (ej. 8A)."),
    max_delta: float = typer.Option(4.0, "--max-delta", help="Margen maximo de BPM."),
) -> None:
    """Muestra sugerencias armonicas y de BPM para la siguiente mezcla."""
    sample_pool = [
        TrackCandidateDJ(track_id="1", title="Warmup Groove", bpm=126.0, camelot="8A"),
        TrackCandidateDJ(track_id="2", title="Fifth Lift", bpm=127.0, camelot="9A"),
        TrackCandidateDJ(track_id="3", title="Peak Roller", bpm=128.0, camelot="8B"),
    ]
    try:
        suggestions = suggest_next_tracks(
            current_bpm=bpm,
            current_camelot=camelot,
            candidates=sample_pool,
            max_bpm_delta=max_delta,
        )
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not suggestions:
        typer.echo("Sin sugerencias compatibles para ese BPM y tonalidad.")
        return

    for item in suggestions:
        typer.echo(f"{item.track_id}: {item.title} ({item.bpm} BPM, {item.camelot})")


@app.command("gain-plan")
def gain_plan(
    lufs: float = typer.Option(..., "--lufs", help="Sonoridad integrada medida en LUFS."),
    peak: float = typer.Option(..., "--peak", help="Pico maximo medido en dBFS."),
    target_lufs: float = typer.Option(-14.0, "--target-lufs", help="Objetivo en LUFS."),
    max_peak: float = typer.Option(-1.0, "--max-peak", help="Techo seguro de pico en dBFS."),
) -> None:
    """Calcula una ganancia segura sin superar el techo de pico."""
    info = AudioLevelInfo(track_id="cli", integrated_lufs=lufs, peak_dbfs=peak)
    gain_db = calculate_safe_gain_db(info, target_lufs=target_lufs, max_peak_dbfs=max_peak)
    projected_peak = round(peak + gain_db, 1)
    sign = "+" if gain_db > 0 else ""
    typer.echo(f"gain={sign}{gain_db:.1f}dB | projected_peak={projected_peak:.1f}dBFS")


@app.command("gain-probe")
def gain_probe(
    track_id: str = typer.Option(..., "--track-id", help="Identificador de la pista"),
    loudnorm_output: str = typer.Option(..., "--loudnorm-output", help="Salida de loudnorm"),
    target_lufs: float = typer.Option(-14.0, "--target-lufs", help="LUFS objetivo"),
    max_peak: float | None = typer.Option(
        -1.0, "--max-peak", help="Techo seguro de pico en dBFS (por defecto -1.0 dBFS)"
    ),
) -> None:
    """Revisa niveles de audio desde la salida de loudnorm y calcula ganancia segura."""
    from mantekaseek.library.level_probe import plan_gain_from_loudnorm

    plan = plan_gain_from_loudnorm(
        track_id=track_id,
        raw_output=loudnorm_output,
        target_lufs=target_lufs,
        max_peak_dbfs=max_peak,
    )
    typer.echo(
        f"track_id={plan.track_id} gain_db={plan.gain_db} "
        f"projected_peak_dbfs={plan.projected_peak_dbfs}"
    )


@app.command("booth-status")
def booth_status(
    auto_mix: bool = typer.Option(False, "--auto-mix", help="Activa el piloto automatico rojo"),
    record_label: str | None = typer.Option(
        None, "--record-label", help="Inicia grabacion con etiqueta de sesion"
    ),
    pad: str | None = typer.Option(
        None, "--pad", help="Dispara un sound pad de cabina (ej. airhorn, riser, impact, scratch)"
    ),
    mic: str | None = typer.Option(
        None, "--mic", help="Canal de microfono a modular (mic_1, mic_2 o mic_3)"
    ),
    mic_style: str | None = typer.Option(
        None, "--mic-style", help="Estilo de voz para el canal indicado"
    ),
) -> None:
    """Muestra o actualiza el estado de la cabina DJ, micros, grabacion y pads."""
    from mantekaseek.dj.booth import (
        BoothState,
        configure_mic,
        summarize_booth_status,
        toggle_auto_mix,
        toggle_session_recording,
    )
    from mantekaseek.dj.sound_pads import SoundPadBank, trigger_sound_pad

    booth = BoothState()
    if mic and mic_style:
        booth = configure_mic(booth, channel=mic, voice_style=mic_style)
    if auto_mix:
        booth = toggle_auto_mix(booth)
    if record_label:
        booth = toggle_session_recording(booth, session_label=record_label)

    pads: SoundPadBank | None = None
    if pad:
        pads = trigger_sound_pad(SoundPadBank(), pad_name=pad)

    typer.echo(summarize_booth_status(booth, sound_pads=pads))


@app.command("midi-karaoke")
def midi_karaoke(
    midi_path: Annotated[Path, typer.Argument(..., help="Ruta al archivo MIDI (.mid) de karaoke")],
    karaoke: Annotated[
        bool,
        typer.Option("--karaoke/--no-karaoke", help="Activa o desactiva modo karaoke"),
    ] = True,
) -> None:
    """Inspecciona una pista MIDI de karaoke y muestra su informacion principal."""
    from mantekaseek.dj.midi_karaoke import load_midi_karaoke_track

    try:
        track = load_midi_karaoke_track(midi_path, karaoke_enabled=karaoke)
    except FileNotFoundError as exc:
        # Sugerir rutas absolutas para entornos WSL/Windows
        suggested = Path(midi_path).resolve()
        typer.secho(
            f"Error: el archivo MIDI no existe ({midi_path}). "
            f"Sugerencia: use ruta absoluta o convierta con `wslpath`. "
            f"Resuelto absolutamente: {suggested}",
            err=True,
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=1) from exc
    except ValueError as exc:
        typer.secho(f"Error: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    karaoke_state = "ON" if track.karaoke_enabled else "OFF"
    typer.echo(
        f"pista={track.title} | tpb={track.ticks_per_beat} "
        f"| notas={len(track.notes)} | karaoke={karaoke_state}"
    )


@app.command("sound-pad")
def sound_pad(
    pad_name: Annotated[
        str,
        typer.Argument(..., help="Nombre del sound pad (ej. airhorn, riser, impact, scratch)"),
    ],
    level_db: Annotated[
        float | None,
        typer.Option("--level-db", help="Nivel de disparo en dB para el pad"),
    ] = None,
) -> None:
    """Dispara un sound pad de cabina y muestra su nivel activo en dB."""
    from mantekaseek.dj.sound_pads import SoundPadBank, trigger_sound_pad

    bank = trigger_sound_pad(SoundPadBank(), pad_name=pad_name, level_db=level_db)
    active_level = bank.pad_levels_db.get(pad_name, 0.0)
    typer.echo(f"pad={bank.last_triggered} | nivel_db={active_level:.1f}")


@app.command("studio-plan")
def studio_plan(
    project_name: Annotated[
        str,
        typer.Argument(..., help="Nombre del proyecto en Mini Studio"),
    ],
    output_format: Annotated[
        str,
        typer.Option("--format", help="Formato de salida (wav, mp3, flac)"),
    ] = "wav",
    tempo_bpm: Annotated[
        float,
        typer.Option("--tempo-bpm", help="Tempo del proyecto en BPM"),
    ] = 120.0,
    output_dir: Annotated[
        str,
        typer.Option("--output-dir", help="Directorio de salida para la exportacion"),
    ] = "out",
) -> None:
    """Prepara y resume un plan de exportacion para un proyecto de Mini Studio."""
    from mantekaseek.studio.editor import (
        StudioProject,
        build_export_plan,
        summarize_studio_project,
    )

    project = StudioProject(
        name=project_name,
        output_format=output_format,
        tempo_bpm=tempo_bpm,
    )
    summary = summarize_studio_project(project)
    plan = build_export_plan(project, output_dir=output_dir)
    typer.echo(f"{summary} | salida={plan['output_path']}")


@app.command("app")
def launch_app() -> None:
    """Abre el modo app interactivo (presentacion, Spotify, YouTube, mezcla y estudio)."""
    import sys

    from mantekaseek.cli.interactive import run_interactive_app

    run_interactive_app(input_stream=sys.stdin, output_stream=sys.stdout)


def _format_library_summary(items: list) -> str:
    if not items:
        return "resumen: pistas=0 | bpm=n/a | camelot=ninguna | huecos=0"

    bpms = [float(x.bpm) for x in items if float(x.bpm) > 0.0]
    if bpms:
        bpm_info = f"{min(bpms):.1f}..{max(bpms):.1f} (media={sum(bpms) / len(bpms):.1f})"
    else:
        bpm_info = "n/a"

    camelot_counts: dict[str, int] = {}
    for x in items:
        key = str(x.camelot or "").strip().upper()
        if key:
            camelot_counts[key] = camelot_counts.get(key, 0) + 1
    top_camelot = (
        ", ".join(
            f"{k}:{v}"
            for k, v in sorted(camelot_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        )
        or "ninguna"
    )

    gaps: list[str] = []
    for x in items:
        bpm_val = float(x.bpm)
        key_val = str(x.camelot or "").strip()
        lufs_val = float(x.lufs)
        artist_val = str(x.artist or "").strip()
        if bpm_val <= 0.0:
            gaps.append(f"{x.track_id}:bpm_invalido")
        if not key_val:
            gaps.append(f"{x.track_id}:camelot_vacio")
        if not artist_val or artist_val.lower() == "unknown":
            gaps.append(f"{x.track_id}:artista_desconocido")
        if lufs_val < -24.0 or lufs_val > -6.0:
            gaps.append(f"{x.track_id}:lufs_fuera_rango({lufs_val:.1f})")

    gaps_str = ",".join(gaps) if gaps else "ninguno"
    return (
        f"resumen: pistas={len(items)} | bpm={bpm_info} "
        f"| top_camelot={top_camelot} | huecos={gaps_str}"
    )


@app.command("analyze")
def analyze_cmd(
    directory: Annotated[Path, typer.Argument(..., help="Carpeta de audio a analizar")],
    db_path: Annotated[
        Path,
        typer.Option("--db", help="Ruta de la base de datos SQLite"),
    ] = Path("mantekaseek.sqlite3"),
    recursive: Annotated[
        bool,
        typer.Option("--recursive/--no-recursive", help="Buscar pistas en subcarpetas"),
    ] = True,
    summary: Annotated[
        bool,
        typer.Option("--summary", help="Muestra estadisticas y deteccion de huecos tras analizar"),
    ] = False,
) -> None:
    """Analiza una carpeta de audio (BPM, Camelot, LUFS) y guarda en SQLite."""
    from mantekaseek.library.analyzer import analyze_directory

    try:
        database = Database(db_path)
        items = analyze_directory(directory, db=database, recursive=recursive)
    except FileNotFoundError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"analizadas={len(items)} | db={db_path}")
    for item in items:
        typer.echo(
            f"{item.track_id}: {item.artist} - {item.title} | "
            f"{item.bpm:.1f} BPM | {item.camelot} | {item.lufs:.1f} LUFS"
        )
    if summary:
        typer.echo(_format_library_summary(items))


def _write_set_json(
    out_path: Path,
    curve: str,
    dj_set: list,
    transitions: list,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "curve": curve,
        "tracks": [
            {
                "position": idx,
                "track_id": item.track_id,
                "title": item.title,
                "bpm": item.bpm,
                "camelot": item.camelot,
            }
            for idx, item in enumerate(dj_set, start=1)
        ],
        "transitions": [
            {
                "from_track_id": r.from_track_id,
                "to_track_id": r.to_track_id,
                "from_camelot": r.from_camelot,
                "to_camelot": r.to_camelot,
                "bpm_delta": r.bpm_delta,
                "harmonic_relation": r.harmonic_relation,
                "compatible": r.compatible,
                "mix_suggestion": r.mix_suggestion,
            }
            for r in transitions
        ],
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_set_m3u(out_path: Path, dj_set: list) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["#EXTM3U"]
    for item in dj_set:
        lines.append(f"#EXTINF:-1,{item.title} [{item.camelot} | {item.bpm:.1f} BPM]")
        lines.append(item.track_id)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@app.command("set-build")
def set_build_cmd(
    db_path: Annotated[
        Path,
        typer.Option("--db", help="Ruta de la base de datos SQLite con pistas analizadas"),
    ] = Path("mantekaseek.sqlite3"),
    length: Annotated[
        int,
        typer.Option("--length", help="Numero de pistas en el set"),
    ] = 4,
    start_bpm: Annotated[
        float | None,
        typer.Option("--start-bpm", help="BPM inicial deseado"),
    ] = None,
    start_camelot: Annotated[
        str | None,
        typer.Option("--start-camelot", help="Tonalidad Camelot inicial (ej. 8A)"),
    ] = None,
    curve: Annotated[
        str,
        typer.Option("--curve", help="Curva energetica: warm-up, peak, cooldown o journey"),
    ] = "journey",
    max_bpm_delta: Annotated[
        float,
        typer.Option("--max-bpm-delta", help="Margen maximo de diferencia de BPM entre pistas"),
    ] = 5.0,
    export_json: Annotated[
        Path | None,
        typer.Option("--export-json", help="Exporta tracklist y transiciones en JSON"),
    ] = None,
    export_m3u: Annotated[
        Path | None,
        typer.Option("--export-m3u", help="Exporta playlist M3U para software DJ"),
    ] = None,
) -> None:
    """Construye una sesion DJ armonica y energetica desde SQLite."""
    from mantekaseek.dj.set_builder import (
        build_auto_set,
        build_set_transitions,
        format_set_transition,
    )

    pool = []
    if db_path.exists():
        database = Database(db_path)
        database.initialize()
        pool = database.list_dj_candidates()

    if not pool:
        pool = [
            TrackCandidateDJ(track_id="1", title="Warmup Groove", bpm=123.0, camelot="8A"),
            TrackCandidateDJ(track_id="2", title="Fifth Lift", bpm=125.0, camelot="9A"),
            TrackCandidateDJ(track_id="3", title="Peak Roller", bpm=127.0, camelot="9A"),
            TrackCandidateDJ(track_id="4", title="Closing Drift", bpm=124.0, camelot="8A"),
        ]

    try:
        dj_set = build_auto_set(
            pool,
            length=length,
            start_bpm=start_bpm,
            start_camelot=start_camelot,
            curve=curve,
            max_bpm_delta=max_bpm_delta,
        )
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"set_tracks={len(dj_set)} | curve={curve}")
    for idx, item in enumerate(dj_set, start=1):
        typer.echo(f"{idx}. {item.track_id}: {item.title} | {item.bpm:.1f} BPM | {item.camelot}")
    transitions = build_set_transitions(dj_set)
    for report in transitions:
        typer.echo(format_set_transition(report))
    if export_json is not None:
        _write_set_json(export_json, curve, dj_set, transitions)
        typer.echo(f"export_json={export_json}")
    if export_m3u is not None:
        _write_set_m3u(export_m3u, dj_set)
        typer.echo(f"export_m3u={export_m3u}")


def _parse_stem_spec(spec: str):
    from mantekaseek.studio.stems_bridge import StemClip

    parts = [p.strip() for p in spec.split(":")]
    stem_id = parts[0] if parts and parts[0] else "stem"
    try:
        start_sec = float(parts[1]) if len(parts) > 1 and parts[1] else 0.0
        end_sec = float(parts[2]) if len(parts) > 2 and parts[2] else 4.0
        repeat = int(parts[3]) if len(parts) > 3 and parts[3] else 1
    except ValueError as exc:
        msg = f"Formato de stem invalido: '{spec}'"
        raise ValueError(msg) from exc
    if start_sec < 0.0 or end_sec < start_sec:
        msg = f"Rango temporal invalido en stem '{stem_id}': {start_sec}..{end_sec}"
        raise ValueError(msg)
    if repeat < 1:
        msg = f"El parametro repeat debe ser >= 1 en stem '{stem_id}'"
        raise ValueError(msg)
    return StemClip(
        stem_id=stem_id,
        start_sec=start_sec,
        end_sec=end_sec,
        repeat=repeat,
    )


def _resolve_stem_source_files(stem_ids: list[str], stem_dir: Path | None) -> dict[str, str]:
    if stem_dir is None or not stem_dir.is_dir():
        return {}
    exts = (".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aiff")
    resolved: dict[str, str] = {}
    for stem_id in stem_ids:
        for ext in exts:
            candidate = stem_dir / f"{stem_id}{ext}"
            if candidate.is_file():
                resolved[stem_id] = str(candidate)
                break
    return resolved


def _estimate_clips_duration_sec(clips: list, crossfade_sec: float) -> float:
    if not clips:
        return 0.0
    total = sum(max(0.0, clip.end_sec - clip.start_sec) * clip.repeat for clip in clips)
    if len(clips) > 1 and crossfade_sec > 0.0:
        overlap = crossfade_sec * (len(clips) - 1)
        total = max(0.0, total - overlap)
    return round(total, 2)


@app.command("studio-stems")
def studio_stems_cmd(
    project_name: Annotated[str, typer.Argument(..., help="Nombre del proyecto de stems")],
    stems: Annotated[
        list[str],
        typer.Option("--stem", help="Stem en formato id[:start[:end[:repeat]]]"),
    ],
    stem_dir: Annotated[
        Path | None,
        typer.Option("--stem-dir", help="Carpeta con archivos de stems para resolver rutas reales"),
    ] = None,
    output_format: Annotated[
        str,
        typer.Option("--format", help="Formato de salida (wav, mp3, flac)"),
    ] = "wav",
    tempo_bpm: Annotated[
        float,
        typer.Option("--tempo-bpm", help="Tempo del proyecto en BPM"),
    ] = 126.0,
    crossfade_sec: Annotated[
        float,
        typer.Option("--crossfade", help="Crossfade en segundos al fusionar stems"),
    ] = 0.0,
    output_dir: Annotated[
        str,
        typer.Option("--output-dir", help="Directorio de salida"),
    ] = "out",
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Muestra plan detallado y comando FFmpeg sin renderizar"),
    ] = False,
) -> None:
    """Construye un proyecto de Mini Studio a partir de stems o loops."""
    from mantekaseek.studio.editor import (
        build_export_plan,
        build_ffmpeg_studio_command,
        summarize_studio_project,
    )
    from mantekaseek.studio.stems_bridge import send_stems_to_studio

    try:
        clips = [_parse_stem_spec(item) for item in stems]
        project = send_stems_to_studio(
            clips,
            project_name=project_name,
            output_format=output_format,
            tempo_bpm=tempo_bpm,
            crossfade_sec=crossfade_sec,
        )
        plan = build_export_plan(project, output_dir=output_dir)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    source_files = _resolve_stem_source_files([c.stem_id for c in clips], stem_dir)
    if stem_dir is not None:
        missing_stems = sorted({c.stem_id for c in clips if c.stem_id not in source_files})
        if missing_stems:
            typer.echo(
                f"aviso_stems_faltantes: {', '.join(missing_stems)} (en {stem_dir})",
                err=True,
            )
    est_dur = _estimate_clips_duration_sec(clips, crossfade_sec)
    typer.echo(
        f"{summarize_studio_project(project)} | duracion_estimada={est_dur:.2f}s "
        f"| salida={plan['output_path']}"
    )
    if dry_run:
        for idx, clip in enumerate(clips, start=1):
            typer.echo(
                f"clip {idx}: {clip.stem_id} "
                f"[{clip.start_sec:.2f}s..{clip.end_sec:.2f}s] x{clip.repeat}"
            )
        ff_cmd = build_ffmpeg_studio_command(
            project,
            output_path=plan["output_path"],
            source_files=source_files or None,
        )
        typer.echo(f"dry_run_cmd: {shlex.join(ff_cmd)}")


@app.command("dj-sub-bass")
def dj_sub_bass_cmd(
    from_bpm: Annotated[float, typer.Option("--from-bpm", help="BPM pista saliente")] = 126.0,
    from_key: Annotated[str, typer.Option("--from-key", help="Camelot pista saliente")] = "8A",
    to_bpm: Annotated[float, typer.Option("--to-bpm", help="BPM pista entrante")] = 126.0,
    to_key: Annotated[str, typer.Option("--to-key", help="Camelot pista entrante")] = "8A",
    phrase_bars: Annotated[int, typer.Option("--phrase-bars", help="Compases de fraseo")] = 16,
) -> None:
    """Evalua colision de subgraves entre dos pistas y sugiere punto de corte."""
    from mantekaseek.dj.booth import detect_sub_bass_clash, format_sub_bass_clash
    from mantekaseek.dj.mixer import TrackCandidateDJ

    t1 = TrackCandidateDJ("deck_a", "Outgoing", from_bpm, from_key)
    t2 = TrackCandidateDJ("deck_b", "Incoming", to_bpm, to_key)
    report = detect_sub_bass_clash(t1, t2, phrase_bars=phrase_bars)
    typer.echo(format_sub_bass_clash(report))


@app.command("dj-loop-rescue")
def dj_loop_rescue_cmd(
    bpm: Annotated[float, typer.Option("--bpm", help="BPM actual del deck")] = 128.0,
    remaining: Annotated[
        float, typer.Option("--remaining", help="Segundos restantes de cola")
    ] = 4.0,
    track_id: Annotated[str, typer.Option("--track-id", help="Identificador del deck")] = "deck_a",
) -> None:
    """Calcula un bucle de rescate de emergencia en cabina."""
    from mantekaseek.dj.booth import format_loop_rescue, plan_loop_rescue
    from mantekaseek.dj.mixer import TrackCandidateDJ

    track = TrackCandidateDJ(track_id, track_id, bpm, "8A")
    plan = plan_loop_rescue(track, remaining_seconds=remaining, default_bpm=bpm)
    typer.echo(format_loop_rescue(plan))


@app.command("dj-arc")
def dj_arc_cmd(
    length: Annotated[int, typer.Option("--length", help="Numero de pistas de la sesion")] = 8,
    curve: Annotated[
        str, typer.Option("--curve", help="Curva energetica (journey, peak)")
    ] = "journey",
) -> None:
    """Planifica el arco narrativo y los picos de energia de un set."""
    from mantekaseek.dj.set_builder import format_narrative_arc, plan_narrative_arc

    segments = plan_narrative_arc(length, curve=curve)
    typer.echo(format_narrative_arc(segments))


@app.command("studio-stem-readiness")
def studio_stem_readiness_cmd(
    track_id: Annotated[str, typer.Argument(..., help="ID o prefijo de pista a auditar")],
    stem_dir: Annotated[Path, typer.Option("--stem-dir", help="Carpeta con stems")] = Path("stems"),
) -> None:
    """Audita si una pista cuenta con los 4 stems listos para cabina hibrida."""
    from mantekaseek.studio.editor import audit_stem_readiness, format_stem_readiness

    report = audit_stem_readiness(track_id, stem_dir)
    typer.echo(format_stem_readiness(report))


@app.command("dj-cue-sheet")
def dj_cue_sheet_cmd(
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base por defecto")] = 126.0,
) -> None:
    """Genera una hoja de cabina con transiciones y stems."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.dj.set_builder import build_booth_cue_sheet, format_booth_cue_sheet

    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(tracks or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"t{idx}"
        title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, title, t_bpm, key))
    if not items:
        items = [
            TrackCandidateDJ("t1", "Opener", bpm, "8A"),
            TrackCandidateDJ("t2", "Builder", bpm + 1.0, "9A"),
        ]
    typer.echo(format_booth_cue_sheet(build_booth_cue_sheet(items, bpm=bpm)))


@app.command("dj-floor-mix")
def dj_floor_mix_cmd(
    from_bpm: Annotated[float, typer.Option("--from-bpm", help="BPM pista saliente")] = 128.0,
    from_key: Annotated[str, typer.Option("--from-key", help="Camelot pista saliente")] = "8A",
    to_bpm: Annotated[float, typer.Option("--to-bpm", help="BPM pista entrante")] = 128.0,
    to_key: Annotated[str, typer.Option("--to-key", help="Camelot pista entrante")] = "9A",
    phase: Annotated[
        str,
        typer.Option("--phase", help="Fase de pista (warm-up, build, peak, valley, climax, outro)"),
    ] = "peak",
) -> None:
    """Sugiere la tecnica de mezcla ideal segun fase de pista, BPM y Camelot."""
    from mantekaseek.dj.mixer import (
        TrackCandidateDJ,
        format_floor_transition,
        predict_floor_transition,
    )

    t1 = TrackCandidateDJ("deck_a", "Outgoing", from_bpm, from_key)
    t2 = TrackCandidateDJ("deck_b", "Incoming", to_bpm, to_key)
    typer.echo(format_floor_transition(predict_floor_transition(t1, t2, phase=phase)))


@app.command("studio-mashup")
def studio_mashup_cmd(
    inst_id: Annotated[str, typer.Option("--inst-id", help="ID pista instrumental")] = "inst_a",
    inst_bpm: Annotated[float, typer.Option("--inst-bpm", help="BPM instrumental")] = 126.0,
    inst_key: Annotated[str, typer.Option("--inst-key", help="Camelot instrumental")] = "8A",
    voc_id: Annotated[str, typer.Option("--voc-id", help="ID pista vocal")] = "voc_b",
    voc_bpm: Annotated[float, typer.Option("--voc-bpm", help="BPM vocal")] = 126.0,
    voc_key: Annotated[str, typer.Option("--voc-key", help="Camelot vocal")] = "8A",
    intro_bars: Annotated[int, typer.Option("--intro-bars", help="Compases de entrada")] = 16,
    voc_density: Annotated[
        float, typer.Option("--voc-density", help="Densidad vocal (0-1)")
    ] = 0.85,
    inst_drums: Annotated[
        float, typer.Option("--inst-drums", help="Densidad drums inst (0-1)")
    ] = 0.8,
) -> None:
    """Genera un plano de mashup con ajuste de pitch y receta de stems."""
    from mantekaseek.dj.mashup_engine import StemProfile, evaluate_stem_mashup
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.stems_bridge import format_mashup_blueprint, plan_mashup_blueprint

    t_inst = TrackCandidateDJ(inst_id, inst_id, inst_bpm, inst_key)
    t_voc = TrackCandidateDJ(voc_id, voc_id, voc_bpm, voc_key)
    typer.echo(format_mashup_blueprint(plan_mashup_blueprint(t_inst, t_voc, intro_bars=intro_bars)))
    sug = evaluate_stem_mashup(
        t_voc,
        t_inst,
        StemProfile(vocals=voc_density, drums=0.4, bass=0.4, other=0.3),
        StemProfile(vocals=0.1, drums=inst_drums, bass=0.6, other=0.4),
    )
    typer.echo(f"Receta Stems: {sug.recipe} (choque={sug.clash_score}/100) | {sug.notes}")


@app.command("dj-set-audit")
def dj_set_audit_cmd(
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base")] = 126.0,
) -> None:
    """Audita saltos de BPM y energia entre pistas consecutivas de un set."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.dj.set_builder import audit_set_pacing, format_set_pacing

    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(tracks or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"p{idx}"
        title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, title, t_bpm, key))
    if len(items) < 2:
        items = [
            TrackCandidateDJ("p1", "One", bpm, "8A"),
            TrackCandidateDJ("p2", "Two", bpm + 6.0, "9A"),
        ]
    from mantekaseek.dj.mashup_engine import (
        simulate_energy_and_phrasing,
        suggest_rhythmic_loops,
    )

    typer.echo(format_set_pacing(audit_set_pacing(items, bpm=bpm)))
    for pt in simulate_energy_and_phrasing(items):
        if pt.alert:
            typer.echo(f"Alerta Energia [{pt.track_id}]: {pt.alert} (frase={pt.phrase_bars}c)")
    for lp in suggest_rhythmic_loops(items):
        typer.echo(
            f"Loop Sugerido [{lp.from_track_id}->{lp.to_track_id}]: "
            f"{lp.loop_beats:g} beats ({lp.loop_duration_ms:.0f} ms, {lp.cut_mode})"
        )


@app.command("studio-set-sheet")
def studio_set_sheet_cmd(
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    title: Annotated[str, typer.Option("--title", help="Titulo de la hoja")] = "MARTILLOHAMER Set",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base")] = 128.0,
    output: Annotated[
        str | None,
        typer.Option("--output", "-o", help="Guarda el resultado en un archivo"),
    ] = None,
) -> None:
    """Genera una hoja Markdown con arco, pacing y plan de mashup."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.stems_bridge import (
        build_session_markdown,
        format_mashup_blueprint,
        format_session_markdown,
        plan_mashup_blueprint,
    )

    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(tracks or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"s{idx}"
        t_title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, t_title, t_bpm, key))
    if not items:
        items = [
            TrackCandidateDJ("s1", "Opener", bpm, "8A"),
            TrackCandidateDJ("s2", "Peak", bpm + 1.0, "9A"),
        ]
    m_sum = (
        format_mashup_blueprint(plan_mashup_blueprint(items[0], items[1]))
        if len(items) >= 2
        else "sin par para mashup"
    )
    sheet = build_session_markdown(items, title=title, bpm=bpm, mashup_summary=m_sum)
    typer.echo(format_session_markdown(sheet))


@app.command("dj-export-xml")
def dj_export_xml_cmd(
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    output: Annotated[
        str,
        typer.Option("--output", "-o", help="Ruta del archivo XML/JSON de salida"),
    ] = "martillohamer_set.xml",
    fmt: Annotated[
        str,
        typer.Option("--format", "-f", help="Formato: rekordbox, engine o both"),
    ] = "rekordbox",
    playlist: Annotated[
        str,
        typer.Option("--playlist", help="Nombre de la playlist exportada"),
    ] = "MARTILLOHAMER Set",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base por defecto")] = 128.0,
) -> None:
    """Exporta el set con Hot Cues y Beatgrids a Rekordbox XML / Engine DJ."""
    from mantekaseek.dj.exporter import export_set_package, format_export_summary
    from mantekaseek.dj.mixer import TrackCandidateDJ

    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(tracks or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"x{idx}"
        t_title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, t_title, t_bpm, key))
    if not items:
        items = [
            TrackCandidateDJ("x1", "Warmup & Groove", bpm, "8A"),
            TrackCandidateDJ("x2", "Peak Weapon", bpm + 2.0, "9A"),
        ]
    summary = export_set_package(items, output_path=output, fmt=fmt, playlist_name=playlist)
    typer.echo(format_export_summary(summary))


@app.command("studio-render-mix")
def studio_render_mix_cmd(
    track_a: Annotated[str, typer.Option("--track-a", help="Ruta de audio pista A")],
    track_b: Annotated[str, typer.Option("--track-b", help="Ruta de audio pista B")],
    output: Annotated[
        str,
        typer.Option("--output", "-o", help="Ruta del WAV/FLAC de salida"),
    ] = "transition_mix.wav",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM de sincronizacion")] = 128.0,
    key_a: Annotated[str, typer.Option("--key-a", help="Tonalidad Camelot pista A")] = "8A",
    key_b: Annotated[str, typer.Option("--key-b", help="Tonalidad Camelot pista B")] = "8A",
    bars: Annotated[int, typer.Option("--bars", help="Duracion de mezcla en compases")] = 8,
    execute: Annotated[
        bool,
        typer.Option("--execute", help="Ejecuta FFmpeg real en disco"),
    ] = False,
) -> None:
    """Calcula y renderiza offline una transicion con corte de subgraves via FFmpeg."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.mix_renderer import (
        build_stem_transition_plan,
        format_render_plan,
        render_stem_transition,
    )

    ta = TrackCandidateDJ("deck_a", Path(track_a).stem, bpm, key_a)
    tb = TrackCandidateDJ("deck_b", Path(track_b).stem, bpm, key_b)
    plan = build_stem_transition_plan(
        ta,
        tb,
        track_a_path=track_a,
        track_b_path=track_b,
        output_path=output,
        bpm=bpm,
        transition_bars=bars,
    )
    res = render_stem_transition(plan, execute=execute)
    typer.echo(format_render_plan(res))


@app.command("dj-live-hud")
def dj_live_hud_cmd(
    deck_a: Annotated[
        str,
        typer.Option("--deck-a", help="Deck activo id:titulo:bpm:camelot"),
    ] = "a1:Acid Pulse:128:8A",
    deck_b: Annotated[
        str,
        typer.Option("--deck-b", help="Siguiente deck id:titulo:bpm:camelot"),
    ] = "b1:Peak Drive:128:8A",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM maestro de cabina")] = 128.0,
    slot: Annotated[int, typer.Option("--slot", help="Tramo del arco narrativo (1-4)")] = 2,
    watch: Annotated[
        bool,
        typer.Option("--watch", help="Refresca el HUD en bucle continuo"),
    ] = False,
    iterations: Annotated[int, typer.Option("--iterations", help="Numero de ciclos del HUD")] = 1,
) -> None:
    """Muestra el dashboard en vivo de cabina con sub-bass guard, fase y armonia."""
    from mantekaseek.dj.live_hud import (
        build_live_booth_snapshot,
        format_live_booth_dashboard,
        run_live_booth_loop,
    )
    from mantekaseek.dj.mixer import TrackCandidateDJ

    def _parse(raw: str, default_id: str) -> TrackCandidateDJ:
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else default_id
        title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        return TrackCandidateDJ(tid, title, t_bpm, key)

    ta = _parse(deck_a, "deck_a")
    tb = _parse(deck_b, "deck_b")
    snap = build_live_booth_snapshot(ta, tb, bpm=bpm, slot=slot)
    if watch:
        for frame in run_live_booth_loop(snap, iterations=max(2, iterations), interval_sec=0.2):
            typer.echo(frame)
    else:
        typer.echo(format_live_booth_dashboard(snap))


@app.command("studio-template")
def studio_template_cmd(
    template: Annotated[
        str,
        typer.Option(
            "--template",
            "-t",
            help="club-peak, deep-warmup, stem-mashup o showcase-card",
        ),
    ] = "showcase-card",
    list_all: Annotated[
        bool,
        typer.Option("--list", help="Lista todas las plantillas disponibles"),
    ] = False,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Devuelve payload JSON estructurado para Web App"),
    ] = False,
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    title: Annotated[
        str,
        typer.Option("--title", help="Titulo de la presentacion"),
    ] = "MARTILLOHAMER Showcase",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base")] = 128.0,
    output: Annotated[
        str | None,
        typer.Option("--output", "-o", help="Guarda el resultado en un archivo"),
    ] = None,
) -> None:
    """Genera vistas Markdown o payloads JSON con plantillas intercambiables."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.templates import (
        build_template_payload,
        list_presentation_templates,
        render_template_output,
    )

    if list_all:
        for spec in list_presentation_templates():
            typer.echo(f"- {spec.template_id}: {spec.name} ({spec.vibe}) -> {spec.description}")
        return

    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(tracks or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"t{idx}"
        t_title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, t_title, t_bpm, key))
    if not items:
        items = [
            TrackCandidateDJ("t1", "Oviedo Midnight Intro", bpm, "8A"),
            TrackCandidateDJ("t2", "Martillohamer Peak Tool", bpm + 2.0, "9A"),
        ]
    payload = build_template_payload(template, items, title=title, bpm=bpm)
    rendered = render_template_output(payload, as_json=as_json)
    if output is not None:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        typer.echo(f"Plantilla exportada en {out_path}")
    else:
        typer.echo(rendered)


@app.command("studio-serve")
def studio_serve_cmd(
    host: Annotated[str, typer.Option("--host", help="Host de escucha")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", help="Puerto HTTP")] = 8765,
    template: Annotated[
        str,
        typer.Option("--template", "-t", help="Plantilla inicial"),
    ] = "club-peak",
    title: Annotated[
        str,
        typer.Option("--title", help="Titulo de la sesion"),
    ] = "MARTILLOHAMER Asturias Session",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base")] = 130.0,
    tracks: Annotated[
        list[str] | None,
        typer.Option("--track", help="Pista en formato id:titulo:bpm:camelot"),
    ] = None,
    audio_dir: Annotated[
        str | None,
        typer.Option("--audio-dir", help="Carpeta local de audio para Decks A/B"),
    ] = None,
) -> None:
    """Levanta visor HTML y endpoint /api/preset para la web app."""
    from mantekaseek.studio.templates import parse_track_specs, serve_preset_viewer

    items = parse_track_specs(tracks, default_bpm=bpm)
    typer.echo(f"Visor MARTILLOHAMER en http://{host}:{port} (API: /api/preset)")
    serve_preset_viewer(
        host=host,
        port=port,
        default_template=template,
        default_title=title,
        default_bpm=bpm,
        default_tracks=items,
        audio_dir=audio_dir,
    )


if __name__ == "__main__":
    app()


@app.command("studio-bundle-export")
def studio_bundle_export_cmd(
    project_name: Annotated[
        str, typer.Option("--name", help="Nombre del proyecto")
    ] = "Martillohamer Set",
    output_dir: Annotated[
        str, typer.Option("--out", help="Directorio de salida")
    ] = "out_studio_bundle",
    profile_id: Annotated[
        str,
        typer.Option("--profile", help="Perfil de cabina MARTILLOHAMER"),
    ] = "martillohamer-club",
    formats: Annotated[
        str,
        typer.Option("--formats", help="Formatos separados por coma (wav,mp3,m3u8,json,xml)"),
    ] = "wav,mp3,m3u8,json,xml",
    bpm: Annotated[float, typer.Option("--bpm", help="BPM base")] = 127.0,
) -> None:
    """Exporta el set multipista en multiples formatos usando un perfil de cabina."""
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.multitrack import (
        MultitrackStemTimeline,
        export_set_bundle,
        get_booth_profile,
    )

    tracks = [
        TrackCandidateDJ("t1", "Track One", bpm, "8A"),
        TrackCandidateDJ("t2", "Track Two", bpm + 1.5, "9A"),
    ]
    tl = MultitrackStemTimeline.from_tracks(project_name, tracks, bpm=bpm)
    prof = get_booth_profile(profile_id)
    fmt_tuple = tuple(f.strip().lower() for f in formats.split(",") if f.strip())
    exported = export_set_bundle(tl, tracks, output_dir, formats=fmt_tuple, profile=prof)
    for fmt, file_path in sorted(exported.items()):
        typer.echo(f"[{fmt.upper()}] -> {file_path}")


@app.command("library-health")
def library_health_cmd(
    entries: Annotated[
        list[str] | None,
        typer.Option("--track", help="Formato id:titulo:bpm:camelot:peak_db"),
    ] = None,
) -> None:
    """Audita BPM, clave Camelot, picos dB y duplicados de la biblioteca."""
    from mantekaseek.library.workflow import LibraryTrackRecord, audit_library_health

    records: list[LibraryTrackRecord] = []
    for idx, raw in enumerate(entries or [], start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"tr_{idx}"
        title = parts[1] if len(parts) > 1 and parts[1] else tid
        bpm_val = float(parts[2]) if len(parts) > 2 and parts[2] else None
        cam_val = parts[3] if len(parts) > 3 and parts[3] else None
        peak_val = float(parts[4]) if len(parts) > 4 and parts[4] else None
        records.append(
            LibraryTrackRecord(
                track_id=tid,
                title=title,
                bpm=bpm_val,
                camelot=cam_val,
                peak_db=peak_val,
            )
        )
    report = audit_library_health(records)
    typer.echo(
        f"Total={report.total_tracks} healthy={report.is_healthy} "
        f"missing_bpm={list(report.missing_bpm)} missing_camelot={list(report.missing_camelot)} "
        f"bad_peak={list(report.bad_peak_tracks)} duplicates={list(report.duplicate_groups)}"
    )
