// manteka-studio.js — Perfiles MARTILLOHAMER, choques de stems, fraseo y auditoría de librería
'use strict';

(function (global) {
  const STEM_TYPES = ['vocals', 'bass', 'drums', 'other'];

  const BOOTH_PROFILES = {
    'martillohamer-club': {
      id: 'martillohamer-club',
      label: 'MARTILLOHAMER Club',
      targetLufs: -9.5,
      duckingDb: -3.0,
      fxChain: ['HPF 35Hz', 'Comp Glue', 'Stereo Widener'],
    },
    'martillohamer-broadcast': {
      id: 'martillohamer-broadcast',
      label: 'MARTILLOHAMER Broadcast',
      targetLufs: -14.0,
      duckingDb: -4.5,
      fxChain: ['Limiter -1dBTP', 'De-Esser', 'EQ Gentle'],
    },
    'martillohamer-vinyl-warm': {
      id: 'martillohamer-vinyl-warm',
      label: 'MARTILLOHAMER Vinyl Warm',
      targetLufs: -11.5,
      duckingDb: -2.0,
      fxChain: ['Tape Saturation', 'Lowpass 16kHz', 'Warmth Bus'],
    },
  };

  function evaluateStemClash(stemA, stemB) {
    const a = String(stemA || 'drums').toLowerCase();
    const b = String(stemB || 'vocals').toLowerCase();
    if (!STEM_TYPES.includes(a) || !STEM_TYPES.includes(b)) {
      return { clash: false, score: 0.75, recipe: 'Balance estándar de capas' };
    }
    if (a === 'vocals' && b === 'vocals') {
      return { clash: true, score: 0.2, recipe: 'Cortar vocal B o alternar cada 8/16 compases' };
    }
    if (a === 'bass' && b === 'bass') {
      return { clash: true, score: 0.25, recipe: 'HPF en canal entrante (>140 Hz) y dejar un solo subgrave' };
    }
    if (a === 'drums' && b === 'drums') {
      return { clash: false, score: 0.7, recipe: 'Alinear transitorios y usar loop de 4 tiempos en entrada' };
    }
    return { clash: false, score: 0.92, recipe: 'Capa complementaria lista para mezcla limpia' };
  }

  function suggestPhraseAndLoop(bpm, bars = 16) {
    const safeBpm = Number.isFinite(Number(bpm)) && Number(bpm) > 40 ? Number(bpm) : 130;
    const safeBars = [8, 16, 32].includes(Number(bars)) ? Number(bars) : 16;
    const secPerBeat = 60 / safeBpm;
    const loopBeats = safeBpm >= 135 ? 2 : 4;
    return {
      bpm: safeBpm,
      bars: safeBars,
      phraseSeconds: Number((safeBars * 4 * secPerBeat).toFixed(2)),
      loopBeats,
      loopSeconds: Number((loopBeats * secPerBeat).toFixed(2)),
    };
  }

  function auditLibrary(tracks) {
    const list = Array.isArray(tracks) ? tracks : [];
    const seen = new Set();
    const duplicates = [];
    const missingBpm = [];
    const missingCamelot = [];
    const unlinked = [];

    list.forEach((tr, i) => {
      if (!tr) return;
      const id = tr.id || tr.key || ('track-' + i);
      const norm = String(tr.title || tr.name || id).trim().toLowerCase() + '|' + String(tr.size || '');
      if (seen.has(norm)) duplicates.push(id);
      else seen.add(norm);
      if (!tr.bpm || Number(tr.bpm) <= 0) missingBpm.push(id);
      if (!tr.camelot) missingCamelot.push(id);
      if (!tr.url) unlinked.push(id);
    });

    return {
      total: list.length,
      duplicates,
      missingBpm,
      missingCamelot,
      unlinked,
      healthy:
        duplicates.length === 0 &&
        missingBpm.length === 0 &&
        unlinked.length === 0,
    };
  }

  const api = {
    STEM_TYPES,
    BOOTH_PROFILES,
    getProfile(id) {
      return BOOTH_PROFILES[id] || BOOTH_PROFILES['martillohamer-club'];
    },
    evaluateStemClash,
    suggestPhraseAndLoop,
    auditLibrary,
  };

  global.MantekaStudio = api;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
