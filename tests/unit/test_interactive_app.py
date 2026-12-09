from io import StringIO
from pathlib import Path
from typing import Any

from mantekaseek.cli.interactive import run_interactive_app


class _FakeYtdlpRunner:
    def run_json_lines(self, args: list[str]) -> list[dict[str, Any]]:
        return [
            {
                "id": "abc123XYZ",
                "title": "Daft Punk - Around the World",
                "webpage_url": "https://www.youtube.com/watch?v=abc123XYZ",
                "duration": 429,
                "abr": 256,
            }
        ]


def test_interactive_app_presentation_and_exit() -> None:
    inputs = StringIO("1\n0\n")
    out = StringIO()
    run_interactive_app(input_stream=inputs, output_stream=out)
    text = out.getvalue()
    assert "mantekaseek" in text
    assert "MartilloDJ" in text


def test_interactive_app_spotify_youtube_mix_and_studio(tmp_path: Path) -> None:
    user_script = (
        "\n".join(
            [
                "2",
                "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT",
                "3",
                "Daft Punk",
                "Around the World",
                "4",
                "126.0",
                "8A",
                "5",
                "sesion_vivo",
                "128.0",
                "wav",
                str(tmp_path),
                "0",
            ]
        )
        + "\n"
    )
    out = StringIO()
    run_interactive_app(
        input_stream=StringIO(user_script),
        output_stream=out,
        ytdlp_runner=_FakeYtdlpRunner(),
    )
    text = out.getvalue()
    assert "4cOdK2wGLETKBW3PvgPWqT" in text
    assert "Around the World" in text
    assert "128.0 BPM" in text
    assert "sesion_vivo" in text
    assert "estado=None" not in text
    assert "salida=None" not in text
    assert str(tmp_path) in text
