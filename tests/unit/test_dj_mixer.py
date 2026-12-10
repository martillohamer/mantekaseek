from mantekaseek.dj.mixer import TrackCandidateDJ, suggest_next_tracks


def test_suggest_next_tracks_prioritizes_harmonic_and_bpm_fit() -> None:
    c1 = TrackCandidateDJ(track_id="1", title="Tema 1", bpm=126.5, camelot="9A")
    c2 = TrackCandidateDJ(track_id="2", title="Tema 2", bpm=126.0, camelot="8A")
    c3 = TrackCandidateDJ(track_id="3", title="Tema 3", bpm=142.0, camelot="8A")
    c4 = TrackCandidateDJ(track_id="4", title="Tema 4", bpm=126.0, camelot="2B")

    suggestions = suggest_next_tracks(
        current_bpm=126.0,
        current_camelot="8A",
        candidates=[c4, c3, c1, c2],
        max_bpm_delta=4.0,
    )
    assert [s.track_id for s in suggestions] == ["2", "1"]


def test_rank_mix_suggestions_prioritizes_harmonic_and_bpm() -> None:
    from mantekaseek.dj.mixer import MixSuggestion, rank_mix_suggestions

    sug_bpm_lejos = MixSuggestion(
        track_id="t_bpm_lejos",
        bpm_diff=8.0,
        harmonic_score=1.0,
    )
    sug_ideal = MixSuggestion(
        track_id="t_ideal",
        bpm_diff=0.5,
        harmonic_score=1.0,
    )
    sug_armonia_baja = MixSuggestion(
        track_id="t_armonia_baja",
        bpm_diff=0.5,
        harmonic_score=0.2,
    )

    ranked = rank_mix_suggestions([sug_bpm_lejos, sug_armonia_baja, sug_ideal])
    assert [item.track_id for item in ranked] == ["t_ideal", "t_bpm_lejos", "t_armonia_baja"]


def test_filter_mix_suggestions_by_harmony_and_bpm() -> None:
    from mantekaseek.dj.mixer import MixSuggestion, filter_mix_suggestions

    candidatos = [
        MixSuggestion(track_id="valida", bpm_diff=1.5, harmonic_score=0.9),
        MixSuggestion(track_id="bpm_alto", bpm_diff=6.0, harmonic_score=1.0),
        MixSuggestion(track_id="armonia_baja", bpm_diff=1.0, harmonic_score=0.3),
    ]

    filtradas = filter_mix_suggestions(
        candidatos,
        min_harmonic_score=0.7,
        max_bpm_diff=3.0,
    )
    assert [item.track_id for item in filtradas] == ["valida"]


def test_select_best_mix_suggestions_filters_and_ranks() -> None:
    from mantekaseek.dj.mixer import MixSuggestion, select_best_mix_suggestions

    candidatos = [
        MixSuggestion(track_id="t_bpm_lejos", bpm_diff=7.5, harmonic_score=1.0),
        MixSuggestion(track_id="t_buena_b", bpm_diff=2.0, harmonic_score=0.8),
        MixSuggestion(track_id="t_buena_a", bpm_diff=0.5, harmonic_score=0.8),
        MixSuggestion(track_id="t_armonia_baja", bpm_diff=0.2, harmonic_score=0.2),
    ]

    seleccionadas = select_best_mix_suggestions(
        candidatos,
        min_harmonic_score=0.7,
        max_bpm_diff=3.0,
    )
    assert [item.track_id for item in seleccionadas] == ["t_buena_a", "t_buena_b"]


def test_format_mix_suggestion() -> None:
    from mantekaseek.dj.mixer import MixSuggestion, format_mix_suggestion

    sug = MixSuggestion(track_id="pista_99", bpm_diff=1.5, harmonic_score=0.9)
    texto = format_mix_suggestion(sug)
    assert "pista_99" in texto
    assert "1.5" in texto
    assert "0.9" in texto


def test_dig_contextual_candidates_respects_used_ids_harmony_and_curve() -> None:
    from mantekaseek.dj.mixer import dig_contextual_candidates, format_dig_candidate

    current = TrackCandidateDJ("c0", "Current Groove", 124.0, "8A")
    pool = [
        current,
        TrackCandidateDJ("c1", "Already Played", 124.5, "8A"),
        TrackCandidateDJ("c2", "Fifth Lift", 125.5, "9A"),
        TrackCandidateDJ("c3", "Key Clash", 124.5, "2B"),
        TrackCandidateDJ("c4", "Too Fast", 136.0, "8A"),
    ]
    picks = dig_contextual_candidates(
        pool,
        current_track=current,
        target_bpm=125.5,
        curve="warm-up",
        max_bpm_delta=4.0,
        used_ids={"c1"},
        limit=2,
    )
    assert [p.track_id for p in picks] == ["c2", "c3"]
    line = format_dig_candidate(picks[0], current)
    assert "crate c0->c2 (Fifth Lift):" in line
    assert "armonica" in line


def test_predict_and_format_floor_transition() -> None:
    from mantekaseek.dj.mixer import (
        TrackCandidateDJ,
        format_floor_transition,
        predict_floor_transition,
    )

    a = TrackCandidateDJ("m1", "Alpha", 128.0, "8A")
    b = TrackCandidateDJ("m2", "Beta", 128.0, "9A")
    c = TrackCandidateDJ("m3", "Gamma", 134.0, "3B")

    peak_adv = predict_floor_transition(a, b, phase="peak")
    assert peak_adv.technique == "stem bass+drums swap"
    assert peak_adv.bars == 8
    assert "floor_mix [peak] m1->m2:" in format_floor_transition(peak_adv)

    clash_adv = predict_floor_transition(a, c, phase="climax")
    assert clash_adv.technique == "echo-out + slam drop"
    assert clash_adv.bars == 4
