"""Exportadores de sets y cue points para Rekordbox XML y Denon Engine DJ."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from mantekaseek.dj.mixer import TrackCandidateDJ


@dataclass(frozen=True)
class ExportedCueMarker:
    name: str
    slot: int
    seconds: float
    color_rgb: tuple[int, int, int]


@dataclass(frozen=True)
class ExportPackageSummary:
    playlist_name: str
    track_count: int
    fmt: str
    xml_path: str | None
    engine_path: str | None


def compute_phrase_cues(bpm: float) -> tuple[ExportedCueMarker, ...]:
    """Calcula Hot Cues (A, B, C) y Memory Cue basados en frases de 16 compases."""
    safe_bpm = max(60.0, float(bpm))
    bar_sec = 4.0 * (60.0 / safe_bpm)
    return (
        ExportedCueMarker("INTRO / MIX-IN", 0, 0.0, (40, 226, 20)),
        ExportedCueMarker("DROP / PHRASE 16", 1, round(16.0 * bar_sec, 3), (255, 140, 0)),
        ExportedCueMarker("MIX-OUT / PHRASE 48", 2, round(48.0 * bar_sec, 3), (230, 30, 45)),
        ExportedCueMarker("MEMORY PHRASE", -1, round(32.0 * bar_sec, 3), (0, 180, 255)),
    )


def build_rekordbox_xml(
    tracks: Sequence[TrackCandidateDJ],
    playlist_name: str = "MARTILLOHAMER Set",
) -> str:
    """Construye un documento XML compatible con Pioneer Rekordbox / CDJ-3000."""
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(
        root,
        "PRODUCT",
        Name="rekordbox",
        Version="6.8.0",
        Company="AlphaTheta / MARTILLOHAMER",
    )
    collection = ET.SubElement(root, "COLLECTION", Entries=str(len(tracks)))

    track_keys: list[str] = []
    for idx, trk in enumerate(tracks, start=1):
        key_id = str(idx)
        track_keys.append(key_id)
        safe_bpm = max(60.0, float(trk.bpm))
        bar_sec = 4.0 * (60.0 / safe_bpm)
        total_time = int(round(64.0 * bar_sec))
        artist = getattr(trk, "artist", "MARTILLOHAMER") or "MARTILLOHAMER"
        location = getattr(
            trk,
            "path",
            f"file://localhost/tracks/{trk.track_id}.wav",
        )
        t_el = ET.SubElement(
            collection,
            "TRACK",
            TrackID=key_id,
            Name=str(trk.title),
            Artist=str(artist),
            Genre="Club / Electronic",
            TotalTime=str(total_time),
            AverageBpm=f"{safe_bpm:.2f}",
            Tonality=str(trk.camelot),
            Location=str(location),
        )
        ET.SubElement(
            t_el,
            "TEMPO",
            Inizio="0.000",
            Bpm=f"{safe_bpm:.2f}",
            Metro="4/4",
            Battito="1",
        )
        for cue in compute_phrase_cues(safe_bpm):
            r, g, b = cue.color_rgb
            ET.SubElement(
                t_el,
                "POSITION_MARK",
                Name=cue.name,
                Type="0",
                Start=f"{cue.seconds:.3f}",
                Num=str(cue.slot),
                Red=str(r),
                Green=str(g),
                Blue=str(b),
            )

    playlists = ET.SubElement(root, "PLAYLISTS")
    root_folder = ET.SubElement(playlists, "NODE", Type="0", Name="ROOT", Count="1")
    brand_folder = ET.SubElement(root_folder, "NODE", Type="0", Name="MARTILLOHAMER", Count="1")
    pl_node = ET.SubElement(
        brand_folder,
        "NODE",
        Name=playlist_name,
        Type="1",
        KeyType="0",
        Entries=str(len(track_keys)),
    )
    for key_id in track_keys:
        ET.SubElement(pl_node, "TRACK", Key=key_id)

    ET.indent(root, space="  ")
    xml_body = ET.tostring(root, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_body}\n'


def build_engine_dj_manifest(
    tracks: Sequence[TrackCandidateDJ],
    playlist_name: str = "MARTILLOHAMER Set",
) -> dict[str, object]:
    """Construye el manifiesto JSON estructurado para Denon Engine DJ."""
    entries: list[dict[str, object]] = []
    for idx, trk in enumerate(tracks, start=1):
        cues = [
            {
                "name": c.name,
                "slot": c.slot,
                "seconds": c.seconds,
                "rgb": list(c.color_rgb),
            }
            for c in compute_phrase_cues(trk.bpm)
        ]
        entries.append(
            {
                "index": idx,
                "id": getattr(trk, "track_id", getattr(trk, "id", f"track_{idx}")),
                "title": trk.title,
                "bpm": round(float(trk.bpm), 2),
                "camelot": trk.camelot,
                "cues": cues,
            }
        )
    return {
        "schema": "martillohamer.engine_dj.v1",
        "playlist": playlist_name,
        "track_count": len(entries),
        "tracks": entries,
    }


def export_set_package(
    tracks: Sequence[TrackCandidateDJ],
    output_path: str | Path,
    fmt: str = "rekordbox",
    playlist_name: str = "MARTILLOHAMER Set",
) -> ExportPackageSummary:
    """Exporta el set a Rekordbox XML y opcionalmente al manifiesto Engine DJ."""
    norm_fmt = fmt.strip().lower()
    if norm_fmt not in {"rekordbox", "engine", "both"}:
        raise ValueError(f"Formato no soportado: {fmt}")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    xml_written: str | None = None
    engine_written: str | None = None

    if norm_fmt in {"rekordbox", "both"}:
        xml_target = out if out.suffix.lower() == ".xml" else out.with_suffix(".xml")
        xml_target.write_text(
            build_rekordbox_xml(tracks, playlist_name=playlist_name),
            encoding="utf-8",
        )
        xml_written = str(xml_target)

    if norm_fmt in {"engine", "both"}:
        eng_target = out.with_suffix(".engine.json") if norm_fmt == "both" else out
        eng_target.write_text(
            json.dumps(
                build_engine_dj_manifest(tracks, playlist_name=playlist_name),
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        engine_written = str(eng_target)

    return ExportPackageSummary(
        playlist_name=playlist_name,
        track_count=len(tracks),
        fmt=norm_fmt,
        xml_path=xml_written,
        engine_path=engine_written,
    )


def format_export_summary(summary: ExportPackageSummary) -> str:
    """Formatea un resumen legible para consola de la exportacion realizada."""
    lines = [
        f"Exportacion DJ completada: {summary.playlist_name} ({summary.track_count} pistas)",
        f"Formato: {summary.fmt}",
    ]
    if summary.xml_path:
        lines.append(f"Rekordbox XML: {summary.xml_path}")
    if summary.engine_path:
        lines.append(f"Engine DJ JSON: {summary.engine_path}")
    return "\n".join(lines)
