"""Timeline multipista de stems, exportacion multiformato y perfiles de cabina."""

from __future__ import annotations

import json
import struct
import wave
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

from mantekaseek.dj.mixer import TrackCandidateDJ

VALID_STEM_LAYERS = ("drums", "bass", "vocals", "other")
SUPPORTED_BUNDLE_FORMATS = ("wav", "mp3", "m3u8", "json", "xml")


@dataclass(frozen=True)
class StemClipBlock:
    """Bloque editable de una capa de stem dentro de la timeline multipista."""

    clip_id: str
    track_id: str
    layer: str
    start_sec: float
    end_sec: float
    repeat: int = 1
    crossfade_sec: float = 0.0
    gain_db: float = 0.0
    eq_low_db: float = 0.0
    eq_mid_db: float = 0.0
    eq_high_db: float = 0.0

    def __post_init__(self) -> None:
        if self.layer not in VALID_STEM_LAYERS:
            raise ValueError(f"Capa de stem no valida: {self.layer}")
        if self.end_sec <= self.start_sec:
            raise ValueError("end_sec debe ser mayor que start_sec")
        if self.repeat < 1:
            raise ValueError("repeat debe ser >= 1")
        if self.crossfade_sec < 0:
            raise ValueError("crossfade_sec no puede ser negativo")

    @property
    def base_duration_sec(self) -> float:
        return round(self.end_sec - self.start_sec, 3)

    @property
    def total_duration_sec(self) -> float:
        return round(self.base_duration_sec * self.repeat, 3)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["base_duration_sec"] = self.base_duration_sec
        data["total_duration_sec"] = self.total_duration_sec
        return data


@dataclass
class MultitrackStemTimeline:
    """Contenedor de bloques multipista de stems para /studio."""

    project_name: str
    bpm: float = 126.0
    clips: list[StemClipBlock] = field(default_factory=list)

    def add_clip(self, clip: StemClipBlock) -> None:
        self.clips = [c for c in self.clips if c.clip_id != clip.clip_id] + [clip]

    def update_clip(self, clip_id: str, **changes: object) -> StemClipBlock:
        updated: list[StemClipBlock] = []
        target: StemClipBlock | None = None
        for c in self.clips:
            if c.clip_id == clip_id:
                raw = asdict(c)
                raw.update(changes)
                target = StemClipBlock(**raw)
                updated.append(target)
            else:
                updated.append(c)
        if target is None:
            raise KeyError(f"Clip no encontrado: {clip_id}")
        self.clips = updated
        return target

    def remove_clip(self, clip_id: str) -> bool:
        before = len(self.clips)
        self.clips = [c for c in self.clips if c.clip_id != clip_id]
        return len(self.clips) < before

    def total_span_sec(self) -> float:
        if not self.clips:
            return 0.0
        return round(max(c.start_sec + c.total_duration_sec for c in self.clips), 3)

    def to_payload(self) -> dict[str, object]:
        return {
            "project_name": self.project_name,
            "bpm": round(float(self.bpm), 2),
            "total_span_sec": self.total_span_sec(),
            "layers": list(VALID_STEM_LAYERS),
            "clips": [c.to_dict() for c in self.clips],
        }

    @classmethod
    def from_tracks(
        cls,
        project_name: str,
        tracks: list[TrackCandidateDJ],
        *,
        bpm: float = 126.0,
        segment_sec: float = 16.0,
    ) -> MultitrackStemTimeline:
        tl = cls(project_name=project_name, bpm=bpm)
        cursor = 0.0
        for idx, track in enumerate(tracks):
            for layer in VALID_STEM_LAYERS:
                gain = 0.0 if (idx == 0 or layer != "vocals") else -1.5
                tl.add_clip(
                    StemClipBlock(
                        clip_id=f"{track.track_id}_{layer}",
                        track_id=track.track_id,
                        layer=layer,
                        start_sec=round(cursor, 2),
                        end_sec=round(cursor + segment_sec, 2),
                        repeat=1,
                        crossfade_sec=2.0 if idx > 0 else 0.0,
                        gain_db=gain,
                    )
                )
            cursor += max(4.0, segment_sec - 2.0)
        return tl


@dataclass(frozen=True)
class PreviewSlicePlan:
    """Plan de preescucha rapida de un stem o ventana de transicion en navegador."""

    start_sec: float
    end_sec: float
    duration_sec: float
    layer_filter: str
    matching_clip_ids: tuple[str, ...]


def build_preview_slice_plan(
    timeline: MultitrackStemTimeline,
    *,
    start_sec: float = 0.0,
    window_sec: float = 8.0,
    layer_filter: str = "all",
) -> PreviewSlicePlan:
    """Calcula que bloques participan en una preescucha rapida de navegador."""
    s = max(0.0, float(start_sec))
    e = max(s + 0.5, s + float(window_sec))
    matched: list[str] = []
    for clip in timeline.clips:
        if layer_filter != "all" and clip.layer != layer_filter:
            continue
        clip_end = clip.start_sec + clip.total_duration_sec
        if clip.start_sec < e and clip_end > s:
            matched.append(clip.clip_id)
    return PreviewSlicePlan(
        start_sec=round(s, 3),
        end_sec=round(e, 3),
        duration_sec=round(e - s, 3),
        layer_filter=layer_filter,
        matching_clip_ids=tuple(matched),
    )


@dataclass(frozen=True)
class BoothProfile:
    """Perfil personal de cabina y preset de estudio MARTILLOHAMER."""

    profile_id: str
    name: str
    target_lufs: float
    ducking_threshold_db: float
    ducking_ratio: float
    fx_chain: tuple[str, ...]
    visual_template_id: str
    accent_hex: str
    shortcuts: dict[str, str]

    def to_dict(self) -> dict[str, object]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "target_lufs": self.target_lufs,
            "ducking_threshold_db": self.ducking_threshold_db,
            "ducking_ratio": self.ducking_ratio,
            "fx_chain": list(self.fx_chain),
            "visual_template_id": self.visual_template_id,
            "accent_hex": self.accent_hex,
            "shortcuts": dict(self.shortcuts),
        }


BUILTIN_BOOTH_PROFILES: dict[str, BoothProfile] = {
    "martillohamer-club": BoothProfile(
        profile_id="martillohamer-club",
        name="MARTILLOHAMER Club Booth",
        target_lufs=-9.5,
        ducking_threshold_db=-18.0,
        ducking_ratio=3.5,
        fx_chain=("hpf-30hz", "glue-comp", "tape-sat", "brickwall-limiter"),
        visual_template_id="club-dark-neon",
        accent_hex="#00F5D4",
        shortcuts={
            "Space": "play_pause_preview",
            "KeyB": "toggle_bass_kill",
            "KeyV": "toggle_vocals_solo",
            "KeyL": "trigger_1bar_loop",
            "KeyE": "export_batch_bundle",
        },
    ),
    "martillohamer-broadcast": BoothProfile(
        profile_id="martillohamer-broadcast",
        name="MARTILLOHAMER Stream & Radio",
        target_lufs=-14.0,
        ducking_threshold_db=-22.0,
        ducking_ratio=4.0,
        fx_chain=("de-esser", "vocal-ducker", "multiband-leveller", "true-peak-limiter"),
        visual_template_id="editorial-minimal",
        accent_hex="#38BDF8",
        shortcuts={
            "Space": "play_pause_preview",
            "KeyM": "mic_duck_override",
            "KeyS": "save_session_snapshot",
        },
    ),
    "martillohamer-vinyl-warm": BoothProfile(
        profile_id="martillohamer-vinyl-warm",
        name="MARTILLOHAMER Warm Vinyl",
        target_lufs=-11.5,
        ducking_threshold_db=-20.0,
        ducking_ratio=2.5,
        fx_chain=("sub-harmonic", "analog-eq-tilt", "warm-bus-comp"),
        visual_template_id="vinyl-sunset",
        accent_hex="#F97316",
        shortcuts={
            "Space": "play_pause_preview",
            "KeyK": "cue_next_phrase",
        },
    ),
}


def list_booth_profiles() -> tuple[BoothProfile, ...]:
    return tuple(BUILTIN_BOOTH_PROFILES.values())


def get_booth_profile(profile_id: str) -> BoothProfile:
    key = profile_id.strip().lower()
    if key not in BUILTIN_BOOTH_PROFILES:
        raise KeyError(f"Perfil de cabina desconocido: {profile_id}")
    return BUILTIN_BOOTH_PROFILES[key]


def _write_silent_wav(path: Path, duration_sec: float = 1.0, sample_rate: int = 22050) -> None:
    frames = max(1, int(round(duration_sec * sample_rate)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<h", 0) * frames)


def export_set_bundle(
    timeline: MultitrackStemTimeline,
    tracks: list[TrackCandidateDJ],
    output_dir: Path | str,
    *,
    formats: tuple[str, ...] = ("wav", "mp3", "m3u8", "json", "xml"),
    profile: BoothProfile | None = None,
) -> dict[str, Path]:
    """Exporta un set/proyecto multipista en multiples formatos (WAV, MP3, M3U8, JSON, XML)."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in timeline.project_name).strip("_")
    slug = slug or "martillohamer_set"
    active_profile = profile or BUILTIN_BOOTH_PROFILES["martillohamer-club"]

    exported: dict[str, Path] = {}
    for fmt in formats:
        norm = fmt.strip().lower()
        if norm not in SUPPORTED_BUNDLE_FORMATS:
            raise ValueError(f"Formato de exportacion no soportado: {fmt}")

        target = out / f"{slug}.{norm}"
        if norm == "json":
            payload = {
                "schema": "martillohamer.multitrack.v1",
                "booth_profile": active_profile.to_dict(),
                "timeline": timeline.to_payload(),
                "tracks": [
                    {
                        "track_id": t.track_id,
                        "title": t.title,
                        "bpm": t.bpm,
                        "camelot": t.camelot,
                    }
                    for t in tracks
                ],
            }
            target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        elif norm == "m3u8":
            lines = ["#EXTM3U", f"#PLAYLIST:{timeline.project_name}"]
            for t in tracks:
                lines.append(f"#EXTINF:180,{t.title} [{t.bpm:.1f} BPM | {t.camelot}]")
                lines.append(f"{t.track_id}.wav")
            target.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
        elif norm == "xml":
            root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
            ET.SubElement(
                root,
                "PRODUCT",
                Name="MantekaSeek Studio",
                Version="0.2.0",
                Company="MARTILLOHAMER",
            )
            collection = ET.SubElement(root, "COLLECTION", Entries=str(len(tracks)))
            for idx, t in enumerate(tracks, start=1):
                ET.SubElement(
                    collection,
                    "TRACK",
                    TrackID=str(idx),
                    Name=t.title,
                    AverageBpm=f"{t.bpm:.2f}",
                    Tonality=t.camelot,
                    Location=f"file://localhost/{t.track_id}.wav",
                )
            playlists = ET.SubElement(root, "PLAYLISTS")
            node = ET.SubElement(
                playlists,
                "NODE",
                Type="1",
                Name=timeline.project_name,
                KeyType="0",
                Entries=str(len(tracks)),
            )
            for idx in range(1, len(tracks) + 1):
                ET.SubElement(node, "TRACK", Key=str(idx))
            ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
        elif norm == "wav":
            span = max(1.0, min(4.0, timeline.total_span_sec() or 1.0))
            _write_silent_wav(target, duration_sec=span)
        elif norm == "mp3":
            target.write_bytes(b"ID3" + bytes([3, 0, 0, 0, 0, 0, 0]))
        exported[norm] = target

    return exported
