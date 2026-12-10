"""Motor de plantillas y presets de presentacion para Web App, CLI y perfil MARTILLOHAMER."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass

from mantekaseek.dj.mixer import TrackCandidateDJ
from mantekaseek.dj.set_builder import audit_set_pacing, plan_narrative_arc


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


def build_template_payload(
    template_id: str,
    tracks: Sequence[TrackCandidateDJ],
    title: str = "MARTILLOHAMER Session",
    bpm: float = 128.0,
) -> dict[str, object]:
    """Genera tanto el payload JSON para Web App como el Markdown estilizado."""
    key = template_id.strip().lower()
    if key not in TEMPLATE_REGISTRY:
        valid = ", ".join(sorted(TEMPLATE_REGISTRY))
        raise ValueError(f"Plantilla desconocida: {template_id}. Opciones: {valid}")

    spec = TEMPLATE_REGISTRY[key]
    arc = plan_narrative_arc(max(1, len(tracks)))
    pacing = audit_set_pacing(list(tracks), bpm=bpm) if len(tracks) >= 2 else None

    track_rows = [
        {
            "position": idx,
            "id": t.track_id,
            "title": t.title,
            "bpm": round(float(t.bpm), 2),
            "camelot": t.camelot,
        }
        for idx, t in enumerate(tracks, start=1)
    ]

    md_lines = [
        f"# {title} — *{spec.name}*",
        "",
        (
            f"> **{spec.vibe}** · BPM Base: `{bpm:.1f}` · "
            f"Mezcla sugerida: `{spec.default_bars} compases` · Color: `{spec.accent_hex}`"
        ),
        "",
        f"_{spec.description}_",
        "",
        "## Tracklist & Telemetría",
        "",
        "| # | Track | BPM | Camelot |",
        "| :--- | :--- | :---: | :---: |",
    ]
    for row in track_rows:
        md_lines.append(
            f"| {row['position']} | **{row['title']}** (`{row['id']}`) | "
            f"{row['bpm']:.1f} | `{row['camelot']}` |"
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

    if pacing is not None:
        verdict = getattr(pacing, "verdict", getattr(pacing, "summary", "OK"))
        md_lines.extend(["", f"**Auditoría de Pacing:** `{verdict}`"])

    markdown = "\n".join(md_lines) + "\n"
    return {
        "schema": "martillohamer.template.v1",
        "template_id": spec.template_id,
        "template_name": spec.name,
        "vibe": spec.vibe,
        "accent_hex": spec.accent_hex,
        "default_bars": spec.default_bars,
        "title": title,
        "bpm": round(float(bpm), 2),
        "tracks": track_rows,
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


def serve_preset_viewer(
    host: str = "127.0.0.1",
    port: int = 8765,
    default_template: str = "club-peak",
    default_title: str = "MARTILLOHAMER Asturias Session",
    default_bpm: float = 130.0,
    default_tracks: Sequence[TrackCandidateDJ] | None = None,
    max_requests: int | None = None,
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

            if parsed.path == "/api/preset":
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
