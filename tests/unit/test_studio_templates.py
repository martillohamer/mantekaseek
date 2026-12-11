"""Pruebas unitarias para el motor de plantillas y presets de presentacion."""

import json
import re

import pytest

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.studio.templates import (
    build_template_payload,
    list_presentation_templates,
    render_live_studio_client_html,
    render_template_output,
)


def _parse_track_lines(lines: str) -> list[str]:
    """Replicate the JS parseTrackLines logic: .split(/\r?\n/)."""
    return [track.strip() for track in re.split(r"\r?\n", lines) if track.strip()]


def test_list_and_build_presentation_templates() -> None:
    specs = list_presentation_templates()
    assert len(specs) == 4
    tracks = [
        TrackCandidateDJ("1", "Intro Groove", 126.0, "8A"),
        TrackCandidateDJ("2", "Peak Hammer", 128.0, "9A"),
    ]
    payload = build_template_payload("showcase-card", tracks, title="Club Oviedo", bpm=127.0)
    assert payload["template_id"] == "showcase-card"
    md = render_template_output(payload, as_json=False)
    assert "# Club Oviedo" in md
    assert "Intro Groove" in md
    assert "## Arco Narrativo Sugerido" in md
    assert "): " in md and "): \n" not in md

    raw_json = render_template_output(payload, as_json=True)
    parsed = json.loads(raw_json)
    assert parsed["schema"] == "martillohamer.template.v1"


def test_unknown_template_raises_value_error() -> None:
    with pytest.raises(ValueError):
        build_template_payload("inexistente", [], title="Test")


def test_serve_preset_viewer_api_and_html() -> None:
    import socket
    import threading
    from urllib.request import urlopen

    from mantekaseek.studio.templates import serve_preset_viewer

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        free_port = int(sock.getsockname()[1])

    th = threading.Thread(
        target=serve_preset_viewer,
        kwargs={
            "host": "127.0.0.1",
            "port": free_port,
            "default_template": "club-peak",
            "max_requests": 2,
        },
        daemon=True,
    )
    th.start()
    import time
    from urllib.error import URLError

    api_url = f"http://127.0.0.1:{free_port}/api/preset?template=stem-mashup"
    for _ in range(30):
        try:
            with urlopen(api_url, timeout=1) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                assert data["template_id"] == "stem-mashup"
            break
        except URLError:
            time.sleep(0.05)
    else:
        raise AssertionError("El servidor de presets no llego a responder en el puerto efimero")
    import html as _html

    html_url = f"http://127.0.0.1:{free_port}/?template=deep-warmup"
    with urlopen(html_url, timeout=3) as resp_html:
        html_body = _html.unescape(resp_html.read().decode("utf-8"))
        assert "Hypnotic Warmup & Crate" in html_body

    th.join(timeout=3)


def test_serve_live_studio_client_route() -> None:
    import socket
    import threading
    import time
    from urllib.error import URLError
    from urllib.request import urlopen

    from mantekaseek.studio.templates import serve_preset_viewer

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        free_port = int(sock.getsockname()[1])

    th = threading.Thread(
        target=serve_preset_viewer,
        kwargs={
            "host": "127.0.0.1",
            "port": free_port,
            "default_template": "club-peak",
            "max_requests": 1,
        },
        daemon=True,
    )
    th.start()

    url = f"http://127.0.0.1:{free_port}/studio"
    for _ in range(30):
        try:
            with urlopen(url, timeout=1) as resp:
                body = resp.read().decode("utf-8")
                assert "Live Preset &amp; Crate Studio" in body
                assert "/api/preset?" in body
                assert "Descargar JSON" in body
                assert "Club Peak 130 BPM" in body
            break
        except URLError:
            time.sleep(0.05)
    else:
        raise AssertionError("No respondio la ruta /studio")

    th.join(timeout=3)


def test_quick_preset_html_has_entities_decode_fix() -> None:
    """Verify the quick-preset button handler decodes &#10; entities.

    Browsers may not automatically decode HTML entities &#10; (newline) in
    dataset attributes, so the JavaScript explicitly replaces them with actual
    newlines so that parseTrackLines() can correctly split the track data.
    """
    html = render_live_studio_client_html()
    start = html.find("<script>")
    end = html.find("</script>", start)
    script = html[start : end + len("</script>")]

    # The quick-preset click handler should replace &#10; with actual newlines
    assert "/&#10;/g" in script, "Quick-preset handler missing &#10; entity decode fix"

    # Verify parseTrackLines can correctly split &#10;-separated track data
    # when the fix is applied
    tracks_literal = "t1:Track One:128.0:8A&#10;t2:Track Two:129.0:8A"
    tracks_decoded = tracks_literal.replace("&#10;", "\n")

    result = _parse_track_lines(tracks_decoded)
    assert len(result) == 2, f"Expected 2 tracks after decoding, got {len(result)}: {result}"


def test_camelot_audit_and_custom_bars_in_payload() -> None:
    """Verifica el cálculo de compatibilidad Camelot y el selector de compases (8, 16, 32)."""
    from mantekaseek.dj.set_builder import TrackCandidateDJ
    from mantekaseek.studio.templates import build_template_payload

    tracks = [
        TrackCandidateDJ("t1", "Track A", 128.0, "8A"),
        TrackCandidateDJ("t2", "Track B", 129.0, "9A"),
        TrackCandidateDJ("t3", "Track C", 130.0, "2B"),
    ]
    payload = build_template_payload("club-peak", tracks, title="Test Audit", bpm=129.0, bars=32)

    assert payload["bars"] == 32
    assert "`32 compases`" in str(payload["markdown"])
    rows = payload["tracks"]
    assert isinstance(rows, list)
    assert rows[1]["harmony_status"] == "limpia"
    assert rows[2]["harmony_status"] == "atencion"
    assert "Auditoría Camelot:" in str(payload["markdown"])


def test_copy_tracklist_bpm_alert_and_markdown_columns() -> None:
    """Verifica el botón Copiar Tracklist, alerta de Δ BPM y columnas en Markdown."""
    from mantekaseek.dj.set_builder import TrackCandidateDJ
    from mantekaseek.studio.templates import build_template_payload

    html = render_live_studio_client_html()
    assert 'id="copy-tracklist-btn"' in html
    assert "Copiar Tracklist" in html
    assert "Math.abs(deltaBpm) >= 3.0" in html
    assert "harmony-atencion" in html

    tracks = [
        TrackCandidateDJ("t1", "Base Track", 128.0, "8A"),
        TrackCandidateDJ("t2", "High Pitch Vocal", 132.0, "9A"),
        TrackCandidateDJ("t3", "Slow Down Cut", 124.5, "8A"),
    ]
    payload = build_template_payload("stem-mashup", tracks, title="Delta Check", bpm=128.0, bars=16)
    md = str(payload["markdown"])
    assert "| # | Track | BPM | Δ BPM | Camelot | Armonía |" in md
    assert "`+4.0`" in md
    assert "`-3.5`" in md


def test_template_payload_includes_tempo_transitions_and_binaries_diagnostic(monkeypatch) -> None:
    import shutil
    from mantekaseek.dj.mixer import TrackCandidateDJ
    from mantekaseek.studio.templates import render_studio_template_payload

    monkeypatch.setattr(
        shutil, "which", lambda name: f"/usr/bin/{name}" if name == "ffmpeg" else None
    )
    tracks = [
        TrackCandidateDJ(track_id="a1", title="Intro", artist="DJ", bpm=70.0, camelot="8A"),
        TrackCandidateDJ(track_id="a2", title="Drop", artist="DJ", bpm=140.0, camelot="8A"),
    ]
    payload = render_studio_template_payload("martillohamer", tracks=tracks, bpm=70.0)
    assert payload["binaries_diagnostic"] == {"ffmpeg": True, "ffprobe": False}
    assert any("double-time" in item for item in payload["tempo_transitions"])
    assert "**Diagnóstico Binarios:** `ffmpeg=ok, ffprobe=missing`" in payload["markdown"]
