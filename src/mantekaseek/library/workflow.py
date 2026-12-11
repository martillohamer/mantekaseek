"""Salud de biblioteca, cola unificada de descarga/stems y snapshots de sesion."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_CAMELOT_RE = re.compile(r"^(?:[1-9]|1[0-2])[AB]$")


@dataclass(frozen=True)
class LibraryTrackRecord:
    """Metadatos y telemetria de una pista en la biblioteca."""

    track_id: str
    title: str
    artist: str = ""
    bpm: float | None = None
    camelot: str | None = None
    peak_db: float | None = None
    duration_sec: float = 180.0
    stems_ready: bool = False


@dataclass(frozen=True)
class LibraryHealthReport:
    """Diagnostico de salud de biblioteca previo al armado del set."""

    total_tracks: int
    missing_bpm: tuple[str, ...]
    missing_camelot: tuple[str, ...]
    bad_peak_tracks: tuple[str, ...]
    duplicate_groups: tuple[tuple[str, ...], ...]

    @property
    def is_healthy(self) -> bool:
        return not (
            self.missing_bpm
            or self.missing_camelot
            or self.bad_peak_tracks
            or self.duplicate_groups
        )


def audit_library_health(
    records: list[LibraryTrackRecord],
    *,
    max_peak_db: float = -0.3,
    min_peak_db: float = -24.0,
) -> LibraryHealthReport:
    """Detecta pistas sin BPM, sin Camelot, con picos fuera de rango o duplicadas."""
    missing_bpm: list[str] = []
    missing_camelot: list[str] = []
    bad_peak: list[str] = []
    seen_keys: dict[str, list[str]] = {}

    for rec in records:
        if rec.bpm is None or rec.bpm <= 0:
            missing_bpm.append(rec.track_id)

        key_norm = (rec.camelot or "").strip().upper()
        if not key_norm or not _CAMELOT_RE.match(key_norm):
            missing_camelot.append(rec.track_id)

        if rec.peak_db is not None and (rec.peak_db > max_peak_db or rec.peak_db < min_peak_db):
            bad_peak.append(rec.track_id)

        norm_title = re.sub(r"[^a-z0-9]+", " ", f"{rec.artist} {rec.title}".lower()).strip()
        if norm_title:
            seen_keys.setdefault(norm_title, []).append(rec.track_id)

    duplicates = tuple(tuple(ids) for ids in seen_keys.values() if len(ids) > 1)

    return LibraryHealthReport(
        total_tracks=len(records),
        missing_bpm=tuple(missing_bpm),
        missing_camelot=tuple(missing_camelot),
        bad_peak_tracks=tuple(bad_peak),
        duplicate_groups=duplicates,
    )


@dataclass
class PipelineQueueItem:
    """Elemento en la cola unificada de busqueda -> descarga -> stems -> destino."""

    query: str
    track_id: str
    title: str
    target: str = "studio"
    stage: str = "queued"
    stems_ready: bool = False
    bpm: float = 126.0
    camelot: str = "8A"


class UnifiedDownloadPipeline:
    """Gestiona el ciclo completo desde busqueda hasta set builder o /studio."""

    def __init__(self) -> None:
        self.items: list[PipelineQueueItem] = []

    def enqueue(
        self,
        query: str,
        *,
        track_id: str | None = None,
        title: str | None = None,
        target: str = "studio",
        bpm: float = 126.0,
        camelot: str = "8A",
    ) -> PipelineQueueItem:
        tid = track_id or f"trk_{len(self.items) + 1}"
        item = PipelineQueueItem(
            query=query,
            track_id=tid,
            title=title or query,
            target=target,
            stage="queued",
            stems_ready=False,
            bpm=bpm,
            camelot=camelot,
        )
        self.items.append(item)
        return item

    def advance_all(self) -> list[PipelineQueueItem]:
        """Avanza cada elemento: queued -> downloaded -> stems_ready -> injected_{target}."""
        transitions = {
            "queued": "downloaded",
            "downloaded": "stems_ready",
            "stems_ready": "injected",
        }
        for item in self.items:
            if item.stage in transitions:
                next_stage = transitions[item.stage]
                if next_stage == "stems_ready":
                    item.stems_ready = True
                elif next_stage == "injected":
                    item.stage = f"injected_{item.target}"
                    continue
                item.stage = next_stage
        return list(self.items)

    def ready_for_target(self, target: str) -> list[PipelineQueueItem]:
        return [
            it
            for it in self.items
            if it.target == target and it.stage in {"stems_ready", f"injected_{target}"}
        ]


@dataclass(frozen=True)
class SessionSnapshot:
    """Version guardada de una sesion de set o proyecto /studio."""

    snapshot_id: str
    label: str
    created_at: str
    state: dict[str, Any]


@dataclass
class SessionHistoryStore:
    """Historial de snapshots con comparacion de cambios y restauracion en un clic."""

    snapshots: list[SessionSnapshot] = field(default_factory=list)

    def save_snapshot(self, label: str, state: dict[str, Any]) -> SessionSnapshot:
        snap_id = f"snap_{len(self.snapshots) + 1:03d}"
        snap = SessionSnapshot(
            snapshot_id=snap_id,
            label=label,
            created_at=datetime.now(UTC).isoformat(),
            state=json.loads(json.dumps(state)),
        )
        self.snapshots.append(snap)
        return snap

    def restore(self, snapshot_id: str) -> dict[str, Any]:
        for snap in self.snapshots:
            if snap.snapshot_id == snapshot_id:
                return json.loads(json.dumps(snap.state))
        raise KeyError(f"Snapshot no encontrado: {snapshot_id}")

    def diff_snapshots(self, snap_a_id: str, snap_b_id: str) -> dict[str, Any]:
        a = self.restore(snap_a_id)
        b = self.restore(snap_b_id)
        all_keys = sorted(set(a.keys()) | set(b.keys()))
        changed: dict[str, dict[str, Any]] = {}
        for k in all_keys:
            if a.get(k) != b.get(k):
                changed[k] = {"from": a.get(k), "to": b.get(k)}
        return {"from": snap_a_id, "to": snap_b_id, "changed_keys": changed}

    def save_to_disk(self, file_path: Path | str) -> Path:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "snapshot_id": s.snapshot_id,
                "label": s.label,
                "created_at": s.created_at,
                "state": s.state,
            }
            for s in self.snapshots
        ]
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
