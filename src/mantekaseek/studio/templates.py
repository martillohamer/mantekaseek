"""Motor de plantillas y presets de presentacion para Web App, CLI y perfil MARTILLOHAMER."""

from __future__ import annotations

import json
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from mantekaseek.dj.mashup_engine import (
    simulate_energy_and_phrasing,
    suggest_rhythmic_loops,
)
from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import audit_set_pacing, plan_narrative_arc
from mantekaseek.studio.multitrack import VALID_STEM_LAYERS, list_booth_profiles


@dataclass(frozen=True)
class PresentationTemplateSpec:
    template_id: str
    name: str
    vibe: str
    default_bars: int
    accent_hex: str
    description: str


TEMPLATE_REGISTRY: dict[str, PresentationTemplateSpec] = {
    "club-peak": PresentationTemplateSpec(
        template_id="club-peak",
        name="MARTILLOHAMER Club Peak",
        vibe="High-Energy Warehouse & Peak Floor",
        default_bars=8,
        accent_hex="#FF3B30",
        description="Enfoque en impacto de bombo, corte HPF estricto y clímax sostenido.",
    ),
    "deep-warmup": PresentationTemplateSpec(
        template_id="deep-warmup",
        name="Hypnotic Warmup & Crate",
        vibe="Deep Melodic & Harmonic Flow",
        default_bars=16,
        accent_hex="#00C7BE",
        description="Progresión Camelot suave y mezclas largas de 16 a 32 compases.",
    ),
    "stem-mashup": PresentationTemplateSpec(
        template_id="stem-mashup",
        name="Live Stem & Vocal Lab",
        vibe="Hybrid Booth & Studio Stems",
        default_bars=8,
        accent_hex="#FF9500",
        description="Separación por stems (drums/bass/vocals) y capas en vivo.",
    ),
    "showcase-card": PresentationTemplateSpec(
        template_id="showcase-card",
        name="MARTILLOHAMER Showcase Card",
        vibe="Portfolio & Web App Hero Preset",
        default_bars=8,
        accent_hex="#AF52DE",
        description="Tarjeta ejecutiva limpia para web app, press-kit o README de perfil.",
    ),
}


def list_presentation_templates() -> tuple[PresentationTemplateSpec, ...]:
    """Devuelve el catalogo ordenado de plantillas disponibles."""
    return tuple(TEMPLATE_REGISTRY.values())


def _audit_camelot_transition(prev_camelot: str, curr_camelot: str) -> tuple[str, str]:
    """Devuelve (estado, etiqueta) para una transición entre dos códigos Camelot."""
    a = prev_camelot.strip().upper()
    b = curr_camelot.strip().upper()
    if len(a) < 2 or len(b) < 2 or a[-1] not in ("A", "B") or b[-1] not in ("A", "B"):
        return ("atencion", f"{a or '?'} → {b or '?'} (Revisar)")
    try:
        num_a = int(a[:-1])
        num_b = int(b[:-1])
    except ValueError:
        return ("atencion", f"{a} → {b} (Revisar)")
    if not (1 <= num_a <= 12 and 1 <= num_b <= 12):
        return ("atencion", f"{a} → {b} (Revisar)")

    mode_a = a[-1]
    mode_b = b[-1]
    if num_a == num_b and mode_a == mode_b:
        return ("limpia", f"{a} → {b} (Misma clave)")
    if num_a == num_b and mode_a != mode_b:
        return ("limpia", f"{a} → {b} (Relativa A/B)")
    diff = (num_b - num_a) % 12
    if mode_a == mode_b and diff in (1, 11):
        return ("limpia", f"{a} → {b} (Paso armónico)")
    return ("atencion", f"{a} → {b} (Salto / Stems)")


def build_template_payload(
    template_id: str,
    tracks: Sequence[TrackCandidateDJ],
    title: str = "MARTILLOHAMER Session",
    bpm: float = 128.0,
    bars: int | None = None,
) -> dict[str, object]:
    """Genera tanto el payload JSON para Web App como el Markdown estilizado."""
    key = template_id.strip().lower()
    if key not in TEMPLATE_REGISTRY:
        valid = ", ".join(sorted(TEMPLATE_REGISTRY))
        raise ValueError(f"Plantilla desconocida: {template_id}. Opciones: {valid}")

    spec = TEMPLATE_REGISTRY[key]
    effective_bars = bars if bars in (8, 16, 32) else spec.default_bars
    arc = plan_narrative_arc(max(1, len(tracks)))
    pacing = audit_set_pacing(list(tracks), bpm=bpm) if len(tracks) >= 2 else None

    track_rows: list[dict[str, object]] = []
    camelot_transitions: list[str] = []
    for idx, t in enumerate(tracks, start=1):
        if idx == 1:
            harmony_status = "inicio"
            harmony_label = f"{t.camelot} (Base)"
        else:
            harmony_status, harmony_label = _audit_camelot_transition(
                tracks[idx - 2].camelot, t.camelot
            )
            camelot_transitions.append(harmony_label)
        track_rows.append(
            {
                "position": idx,
                "id": t.track_id,
                "title": t.title,
                "bpm": round(float(t.bpm), 2),
                "camelot": t.camelot,
                "harmony_status": harmony_status,
                "harmony_label": harmony_label,
            }
        )

    md_lines = [
        f"# {title} — *{spec.name}*",
        "",
        (
            f"> **{spec.vibe}** · BPM Base: `{bpm:.1f}` · "
            f"Mezcla sugerida: `{effective_bars} compases` · Color: `{spec.accent_hex}`"
        ),
        "",
        f"_{spec.description}_",
        "",
        "## Tracklist & Telemetría",
        "",
        "| # | Track | BPM | Δ BPM | Camelot | Armonía |",
        "| :--- | :--- | :---: | :---: | :---: | :--- |",
    ]
    for row in track_rows:
        delta = round(float(row["bpm"]) - float(bpm), 1)
        delta_str = f"{delta:+.1f}" if abs(delta) >= 0.05 else "0.0"
        md_lines.append(
            f"| {row['position']} | **{row['title']}** (`{row['id']}`) | "
            f"{row['bpm']:.1f} | `{delta_str}` | `{row['camelot']}` | {row['harmony_label']} |"
        )

    phase_defaults = {
        "intro": "Apertura atmosférica, ajuste de ganancia y entrada limpia de percusión.",
        "warmup": "Construcción progresiva del groove y transición armónica Camelot.",
        "build": "Aumento de tensión rítmica, filtros progresivos y preparación de drop.",
        "peak": "Máxima presión en pista, control HPF estricto en bajos y clímax.",
        "cooldown": "Liberación controlada de energía manteniendo la cohesión tonal.",
        "outro": "Cierre limpio en compás, mezcla larga y salida sin cortes bruscos.",
    }
    md_lines.extend(["", "## Arco Narrativo Sugerido", ""])
    for seg in arc:
        phase = str(getattr(seg, "phase", "FLOW"))
        energy = getattr(seg, "target_energy", 75)
        focus = str(getattr(seg, "focus", "")).strip() or phase_defaults.get(
            phase.lower(), "Transición controlada y balance espectral."
        )
        md_lines.append(f"- **{phase}** (`{energy}%` energía): {focus}")

    if camelot_transitions:
        joined_camelot = " | ".join(camelot_transitions)
        md_lines.extend(["", f"**Auditoría Camelot:** `{joined_camelot}`"])

    tempo_flags: list[str] = []
    for prev_t, curr_t in zip(tracks, tracks[1:], strict=False):
        if prev_t.bpm > 0 and curr_t.bpm > 0:
            ratio = curr_t.bpm / prev_t.bpm
            if ratio >= 1.75:
                tempo_flags.append(
                    f"{prev_t.track_id}->{curr_t.track_id}: double-time ({ratio:.2f}x)"
                )
            elif ratio <= 0.58:
                tempo_flags.append(
                    f"{prev_t.track_id}->{curr_t.track_id}: half-time ({ratio:.2f}x)"
                )

    binaries_diag = {
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "ffprobe": shutil.which("ffprobe") is not None,
    }

    if tempo_flags:
        md_lines.extend(["", f"**Tempo 2:1 / 1:2:** `{' | '.join(tempo_flags)}`"])

    if pacing is not None:
        verdict = getattr(pacing, "verdict", getattr(pacing, "summary", "OK"))
        md_lines.extend(["", f"**Auditoría de Pacing:** `{verdict}`"])

    energy_points = simulate_energy_and_phrasing(list(tracks))
    loop_plans = suggest_rhythmic_loops(list(tracks))

    if energy_points:
        md_lines.extend(["", "## Energía, Fraseo & Loops", ""])
        for pt in energy_points:
            alert_txt = f" · ⚠ {pt.alert}" if pt.alert else ""
            md_lines.append(
                f"- **#{pt.index} {pt.title}**: energía `{pt.energy_level:.1f}` "
                f"(acum. `{pt.cumulative_energy:.1f}`) · frase `{pt.phrase_bars}c`{alert_txt}"
            )
    if loop_plans:
        md_lines.append("")
        for lp in loop_plans:
            md_lines.append(
                f"- **Loop {lp.from_track_id}→{lp.to_track_id}**: `{lp.loop_beats:g} beats` "
                f"(`{lp.loop_duration_ms:.0f} ms`, `{lp.cut_mode}`)"
            )

    bin_summary = (
        f"ffmpeg={'ok' if binaries_diag['ffmpeg'] else 'missing'}, "
        f"ffprobe={'ok' if binaries_diag['ffprobe'] else 'missing'}"
    )
    md_lines.extend(["", f"**Diagnóstico Binarios:** `{bin_summary}`"])

    markdown = "\n".join(md_lines) + "\n"
    return {
        "schema": "martillohamer.template.v1",
        "template_id": spec.template_id,
        "template_name": spec.name,
        "vibe": spec.vibe,
        "accent_hex": spec.accent_hex,
        "default_bars": spec.default_bars,
        "bars": effective_bars,
        "camelot_audit": camelot_transitions,
        "tempo_transitions": tempo_flags,
        "energy_phrasing": [
            {
                "index": pt.index,
                "track_id": pt.track_id,
                "energy_level": pt.energy_level,
                "cumulative_energy": pt.cumulative_energy,
                "phrase_bars": pt.phrase_bars,
                "alert": pt.alert,
            }
            for pt in energy_points
        ],
        "rhythmic_loops": [
            {
                "from_track_id": lp.from_track_id,
                "to_track_id": lp.to_track_id,
                "loop_beats": lp.loop_beats,
                "loop_duration_ms": lp.loop_duration_ms,
                "cut_mode": lp.cut_mode,
            }
            for lp in loop_plans
        ],
        "binaries_diagnostic": binaries_diag,
        "title": title,
        "bpm": round(float(bpm), 2),
        "tracks": track_rows,
        "stem_layers": list(VALID_STEM_LAYERS),
        "booth_profiles": [p.to_dict() for p in list_booth_profiles()],
        "markdown": markdown,
    }


def render_template_output(payload: dict[str, object], as_json: bool = False) -> str:
    """Formatea el resultado en Markdown listo para renderizar o en JSON para Web App."""
    if as_json:
        return json.dumps(payload, indent=2, ensure_ascii=False)
    return str(payload["markdown"])


DEFAULT_PRESET_TRACKS: tuple[TrackCandidateDJ, ...] = (
    TrackCandidateDJ("t1", "Nordic Pressure", 129.0, "8A"),
    TrackCandidateDJ("t2", "Iron Hammer", 130.0, "9A"),
    TrackCandidateDJ("t3", "Cantabrian Bassline", 131.0, "10A"),
)


def parse_track_specs(
    track_specs: Sequence[str] | None,
    default_bpm: float = 130.0,
) -> list[TrackCandidateDJ]:
    """Convierte especificaciones id:titulo:bpm:camelot en pistas DJ."""
    items: list[TrackCandidateDJ] = []
    for idx, raw in enumerate(track_specs or (), start=1):
        parts = raw.split(":")
        tid = parts[0] if len(parts) > 0 and parts[0] else f"t{idx}"
        t_title = parts[1] if len(parts) > 1 and parts[1] else tid
        t_bpm = float(parts[2]) if len(parts) > 2 and parts[2] else default_bpm
        key = parts[3] if len(parts) > 3 and parts[3] else "8A"
        items.append(TrackCandidateDJ(tid, t_title, t_bpm, key))
    return items or list(DEFAULT_PRESET_TRACKS)


def render_preset_preview_html(
    active_id: str,
    payload: dict[str, object],
) -> str:
    """Renderiza el visor HTML interactivo para un payload de plantilla."""
    import html as _html

    specs = list_presentation_templates()
    accent = _html.escape(str(payload["accent_hex"]))
    title = _html.escape(str(payload["title"]))
    tpl_name = _html.escape(str(payload["template_name"]))
    vibe = _html.escape(str(payload["vibe"]))
    bpm = float(str(payload["bpm"]))
    bars = int(str(payload["default_bars"]))
    md_text = str(payload["markdown"])
    tracks = list(payload["tracks"])  # type: ignore[arg-type]

    tabs_html: list[str] = []
    for spec in specs:
        is_active = spec.template_id == active_id
        style = (
            f"border-color:{_html.escape(spec.accent_hex)};"
            f"background:{_html.escape(spec.accent_hex)};color:#09090b;"
            if is_active
            else "border-color:#27272a;background:#18181b;color:#e4e4e7;"
        )
        tabs_html.append(
            f'<a href="/?template={_html.escape(spec.template_id)}" '
            f'style="{style}" class="tab">{_html.escape(spec.template_id)}</a>'
        )

    rows_html: list[str] = []
    for row in tracks:
        rows_html.append(
            "<tr>"
            f"<td>#{_html.escape(str(row['position']))}</td>"
            f"<td><strong>{_html.escape(str(row['title']))}</strong> "
            f"<code>{_html.escape(str(row['id']))}</code></td>"
            f"<td>{float(row['bpm']):.1f}</td>"
            f"<td><code>{_html.escape(str(row['camelot']))}</code></td>"
            "</tr>"
        )

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>MARTILLOHAMER Preset Preview — {tpl_name}</title>
  <style>
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      background:#09090b; color:#f4f4f5; margin:0; padding:32px;
    }}
    .wrap {{ max-width:860px; margin:0 auto; }}
    .tabs {{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:20px; }}
    .tab {{
      text-decoration:none; border:1px solid; padding:8px 14px;
      border-radius:8px; font-weight:700; font-size:13px;
    }}
    .card {{
      border:2px solid {accent}; border-radius:14px;
      background:#111114; padding:24px;
    }}
    .top {{
      display:flex; justify-content:space-between; gap:16px;
      border-bottom:1px solid #27272a; padding-bottom:16px;
    }}
    .tag {{
      color:{accent}; font-size:12px; font-weight:800;
      letter-spacing:.08em; text-transform:uppercase;
    }}
    h1 {{ margin:4px 0; font-size:24px; }}
    .meta {{ color:#a1a1aa; font-size:14px; }}
    table {{ width:100%; border-collapse:collapse; margin-top:18px; font-size:14px; }}
    th, td {{ text-align:left; padding:10px 8px; border-bottom:1px solid #27272a; }}
    pre {{
      background:#09090b; border:1px solid #27272a; border-radius:10px;
      padding:14px; overflow:auto; font-size:12px; color:#d4d4d8;
    }}
    button {{
      background:{accent}; color:#09090b; border:0; border-radius:8px;
      padding:8px 14px; font-weight:700; cursor:pointer; margin-top:12px;
    }}
    .api-note {{ margin-top:14px; font-size:12px; color:#a1a1aa; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="tabs">{"".join(tabs_html)}</div>
    <div class="card">
      <div class="top">
        <div>
          <div class="tag">{tpl_name}</div>
          <h1>{title}</h1>
          <div class="meta">{vibe}</div>
        </div>
        <div style="text-align:right">
          <div><strong>{bpm:.1f} BPM</strong></div>
          <div class="meta">{bars} compases</div>
        </div>
      </div>
      <table>
        <thead><tr><th>#</th><th>Track</th><th>BPM</th><th>Camelot</th></tr></thead>
        <tbody>{"".join(rows_html)}</tbody>
      </table>
      <button onclick="navigator.clipboard.writeText(document.getElementById('md').innerText)">
        Copiar Markdown
      </button>
      <pre id="md">{_html.escape(md_text)}</pre>
      <div class="api-note">
        JSON endpoint: <code>/api/preset?template={_html.escape(active_id)}</code>
      </div>
    </div>
  </div>
</body>
</html>"""


AUDIO_EXTENSIONS = (".mp3", ".wav", ".flac", ".ogg", ".m4a")
_AUDIO_MIME = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
}


def scan_local_audio_files(audio_dir: Path | str | None) -> list[dict[str, object]]:
    """Lista archivos de audio locales ordenados dentro de audio_dir."""
    if audio_dir is None:
        return []
    root = Path(audio_dir).resolve()
    if not root.exists() or not root.is_dir():
        return []
    found: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in AUDIO_EXTENSIONS:
            continue
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        found.append(
            {
                "name": path.stem,
                "filename": rel,
                "format": path.suffix.lower().lstrip("."),
                "size_bytes": path.stat().st_size,
                "url": f"/api/audio?file={rel}",
            }
        )
    return found


def _resolve_safe_audio_path(audio_dir: Path | str | None, rel_file: str) -> Path | None:
    """Resuelve una ruta relativa de audio evitando path traversal fuera de audio_dir."""
    if audio_dir is None or not rel_file:
        return None
    root = Path(audio_dir).resolve()
    if not root.exists() or not root.is_dir():
        return None
    candidate = (root / rel_file).resolve()
    if candidate != root and root not in candidate.parents:
        return None
    if not candidate.is_file() or candidate.suffix.lower() not in AUDIO_EXTENSIONS:
        return None
    return candidate


def serve_preset_viewer(
    host: str = "127.0.0.1",
    port: int = 8765,
    default_template: str = "club-peak",
    default_title: str = "MARTILLOHAMER Asturias Session",
    default_bpm: float = 130.0,
    default_tracks: Sequence[TrackCandidateDJ] | None = None,
    max_requests: int | None = None,
    audio_dir: Path | str | None = None,
) -> None:
    """Levanta un servidor HTTP local con visor HTML y endpoint JSON /api/preset."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlparse

    base_tracks = list(default_tracks) if default_tracks else list(DEFAULT_PRESET_TRACKS)
    served_count = 0

    class PresetViewerHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            nonlocal served_count
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            tpl_id = params.get("template", [default_template])[0]
            title = params.get("title", [default_title])[0]
            try:
                bpm = float(params.get("bpm", [str(default_bpm)])[0])
            except ValueError:
                bpm = default_bpm

            raw_tracks = params.get("track")
            tracks = parse_track_specs(raw_tracks, default_bpm=bpm) if raw_tracks else base_tracks

            try:
                payload = build_template_payload(tpl_id, tracks, title=title, bpm=bpm)
            except ValueError as exc:
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(exc)}).encode("utf-8"))
                return

            if parsed.path == "/api/audio-tracks":
                tracks_payload = {
                    "audio_dir": str(Path(audio_dir).resolve()) if audio_dir else None,
                    "tracks": scan_local_audio_files(audio_dir),
                }
                body = json.dumps(tracks_payload, indent=2, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path == "/api/audio":
                rel_name = params.get("file", [""])[0]
                resolved = _resolve_safe_audio_path(audio_dir, rel_name)
                if resolved is None:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(b'{"error":"Archivo de audio no encontrado"}')
                    return
                file_size = resolved.stat().st_size
                mime = _AUDIO_MIME.get(resolved.suffix.lower(), "application/octet-stream")
                range_hdr = self.headers.get("Range")
                start_byte = 0
                end_byte = file_size - 1
                status_code = 200
                if range_hdr and range_hdr.startswith("bytes="):
                    spec = range_hdr.replace("bytes=", "", 1).split(",")[0].strip()
                    parts = spec.split("-")
                    try:
                        if parts[0]:
                            start_byte = max(0, int(parts[0]))
                        if len(parts) > 1 and parts[1]:
                            end_byte = min(file_size - 1, int(parts[1]))
                        if start_byte <= end_byte and file_size > 0:
                            status_code = 206
                    except ValueError:
                        start_byte = 0
                        end_byte = file_size - 1
                chunk_len = max(0, end_byte - start_byte + 1)
                self.send_response(status_code)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(chunk_len))
                if status_code == 206:
                    self.send_header("Content-Range", f"bytes {start_byte}-{end_byte}/{file_size}")
                self.end_headers()
                with resolved.open("rb") as fh:
                    fh.seek(start_byte)
                    remaining = chunk_len
                    while remaining > 0:
                        buf = fh.read(min(65536, remaining))
                        if not buf:
                            break
                        self.wfile.write(buf)
                        remaining -= len(buf)
            elif parsed.path == "/studio" or parsed.path.startswith("/studio/"):
                asset_path = _resolve_hammer_asset(parsed.path)
                if asset_path is not None:
                    raw_bytes = asset_path.read_bytes()
                    mime = _HAMMER_MIME.get(asset_path.suffix.lower(), "application/octet-stream")
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(raw_bytes)))
                    self.end_headers()
                    self.wfile.write(raw_bytes)
                else:
                    studio_doc = render_live_studio_client_html(
                        default_template=str(payload["template_id"]),
                        default_title=str(payload["title"]),
                        default_bpm=float(str(payload["bpm"])),
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(studio_doc)
            elif parsed.path in ("/styles.css", "/img/pcdj.png") or parsed.path.startswith("/js/"):
                asset_path = _resolve_hammer_asset(parsed.path)
                if asset_path is not None:
                    raw_bytes = asset_path.read_bytes()
                    mime = _HAMMER_MIME.get(asset_path.suffix.lower(), "application/octet-stream")
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(raw_bytes)))
                    self.end_headers()
                    self.wfile.write(raw_bytes)
                else:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(b'{"error":"Recurso de cabina no encontrado"}')
            elif parsed.path == "/api/preset":
                body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            else:
                html_doc = render_preset_preview_html(str(payload["template_id"]), payload).encode(
                    "utf-8"
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html_doc)

            served_count += 1
            if max_requests is not None and served_count >= max_requests:
                import threading as _threading

                _threading.Thread(target=server.shutdown, daemon=True).start()

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer((host, port), PresetViewerHandler)
    try:
        server.serve_forever(poll_interval=0.05)
    finally:
        server.server_close()


HAMMER_ASSETS_DIR = Path(__file__).resolve().parent / "hammer_assets"

_HAMMER_MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def _resolve_hammer_asset(rel_path: str) -> Path | None:
    cleaned = (rel_path or "").lstrip("/")
    if not cleaned or cleaned == "studio":
        cleaned = "index.html"
    elif cleaned.startswith("studio/"):
        cleaned = cleaned[len("studio/") :] or "index.html"
    base = HAMMER_ASSETS_DIR.resolve()
    target = (base / cleaned).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        return None
    if not target.is_file():
        return None
    return target


def render_live_studio_client_html(
    default_template: str = "club-peak",
    default_title: str = "MARTILLOHAMER Asturias Session",
    default_bpm: float = 130.0,
) -> str:
    """Renderiza el cliente web interactivo conectado a /api/preset en tiempo real."""
    import html as _html

    init_tpl = _html.escape(default_template, quote=True)
    init_title = _html.escape(default_title, quote=True)
    init_bpm = f"{float(default_bpm):.1f}"

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MARTILLOHAMER Studio — Live /api/preset Client</title>
  <style>
    :root {{
      --accent: #FF3B30;
      --bg: #09090b;
      --panel: #111115;
      --panel-2: #18181f;
      --border: #27272f;
      --text: #f4f4f6;
      --muted: #a1a1aa;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 24px;
    }}
    .app {{
      max-width: 1080px;
      margin: 0 auto;
      display: grid;
      gap: 18px;
    }}
    .topbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      background: var(--panel);
      border: 1px solid var(--border);
      border-top: 3px solid var(--accent);
      border-radius: 14px;
      padding: 16px 20px;
    }}
    .brand {{ font-weight: 800; letter-spacing: 0.08em; font-size: 13px; color: var(--accent); }}
    .title-main {{ margin: 2px 0 0; font-size: 20px; }}
    .status {{
      font-size: 12px;
      padding: 6px 10px;
      border-radius: 999px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      color: var(--muted);
    }}
    .grid {{
      display: grid;
      grid-template-columns: 360px 1fr;
      gap: 18px;
    }}
    @media (max-width: 860px) {{
      .grid {{ grid-template-columns: 1fr; }}
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
    }}
    .card h2 {{ margin: 0 0 12px; font-size: 15px; }}
    .preset-tabs {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-bottom: 14px;
    }}
    .preset-btn {{
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      padding: 9px 10px;
      border-radius: 9px;
      font-weight: 700;
      font-size: 12px;
      cursor: pointer;
    }}
    .preset-btn.active {{
      background: var(--accent);
      color: #09090b;
      border-color: var(--accent);
    }}
    label {{ display: block; font-size: 12px; color: var(--muted); margin: 10px 0 4px; }}
    input, textarea {{
      width: 100%;
      background: var(--bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      font-size: 13px;
      font-family: inherit;
    }}
    textarea {{ min-height: 112px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .actions {{ display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }}
    .btn-primary {{
      background: var(--accent);
      color: #09090b;
      border: 0;
      border-radius: 8px;
      padding: 9px 14px;
      font-weight: 800;
      font-size: 13px;
      cursor: pointer;
    }}
    .btn-secondary {{
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 12px;
      font-weight: 600;
      font-size: 12px;
      cursor: pointer;
    }}
    .meta-row {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 12px;
    }}
    .vibe {{ color: var(--muted); font-size: 13px; margin-top: 4px; }}
    .harmony-limpia {{ color: #34d399; font-weight: 600; }}
    .harmony-atencion {{ color: #fbbf24; font-weight: 600; }}
    .harmony-inicio {{ color: var(--muted); }}
    .bpm-badge {{
      font-weight: 800;
      font-size: 15px;
      color: var(--accent);
      white-space: nowrap;
    }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }}
    pre {{
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      overflow: auto;
      font-size: 12px;
      line-height: 1.45;
      max-height: 300px;
    }}
  </style>
</head>
<body>
  <div class="app">
    <div class="topbar">
      <div>
        <div class="brand">MARTILLOHAMER · MANTEKESEEK</div>
        <h1 class="title-main">Live Preset &amp; Crate Studio</h1>
      </div>
      <div id="status-pill" class="status">Conectando a /api/preset…</div>
    </div>

    <div class="grid">
      <section class="card">
        <h2>Controles en Tiempo Real</h2>
        <div class="preset-tabs" id="preset-tabs">
          <button type="button" class="preset-btn" data-preset="club-peak">club-peak</button>
          <button type="button" class="preset-btn" data-preset="deep-warmup">deep-warmup</button>
          <button type="button" class="preset-btn" data-preset="stem-mashup">stem-mashup</button>
          <button type="button" class="preset-btn"
            data-preset="showcase-card">showcase-card</button>
        </div>

        <label>Sesiones rapidas de prueba</label>
        <div class="actions" style="margin-top:4px;margin-bottom:8px;">
          <button type="button" class="btn-secondary quick-preset-btn"
            data-q-tpl="club-peak" data-q-bpm="130.0"
            data-q-title="MARTILLOHAMER Club Peak 130"
            data-q-tracks="t1:Nordic Pressure:129.0:8A&#10;"
              "t2:Iron Hammer:130.0:9A&#10;"
              "t3:Cantabrian Bassline:131.0:10A">Club Peak 130 BPM</button>
          <button type="button" class="btn-secondary quick-preset-btn"
            data-q-tpl="deep-warmup" data-q-bpm="124.0"
            data-q-title="MARTILLOHAMER Deep Warmup 124"
            data-q-tracks="w1:Mist Over Nalón:123.0:5A&#10;"
              "w2:Subterranean Pulse:124.0:6A&#10;"
              "w3:Late Night Drift:124.5:7A">Warmup 124 BPM</button>
          <button type="button" class="btn-secondary quick-preset-btn"
            data-q-tpl="stem-mashup" data-q-bpm="128.0"
            data-q-title="MARTILLOHAMER Stem Lab 128"
            data-q-tracks="s1:Steel Vocal Acapella:128.0:8A&#10;"
              "s2:Industrial Drum Stem:128.0:8A&#10;"
              "s3:Sub Rework Bus:128.0:11B">Stem Mashup 128 BPM</button>
          <button type="button" class="btn-secondary quick-preset-btn"
            data-q-tpl="stem-mashup" data-q-bpm="128.0"
            data-q-title="MARTILLOHAMER Mix Armónico 128"
            data-q-tracks="m1:Asturian Synth:127.0:7A&#10;"
              "m2:Hammer Groove:128.0:8A&#10;"
              "m3:Warehouse Tension:128.5:2B">Mix Armónico 128 BPM</button>
        </div>

        <label for="session-title">Titulo de sesion</label>
        <input id="session-title" type="text" value="{init_title}" />

        <label for="session-bpm">BPM base</label>
        <input id="session-bpm" type="number" step="0.5" min="60" max="210" value="{init_bpm}" />

        <label for="bars-select">Fraseo / Compases</label>
        <select id="bars-select">
          <option value="8">8 compases</option>
          <option value="16">16 compases</option>
          <option value="32">32 compases</option>
        </select>

        <label for="tracks-input">Pistas (una por linea: id:titulo:bpm:camelot)</label>
        <textarea id="tracks-input">t1:Nordic Pressure:129.0:8A
t2:Iron Hammer:130.0:9A
t3:Cantabrian Bassline:131.0:10A</textarea>

        <div class="actions">
          <button type="button" class="btn-primary" id="apply-btn">Actualizar /api/preset</button>
          <button type="button" class="btn-secondary" id="copy-md-btn">Copiar Markdown</button>
          <button type="button" class="btn-secondary"
            id="copy-tracklist-btn">Copiar Tracklist</button>
          <button type="button" class="btn-secondary"
            id="dl-json-btn">Descargar JSON</button>
          <button type="button" class="btn-secondary"
            id="dl-md-btn">Descargar Markdown</button>
        </div>
      </section>

      <section class="card">
        <div class="meta-row">
          <div>
            <div id="preset-vibe" class="vibe">Cargando preset…</div>
            <h2 id="preset-heading" style="margin:4px 0 0;font-size:18px;">—</h2>
          </div>
          <div id="preset-bpm-label" class="bpm-badge">— BPM</div>
        </div>

        <div id="harmony-summary" class="meta" style="margin-bottom:8px;">Armonía: —</div>
        <table>
          <thead>
            <tr><th>#</th><th>Track</th><th>BPM</th><th>Camelot</th><th>Armonía</th></tr>
          </thead>
          <tbody id="tracks-tbody"></tbody>
        </table>

        <label for="md-output">Salida Markdown generada</label>
        <pre id="md-output"></pre>
      </section>
    </div>
  </div>

  <section class="panel" id="martillohamer-dj-decks">
    <h2>Consola DJ &amp; Mezclador (Deck A · Mixer · Deck B)</h2>
    <div id="dj-library-bar">
      <select id="dj-track-select">
        <option value="">Selecciona pista de audio local...</option>
      </select>
      <button type="button" id="load-deck-a">Cargar Deck A</button>
      <button type="button" id="load-deck-b">Cargar Deck B</button>
      <span id="dj-audio-status">Listo para audio</span>
    </div>
    <div id="dj-decks-grid">
      <div id="deck-a-box">
        <strong>DECK A</strong> <span id="deck-a-title">Sin pista</span>
        <div>
          <button type="button" id="deck-a-play">Play/Pause</button>
          <button type="button" id="deck-a-cue">Cue</button>
          <span id="deck-a-time">00:00 / 00:00</span>
        </div>
        <label>Tempo
          <input type="range" id="deck-a-rate" min="0.92" max="1.08" step="0.005" value="1.0">
        </label>
        <label>Vol A
          <input type="range" id="deck-a-vol" min="0" max="1" step="0.02" value="0.85">
        </label>
        <audio id="audio-deck-a" preload="metadata"></audio>
      </div>
      <div id="dj-mixer-box">
        <strong>MIXER</strong>
        <label for="dj-crossfader">Crossfader</label>
        <input type="range" id="dj-crossfader" min="0" max="1" step="0.01" value="0.5">
        <label for="dj-master-filter">Filtro Hz</label>
        <input type="range" id="dj-master-filter" min="300" max="18000" step="100" value="18000">
      </div>
      <div id="deck-b-box">
        <strong>DECK B</strong> <span id="deck-b-title">Sin pista</span>
        <div>
          <button type="button" id="deck-b-play">Play/Pause</button>
          <button type="button" id="deck-b-cue">Cue</button>
          <span id="deck-b-time">00:00 / 00:00</span>
        </div>
        <label>Tempo
          <input type="range" id="deck-b-rate" min="0.92" max="1.08" step="0.005" value="1.0">
        </label>
        <label>Vol B
          <input type="range" id="deck-b-vol" min="0" max="1" step="0.02" value="0.85">
        </label>
        <audio id="audio-deck-b" preload="metadata"></audio>
      </div>
    </div>
  </section>

  <section class="panel" id="martillohamer-booth-panel">
    <h2>Perfiles de Cabina MARTILLOHAMER &amp; Multipista Stems</h2>
    <p id="booth-summary">
      Capas: drums, bass, vocals, other | Club -9.5 LUFS, Vinyl -11.5 LUFS, Broadcast -14.0 LUFS
    </p>
  </section>

  <script>
    let currentTemplate = "{init_tpl}";
    const statusEl = document.getElementById("status-pill");
    const titleEl = document.getElementById("session-title");
    const bpmEl = document.getElementById("session-bpm");
    const tracksEl = document.getElementById("tracks-input");
    const headingEl = document.getElementById("preset-heading");
    const vibeEl = document.getElementById("preset-vibe");
    const bpmLabelEl = document.getElementById("preset-bpm-label");
    const barsEl = document.getElementById("bars-select");
    const tbodyEl = document.getElementById("tracks-tbody");
    const harmonySummaryEl = document.getElementById("harmony-summary");
    const mdEl = document.getElementById("md-output");
    let userSelectedBars = null;

    function syncTabStyles() {{
      document.querySelectorAll(".preset-btn").forEach((btn) => {{
        btn.classList.toggle("active", btn.dataset.preset === currentTemplate);
      }});
    }}

    function parseTrackLines() {{
      return tracksEl.value
        .split(/\\r?\\n/)
        .map((line) => line.trim())
        .filter(Boolean);
    }}

    async function refreshPreset() {{
      syncTabStyles();
      statusEl.textContent = "Consultando /api/preset…";
      const queryObj = {{
        template: currentTemplate,
        title: titleEl.value.trim() || "MARTILLOHAMER Session",
        bpm: String(bpmEl.value || "130.0"),
      }};
      if (userSelectedBars !== null) {{
        queryObj.bars = String(userSelectedBars);
      }}
      const params = new URLSearchParams(queryObj);
      for (const line of parseTrackLines()) {{
        params.append("track", line);
      }}

      try {{
        const res = await fetch(`/api/preset?${{params.toString()}}`);
        if (!res.ok) {{
          throw new Error(`HTTP ${{res.status}}`);
        }}
        const data = await res.json();
        latestPayload = data;
        document.documentElement.style.setProperty("--accent", data.accent_hex || "#FF3B30");
        const activeBars = Number(data.bars || data.default_bars || 8);
        if (barsEl) {{
          barsEl.value = String(activeBars);
        }}
        headingEl.textContent = `${{data.title}} · ${{data.template_name}}`;
        vibeEl.textContent = `${{data.vibe}} · ${{activeBars}} compases`;
        bpmLabelEl.textContent = `${{Number(data.bpm).toFixed(1)}} BPM`;

        tbodyEl.innerHTML = "";
        let cleanCount = 0;
        let attentionCount = 0;
        for (const row of data.tracks || []) {{
          const tr = document.createElement("tr");
          const bpmNum = Number(row.bpm);
          const baseBpmNum = Number(data.bpm || bpmNum);
          const deltaBpm = Number((bpmNum - baseBpmNum).toFixed(1));
          const deltaLabel =
            Math.abs(deltaBpm) >= 0.05
              ? ` (${{deltaBpm > 0 ? "+" : ""}}${{deltaBpm.toFixed(1)}})`
              : "";
          const bpmClass = Math.abs(deltaBpm) >= 3.0 ? "harmony-atencion" : "";
          const bpmText = `${{bpmNum.toFixed(1)}}${{deltaLabel}}`;
          const harmonyText = row.harmony_label || row.camelot || "";
          const rawStatus = String(row.harmony_status || "inicio");
          if (rawStatus === "limpia") cleanCount += 1;
          else if (rawStatus === "atencion") attentionCount += 1;
          const harmonyClass =
            rawStatus === "limpia"
              ? "harmony-limpia"
              : rawStatus === "atencion"
                ? "harmony-atencion"
                : "harmony-inicio";
          tr.innerHTML =
            `<td>#${{row.position}}</td>`
            + `<td><strong>${{row.title}}</strong> <code>${{row.id}}</code></td>`
            + `<td><span class="${{bpmClass}}">${{bpmText}}</span></td>`
            + `<td><code>${{row.camelot}}</code></td>`
            + `<td><span class="${{harmonyClass}}">${{harmonyText}}</span></td>`;
          tbodyEl.appendChild(tr);
        }}

        if (harmonySummaryEl) {{
          harmonySummaryEl.textContent =
            `Transiciones: ${{cleanCount}} limpias · ${{attentionCount}} atención`;
          harmonySummaryEl.style.color =
            attentionCount > 0
              ? "#fbbf24"
              : cleanCount > 0
                ? "#34d399"
                : "var(--muted)";
          harmonySummaryEl.style.fontWeight =
            attentionCount > 0 || cleanCount > 0 ? "600" : "400";
        }}
        mdEl.textContent = data.markdown || "";
        statusEl.textContent = `OK · ${{data.template_id}} (${{data.schema}})`;
      }} catch (err) {{
        statusEl.textContent = `Error: ${{err.message}}`;
      }}
    }}

    document.querySelectorAll(".preset-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        currentTemplate = btn.dataset.preset;
    
    (() => {{
      const sel = document.getElementById("dj-track-select");
      const st = document.getElementById("dj-audio-status");
      const xf = document.getElementById("dj-crossfader");
      const flt = document.getElementById("dj-master-filter");
      const fltLbl = document.getElementById("dj-filter-hz-label");
      const mVolEl = document.getElementById("dj-master-vol");
      const mVolLbl = document.getElementById("dj-master-vol-label");
      const rcRows = document.getElementById("dj-recordcase-rows");
      const bpmIn = document.getElementById("studio-bpm");
      if (!sel || !xf) return;

      let ctx = null, mFlt = null, mGain = null;
      const mkDeck = (k) => ({{
        el: document.getElementById("audio-deck-" + k),
        title: document.getElementById("deck-" + k + "-title"),
        time: document.getElementById("deck-" + k + "-time"),
        rem: document.getElementById("deck-" + k + "-rem"),
        bpm: document.getElementById("deck-" + k + "-bpm"),
        vu: document.getElementById("deck-" + k + "-vu"),
        pVal: document.getElementById("deck-" + k + "-pitch-val"),
        pZero: document.getElementById("deck-" + k + "-pitch-zero"),
        vLbl: document.getElementById("deck-" + k + "-vol-label"),
        play: document.getElementById("deck-" + k + "-play"),
        cue: document.getElementById("deck-" + k + "-cue"),
        rate: document.getElementById("deck-" + k + "-rate"),
        vol: document.getElementById("deck-" + k + "-vol"),
        gain: null,
      }});
      const decks = {{ a: mkDeck("a"), b: mkDeck("b") }};

      const fmtP = (sec) => {{
        if (!Number.isFinite(sec) || sec < 0) return "00:00.00";
        const m = Math.floor(sec / 60);
        const sc = Math.floor(sec % 60);
        const cs = Math.floor((sec - Math.floor(sec)) * 100);
        return (
          String(m).padStart(2, "0") + ":" +
          String(sc).padStart(2, "0") + "." +
          String(cs).padStart(2, "0")
        );
      }};

      const updBpm = (k) => {{
        const d = decks[k];
        const base = Number(bpmIn && bpmIn.value ? bpmIn.value : 130.0);
        const r = Number(d.rate.value || 1.0);
        const pct = (r - 1.0) * 100.0;
        if (d.pVal) d.pVal.textContent = (pct >= 0 ? "+" : "") + pct.toFixed(1) + "%";
        if (d.bpm) d.bpm.textContent = (base * r).toFixed(1);
      }};

      const syncMix = () => {{
        const x = Number(xf.value || 0.5);
        const mv = Number(mVolEl ? mVolEl.value : 0.9);
        const fz = Number(flt ? flt.value : 18000);
        if (fltLbl) fltLbl.textContent = String(fz);
        if (mVolLbl) mVolLbl.textContent = String(Math.round(mv * 100)) + "%";
        if (mGain) mGain.gain.value = mv;
        if (mFlt) mFlt.frequency.value = fz;
        const gA = Math.cos(x * Math.PI * 0.5);
        const gB = Math.cos((1 - x) * Math.PI * 0.5);
        ["a", "b"].forEach((k) => {{
          const d = decks[k];
          const rv = Number(d.vol.value || 0.85);
          if (d.vLbl) d.vLbl.textContent = String(Math.round(rv * 100)) + "%";
          const eff = Math.min(1, Math.max(0, rv * (k === "a" ? gA : gB) * mv));
          if (d.el) d.el.volume = eff;
          if (d.gain) d.gain.gain.value = rv * (k === "a" ? gA : gB);
          if (d.vu) {{
            const h = d.el && !d.el.paused ? Math.max(18, Math.round(eff * 92)) : 6;
            d.vu.style.height = String(h) + "%";
          }}
        }});
      }};

      const initGraph = () => {{
        if (ctx) return;
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        ctx = new AC();
        mFlt = ctx.createBiquadFilter();
        mFlt.type = "lowpass";
        mGain = ctx.createGain();
        mFlt.connect(mGain);
        mGain.connect(ctx.destination);
        ["a", "b"].forEach((k) => {{
          const d = decks[k];
          if (!d.el) return;
          const src = ctx.createMediaElementSource(d.el);
          const g = ctx.createGain();
          src.connect(g);
          g.connect(mFlt);
          d.gain = g;
        }});
        syncMix();
      }};

      xf.addEventListener("input", syncMix);
      if (flt) flt.addEventListener("input", syncMix);
      if (mVolEl) mVolEl.addEventListener("input", syncMix);

      const loadInto = (k, url, lbl) => {{
        const d = decks[k];
        d.el.src = url;
        d.el.load();
        d.title.textContent = "PLAYER " + k.toUpperCase() + " · " + lbl;
        updBpm(k);
        st.textContent = "Cargado en Player " + k.toUpperCase() + ": " + lbl;
      }};

      const loadSelected = (k) => {{
        const opt = sel.selectedOptions[0];
        if (!opt || !opt.value) {{
          st.textContent = "Selecciona una pista primero";
          return;
        }}
        loadInto(k, opt.value, opt.textContent);
      }};

      document.getElementById("load-deck-a").addEventListener("click", () => loadSelected("a"));
      document.getElementById("load-deck-b").addEventListener("click", () => loadSelected("b"));

      ["a", "b"].forEach((k) => {{
        const d = decks[k];
        updBpm(k);
        d.play.addEventListener("click", async () => {{
          initGraph();
          if (ctx && ctx.state === "suspended") await ctx.resume();
          if (!d.el.src) return;
          if (d.el.paused) await d.el.play();
          else d.el.pause();
          syncMix();
        }});
        d.cue.addEventListener("click", () => {{
          if (!d.el.src) return;
          d.el.pause();
          d.el.currentTime = 0;
          syncMix();
        }});
        d.rate.addEventListener("input", () => {{
          d.el.playbackRate = Number(d.rate.value || 1.0);
          updBpm(k);
        }});
        if (d.pZero) {{
          d.pZero.addEventListener("click", () => {{
            d.rate.value = "1.0";
            d.el.playbackRate = 1.0;
            updBpm(k);
          }});
        }}
        d.vol.addEventListener("input", syncMix);
        d.el.addEventListener("timeupdate", () => {{
          d.time.textContent = fmtP(d.el.currentTime);
          const hasDur = Number.isFinite(d.el.duration);
          const r = hasDur ? Math.max(0, d.el.duration - d.el.currentTime) : 0;
          d.rem.textContent = fmtP(r);
          syncMix();
        }});
      }});

      const fillRc = (list) => {{
        if (!rcRows || !list.length) return;
        const bStr = Number(bpmIn && bpmIn.value ? bpmIn.value : 130.0).toFixed(1);
        rcRows.innerHTML = "";
        list.forEach((t) => {{
          const fn = String(t.filename || t.name || "");
          const parts = fn.split("/");
          const folder = parts.length > 1 ? parts.slice(0, -1).join("/") : "root";
          const lbl = String(t.name || fn) + " (." + String(t.format || "mp3") + ")";
          const row = document.createElement("div");
          row.className = "pcdj-rc-row";
          row.innerHTML =
            "<span>" + bStr + "</span>" +
            "<span>MARTILLOHAMER</span>" +
            "<span>" + String(t.name || fn) + "</span>" +
            "<span>." + String(t.format || "mp3") + "</span>" +
            "<span>" + folder + "</span>" +
            "<span></span>";
          const act = row.lastElementChild;
          const bA = document.createElement("button");
          bA.type = "button";
          bA.className = "pcdj-mini-btn";
          bA.textContent = "A";
          bA.addEventListener("click", () => loadInto("a", String(t.url), lbl));
          const bB = document.createElement("button");
          bB.type = "button";
          bB.className = "pcdj-mini-btn";
          bB.textContent = "B";
          bB.addEventListener("click", () => loadInto("b", String(t.url), lbl));
          act.appendChild(bA);
          act.appendChild(bB);
          rcRows.appendChild(row);
        }});
      }};

      fetch("/api/audio-tracks")
        .then((r) => r.json())
        .then((d) => {{
          const list = Array.isArray(d.tracks) ? d.tracks : [];
          if (!list.length) {{
            st.textContent = "Sin pistas locales (--audio-dir no indicado)";
            return;
          }}
          list.forEach((t) => {{
            const o = document.createElement("option");
            o.value = t.url;
            o.textContent = t.name + " (." + t.format + ")";
            sel.appendChild(o);
          }});
          fillRc(list);
          st.textContent = list.length + " pistas locales listas";
        }})
        .catch(() => {{
          st.textContent = "Audio local no disponible";
        }});
    }})();

    refreshPreset();
      }});
    }});

    document.getElementById("apply-btn").addEventListener("click", refreshPreset);
    bpmEl.addEventListener("change", refreshPreset);

    let latestPayload = null;

    function triggerDownload(filename, content, mime) {{
      const blob = new Blob([content], {{ type: mime }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    }}

    document.querySelectorAll(".quick-preset-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        currentTemplate = btn.dataset.qTpl || "club-peak";
        titleEl.value = btn.dataset.qTitle || "MARTILLOHAMER Session";
        bpmEl.value = btn.dataset.qBpm || "128.0";
        tracksEl.value = (btn.dataset.qTracks || "").replace(/&#10;/g, "\\n");
        refreshPreset();
      }});
    }});

    document.getElementById("dl-json-btn").addEventListener("click", () => {{
      if (!latestPayload) {{
        return;
      }}
      const slug = `${{currentTemplate}}-${{Number(latestPayload.bpm || 128).toFixed(0)}}bpm`;
      triggerDownload(
        `${{slug}}.json`,
        JSON.stringify(latestPayload, null, 2),
        "application/json;charset=utf-8"
      );
      statusEl.textContent = `Descargado ${{slug}}.json`;
    }});

    document.getElementById("dl-md-btn").addEventListener("click", () => {{
      const text = mdEl.textContent || "";
      if (!text) {{
        return;
      }}
      const slug = `${{currentTemplate}}-${{Number(bpmEl.value || 128).toFixed(0)}}bpm`;
      triggerDownload(`${{slug}}.md`, text, "text/markdown;charset=utf-8");
      statusEl.textContent = `Descargado ${{slug}}.md`;
    }});

    document.getElementById("copy-md-btn").addEventListener("click", async () => {{
      if (navigator.clipboard && mdEl.textContent) {{
        await navigator.clipboard.writeText(mdEl.textContent);
        statusEl.textContent = "Markdown copiado al portapapeles";
      }}
    }});

    document.getElementById("copy-tracklist-btn").addEventListener("click", async () => {{
      const rows = Array.from(tbodyEl.querySelectorAll("tr"));
      if (!rows.length) return;
      const lines = rows.map((tr) => {{
        const cells = Array.from(tr.querySelectorAll("td"))
          .map((td) => td.textContent.trim());
        return (
          `${{cells[0] || ""}} | ${{cells[1] || ""}} | `
          + `${{cells[2] || ""}} BPM | ${{cells[3] || ""}} | ${{cells[4] || ""}}`
        );
      }});
      if (navigator.clipboard) {{
        await navigator.clipboard.writeText(lines.join(String.fromCharCode(10)));
        statusEl.textContent = "Tracklist copiado al portapapeles";
      }}
    }});

    refreshPreset();
  </script>
</body>
</html>"""
