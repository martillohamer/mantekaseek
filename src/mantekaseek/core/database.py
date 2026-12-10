import sqlite3
from pathlib import Path

from mantekaseek.dj.mixer import TrackCandidateDJ


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tracks (
                    track_id TEXT PRIMARY KEY,
                    artist TEXT NOT NULL,
                    title TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    downloaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    bpm REAL,
                    camelot TEXT,
                    lufs REAL
                )
                """
            )
            existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(tracks)").fetchall()}
            if "bpm" not in existing_cols:
                conn.execute("ALTER TABLE tracks ADD COLUMN bpm REAL")
            if "camelot" not in existing_cols:
                conn.execute("ALTER TABLE tracks ADD COLUMN camelot TEXT")
            if "lufs" not in existing_cols:
                conn.execute("ALTER TABLE tracks ADD COLUMN lufs REAL")
            conn.commit()

    def is_track_downloaded(self, track_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM tracks WHERE track_id = ? LIMIT 1",
                (track_id,),
            ).fetchone()
        return row is not None

    def mark_track_downloaded(
        self,
        track_id: str,
        artist: str,
        title: str,
        file_path: str,
    ) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO tracks (track_id, artist, title, file_path)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    artist = excluded.artist,
                    title = excluded.title,
                    file_path = excluded.file_path
                """,
                (track_id, artist, title, file_path),
            )
            conn.commit()

    def upsert_analyzed_track(
        self,
        track_id: str,
        artist: str,
        title: str,
        file_path: str,
        bpm: float | None = None,
        camelot: str | None = None,
        lufs: float | None = None,
    ) -> None:
        self.initialize()
        clean_camelot = camelot.strip().upper() if camelot else None
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO tracks (track_id, artist, title, file_path, bpm, camelot, lufs)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    artist = excluded.artist,
                    title = excluded.title,
                    file_path = excluded.file_path,
                    bpm = COALESCE(excluded.bpm, tracks.bpm),
                    camelot = COALESCE(excluded.camelot, tracks.camelot),
                    lufs = COALESCE(excluded.lufs, tracks.lufs)
                """,
                (track_id, artist, title, file_path, bpm, clean_camelot, lufs),
            )
            conn.commit()

    def list_dj_candidates(self) -> list[TrackCandidateDJ]:
        if not self.db_path.exists():
            return []
        self.initialize()
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT track_id, artist, title, bpm, camelot
                FROM tracks
                WHERE bpm IS NOT NULL AND camelot IS NOT NULL AND TRIM(camelot) != ''
                ORDER BY artist, title
                """
            ).fetchall()
        candidates: list[TrackCandidateDJ] = []
        for track_id, artist, title, bpm, camelot in rows:
            label = f"{artist} - {title}".strip(" -") if artist else title
            candidates.append(
                TrackCandidateDJ(
                    track_id=str(track_id),
                    title=str(label),
                    bpm=float(bpm),
                    camelot=str(camelot).strip().upper(),
                )
            )
        return candidates
