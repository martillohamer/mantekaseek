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

  function mountBoothBar() {
    if (typeof document === 'undefined' || !document.body) return;
    if (document.getElementById('manteka-booth-bar')) return;

    const bar = document.createElement('div');
    bar.id = 'manteka-booth-bar';
    bar.style.cssText = [
      'display:flex',
      'flex-wrap:wrap',
      'align-items:center',
      'gap:10px',
      'padding:8px 12px',
      'margin:8px 12px',
      'border-radius:6px',
      'background:linear-gradient(180deg, rgba(34,39,46,0.96) 0%, rgba(16,19,24,0.98) 100%)',
      'border:1px solid rgba(180,192,208,0.24)',
      'box-shadow:inset 0 1px 0 rgba(255,255,255,0.08), 0 2px 6px rgba(0,0,0,0.45)',
      'color:#f0f4f8',
      'font-size:12px',
      'font-family:monospace',
    ].join(';');

    const ctrlStyle = [
      'min-height:28px',
      'padding:4px 10px',
      'border-radius:4px',
      'background:#11151b',
      'color:#f8fafc',
      'border:1px solid rgba(148,163,184,0.38)',
      'font-family:inherit',
      'font-size:12px',
      'cursor:pointer',
    ].join(';');

    profileSel.style.cssText = ctrlStyle + ';min-width:255px;';
    stemASel.style.cssText = ctrlStyle + ';min-width:96px;';
    stemBSel.style.cssText = ctrlStyle + ';min-width:96px;';
    btnCheck.style.cssText =
      ctrlStyle +
      ';background:linear-gradient(180deg,#2d3748 0%,#1a202c 100%);border-color:rgba(226,232,240,0.45);font-weight:600;';

    const profileSel = document.createElement('select');
    profileSel.id = 'manteka-profile-select';
    profileSel.setAttribute('aria-label', 'Perfil de cabina MARTILLOHAMER');
    Object.values(BOOTH_PROFILES).forEach((prof) => {
      const opt = document.createElement('option');
      opt.value = prof.id;
      opt.textContent = prof.label + ' (' + prof.targetLufs + ' LUFS)';
      profileSel.appendChild(opt);
    });

    const stemASel = document.createElement('select');
    stemASel.id = 'manteka-stem-a';
    stemASel.setAttribute('aria-label', 'Stem Deck A');
    STEM_TYPES.forEach((st) => {
      const opt = document.createElement('option');
      opt.value = st;
      opt.textContent = 'A:' + st;
      stemASel.appendChild(opt);
    });

    const stemBSel = document.createElement('select');
    stemBSel.id = 'manteka-stem-b';
    stemBSel.setAttribute('aria-label', 'Stem Deck B');
    ['vocals', 'bass', 'drums', 'other'].forEach((st, i) => {
      const opt = document.createElement('option');
      opt.value = st;
      opt.textContent = 'B:' + st;
      if (i === 1) opt.selected = true;
      stemBSel.appendChild(opt);
    });

    const btnCheck = document.createElement('button');
    btnCheck.type = 'button';
    btnCheck.id = 'manteka-btn-check';
    btnCheck.textContent = 'Mix & Audit';

    const outSpan = document.createElement('span');
    outSpan.id = 'manteka-booth-readout';
    outSpan.style.opacity = '0.9';

    function resolveActiveBpm() {
      const candidates = [];
      if (global.decks && typeof global.decks === 'object') {
        ['A', 'B', 'a', 'b'].forEach((k) => {
          const d = global.decks[k];
          if (!d) return;
          const bpmVal = Number(d.bpm || (d.track && d.track.bpm) || 0);
          if (Number.isFinite(bpmVal) && bpmVal > 40) {
            const isPlaying = d.state === 'PLAYING' || (d.audio && !d.audio.paused);
            candidates.push({ bpm: bpmVal, priority: isPlaying ? 0 : 1 });
          }
        });
      }
      if (global.Library && global.Library.sel) {
        const selBpm = Number(global.Library.sel.bpm || 0);
        if (Number.isFinite(selBpm) && selBpm > 40) {
          candidates.push({ bpm: selBpm, priority: 2 });
        }
      }
      candidates.sort((x, y) => x.priority - y.priority);
      return candidates.length ? candidates[0].bpm : 130;
    }

    function refreshReadout() {
      const prof = api.getProfile(profileSel.value);
      const clash = evaluateStemClash(stemASel.value, stemBSel.value);
      const libTracks =
        global.Library && Array.isArray(global.Library.tracks) ? global.Library.tracks : [];
      const aud = auditLibrary(libTracks);
      const activeBpm = resolveActiveBpm();
      const phrase = suggestPhraseAndLoop(activeBpm, 16);
      const statusText =
        prof.label +
        ' · ' +
        (clash.clash ? 'CHOQUE' : 'OK') +
        ' (' +
        clash.recipe +
        ') · Loop ' +
        phrase.loopBeats +
        't (' +
        phrase.loopSeconds +
        's) · Lib:' +
        aud.total +
        ' [sinBPM:' +
        aud.missingBpm.length +
        ' sinUrl:' +
        aud.unlinked.length +
        ']';
      outSpan.textContent = statusText;
      if (typeof global.setStatus === 'function') {
        global.setStatus(statusText);
      }
    }

    profileSel.addEventListener('change', refreshReadout);
    stemASel.addEventListener('change', refreshReadout);
    stemBSel.addEventListener('change', refreshReadout);
    btnCheck.addEventListener('click', refreshReadout);

    bar.appendChild(profileSel);
    bar.appendChild(stemASel);
    bar.appendChild(stemBSel);
    bar.appendChild(btnCheck);
    bar.appendChild(outSpan);

    const anchor = document.querySelector('header') || document.body.firstElementChild;
    if (anchor && anchor.parentNode) {
      anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    } else {
      document.body.prepend(bar);
    }
    refreshReadout();
  }

  api.mountBoothBar = mountBoothBar;
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mountBoothBar, { once: true });
    } else {
      mountBoothBar();
    }
  }

  global.MantekaStudio = api;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
