"""Pruebas unitarias para salud de biblioteca, cola unificada y snapshots."""

from pathlib import Path

from mantekaseek.library.workflow import (
    LibraryTrackRecord,
    SessionHistoryStore,
    UnifiedDownloadPipeline,
    audit_library_health,
)


def test_audit_library_health_detects_issues_and_duplicates() -> None:
    records = [
        LibraryTrackRecord("1", "Midnight Groove", "Artist X", 126.0, "8A", -1.2),
        LibraryTrackRecord("2", "Midnight Groove", "Artist X", 126.0, "8A", -1.2),
        LibraryTrackRecord("3", "No Bpm Track", "Artist Y", None, "9A", -3.0),
        LibraryTrackRecord("4", "Bad Key Peak", "Artist Z", 128.0, "ZZ", 0.5),
    ]
    report = audit_library_health(records)
    assert not report.is_healthy
    assert report.missing_bpm == ("3",)
    assert report.missing_camelot == ("4",)
    assert report.bad_peak_tracks == ("4",)
    assert report.duplicate_groups == (("1", "2"),)


def test_unified_pipeline_and_session_snapshots(tmp_path: Path) -> None:
    pipe = UnifiedDownloadPipeline()
    pipe.enqueue("Asturias Dub 127", track_id="d1", target="studio", bpm=127.0, camelot="8A")
    pipe.advance_all()
    pipe.advance_all()
    assert len(pipe.ready_for_target("studio")) == 1
    pipe.advance_all()
    assert pipe.items[0].stage == "injected_studio"

    store = SessionHistoryStore()
    s1 = store.save_snapshot("v1 base", {"bpm": 126.0, "tracks": ["t1"]})
    s2 = store.save_snapshot("v2 peak", {"bpm": 128.0, "tracks": ["t1", "t2"]})
    diff = store.diff_snapshots(s1.snapshot_id, s2.snapshot_id)
    assert "bpm" in diff["changed_keys"]
    assert "tracks" in diff["changed_keys"]

    restored = store.restore(s1.snapshot_id)
    assert restored["bpm"] == 126.0

    saved_file = store.save_to_disk(tmp_path / "snapshots.json")
    assert saved_file.exists()
