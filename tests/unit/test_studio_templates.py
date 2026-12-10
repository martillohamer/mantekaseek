"""Pruebas unitarias para el motor de plantillas y presets de presentacion."""

import json

import pytest

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.studio.templates import (
    build_template_payload,
    list_presentation_templates,
    render_template_output,
)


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
