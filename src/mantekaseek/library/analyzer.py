import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from mantekaseek.core.database import Database
from mantekaseek.library.keys import key_to_camelot
from mantekaseek.library.level_probe import FfmpegRunner, parse_loudnorm_output

AUDIO_EXTENSIONS = (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aiff")
_CAMELOT_CYCLE = (
    "8A",
    "9A",
    "10A",
    "11A",
    "12A",
    "1A",
    "2A",
    "3A",
    "4A",
    "5A",
    "6A",
    "7A",
)


@dataclass(frozen=True)
class TrackAnalysisResult:
    track_id: str
    artist: str
    title: str
    file_path: str
    bpm: float
    camelot: str
    lufs: float


def _default_bpm_estimator(path: Path) -> float:
    digest = hashlib.sha256(str(path).encode("utf-8")).digest()
    return round(118.0 + (digest[0] % 18) + (digest[1] / 255.0), 1)


def _default_key_estimator(path: Path) -> str:
    digest = hashlib.sha256(str(path).encode("utf-8")).digest()
    return _CAMELOT_CYCLE[digest[2] % len(_CAMELOT_CYCLE)]


def _default_lufs_probe(path: Path) -> float:
    digest = hashlib.sha256(str(path).encode("utf-8")).digest()
    return round(-14.0 + ((digest[3] % 70) - 35) / 10.0, 1)


@dataclass(frozen=True)
class AudioProbeInfo:
    duration_sec: float
    bitrate_kbps: int
    channels: int


def probe_audio_metadata(
    path: Path,
    *,
    runner: FfmpegRunner | None = None,
) -> AudioProbeInfo:
    size_bytes = path.stat().st_size if path.exists() else 0
    fallback = AudioProbeInfo(
        duration_sec=max(1.0, round(size_bytes / 16000.0, 2)) if size_bytes else 180.0,
        bitrate_kbps=320,
        channels=2,
    )
    if runner is None:
        return fallback
    try:
        raw = runner.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_streams",
                str(path),
            ]
        )
        payload = json.loads(raw)
        streams = payload.get("streams", [])
        audio = next((st for st in streams if st.get("codec_type") == "audio"), None)
        if not audio:
            return fallback
        duration = float(audio.get("duration") or fallback.duration_sec)
        bit_rate_raw = audio.get("bit_rate")
        bitrate = int(int(bit_rate_raw) / 1000) if bit_rate_raw else fallback.bitrate_kbps
        channels = int(audio.get("channels") or fallback.channels)
        return AudioProbeInfo(
            duration_sec=max(0.1, round(duration, 2)),
            bitrate_kbps=max(32, bitrate),
            channels=max(1, channels),
        )
    except Exception:
        return fallback


def probe_lufs_with_ffmpeg(
    path: Path,
    *,
    runner: FfmpegRunner | None = None,
) -> float:
    if runner is None:
        return _default_lufs_probe(path)
    raw = runner.run(
        [
            "ffmpeg",
            "-i",
            str(path),
            "-af",
            "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ]
    )
    info = parse_loudnorm_output(path.stem, raw)
    return info.integrated_lufs


def _parse_artist_title(stem: str) -> tuple[str, str]:
    if " - " in stem:
        artist, title = stem.split(" - ", 1)
        return artist.strip() or "Unknown", title.strip() or stem
    return "Unknown", stem.strip() or "Untitled"


def analyze_directory(
    directory: str | Path,
    *,
    db: Database | None = None,
    recursive: bool = True,
    bpm_estimator: Callable[[Path], float] | None = None,
    key_estimator: Callable[[Path], str] | None = None,
    lufs_probe: Callable[[Path], float] | None = None,
    extensions: tuple[str, ...] = AUDIO_EXTENSIONS,
) -> list[TrackAnalysisResult]:
    root = Path(directory)
    if not root.exists() or not root.is_dir():
        msg = f"Directorio de audio no valido: {directory}"
        raise FileNotFoundError(msg)

    allowed = {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions}
    iterator = root.rglob("*") if recursive else root.glob("*")
    files = sorted(p for p in iterator if p.is_file() and p.suffix.lower() in allowed)

    bpm_fn = bpm_estimator or _default_bpm_estimator
    key_fn = key_estimator or _default_key_estimator
    lufs_fn = lufs_probe or _default_lufs_probe

    if db is not None:
        db.initialize()

    results: list[TrackAnalysisResult] = []
    for file_path in files:
        resolved = str(file_path.resolve())
        track_id = hashlib.sha1(resolved.encode("utf-8")).hexdigest()[:12]
        artist, title = _parse_artist_title(file_path.stem)
        bpm = float(bpm_fn(file_path))
        raw_key = str(key_fn(file_path))
        camelot = (
            raw_key
            if raw_key.endswith(("A", "B")) and raw_key[:-1].isdigit()
            else key_to_camelot(raw_key)
        )
        lufs = float(lufs_fn(file_path))

        item = TrackAnalysisResult(
            track_id=track_id,
            artist=artist,
            title=title,
            file_path=resolved,
            bpm=bpm,
            camelot=camelot,
            lufs=lufs,
        )
        results.append(item)
        if db is not None:
            db.upsert_analyzed_track(
                track_id=item.track_id,
                artist=item.artist,
                title=item.title,
                file_path=item.file_path,
                bpm=item.bpm,
                camelot=item.camelot,
                lufs=item.lufs,
            )

    return results
