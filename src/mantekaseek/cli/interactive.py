from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, TextIO

from mantekaseek.core.config import AppConfig, load_config
from mantekaseek.core.database import Database
from mantekaseek.dj.mixer import (
    MixSuggestion,
    TrackCandidateDJ,
    format_mix_suggestion,
    rank_mix_suggestions,
    suggest_next_tracks,
)
from mantekaseek.downloads.ytdlp_client import YtdlpCommandRunner, YtdlpSearcher
from mantekaseek.spotify.parser import parse_spotify_url
from mantekaseek.spotify.resolver import SpotifyTrack, resolve_spotify_target
from mantekaseek.studio.editor import (
    StudioProject,
    cut_segment,
    format_studio_report,
    merge_tracks,
    paste_segment,
    run_export_workflow,
)


class _DemoSpotifyCatalog:
    def __init__(self) -> None:
        self._tracks: dict[str, list[SpotifyTrack]] = {
            "4cOdK2wGLETKBW3PvgPWqT": [
                SpotifyTrack(
                    spotify_id="4cOdK2wGLETKBW3PvgPWqT",
                    title="Never Gonna Give You Up",
                    artist="Rick Astley",
                    duration_ms=213573,
                    album="Whenever You Need Somebody",
                )
            ]
        }

    def get_track(self, track_id: str) -> list[SpotifyTrack]:
        return list(self._tracks.get(track_id, []))

    def get_album_tracks(self, album_id: str) -> list[SpotifyTrack]:
        return list(self._tracks.get(album_id, []))

    def get_playlist_tracks(self, playlist_id: str) -> list[SpotifyTrack]:
        return list(self._tracks.get(playlist_id, []))


_DEMO_SPOTIFY_CATALOG = _DemoSpotifyCatalog()

_DEMO_MIX_CANDIDATES: list[TrackCandidateDJ] = [
    TrackCandidateDJ(track_id="t-101", title="Warmup Groove", bpm=126.0, camelot="8A"),
    TrackCandidateDJ(track_id="t-102", title="Peak Roller", bpm=128.0, camelot="8B"),
    TrackCandidateDJ(track_id="t-103", title="Fifth Lift", bpm=127.0, camelot="9A"),
    TrackCandidateDJ(track_id="t-104", title="Sub Harmonic", bpm=126.5, camelot="7A"),
    TrackCandidateDJ(track_id="t-105", title="Late Night Drift", bpm=136.0, camelot="2B"),
]


class SubprocessYtdlpRunner:
    def run_json_lines(self, args: list[str]) -> list[dict[str, Any]]:
        if not args or shutil.which(args[0]) is None:
            raise FileNotFoundError("No se encontro el ejecutable 'yt-dlp' en el entorno actual.")
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=True,
        )
        items: list[dict[str, Any]] = []
        for line in completed.stdout.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                items.append(parsed)
        return items


def _read_line(prompt: str, input_stream: TextIO, output_stream: TextIO) -> str:
    output_stream.write(prompt)
    output_stream.flush()
    raw = input_stream.readline()
    if raw == "":
        return "0"
    return raw.strip()


def _handle_presentation(output_stream: TextIO) -> None:
    # repo_root configurable via MANTEKASEEK_ROOT env var, fallback to calculated path
    repo_root_env = os.getenv("MANTEKASEEK_ROOT")
    if repo_root_env:
        repo_root = Path(repo_root_env).resolve()
    else:
        repo_root = Path(__file__).resolve().parents[3]
    pres_path = repo_root / "presentacion.md"
    if pres_path.is_file():
        lines = pres_path.read_text(encoding="utf-8").splitlines()
        output_stream.write("\n--- Presentacion de mantekaseek ---\n")
        output_stream.write("\n".join(lines[:32]) + "\n")
        output_stream.write("-----------------------------------\n")
        return
    output_stream.write(
        "\nmantekaseek: ecosistema musical y de cabina para MartilloDJ "
        "(descargas, libreria, mezcla armonica y Mini Studio).\n"
    )


def _handle_spotify(
    input_stream: TextIO,
    output_stream: TextIO,
    config: AppConfig | None = None,
) -> None:
    raw_url = _read_line(
        "URL o URI de Spotify (track/album/playlist): ", input_stream, output_stream
    )
    try:
        target = parse_spotify_url(raw_url)
    except ValueError as exc:
        output_stream.write(f"Aviso de enlace Spotify: {exc}\n")
        return

    output_stream.write(f"Enlace valido -> tipo: {target.kind} | id: {target.spotify_id}\n")
    resolved = resolve_spotify_target(target, _DEMO_SPOTIFY_CATALOG)
    if resolved:
        for track in resolved:
            output_stream.write(
                f"Pista localizada en catalogo de referencia: {track.artist} - {track.title} "
                f"({track.duration_ms} ms)\n"
            )
    else:
        output_stream.write(
            "Sin conexion activa a Spotify Web API ni pista en el catalogo local de ejemplo: "
            "no se ha realizado descarga real.\n"
        )
    active_cfg = config if config is not None else load_config()
    if active_cfg.db_path.exists():
        db = Database(active_cfg.db_path)
        uri_key = f"spotify:{target.kind}:{target.spotify_id}"
        if db.is_track_downloaded(target.spotify_id) or db.is_track_downloaded(uri_key):
            output_stream.write(f"Estado en libreria local ({active_cfg.db_path}): registrada\n")


def _handle_youtube(
    input_stream: TextIO,
    output_stream: TextIO,
    ytdlp_runner: YtdlpCommandRunner,
) -> None:
    artist = _read_line("Artista a buscar en YouTube: ", input_stream, output_stream)
    title = _read_line("Titulo o pista a buscar en YouTube: ", input_stream, output_stream)
    searcher = YtdlpSearcher(runner=ytdlp_runner, limit=5)
    try:
        candidates = searcher.search(artist=artist, title=title)
    except Exception as exc:
        output_stream.write(f"No se pudo completar la consulta en YouTube: {exc}\n")
        return

    if not candidates:
        output_stream.write("YouTube no devolvio candidatos para esa busqueda.\n")
        return

    for idx, cand in enumerate(candidates, start=1):
        link = getattr(cand, "url", None) or getattr(cand, "uri", "")
        suffix = f" | {link}" if link else ""
        output_stream.write(
            f"{idx}. {cand.title} | fuente={cand.source} | "
            f"bitrate={cand.bitrate_kbps}kbps{suffix}\n"
        )


def _handle_mix_check(
    input_stream: TextIO,
    output_stream: TextIO,
    config: AppConfig | None = None,
) -> None:
    bpm_raw = _read_line("BPM actual en deck (ej. 126.0): ", input_stream, output_stream)
    camelot = _read_line("Tonalidad Camelot actual (ej. 8A): ", input_stream, output_stream).upper()
    try:
        current_bpm = float(bpm_raw)
    except ValueError:
        output_stream.write("BPM invalido; introduce un numero como 126.0.\n")
        return

    active_cfg = config if config is not None else load_config()
    db_candidates = Database(active_cfg.db_path).list_dj_candidates()
    pool = db_candidates if db_candidates else _DEMO_MIX_CANDIDATES
    source_label = "biblioteca SQLite" if db_candidates else "catalogo demo"
    compatible_tracks = suggest_next_tracks(
        current_bpm=current_bpm,
        current_camelot=camelot,
        candidates=pool,
        max_bpm_delta=4.0,
    )
    by_id = {c.track_id: c for c in compatible_tracks}
    raw_suggestions = [
        MixSuggestion(
            track_id=c.track_id,
            bpm_diff=abs(c.bpm - current_bpm),
            harmonic_score=1.0 if c.camelot.strip().upper() == camelot else 0.75,
        )
        for c in compatible_tracks
    ]
    ranked = rank_mix_suggestions(raw_suggestions)
    output_stream.write(
        f"Pinchando a {current_bpm:.1f} BPM ({camelot}) [{source_label}] -> "
        "enganches compatibles:\n"
    )
    if not ranked:
        output_stream.write("Sin enganches dentro de +-4.0 BPM y rueda Camelot.\n")
        return
    for item in ranked:
        cand = by_id.get(item.track_id)
        detail = f" ({cand.title} - {cand.bpm:.1f} BPM, {cand.camelot})" if cand is not None else ""
        output_stream.write(f"  - {format_mix_suggestion(item)}{detail}\n")


def _handle_studio(input_stream: TextIO, output_stream: TextIO) -> None:
    name = _read_line("Nombre del proyecto de estudio: ", input_stream, output_stream)
    bpm_raw = _read_line("Tempo BPM del proyecto (ej. 128.0): ", input_stream, output_stream)
    fmt = (
        _read_line("Formato de salida (wav/mp3/flac): ", input_stream, output_stream).lower()
        or "wav"
    )
    out_dir = _read_line("Carpeta de salida para el plan: ", input_stream, output_stream) or "out"
    try:
        tempo_bpm = float(bpm_raw)
    except ValueError:
        output_stream.write("Tempo invalido; introduce un numero como 128.0.\n")
        return

    project = StudioProject(
        name=name or "sesion_estudio",
        output_format=fmt,
        tempo_bpm=tempo_bpm,
    )
    project = cut_segment(project, source_id="intro_loop", start_sec=0.0, end_sec=8.0)
    project = paste_segment(project, source_id="drop_clip", at_sec=8.0, repeat=2)
    project = merge_tracks(project, ("intro_loop", "drop_clip"), crossfade_sec=1.5)

    output_stream.write(f"{format_studio_report(project)}\n")
    export_bundle = run_export_workflow(project, output_dir=out_dir)
    formatted = export_bundle.get("formatted")
    raw_res = export_bundle.get("result")
    if isinstance(raw_res, dict):
        status = raw_res.get("status") or "listo"
        out_path = raw_res.get("output_path") or out_dir
    else:
        status = getattr(raw_res, "status", None) or "listo"
        out_path = getattr(raw_res, "output_path", None) or out_dir
    if formatted:
        output_stream.write(f"{formatted}\n")
    output_stream.write(f"Plan de estudio preparado -> estado={status} | salida={out_path}\n")


def run_interactive_app(
    input_stream: TextIO,
    output_stream: TextIO,
    ytdlp_runner: YtdlpCommandRunner | None = None,
    config: AppConfig | None = None,
) -> None:
    runner = ytdlp_runner if ytdlp_runner is not None else SubprocessYtdlpRunner()
    active_cfg = config if config is not None else load_config()
    while True:
        output_stream.write(
            "\n=== mantekaseek APP (Modo Interactivo) ===\n"
            "1) Ver presentacion de la app\n"
            "2) Spotify (validar enlace y consultar pistas)\n"
            "3) YouTube (buscar pistas con yt-dlp)\n"
            "4) Poner musica y ver como engancha (BPM + Camelot)\n"
            "5) Mini Studio (cortar/pegar/mezclar y plan de exportacion)\n"
            "0) Salir\n"
        )
        choice = _read_line("Elige una opcion: ", input_stream, output_stream)
        if choice == "0":
            output_stream.write("Hasta la proxima sesion.\n")
            return
        if choice == "1":
            _handle_presentation(output_stream)
        elif choice == "2":
            _handle_spotify(input_stream, output_stream, config=active_cfg)
        elif choice == "3":
            _handle_youtube(input_stream, output_stream, runner)
        elif choice == "4":
            _handle_mix_check(input_stream, output_stream, config=active_cfg)
        elif choice == "5":
            _handle_studio(input_stream, output_stream)
        else:
            output_stream.write("Opcion no reconocida; elige entre 0 y 5.\n")


def run_interactive_analyze(
    directory: str | Path,
    *,
    db_path: str | Path = "mantekaseek.sqlite3",
) -> dict[str, object]:
    from mantekaseek.core.database import Database
    from mantekaseek.library.analyzer import analyze_directory

    db = Database(Path(db_path))
    db.initialize()
    tracks = analyze_directory(Path(directory), db=db)
    return {
        "analyzed_count": len(tracks),
        "db_path": str(db_path),
        "tracks": tracks,
    }


def run_interactive_set_build(
    *,
    db_path: str | Path = "mantekaseek.sqlite3",
    length: int = 4,
    curve: str = "journey",
    start_bpm: float | None = None,
    start_camelot: str | None = None,
    max_bpm_delta: float = 5.0,
) -> list[object]:
    from mantekaseek.core.database import Database
    from mantekaseek.dj.set_builder import build_auto_set

    pool = []
    db_file = Path(db_path)
    if db_file.exists():
        db = Database(db_file)
        db.initialize()
        pool = db.list_dj_candidates()
    return build_auto_set(
        pool,
        length=length,
        start_bpm=start_bpm,
        start_camelot=start_camelot,
        curve=curve,
        max_bpm_delta=max_bpm_delta,
    )


def run_interactive_set_build_report(
    *,
    db_path: str | Path = "mantekaseek.sqlite3",
    length: int = 4,
    curve: str = "journey",
    start_bpm: float | None = None,
    start_camelot: str | None = None,
    max_bpm_delta: float = 5.0,
) -> dict[str, object]:
    from mantekaseek.dj.set_builder import build_set_transitions, format_set_transition

    tracks = run_interactive_set_build(
        db_path=db_path,
        length=length,
        curve=curve,
        start_bpm=start_bpm,
        start_camelot=start_camelot,
        max_bpm_delta=max_bpm_delta,
    )
    transitions = build_set_transitions(tracks)  # type: ignore[arg-type]
    return {
        "tracks": tracks,
        "transitions": transitions,
        "formatted_transitions": [format_set_transition(r) for r in transitions],
    }


def run_interactive_studio_stems(
    project_name: str,
    stems: list[tuple[str, float, float, int]],
    *,
    output_format: str = "wav",
    tempo_bpm: float = 126.0,
    crossfade_sec: float = 0.0,
    output_dir: str | Path = "out",
) -> dict[str, object]:
    from mantekaseek.studio.editor import build_export_plan, summarize_studio_project
    from mantekaseek.studio.stems_bridge import StemClip, send_stems_to_studio

    clips = [
        StemClip(stem_id=sid, start_sec=start, end_sec=end, repeat=rep)
        for sid, start, end, rep in stems
    ]
    project = send_stems_to_studio(
        clips,
        project_name=project_name,
        output_format=output_format,
        tempo_bpm=tempo_bpm,
        crossfade_sec=crossfade_sec,
    )
    plan = build_export_plan(project, output_dir=str(output_dir))
    return {
        "summary": summarize_studio_project(project),
        "export_plan": plan,
        "project": project,
    }


def build_live_set_hud(
    dj_set: list[Any],
    *,
    current_index: int = 0,
    curve: str = "journey",
) -> dict[str, Any]:
    """Construye una vista de control/cabina en tiempo real para una sesion DJ."""
    from mantekaseek.dj.set_builder import build_set_transitions

    if not dj_set:
        return {
            "curve": curve,
            "index": 0,
            "total": 0,
            "now_playing": None,
            "next_up": None,
            "transition": None,
            "bpm_map": "",
            "avg_score": 0.0,
        }

    clamped_idx = max(0, min(int(current_index), len(dj_set) - 1))
    curr = dj_set[clamped_idx]
    nxt = dj_set[clamped_idx + 1] if clamped_idx + 1 < len(dj_set) else None
    transitions = build_set_transitions(dj_set)
    active_transition = transitions[clamped_idx] if clamped_idx < len(transitions) else None
    avg_score = (
        round(sum(t.compatibility_score for t in transitions) / len(transitions), 1)
        if transitions
        else 100.0
    )
    bpm_map = " -> ".join(f"{float(t.bpm):.1f}({str(t.camelot).strip().upper()})" for t in dj_set)

    return {
        "curve": curve,
        "index": clamped_idx,
        "total": len(dj_set),
        "now_playing": {
            "track_id": curr.track_id,
            "artist": getattr(curr, "artist", ""),
            "title": curr.title,
            "bpm": float(curr.bpm),
            "camelot": str(curr.camelot).strip().upper(),
        },
        "next_up": (
            {
                "track_id": nxt.track_id,
                "artist": getattr(nxt, "artist", ""),
                "title": nxt.title,
                "bpm": float(nxt.bpm),
                "camelot": str(nxt.camelot).strip().upper(),
            }
            if nxt is not None
            else None
        ),
        "transition": active_transition,
        "bpm_map": bpm_map,
        "avg_score": avg_score,
    }


def format_live_set_hud(hud: dict[str, Any]) -> str:
    """Formatea la vista de cabina en una salida compacta de lectura rapida."""
    if not hud or not hud.get("now_playing"):
        return "HUD CABINA: sin pistas en el set"

    now = hud["now_playing"]
    nxt = hud.get("next_up")
    trans = hud.get("transition")
    idx_num = int(hud["index"]) + 1
    total_num = int(hud["total"])
    curve_name = str(hud["curve"])
    score_val = float(hud["avg_score"])
    bpm_map = str(hud["bpm_map"])

    header = f"HUD [{idx_num}/{total_num}] curva={curve_name} score_medio={score_val:.1f}/100"
    now_line = (
        f"NOW: {now['track_id']} - {now['artist']} - {now['title']} "
        f"({now['bpm']:.1f} BPM | {now['camelot']})"
    )
    if nxt is None or trans is None:
        return f"{header}\n{now_line}\nNEXT: fin de set\nMAPA: {bpm_map}"

    next_line = (
        f"NEXT: {nxt['track_id']} - {nxt['artist']} - {nxt['title']} "
        f"({nxt['bpm']:.1f} BPM | {nxt['camelot']}) | "
        f"delta={trans.bpm_delta:+.1f} | frase={trans.phrase_bars}c | {trans.mix_suggestion}"
    )
    return f"{header}\n{now_line}\n{next_line}\nMAPA: {bpm_map}"
