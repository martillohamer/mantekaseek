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
