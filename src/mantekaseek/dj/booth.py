from dataclasses import dataclass, field


@dataclass(frozen=True)
class MicChannel:
    channel: str
    active: bool = True
    gain_db: float = 0.0
    karaoke_mode: bool = True
    voice_style: str = "natural"


def _default_mics() -> tuple[MicChannel, MicChannel, MicChannel]:
    return (
        MicChannel(channel="mic_1"),
        MicChannel(channel="mic_2"),
        MicChannel(channel="mic_3"),
    )


@dataclass(frozen=True)
class BoothState:
    mics: tuple[MicChannel, ...] = field(default_factory=_default_mics)
    auto_mix_active: bool = False
    recording_active: bool = False
    session_label: str | None = None

    @property
    def auto_mix_button_color(self) -> str:
        return "red" if self.auto_mix_active else "off"

    @property
    def auto_mix_blinking(self) -> bool:
        return self.auto_mix_active


def toggle_auto_mix(state: BoothState) -> BoothState:
    return BoothState(
        mics=state.mics,
        auto_mix_active=not state.auto_mix_active,
        recording_active=state.recording_active,
        session_label=state.session_label,
    )


def configure_mic(
    state: BoothState,
    channel: str,
    voice_style: str | None = None,
    gain_db: float | None = None,
    karaoke_mode: bool | None = None,
    active: bool | None = None,
) -> BoothState:
    found = False
    updated_mics: list[MicChannel] = []
    for mic in state.mics:
        if mic.channel == channel:
            found = True
            updated_mics.append(
                MicChannel(
                    channel=mic.channel,
                    active=mic.active if active is None else active,
                    gain_db=mic.gain_db if gain_db is None else gain_db,
                    karaoke_mode=mic.karaoke_mode if karaoke_mode is None else karaoke_mode,
                    voice_style=mic.voice_style if voice_style is None else voice_style,
                )
            )
        else:
            updated_mics.append(mic)
    if not found:
        msg = f"Canal de microfono desconocido: {channel}"
        raise ValueError(msg)
    return BoothState(
        mics=tuple(updated_mics),
        auto_mix_active=state.auto_mix_active,
        recording_active=state.recording_active,
        session_label=state.session_label,
    )


def toggle_session_recording(
    state: BoothState,
    session_label: str | None = None,
) -> BoothState:
    next_active = not state.recording_active
    next_label = session_label if next_active else None
    return BoothState(
        mics=state.mics,
        auto_mix_active=state.auto_mix_active,
        recording_active=next_active,
        session_label=next_label,
    )


def summarize_booth_status(
    state: BoothState,
    sound_pads: object | None = None,
) -> str:
    mics_summary = ",".join(
        f"{mic.channel}:{mic.voice_style}" if mic.active else f"{mic.channel}:off"
        for mic in state.mics
    )
    automix_str = "RED_BLINK" if state.auto_mix_blinking else "OFF"
    if not state.recording_active:
        rec_str = "OFF"
    elif state.session_label:
        rec_str = state.session_label
    else:
        rec_str = "ON"
    last_pad = getattr(sound_pads, "last_triggered", None)
    pad_str = last_pad if last_pad else "none"
    return f"mics=[{mics_summary}] | automix={automix_str} | rec={rec_str} | pad={pad_str}"


def plan_automix_transition(
    state: BoothState,
    candidates: list[object],
    limit: int = 1,
) -> object | None:
    if not state.auto_mix_active:
        return None
    from mantekaseek.dj.mixer import select_best_mix_suggestions

    selected = select_best_mix_suggestions(candidates, limit=limit)
    if not selected:
        return None
    return selected[0]


@dataclass(frozen=True)
class StemAutomixPlan:
    from_track_id: str
    to_track_id: str
    swap_bass_on_bar: int
    active_stems_incoming: tuple[str, ...]
    muted_stems_outgoing: tuple[str, ...]
    crossfade_sec: float
    notes: str


def build_stem_aware_automix(
    from_track: object,
    to_track: object,
    *,
    phrase_bars: int = 16,
    beats_per_bar: int = 4,
    bpm: float = 128.0,
) -> StemAutomixPlan:
    """Genera un plan de automix por capas de stems evitando choque de graves y armonias."""
    from mantekaseek.dj.controller import harmonic_compatible

    from_id = str(getattr(from_track, "track_id", "track_a"))
    to_id = str(getattr(to_track, "track_id", "track_b"))
    from_key = str(getattr(from_track, "camelot", "8A"))
    to_key = str(getattr(to_track, "camelot", "8A"))
    from_bpm = float(getattr(from_track, "bpm", bpm))
    to_bpm = float(getattr(to_track, "bpm", bpm))

    effective_bpm = bpm if bpm > 0 else max(60.0, (from_bpm + to_bpm) / 2.0)
    bars = max(4, int(phrase_bars))
    swap_bar = max(1, bars // 2)
    sec_per_beat = 60.0 / effective_bpm
    crossfade_sec = round(min(16.0, max(2.0, (bars // 2) * beats_per_bar * sec_per_beat)), 2)

    compat = harmonic_compatible(from_key, to_key)
    bpm_gap = abs(to_bpm - from_bpm)

    if not compat:
        incoming = ("drums", "bass")
        outgoing_muted = ("bass", "melody", "vocals")
        notes = "choque armonico: entra base ritmica y se silencian graves/melodia/voz salientes"
    elif bpm_gap > 3.5:
        incoming = ("drums",)
        outgoing_muted = ("vocals",)
        notes = "diferencia amplia de BPM: usar loop de drums y cortar voces salientes"
    else:
        incoming = ("drums", "bass", "melody")
        outgoing_muted = ("bass",)
        notes = "encaje fluido: intercambio de bass en mitad de frase manteniendo drums y melodia"

    return StemAutomixPlan(
        from_track_id=from_id,
        to_track_id=to_id,
        swap_bass_on_bar=swap_bar,
        active_stems_incoming=incoming,
        muted_stems_outgoing=outgoing_muted,
        crossfade_sec=crossfade_sec,
        notes=notes,
    )


def format_stem_aware_automix(plan: StemAutomixPlan) -> str:
    inc = ",".join(plan.active_stems_incoming)
    mut = ",".join(plan.muted_stems_outgoing)
    return (
        f"stem_automix {plan.from_track_id}->{plan.to_track_id}: "
        f"swap_bass_bar={plan.swap_bass_on_bar} | in=[{inc}] | mute_out=[{mut}] | "
        f"xfade={plan.crossfade_sec:.2f}s | {plan.notes}"
    )


@dataclass(frozen=True)
class SubBassClashReport:
    from_track_id: str
    to_track_id: str
    severity: str
    cut_low_end_bar: int
    recommended_action: str
    reason: str


def detect_sub_bass_clash(
    from_track: object,
    to_track: object,
    *,
    phrase_bars: int = 16,
) -> SubBassClashReport:
    from mantekaseek.dj.controller import harmonic_compatible

    from_id = str(getattr(from_track, "track_id", "track_a"))
    to_id = str(getattr(to_track, "track_id", "track_b"))
    k1 = str(getattr(from_track, "camelot", "8A")).strip().upper()
    k2 = str(getattr(to_track, "camelot", "8A")).strip().upper()
    b1 = float(getattr(from_track, "bpm", 128.0))
    b2 = float(getattr(to_track, "bpm", 128.0))
    bars = max(4, int(phrase_bars))
    cut_bar = max(1, bars // 2)
    compat = harmonic_compatible(k1, k2)
    bpm_diff = abs(b2 - b1)

    if not compat and bpm_diff > 2.5:
        return SubBassClashReport(
            from_id,
            to_id,
            "HIGH",
            cut_bar,
            "echo-out + bass swap",
            "choque armonico y desfase de BPM en subgraves",
        )
    if not compat or bpm_diff > 2.0:
        return SubBassClashReport(
            from_id,
            to_id,
            "MEDIUM",
            cut_bar,
            "high-pass outgoing bass",
            "riesgo de emborronamiento en low-end; cortar graves salientes",
        )
    return SubBassClashReport(
        from_id, to_id, "LOW", bars, "clean low-end swap", "subgraves alineados en compas y armonia"
    )


def format_sub_bass_clash(report: SubBassClashReport) -> str:
    return (
        f"sub_bass {report.from_track_id}->{report.to_track_id}: "
        f"severity={report.severity} | cut_bar={report.cut_low_end_bar} | "
        f"{report.recommended_action} | {report.reason}"
    )


@dataclass(frozen=True)
class LoopRescuePlan:
    track_id: str
    loop_bars: int
    loop_duration_s: float
    fx_tail: str
    recovery_action: str


def plan_loop_rescue(
    track: object,
    *,
    remaining_seconds: float = 6.0,
    default_bpm: float = 128.0,
) -> LoopRescuePlan:
    tid = str(getattr(track, "track_id", "deck_a"))
    bpm = max(60.0, float(getattr(track, "bpm", default_bpm)))
    bar_seconds = (60.0 / bpm) * 4.0
    rem = max(0.0, float(remaining_seconds))
    if rem <= 2.0:
        bars, fx, action = (
            1,
            "reverb_freeze + echo_1_2",
            "activar loop de 1 compas y preparar corte de emergencia",
        )
    elif rem <= 5.0:
        bars, fx, action = 2, "delay_1_4 + high_pass", "activar loop de 2 compases y filtrar graves"
    else:
        bars, fx, action = 4, "smooth_echo_out", "activar loop de 4 compases y entrar por frase"
    return LoopRescuePlan(
        track_id=tid,
        loop_bars=bars,
        loop_duration_s=round(bar_seconds * bars, 3),
        fx_tail=fx,
        recovery_action=action,
    )


def format_loop_rescue(plan: LoopRescuePlan) -> str:
    return (
        f"loop_rescue [{plan.track_id}]: {plan.loop_bars}c ({plan.loop_duration_s:.2f}s) | "
        f"fx={plan.fx_tail} | {plan.recovery_action}"
    )
