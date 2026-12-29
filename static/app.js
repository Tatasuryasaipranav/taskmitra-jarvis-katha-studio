const state = {
  // Audio preloader cache eliminates lag between scenes!
  preloadedAudio: new Map(),
  view: "katha",
  health: null,
  library: null,
  inputTab: "starters",
  selectedBookId: null,
  mode: "Bedtime Story",
  ttsModel: "bulbul:v4-flash",
  usedVision: false,
  visionFiles: [],
  pollTimer: null,
  episode: null,
  currentLine: 0,
  isPlaying: false,
  continuousMode: false,
  pendingAudioRefresh: false,
  showEnglish: true,
  playbackRate: 1.0,
  audioEl: new Audio(),
  askHistory: [],
  askInFlight: false,
  askAudio: null,
  // Web Audio waveform + ambient bed
  audioCtx: null,
  analyser: null,
  sourceConnected: false,
  ambientMode: "off",
  ambientNodes: [],
  ambientGain: null,
  ambientVol: 0.14,
  vizRaf: null,
  // JARVIS state
  dryRun: false,
  recorder: null,
  recTarget: null,
  focusEndsAt: null,
  timerInterval: null,
};

state.audioEl.removeAttribute("crossorigin");

const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function toast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = `toast${isError ? " error" : ""}`;
  el.textContent = msg;
  $("#toastHost").appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

async function api(url, opts = {}) {
  const headers = opts.body instanceof FormData ? {} : { "Content-Type": "application/json" };
  const res = await fetch(url, { headers, ...opts });
  let data = {};
  try {
    data = await res.json();
  } catch (_) {}
  if (!res.ok) throw new Error(data.detail || `Error ${res.status}`);
  return data;
}

function switchView(view) {
  state.view = view;
  $$(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
}

// ── Web Audio API: Live Waveform Visualizer & Procedural Ambient Beds ───────
// Native audio playback directly on state.audioEl (NO Web Audio MediaElementSource hijacking —
// prevents Chrome/Edge auto-muting, AudioContext suspend silence, and high-CPU resampling lag!).
state.audioEl.muted = false;
state.audioEl.volume = 1.0;
state.audioEl.preload = "auto";
state.audioEl.removeAttribute("crossorigin");

function ensureAudioGraph() {
  // Lazy AudioContext used strictly for optional ambient sound beds (never hijacks voice audio!)
  if (!state.audioCtx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    state.audioCtx = new AC();
  }
  if (state.audioCtx.state === "suspended") {
    state.audioCtx.resume().catch(() => {});
  }
  return state.audioCtx;
}

function isGaplessEpisode(ep) {
  return Boolean(
    ep?.has_full_audio &&
    ep?.full_audio_url &&
    Array.isArray(ep?.lines) &&
    ep.lines.length > 0 &&
    ep.lines.every((ln) => Number.isFinite(Number(ln.start_sec)) && Number.isFinite(Number(ln.end_sec)))
  );
}

function findLineIndexAtTime(ep, t) {
  const lines = ep?.lines || [];
  if (!lines.length) return 0;
  for (let i = 0; i < lines.length; i++) {
    const start = Number(lines[i].start_sec || 0);
    const end = Number(lines[i].end_sec || 0);
    if (t < end || i === lines.length - 1) return t >= start || i === 0 ? i : Math.max(0, i - 1);
  }
  return lines.length - 1;
}

function syncLineFromAudioClock() {
  const ep = state.episode;
  if (!state.continuousMode || !ep?.lines?.length) return;
  const idx = findLineIndexAtTime(ep, Number(state.audioEl.currentTime || 0));
  if (idx !== state.currentLine) {
    state.currentLine = idx;
    syncHighlights();
  }
}

function startWaveformLoop() {
  if (state.vizRaf) cancelAnimationFrame(state.vizRaf);
  const draw = () => {
    const canvas = $("#waveformCanvas");
    if (!canvas) return;
    if (state.isPlaying && state.continuousMode) syncLineFromAudioClock();
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    const activeLine = state.episode?.lines?.[state.currentLine];
    const barColor = activeLine?.color || "#E8A849";
    const bars = 46;
    const gap = 3;
    const bw = (W - gap * (bars - 1)) / bars;

    const t = Date.now() / (state.isPlaying ? 150 : 480);
    for (let i = 0; i < bars; i++) {
      const wave = Math.abs(Math.sin(t + i * 0.42)) * 0.55 + Math.abs(Math.cos(t * 0.7 - i * 0.19)) * 0.35;
      const norm = state.isPlaying ? Math.max(0.16, wave) : 0.08 + 0.06 * Math.abs(Math.sin(t + i * 0.25));
      const bh = Math.max(4, norm * (H - 8));
      const x = i * (bw + gap);
      const y = (H - bh) / 2;
      ctx.fillStyle = barColor;
      ctx.globalAlpha = state.isPlaying ? 0.88 : 0.32;
      ctx.beginPath();
      ctx.roundRect ? ctx.roundRect(x, y, bw, bh, 3) : ctx.rect(x, y, bw, bh);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    state.vizRaf = requestAnimationFrame(draw);
  };
  draw();
}

function stopAmbient() {
  state.ambientNodes.forEach((n) => {
    try { n.stop?.(); n.disconnect?.(); } catch (_) {}
  });
  state.ambientNodes = [];
}

function setAmbient(mode) {
  state.ambientMode = mode;
  stopAmbient();
  $$(".amb-chip").forEach((c) => c.classList.toggle("active", c.dataset.amb === mode));
  if (mode === "off") return;

  const ctx = ensureAudioGraph();
  if (!ctx) return;

  const master = ctx.createGain();
  master.gain.value = state.ambientVol;
  master.connect(ctx.destination);
  state.ambientGain = master;
  state.ambientNodes.push(master);

  // Soft noise buffer generated procedurally (zero external assets!)
  const bufSize = ctx.sampleRate * 3;
  const buf = ctx.createBuffer(1, bufSize, ctx.sampleRate);
  const data = buf.getChannelData(0);
  let last = 0;
  for (let i = 0; i < bufSize; i++) {
    const white = Math.random() * 2 - 1;
    if (mode === "library") {
      data[i] = (last + 0.02 * white) / 1.02;
      last = data[i];
      data[i] *= 2.8;
    } else if (mode === "rain") {
      data[i] = (last + 0.08 * white) / 1.08;
      last = data[i];
      data[i] *= 1.5;
    } else {
      data[i] = (last + 0.04 * white) / 1.04;
      last = data[i];
      data[i] *= 1.8;
    }
  }
  const src = ctx.createBufferSource();
  src.buffer = buf;
  src.loop = true;

  const filter = ctx.createBiquadFilter();
  filter.type = mode === "rain" ? "bandpass" : "lowpass";
  filter.frequency.value = mode === "rain" ? 1100 : mode === "library" ? 340 : 520;
  filter.Q.value = mode === "rain" ? 0.6 : 1.0;

  src.connect(filter);
  filter.connect(master);
  src.start();
  state.ambientNodes.push(src, filter);

  // Subtle harmonic cricket shimmer for Night Forest
  if (mode === "forest") {
    const osc = ctx.createOscillator();
    const oscGain = ctx.createGain();
    osc.frequency.value = 392;
    oscGain.gain.value = 0.015;
    osc.connect(oscGain);
    oscGain.connect(master);
    osc.start();
    state.ambientNodes.push(osc, oscGain);
  }
}

// ── Katha Studio ────────────────────────────────────────────────────────────
function updateKathaStats() {
  const st = state.library?.stats || {};
  $("#statFinished").textContent = st.books_finished ?? 0;
  $("#statXp").textContent = st.quiz_xp ?? 0;
  $("#statStreak").textContent = `${st.streak_days ?? 1}d`;
  $("#statMinutes").textContent = `${st.minutes_listened ?? 0}m`;
}

function renderDictionaries() {
  const dicts = state.library?.dictionaries || [];
  const sel = $("#dictSelect");
  const prev = sel.value;
  sel.innerHTML = `<option value="">Default pronunciation (no dictionary)</option>` + dicts
    .map((d) => `<option value="${esc(d.dictionary_id)}">${esc(d.dictionary_id)}</option>`)
    .join("");
  if (prev && dicts.some((d) => d.dictionary_id === prev)) sel.value = prev;
  $("#dictActiveTag").textContent = sel.value || "None";
}

function renderClonedVoices() {
  const voices = state.library?.cloned_voices || [];
  const sel = $("#cloneSelect");
  if (!sel) return;
  const prev = sel.value;
  sel.innerHTML = `<option value="">Use sweet Sarvam cast (recommended)</option>` + voices
    .map((v) => `<option value="${esc(v.id)}">${esc(v.name)} (${esc(v.language || "multi")})</option>`)
    .join("");
  if (prev && voices.some((v) => v.id === prev)) sel.value = prev;
  const chosen = voices.find((v) => v.id === sel.value);
  $("#cloneActiveTag").textContent = chosen ? chosen.name : "Off";
}

function renderVoiceAgentSummary() {
  const va = state.library?.voice_agent;
  const box = $("#voiceAgentSummary");
  if (!va || !box) return;
  const agents = (va.council_agents || [])
    .map((a) => `<span class="meta-chip">${esc(a.name)} · ${esc(a.model)}</span>`)
    .join(" ");
  box.innerHTML = `
    <div class="tiny-note" style="margin:0 0 6px;"><strong>Built-in Sarvam Voice Agent Active</strong> · 48 kHz Sweet Mastering (${esc(va.key_source || "SARVAM_API_KEY")})</div>
    <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px;">${agents}</div>
    <small style="color:var(--muted)">${esc(va.samvaad_cloud?.note || "")}</small>
  `;
}

function renderLanguages() {
  const langs = state.library?.languages || [];
  const opts = langs.map((l) => `<option value="${esc(l.code)}">${esc(l.name)} (${esc(l.native)})</option>`).join("");
  $("#kathaLangSelect").innerHTML = opts;
  $("#visionLangSelect").innerHTML = opts;
  $("#jarvisLangSelect").innerHTML = opts;
  if ($("#focusLangSelect")) { $("#focusLangSelect").innerHTML = opts; $("#focusLangSelect").value = "en-IN"; }
  $("#visionLangSelect").value = "en-IN";
  $("#jarvisLangSelect").value = "en-IN";
  renderCastPreview();
}

function fmtDuration(sec) {
  const s = Math.max(0, Math.round(Number(sec || 0)));
  if (!s) return "";
  const m = Math.floor(s / 60);
  const r = String(s % 60).padStart(2, "0");
  return `${m}:${r}`;
}

function renderCastPreview() {
  const code = $("#kathaLangSelect").value || "te-IN";
  const lang = state.library?.languages?.find((l) => l.code === code) || state.library?.languages?.[0];
  if (!lang?.cast) return;
  $("#castPreview").innerHTML = lang.cast
    .map((c) => `<span class="cast-mini" title="${esc(c.desc || "")}"><span class="cast-dot" style="background:${esc(c.color)}"></span>${esc(c.role)}</span>`)
    .join("");
}

function renderStarters() {
  const books = state.library?.starter_books || [];
  if (!state.selectedBookId && books.length) state.selectedBookId = books[0].id;
  $("#starterGrid").innerHTML = books
    .map(
      (b) => `
      <button type="button" class="book-card ${b.id === state.selectedBookId ? "selected" : ""}" style="--book-accent:${esc(b.accent)}" data-book-id="${esc(b.id)}">
        <span class="bk-genre">${esc(b.genre)}</span>
        <h4>${esc(b.title)}</h4>
        <small>${esc(b.author)}</small>
      </button>`
    )
    .join("");
  $$(".book-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedBookId = btn.dataset.bookId;
      state.usedVision = false;
      const b = books.find((x) => x.id === state.selectedBookId);
      if (b?.default_mode) {
        state.mode = b.default_mode;
        $$("#modeChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.mode === state.mode));
      }
      renderStarters();
    });
  });
}

function renderShelf() {
  const eps = state.library?.episodes || [];
  $("#shelfCount").textContent = `${eps.length} saved`;
  if (!eps.length) {
    $("#shelfGrid").innerHTML = `<p class="tiny-note">Generated episodes appear here ready to replay or download.</p>`;
    return;
  }
  $("#shelfGrid").innerHTML = eps
    .map(
      (ep) => `
      <div class="shelf-card" style="--shelf-accent:${esc(ep.accent)}" data-ep-id="${esc(ep.id)}">
        <span class="eyebrow amber" style="margin:0">${esc(ep.mode)} · ${esc(ep.language_name)}</span>
        <h4>${esc(ep.title)}</h4>
        <small>${ep.line_count}${ep.target_lines && ep.target_lines > ep.line_count ? `/${ep.target_lines}` : ""} scenes${ep.duration_sec ? ` · ${fmtDuration(ep.duration_sec)}` : ""} · ${esc(ep.status === "rendering" ? `Act ${ep.acts_done}/${ep.acts_total}…` : ep.tts_model)}${ep.quiz_completed ? ` · Quiz ${esc(ep.quiz_score)}` : ""}</small>
        <div class="shelf-card-foot">
          <span class="meta-chip">${esc(ep.prism?.mood_label || ep.genre)}</span>
          <button type="button" class="del-btn" data-del-id="${esc(ep.id)}">Delete</button>
        </div>
      </div>`
    )
    .join("");

  $$(".shelf-card").forEach((card) => {
    card.addEventListener("click", async (e) => {
      if (e.target.closest(".del-btn")) return;
      try {
        const data = await api(`/api/katha/episodes/${encodeURIComponent(card.dataset.epId)}`);
        openEpisode(data.episode);
        window.scrollTo({ top: 0, behavior: "smooth" });
      } catch (err) {
        toast(err.message, true);
      }
    });
  });
  $$(".del-btn").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        const id = btn.dataset.delId;
        const data = await api(`/api/katha/episodes/${encodeURIComponent(id)}`, { method: "DELETE" });
        state.library = { ...data.library, dictionaries: state.library?.dictionaries || [] };
        if (state.episode?.id === id) {
          stopAudio();
          state.episode = null;
          $("#activeEpisodeView").hidden = true;
          $("#emptyStage").hidden = false;
        }
        renderShelf();
        toast("Removed from shelf.");
      } catch (err) {
        toast(err.message, true);
      }
    });
  });
}

function stopAudio() {
  state.audioEl.pause();
  state.isPlaying = false;
}

function preloadLine(idx) {
  const ep = state.episode;
  if (!ep?.lines || idx < 0 || idx >= ep.lines.length) return;
  const ln = ep.lines[idx];
  if (!ln.audio_url || state.preloadedAudio.has(ln.audio_url)) return;
  const a = new Audio();
  a.preload = "auto";
  a.src = ln.audio_url;
  state.preloadedAudio.set(ln.audio_url, a);
}

function playLine(idx, startAt = 0) {
  const ep = state.episode;
  if (!ep?.lines?.length) return;
  const clamped = Math.max(0, Math.min(idx, ep.lines.length - 1));
  state.currentLine = clamped;
  const line = ep.lines[clamped];
  state.audioEl.muted = false;
  state.audioEl.volume = 1.0;
  state.audioEl.playbackRate = 1.0;

  if (state.continuousMode && ep.full_audio_url) {
    const fullWanted = new URL(ep.full_audio_url, window.location.origin).href;
    if (state.audioEl.src !== fullWanted) {
      state.audioEl.src = ep.full_audio_url;
    }
    const targetSec = Math.max(0, Number(line.start_sec || 0) + Math.max(0, Number(startAt || 0)));
    const seekAndPlay = () => {
      try { state.audioEl.currentTime = targetSec; } catch (_) {}
      state.audioEl.play().then(() => {
        state.isPlaying = true;
        syncHighlights();
      }).catch(() => {
        state.isPlaying = false;
        syncHighlights();
        toast("Click Play from Start once to enable audio.", false);
      });
    };
    if (state.audioEl.readyState >= 1) seekAndPlay();
    else {
      state.audioEl.addEventListener("loadedmetadata", seekAndPlay, { once: true });
      state.audioEl.load();
    }
    syncHighlights();
    return;
  }

  if (!line.audio_url) return toast("No audio for this scene.", true);
  const fullWanted = new URL(line.audio_url, window.location.origin).href;
  const sameSrc = state.audioEl.src === fullWanted;
  if (!sameSrc) {
    state.audioEl.src = line.audio_url;
  }
  if (startAt >= 0 && Number.isFinite(startAt)) {
    try { state.audioEl.currentTime = startAt; } catch (_) {}
  }
  preloadLine(clamped + 1);
  preloadLine(clamped + 2);
  state.audioEl.play().then(() => {
    state.isPlaying = true;
    syncHighlights();
  }).catch(() => {
    state.isPlaying = false;
    syncHighlights();
    toast("Click Play from Start once to enable audio.", false);
  });
  syncHighlights();
}

function playFromStart() {
  if (!state.episode?.lines?.length) return;
  // Always jump back to Scene 1, 0:00 inside the seamless continuous stream!
  if (state.continuousMode && state.pendingAudioRefresh && state.episode.full_audio_url) {
    state.audioEl.src = state.episode.full_audio_url;
    state.pendingAudioRefresh = false;
  }
  playLine(0, 0);
}

function resumeOrPause() {
  if (!state.episode?.lines?.length) return;
  state.audioEl.muted = false;
  state.audioEl.volume = 1.0;
  if (state.isPlaying) {
    state.audioEl.pause();
    state.isPlaying = false;
    syncHighlights();
    return;
  }
  // If paused mid-line, continue from exact current second; otherwise play current line
  if (state.audioEl.src && !state.audioEl.ended && state.audioEl.currentTime > 0) {
    state.audioEl.play().then(() => {
      state.isPlaying = true;
      syncHighlights();
    }).catch(() => {
      playLine(state.currentLine);
    });
  } else {
    playLine(state.currentLine, 0);
  }
}

function syncHighlights() {
  const ep = state.episode;
  if (!ep) return;
  const active = ep.lines[state.currentLine];
  $$(".script-line").forEach((el, i) => {
    const on = i === state.currentLine;
    el.classList.toggle("active", on);
    if (on && state.isPlaying) el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  });
  $$(".actor-card").forEach((el) => {
    el.classList.toggle("speaking", state.isPlaying && active && Number(el.dataset.slot) === active.cast_slot);
  });
  const resumeBtn = $("#resumePauseBtn");
  if (resumeBtn) {
    const hasProgress = state.audioEl.currentTime > 0 && !state.audioEl.ended;
    resumeBtn.textContent = state.isPlaying ? "❚❚ Pause" : hasProgress ? "▶ Resume" : "▶ Play";
  }
  const st = $("#playerStatus");
  if (st && active) st.textContent = `Scene ${state.currentLine + 1}/${ep.lines.length} · ${active.character}`;
}

state.audioEl.addEventListener("ended", () => {
  if (!state.episode) return;
  if (state.currentLine + 1 < state.episode.lines.length) playLine(state.currentLine + 1);
  else {
    state.isPlaying = false;
    syncHighlights();
    toast("Episode finished! Take the 2-question quiz to earn XP.");
  }
});

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

function renderScriptLinesHtml(ep) {
  let lastAct = 0;
  return (ep.lines || [])
    .map((ln, i) => {
      const actNum = ln.act || 1;
      const divider = actNum !== lastAct && (ep.acts_total || 1) > 1
        ? `<div class="act-divider">Act ${actNum} · ${esc(ln.act_title || `Part ${actNum}`)}</div>`
        : "";
      lastAct = actNum;
      return `${divider}
        <div class="script-line ${i === state.currentLine ? "active" : ""}" data-idx="${i}" style="--line-color:${esc(ln.color)}">
          <div class="sl-head">
            <span class="sl-char">${esc(ln.character)} <span style="color:var(--muted);font-weight:500">· ${esc(ln.role || "Storyteller")}</span></span>
            <span class="sl-emotion">${esc(ln.emotion_label)}${ln.duration_sec ? ` · ${fmtDuration(ln.duration_sec)}` : ""}</span>
          </div>
          <div class="sl-native">${esc(ln.clean_text)}</div>
          ${ln.performed_text && ln.performed_text !== ln.clean_text ? `<div class="sl-tags">Performed: ${esc(ln.performed_text)}</div>` : ""}
          ${ln.english_meaning ? `<div class="sl-en" ${state.showEnglish ? "" : "hidden"}>${esc(ln.english_meaning)}</div>` : ""}
        </div>`;
    })
    .join("");
}

function bindScriptClicks() {
  $$(".script-line").forEach((el) => el.addEventListener("click", () => playLine(Number(el.dataset.idx))));
}

function startEpisodePolling(epId) {
  stopPolling();
  state.pollTimer = setInterval(async () => {
    if (!state.episode || state.episode.id !== epId) return stopPolling();
    try {
      const data = await api(`/api/katha/episodes/${encodeURIComponent(epId)}`);
      const fresh = data.episode;
      const prevCount = state.episode.lines?.length || 0;
      state.episode = fresh;
      const prog = $("#renderProgress");
      if (prog) {
        const pct = Math.min(100, Math.round(((fresh.acts_done || 1) / (fresh.acts_total || 1)) * 100));
        if (fresh.status === "rendering") {
          prog.hidden = false;
          prog.innerHTML = `<div class="rp-row"><span><strong>Generating full story in background:</strong> Act ${fresh.acts_done}/${fresh.acts_total} · ${fresh.lines.length}/${fresh.target_lines} scenes</span><span class="mono">${fmtDuration(fresh.duration_sec)} ready</span></div><div class="bar"><i style="width:${pct}%"></i></div>`;
        } else {
          prog.hidden = true;
        }
      }
      if ((fresh.lines?.length || 0) !== prevCount && $("#scriptList")) {
        $("#scriptList").innerHTML = renderScriptLinesHtml(fresh);
        bindScriptClicks();
        const durChip = $("#epDurationChip");
        if (durChip && fresh.duration_sec) durChip.textContent = `${fmtDuration(fresh.duration_sec)} total`;
        const scChip = $("#epSceneChip");
        if (scChip) scChip.textContent = `${fresh.lines.length} scenes`;
        const dlBtn = $("#epDownloadBtn");
        if (dlBtn && fresh.full_audio_url) dlBtn.href = fresh.full_audio_url;
        state.continuousMode = isGaplessEpisode(fresh);
        if (state.isPlaying) {
          state.pendingAudioRefresh = true;
        } else if (fresh.full_audio_url && $("#nativeAudioBar")) {
          const prevTime = Number(state.audioEl.currentTime || 0);
          state.audioEl.src = fresh.full_audio_url;
          try { state.audioEl.currentTime = prevTime; } catch (_) {}
          state.pendingAudioRefresh = false;
        }
        syncHighlights();
      }
      if (fresh.status !== "rendering") {
        stopPolling();
        const lib = await api("/api/katha/library");
        state.library = lib;
        updateKathaStats();
        renderShelf();
        toast(fresh.status === "ready" ? `Full episode ready (${fmtDuration(fresh.duration_sec)})!` : "Episode saved (partial).", fresh.status !== "ready");
      }
    } catch (_) {}
  }, 4000);
}

function openEpisode(ep) {
  stopAudio();
  stopPolling();
  state.episode = ep;
  state.currentLine = 0;
  state.continuousMode = isGaplessEpisode(ep);
  state.pendingAudioRefresh = false;
  state.askHistory = ep.qa_history || [];
  $("#emptyStage").hidden = true;
  const view = $("#activeEpisodeView");
  view.hidden = false;

  const prism = ep.prism || {};
  const probs = prism.probabilities || {};
  const topKey = prism.mood_key;
  const topPct = Math.round(((probs[topKey] ?? prism.mood_confidence) || 0) * 100);
  const isRendering = ep.status === "rendering";
  const pct = Math.min(100, Math.round(((ep.acts_done || 1) / (ep.acts_total || 1)) * 100));

  view.innerHTML = `
    <div class="ep-head">
      <div>
        <span class="eyebrow amber">${esc(ep.mode)} · ${esc(ep.language_name)} · ${esc(ep.fidelity === "faithful" ? "Original Book Story" : "Fresh Seed Tale")}</span>
        <h2>${esc(ep.title)}</h2>
        <div class="ep-meta">
          <span class="meta-chip" id="epSceneChip">${ep.lines.length} scenes</span>
          <span class="meta-chip" id="epDurationChip">${ep.duration_sec ? `${fmtDuration(ep.duration_sec)} total` : "Playing"}</span>
          <span class="meta-chip">${ep.sample_rate ? `${Math.round(ep.sample_rate / 1000)} kHz` : "48 kHz"} · ${esc(ep.tts_model)}</span>
          ${ep.mastering?.mode === "cinema-gapless" ? `<span class="meta-chip" style="border-color:rgba(56,189,248,0.45);color:var(--cyan)" title="Silence trimmed + ${ep.mastering.crossfade_ms || 30}ms crossfade">Gapless Cinema Mix</span>` : ""}
          ${ep.sweetness_audit?.enabled ? `<span class="meta-chip" style="border-color:rgba(110,231,183,0.45);color:var(--mint)">Sweetness Gate · ${ep.sweetness_audit.gentleness_pct ?? 98}% Baby-Safe${ep.sweetness_audit.lines_softened ? ` (${ep.sweetness_audit.lines_softened} softened)` : ""}</span>` : ""}
          <span class="meta-chip">${esc(ep.genre)}</span>
        </div>
      </div>
      <div class="player-controls">
        ${ep.full_audio_url ? `<select id="dubTargetSelect" class="hud-select" style="height:28px;font-size:0.72rem;" title="Target language for Sarvam Content Studio Dubbing">${(state.library?.languages || []).filter((l) => l.code !== ep.language_code).map((l) => `<option value="${esc(l.code)}">Dub → ${esc(l.name)}</option>`).join("")}</select><button type="button" class="btn btn-outline btn-xs" id="dubEpisodeBtn" title="Send this episode MP3 to Sarvam Content Studio Dubbing API">Dub Studio</button><a id="epDownloadBtn" class="btn btn-outline btn-xs" download="${esc(ep.id)}.mp3" href="${esc(ep.full_audio_url)}">Download MP3</a>` : ""}
        <a class="btn btn-outline btn-xs" download="${esc(ep.id)}_script.txt" href="/api/katha/episodes/${encodeURIComponent(ep.id)}/script">Script</a>
      </div>
    </div>
    <div id="dubStatusBox" class="tiny-note" style="margin:6px 0;" hidden></div>

    <div class="render-progress" id="renderProgress" ${isRendering ? "" : "hidden"}>
      <div class="rp-row">
        <span><strong>Generating full story in background:</strong> Act ${ep.acts_done || 1}/${ep.acts_total || 1} · ${ep.lines.length}/${ep.target_lines || ep.lines.length} scenes</span>
        <span class="mono">${fmtDuration(ep.duration_sec)} ready</span>
      </div>
      <div class="bar"><i style="width:${pct}%"></i></div>
    </div>

    <div class="waveform-box">
      <canvas id="waveformCanvas" width="760" height="54"></canvas>
      <audio id="nativeAudioBar" controls style="width:100%;height:34px;margin:2px 0;" preload="auto"></audio>
      <div class="mixer-row">
        <div class="mixer-group">
          <span>Ambient:</span>
          ${["off", "rain", "forest", "library"].map((m) => `<button type="button" class="amb-chip ${state.ambientMode === m ? "active" : ""}" data-amb="${m}">${m === "off" ? "Off" : m === "rain" ? "Rain" : m === "forest" ? "Night Forest" : "Library"}</button>`).join("")}
          <input type="range" id="ambVolSlider" min="0" max="0.45" step="0.02" value="${state.ambientVol}" title="Ambient volume" />
        </div>
        <span class="mono" style="color:var(--mint)">${state.continuousMode ? "Zero-Gap Stream" : (ep.sample_rate ? `${Math.round(ep.sample_rate / 1000)} kHz Sweet` : "Sweet Audio")} · Unmuted</span>
      </div>
    </div>

    ${
      prism.enabled
        ? `<div class="prism-bar">
             <div class="prism-top">
               <span>Sarvam Prism · Mood: ${esc(prism.mood_label)} (${topPct}%) · Difficulty: ${esc(prism.difficulty)}</span>
               <span style="color:var(--muted)">Best fit: ${esc(prism.recommended_mode)}</span>
             </div>
             <div class="prism-probs">
               ${Object.entries(probs).map(([k, v]) => `<span class="prob-pill ${k === topKey ? "top" : ""}">${esc(k)}: ${Math.round(v * 100)}%</span>`).join("")}
             </div>
           </div>`
        : ""
    }

    <div class="cast-strip">
      ${(ep.cast || [])
        .map(
          (c) => `
          <div class="actor-card" data-slot="${c.slot}" style="--actor-color:${esc(c.color)}">
            <div class="actor-avatar" style="background:${esc(c.color)}">${esc((c.name || c.role).slice(0, 2).toUpperCase())}</div>
            <div style="min-width:0"><strong>${esc(c.name || c.role)}</strong><small>${esc(c.role)}</small></div>
          </div>`
        )
        .join("")}
    </div>

    <div class="player-bar">
      <div class="player-controls">
        <button type="button" class="btn btn-amber btn-sm" id="playStartBtn" title="Restart from Scene 1">⏮ Play from Start</button>
        <button type="button" class="btn btn-cyan btn-sm" id="resumePauseBtn" title="Pause or continue where you left off">▶ Resume</button>
        <button type="button" class="btn btn-outline btn-xs" id="prevLineBtn" title="Previous scene">‹</button>
        <button type="button" class="btn btn-outline btn-xs" id="nextLineBtn" title="Next scene">›</button>
        <button type="button" class="btn btn-ask btn-xs" id="openAskBtn">✋ Pause &amp; Ask</button>
      </div>
      <span class="player-status" id="playerStatus">Scene 1/${ep.lines.length}</span>
      <label class="toggle-en"><input type="checkbox" id="toggleEnCb" ${state.showEnglish ? "checked" : ""} /> English</label>
    </div>

    <div class="ask-drawer" id="askDrawer" hidden>
      <div class="ask-head">
        <strong>Pause &amp; Ask (saaras:v4 → 105b-conversations → v4-flash)</strong>
        <button type="button" class="btn btn-outline btn-xs" id="closeAskBtn">Close</button>
      </div>
      <div class="ask-row">
        <button type="button" class="btn-mic" id="askMicBtn">● Record</button>
        <input type="text" id="askInput" placeholder="Ask about this scene in English or ${esc(ep.language_name)}..." />
        <button type="button" class="btn btn-amber btn-xs" id="askSendBtn">Ask</button>
      </div>
      <div class="qa-log" id="qaLog"></div>
    </div>

    <div class="script-list" id="scriptList">
      ${renderScriptLinesHtml(ep)}
    </div>

    <div class="insights-grid">
      <div class="sub-card">
        <h4>Key Takeaways</h4>
        <ul>${(ep.takeaways || []).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
      </div>
      <div class="sub-card">
        <h4>Retention Check</h4>
        <form id="quizForm">
          ${(ep.quiz || [])
            .map(
              (q, qi) => `
              <div class="quiz-q">
                <p>${qi + 1}. ${esc(q.question)}</p>
                ${(q.options || []).map((opt, oi) => `<label class="quiz-opt"><input type="radio" name="q${qi}" value="${oi}" required /><span>${esc(opt)}</span></label>`).join("")}
              </div>`
            )
            .join("")}
          <button type="submit" class="btn btn-amber btn-xs">${ep.quiz_completed ? `Done (${esc(ep.quiz_score)}) · Retake` : "Submit & Earn XP"}</button>
          <div class="quiz-result" id="quizResult"></div>
        </form>
      </div>
    </div>

    <div class="disclosure">
      <span>AI-generated multi-voice performance · ${esc(ep.tts_model)}</span>
      <div class="model-badges">${(ep.models_used || []).map((m) => `<span class="m-badge">${esc(m)}</span>`).join("")}</div>
    </div>
  `;

  // Bind theater controls
  $$(".amb-chip").forEach((c) => c.addEventListener("click", () => setAmbient(c.dataset.amb)));
  $("#ambVolSlider").addEventListener("input", (e) => {
    state.ambientVol = Number(e.target.value);
    if (state.ambientGain) state.ambientGain.gain.value = state.ambientVol;
  });
  // Bind native visible <audio> element directly (guaranteed unmuted, native scrubber & volume!)
  const el = $("#nativeAudioBar");
  if (el) {
    state.audioEl = el;
    state.audioEl.muted = false;
    state.audioEl.volume = 1.0;
    state.audioEl.playbackRate = 1.0;
    state.audioEl.onerror = async () => {
      state.isPlaying = false;
      syncHighlights();
      // Gracefully recover if an episode file was removed
      toast("Audio clip missing — refreshing library.", true);
      try {
        const lib = await api("/api/katha/library");
        state.library = lib;
        renderShelf();
      } catch (_) {}
    };
    state.audioEl.onplay = () => { state.isPlaying = true; syncHighlights(); };
    state.audioEl.onpause = () => { state.isPlaying = false; syncHighlights(); };
    state.audioEl.ontimeupdate = () => { if (state.continuousMode) syncLineFromAudioClock(); };
    state.audioEl.onended = () => {
      if (!state.episode) return;
      if (state.continuousMode) {
        if (state.pendingAudioRefresh && state.episode.full_audio_url) {
          const resumeAt = Math.max(0, Number(state.audioEl.duration || 0) - 0.05);
          state.audioEl.src = state.episode.full_audio_url;
          state.pendingAudioRefresh = false;
          state.audioEl.addEventListener("loadedmetadata", () => {
            try { state.audioEl.currentTime = resumeAt; } catch (_) {}
            state.audioEl.play().catch(() => {});
          }, { once: true });
          state.audioEl.load();
          return;
        }
        state.isPlaying = false;
        syncHighlights();
        toast("Story finished! Click Play from Start to replay or try the quiz.");
        return;
      }
      if (state.currentLine + 1 < state.episode.lines.length) playLine(state.currentLine + 1, 0);
      else {
        state.isPlaying = false;
        syncHighlights();
        toast("Story finished! Click Play from Start to replay or try the quiz.");
      }
    };
    const initialSrc = state.continuousMode ? ep.full_audio_url : ep.lines?.[0]?.audio_url;
    if (initialSrc) {
      state.audioEl.src = initialSrc;
    }
  }
  // Make cast actor cards interactive: click a character to jump right to their line & listen!
  $$(".actor-card").forEach((card) => {
    card.style.cursor = "pointer";
    card.title = "Click to hear this character speak";
    card.addEventListener("click", () => {
      const slot = Number(card.dataset.slot);
      const firstIdx = ep.lines.findIndex((ln) => ln.cast_slot === slot);
      if (firstIdx >= 0) playLine(firstIdx, 0);
    });
  });
  $("#playStartBtn").addEventListener("click", playFromStart);
  $("#resumePauseBtn").addEventListener("click", resumeOrPause);
  $("#prevLineBtn").addEventListener("click", () => playLine(state.currentLine - 1));
  $("#nextLineBtn").addEventListener("click", () => playLine(state.currentLine + 1));
  $("#toggleEnCb").addEventListener("change", (e) => {
    state.showEnglish = e.target.checked;
    $$(".sl-en").forEach((el) => (el.hidden = !state.showEnglish));
  });
  bindScriptClicks();
  $("#dubEpisodeBtn")?.addEventListener("click", async () => {
    const btn = $("#dubEpisodeBtn");
    const box = $("#dubStatusBox");
    const tgt = $("#dubTargetSelect")?.value;
    if (!tgt) return;
    btn.disabled = true;
    btn.textContent = "Dubbing…";
    if (box) { box.hidden = false; box.textContent = "Uploading episode MP3 to Sarvam Content Studio Dubbing API…"; }
    try {
      const res = await api(`/api/katha/episodes/${encodeURIComponent(ep.id)}/dub`, {
        method: "POST",
        body: JSON.stringify({ target_language_code: tgt }),
      });
      if (box) {
        box.innerHTML = `Content Studio job <strong>${esc(res.job_id)}</strong> started (${esc(res.source_language)} → ${esc(res.target_language)} · ${esc(res.engine)}). <button type="button" class="btn btn-outline btn-xs" id="dubPollBtn">Check Status</button>`;
        $("#dubPollBtn")?.addEventListener("click", async () => {
          try {
            const st = await api(`/api/katha/dub/${encodeURIComponent(res.job_id)}`);
            box.textContent = `Content Studio job ${res.job_id}: ${JSON.stringify(st.live?.status || st.live?.data?.status || st.live).slice(0, 180)}`;
          } catch (e) { toast(e.message, true); }
        });
      }
      toast("Sent to Sarvam Content Studio Dubbing!");
    } catch (err) {
      if (box) box.textContent = err.message;
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Dub Studio";
    }
  });
  if (isRendering) startEpisodePolling(ep.id);
  $("#openAskBtn").addEventListener("click", () => { stopAudio(); syncHighlights(); $("#askDrawer").hidden = false; $("#askInput").focus(); });
  $("#closeAskBtn").addEventListener("click", () => ($("#askDrawer").hidden = true));
  $("#askMicBtn").addEventListener("click", () => toggleMic("ask"));
  $("#askSendBtn").addEventListener("click", submitAsk);
  $("#askInput").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); submitAsk(); } });
  (ep.qa_history || []).forEach((qa) => appendQa(qa.question, qa.answer_native, qa.answer_english, qa.speaker_role, null));

  $("#quizForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const answers = (ep.quiz || []).map((_, i) => Number(fd.get(`q${i}`)));
    try {
      const res = await api(`/api/katha/episodes/${encodeURIComponent(ep.id)}/quiz`, { method: "POST", body: JSON.stringify({ answers }) });
      state.library.stats = res.stats;
      updateKathaStats();
      $("#quizResult").textContent = `Scored ${res.score}/${res.total}! Chapter finished.`;
      toast(`Scored ${res.score}/${res.total}!`);
    } catch (err) { toast(err.message, true); }
  });

  startWaveformLoop();
}

function appendQa(q, ansNative, ansEn, role, audioB64) {
  const el = document.createElement("div");
  el.className = "qa-item";
  const src = audioB64 ? `data:audio/mp3;base64,${audioB64}` : "";
  el.innerHTML = `
    <div><strong>You:</strong> ${esc(q)}</div>
    <div style="margin-top:3px"><strong style="color:var(--amber)">${esc(role)}:</strong> ${esc(ansNative)}</div>
    ${ansEn ? `<small>${esc(ansEn)}</small>` : ""}
    ${src ? `<audio controls src="${src}" autoplay></audio>` : ""}`;
  $("#qaLog").appendChild(el);
}

async function submitAsk() {
  if (state.askInFlight || !state.episode) return;
  const question = $("#askInput").value.trim();
  if (!question && !state.askAudio) return toast("Type or record a question first.", true);
  state.askInFlight = true;
  $("#askSendBtn").disabled = true;
  try {
    const data = await api(`/api/katha/episodes/${encodeURIComponent(state.episode.id)}/interrupt`, {
      method: "POST",
      body: JSON.stringify({
        question,
        paused_line_index: state.currentLine,
        history: state.askHistory.map((x) => ({ role: "user", content: x.question || "" })).slice(-4),
        ...(state.askAudio || {}),
      }),
    });
    $("#askInput").value = "";
    state.askAudio = null;
    appendQa(data.question, data.answer.answer_native, data.answer.answer_english, data.answer.speaker_role, data.answer.audio_base64);
    state.askHistory.push({ question: data.question });
  } catch (err) { toast(err.message, true); }
  finally {
    state.askInFlight = false;
    if ($("#askSendBtn")) $("#askSendBtn").disabled = false;
  }
}

// ── JARVIS Core ─────────────────────────────────────────────────────────────
function setOrbMode(mode, label, hint) {
  $("#voiceOrb").className = `voice-orb ${mode}`;
  $("#orbLabel").textContent = label;
  if (hint) $("#orbStatus").innerHTML = hint;
}

function renderTelemetry(t) {
  if (!t) return;
  $("#cpuVal").textContent = `${t.cpu_pct}%`; $("#cpuBar").style.width = `${Math.min(100, t.cpu_pct)}%`;
  $("#ramVal").textContent = `${t.ram_pct}%`; $("#ramBar").style.width = `${Math.min(100, t.ram_pct)}%`;
  $("#diskVal").textContent = `${t.disk_pct}%`; $("#diskBar").style.width = `${Math.min(100, t.disk_pct)}%`;
  if (t.battery_pct !== null && t.battery_pct !== undefined) {
    $("#batVal").textContent = `${t.battery_pct}%${t.battery_charging ? " ⚡" : ""}`;
    $("#batBar").style.width = `${Math.min(100, t.battery_pct)}%`;
  } else {
    $("#batVal").textContent = "AC"; $("#batBar").style.width = "100%";
  }
  $("#uptimeLabel").textContent = `up ${t.uptime_hours}h`;
}

function renderJarvisState(st) {
  if (!st) return;
  state.dryRun = Boolean(st.dry_run);
  const dryBtn = $("#dryRunBtn");
  dryBtn.textContent = state.dryRun ? "DRY RUN" : "LIVE OS";
  dryBtn.classList.toggle("dry", state.dryRun);
  $("#modeBadge").textContent = state.dryRun ? "SAFE DRY-RUN" : "LIVE OS CONTROL";
  $("#undoCount").textContent = st.undo_count || 0;
  $("#undoBtn").disabled = !st.undo_count;

  const files = st.sandbox_files || [];
  $("#sandboxFiles").innerHTML = files.length
    ? files.map((f) => `<span class="file-pill">${esc(f)}</span>`).join("")
    : `<span class="tiny-note">Empty — click Seed Messy Files.</span>`;

  const pending = st.pending_approvals || [];
  $("#approvalPanel").hidden = pending.length === 0;
  $("#approvalCount").textContent = `${pending.length} pending`;
  $("#approvalsList").innerHTML = pending
    .map(
      (p) => `
      <div class="approval-item">
        <div class="apr-head">
          <span class="step-tool">${esc(p.tool)}(${esc(JSON.stringify(p.args || {}))})</span>
          <span class="risk-badge risk-${esc(p.prism?.category || "dangerous")}">Prism ${p.prism?.risk_pct ?? 90}% · ${esc(p.prism?.category || "dangerous")}</span>
        </div>
        <div class="tiny-note" style="margin:0">${esc(p.why || p.user_command || "")}</div>
        <div class="apr-actions">
          <button type="button" class="btn btn-crimson btn-xs" data-apr="${esc(p.id)}" data-ok="true">Approve &amp; Execute</button>
          <button type="button" class="btn btn-outline btn-xs" data-apr="${esc(p.id)}" data-ok="false">Cancel (Keep Safe)</button>
        </div>
      </div>`
    )
    .join("");
  $$("[data-apr]").forEach((btn) => btn.addEventListener("click", () => handleApproval(btn.dataset.apr, btn.dataset.ok === "true")));

  const logs = st.audit_log || [];
  $("#auditCount").textContent = `${logs.length} event${logs.length === 1 ? "" : "s"}`;
  if (logs.length) {
    $("#auditLog").innerHTML = logs
      .map(
        (l) => `
        <div class="audit-row">
          <div><strong>${esc(l.tool)}</strong> · ${esc(l.status)}<small>${esc(l.summary)}</small></div>
          <span class="risk-badge risk-${esc(l.category || "safe")}">${l.risk_pct ?? 0}%</span>
        </div>`
      )
      .join("");
  }

  if (st.focus_timer?.ends_at_ms && st.focus_timer.ends_at_ms > Date.now()) {
    state.focusEndsAt = st.focus_timer.ends_at_ms;
    $("#focusLabel").textContent = st.focus_timer.label || "Focus";
    $("#focusStrip").hidden = false;
    if (state.timerInterval) clearInterval(state.timerInterval);
    const tick = () => {
      const rem = Math.max(0, Math.floor((state.focusEndsAt - Date.now()) / 1000));
      $("#focusClock").textContent = `${String(Math.floor(rem / 60)).padStart(2, "0")}:${String(rem % 60).padStart(2, "0")}`;
      if (rem <= 0) clearInterval(state.timerInterval);
    };
    tick();
    state.timerInterval = setInterval(tick, 1000);
  }
}

async function runJarvisCommand(text, audioPayload = null) {
  setOrbMode("thinking", "THINK", "Planning with sarvam-105b & scoring safety with Sarvam Prism…");
  $("#execBtn").disabled = true;
  try {
    const data = await api("/api/agent/command", {
      method: "POST",
      body: JSON.stringify({
        text: text || "",
        language_code: $("#jarvisLangSelect").value || "en-IN",
        tts_model: $("#jarvisTtsSelect").value || "bulbul:v4-flash",
        ...(audioPayload || {}),
      }),
    });
    const audioSrc = data.audio?.audio_base64 ? `data:${data.audio.mime_type || "audio/mp3"};base64,${data.audio.audio_base64}` : "";
    const blocked = (data.steps || []).some((s) => s.status === "pending_approval");
    setOrbMode(blocked ? "blocked" : "idle", blocked ? "GATE" : "SPEAK", blocked ? "Paused by Sarvam Prism Safety Gate." : esc(data.intent_summary));

    let shot = null;
    const stepsHtml = (data.steps || [])
      .map((s) => {
        if (s.tool === "screen_read" && s.data?.screenshot_url) shot = s.data;
        const pct = s.prism?.risk_pct ?? 0;
        const cat = s.prism?.category || "safe";
        const color = cat === "dangerous" ? "#EF4444" : cat === "caution" ? "#F59E0B" : "#10B981";
        return `
          <div class="step-card ${esc(s.status)}">
            <div class="step-top">
              <span class="step-tool">${esc(s.tool)}(${esc(JSON.stringify(s.args || {}))})</span>
              <span class="risk-badge risk-${esc(cat)}">Prism ${pct}% · ${esc(cat)}</span>
            </div>
            <div class="step-sum">${esc(s.summary)}</div>
            <div class="risk-meter"><i style="width:${Math.max(4, pct)}%;background:${color}"></i></div>
          </div>`;
      })
      .join("");

    $("#runOutput").innerHTML = `
      <div class="reply-banner">
        <div class="tiny-note" style="margin:0">Heard: <strong>${esc(data.command)}</strong></div>
        <p>${esc(data.reply_text)}</p>
        ${audioSrc ? `<audio controls autoplay src="${audioSrc}"></audio>` : ""}
      </div>
      ${stepsHtml || `<p class="tiny-note">Conversational reply — no OS tool needed.</p>`}
      <div class="model-badges">${(data.models_used || []).map((m) => `<span class="m-badge">${esc(m)}</span>`).join("")}</div>`;

    if (shot) {
      $("#screenCard").hidden = false;
      $("#screenPreviewImg").src = shot.screenshot_url;
      $("#screenOcrText").textContent = shot.ocr_text || "";
    }
    renderJarvisState(data.state);
    refreshTelemetry();

    // Seamless Bridge: if JARVIS created an audio drama, open it right inside Katha Studio!
    if (data.open_episode_id) {
      const [lib, epData] = await Promise.all([
        api("/api/katha/library"),
        api(`/api/katha/episodes/${encodeURIComponent(data.open_episode_id)}`),
      ]);
      state.library = lib;
      updateKathaStats();
      renderShelf();
      switchView("katha");
      openEpisode(epData.episode);
      toast(`Opened "${epData.episode.title}" in Katha Studio!`);
    } else if (blocked) {
      toast("Sarvam Prism paused a risky action for your approval!", true);
    } else {
      toast("JARVIS completed your command!");
    }
  } catch (err) {
    setOrbMode("idle", "SPEAK", "Speak Tenglish / Hinglish / English.");
    toast(err.message, true);
  } finally {
    $("#execBtn").disabled = false;
  }
}

async function handleApproval(id, approve) {
  try {
    const data = await api(`/api/agent/approve/${encodeURIComponent(id)}`, {
      method: "POST",
      body: JSON.stringify({ approve, language_code: $("#jarvisLangSelect").value || "en-IN", tts_model: $("#jarvisTtsSelect").value || "bulbul:v4-flash" }),
    });
    renderJarvisState(data.state);
    toast(data.summary, !approve);
    if (data.audio?.audio_base64) new Audio(`data:audio/mp3;base64,${data.audio.audio_base64}`).play().catch(() => {});
  } catch (err) { toast(err.message, true); }
}

async function toggleMic(target) {
  if (state.recorder && state.recorder.state === "recording") { state.recorder.stop(); return; }
  if (!navigator.mediaDevices?.getUserMedia) return toast("Mic unavailable — type instead.", true);
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimePref = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus"].find((t) => window.MediaRecorder?.isTypeSupported?.(t));
    const rec = mimePref ? new MediaRecorder(stream, { mimeType: mimePref }) : new MediaRecorder(stream);
    const chunks = [];
    state.recorder = rec;
    state.recTarget = target;
    if (target === "jarvis") setOrbMode("listening", "STOP", "Listening… speak naturally.");
    else if (target === "dictate" && $("#dictateStoryBtn")) { $("#dictateStoryBtn").classList.add("recording"); $("#dictateStoryBtn").textContent = "■ Stop"; }
    else if ($("#askMicBtn")) { $("#askMicBtn").classList.add("recording"); $("#askMicBtn").textContent = "■ Stop"; }
    rec.ondataavailable = (ev) => ev.data.size > 0 && chunks.push(ev.data);
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      if (target === "ask" && $("#askMicBtn")) { $("#askMicBtn").classList.remove("recording"); $("#askMicBtn").textContent = "● Record"; }
      if (target === "dictate" && $("#dictateStoryBtn")) { $("#dictateStoryBtn").classList.remove("recording"); $("#dictateStoryBtn").textContent = "Dictate"; }
      const mime = rec.mimeType || "audio/webm";
      const ext = mime.includes("ogg") ? "ogg" : "webm";
      const reader = new FileReader();
      reader.onloadend = async () => {
        const payload = { audio_base64: reader.result, audio_mime: mime, audio_filename: `${target}.${ext}` };
        if (target === "jarvis") runJarvisCommand("", payload);
        else if (target === "dictate") {
          const prev = $("#dictatePreview");
          if (prev) { prev.hidden = false; prev.textContent = "Polishing with Sarvam Dictate (removing fillers & fixing punctuation)…"; }
          try {
            const lang = $("#kathaLangSelect").value || "auto";
            const res = await api("/api/katha/dictate", { method: "POST", body: JSON.stringify({ ...payload, language_code: lang }) });
            const cur = $("#customText").value.trim();
            $("#customText").value = cur ? `${cur} ${res.polished_text}` : res.polished_text;
            if (prev) prev.innerHTML = `<strong>Dictate (${esc(res.model)}):</strong> cleaned "${esc(res.raw_transcript)}" → <strong>"${esc(res.polished_text)}"</strong>`;
            toast("Polished story idea with Sarvam Dictate!");
          } catch (err) {
            if (prev) prev.textContent = err.message;
            toast(err.message, true);
          }
        }
        else { state.askAudio = payload; submitAsk(); }
      };
      reader.readAsDataURL(new Blob(chunks, { type: mime }));
    };
    rec.start();
  } catch (_) { toast("Mic permission denied.", true); }
}

async function refreshTelemetry() {
  try { renderTelemetry(await api("/api/telemetry")); } catch (_) {}
}

function bindEvents() {
  // Primary View Switcher
  $$(".nav-tab").forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.view)));

  // 13 Sarvam Products & 24h Audit Modals
  $("#openModelsBtn").addEventListener("click", () => ($("#modelsModal").hidden = false));
  $("#closeModelsBtn").addEventListener("click", () => ($("#modelsModal").hidden = true));
  $("#modelsModal").addEventListener("click", (e) => { if (e.target.id === "modelsModal") $("#modelsModal").hidden = true; });
  $("#openAuditBtn").addEventListener("click", async () => {
    $("#auditModal").hidden = false;
    try { renderAuditStatus(await api("/api/audit/status")); } catch (err) { toast(err.message, true); }
  });
  $("#closeAuditBtn").addEventListener("click", () => ($("#auditModal").hidden = true));
  $("#auditModal").addEventListener("click", (e) => { if (e.target.id === "auditModal") $("#auditModal").hidden = true; });
  $("#runAuditNowBtn").addEventListener("click", async () => {
    $("#runAuditNowBtn").disabled = true;
    try {
      const res = await api("/api/audit/run", { method: "POST" });
      renderAuditStatus(res.status);
      toast(`Audit complete: ${res.report.overall.toUpperCase()} (${res.report.duration_ms}ms)`);
    } catch (err) { toast(err.message, true); }
    finally { $("#runAuditNowBtn").disabled = false; }
  });

  // Katha Input Tabs
  $$(".itab").forEach((btn) => btn.addEventListener("click", () => {
    state.inputTab = btn.dataset.itab;
    $$(".itab").forEach((b) => b.classList.toggle("active", b === btn));
    $$(".ipane").forEach((p) => p.classList.toggle("active", p.id === `ipane-${state.inputTab}`));
  }));
  $$("#modeChips .chip").forEach((c) => c.addEventListener("click", () => {
    state.mode = c.dataset.mode;
    $$("#modeChips .chip").forEach((x) => x.classList.toggle("active", x === c));
  }));
  $$("#engineChips .chip").forEach((c) => c.addEventListener("click", () => {
    state.ttsModel = c.dataset.engine;
    $$("#engineChips .chip").forEach((x) => x.classList.toggle("active", x === c));
  }));
  $("#kathaLangSelect").addEventListener("change", renderCastPreview);
  $("#dictSelect").addEventListener("change", (e) => ($("#dictActiveTag").textContent = e.target.value || "None"));
  $("#cloneSelect")?.addEventListener("change", (e) => {
    const v = (state.library?.cloned_voices || []).find((x) => x.id === e.target.value);
    $("#cloneActiveTag").textContent = v ? v.name : "Off";
  });

  // Optional Mom / Grandma Instant Voice Clone
  $("#cloneSaveBtn")?.addEventListener("click", async () => {
    const f = $("#cloneFile")?.files?.[0];
    const name = $("#cloneName")?.value?.trim() || "Family Voice";
    const consent = $("#cloneConsent")?.checked;
    if (!f) return toast("Select a 10–15 second voice clip first.", true);
    if (!consent) return toast("Please tick the consent box first.", true);
    const fd = new FormData();
    fd.append("file", f);
    fd.append("name", name);
    fd.append("language_code", $("#kathaLangSelect").value || "te-IN");
    fd.append("consent", "true");
    $("#cloneSaveBtn").disabled = true;
    try {
      const res = await api("/api/katha/voices/clone", { method: "POST", body: fd });
      state.library.cloned_voices = res.voices || [];
      renderClonedVoices();
      $("#cloneSelect").value = res.voice_id;
      $("#cloneActiveTag").textContent = res.name;
      $("#cloneName").value = "";
      $("#cloneFile").value = "";
      $("#cloneConsent").checked = false;
      toast(`Cloned "${res.name}"! Ready to narrate stories.`);
    } catch (err) { toast(err.message, true); }
    finally { $("#cloneSaveBtn").disabled = false; }
  });

  // Pronunciation dictionary save
  $("#dictSaveBtn").addEventListener("click", async () => {
    const word = $("#dictWord").value.trim();
    const say = $("#dictSay").value.trim();
    if (!word || !say) return toast("Enter both a word and how to pronounce it.", true);
    $("#dictSaveBtn").disabled = true;
    try {
      const res = await api("/api/katha/pronunciation", {
        method: "POST",
        body: JSON.stringify({ language_code: $("#kathaLangSelect").value, entries: { [word]: say } }),
      });
      state.library.dictionaries = res.dictionaries;
      renderDictionaries();
      $("#dictSelect").value = res.dictionary_id;
      $("#dictActiveTag").textContent = res.dictionary_id;
      $("#dictWord").value = ""; $("#dictSay").value = "";
      toast(`Saved Pronunciation Dict (${res.dictionary_id})!`);
    } catch (err) { toast(err.message, true); }
    finally { $("#dictSaveBtn").disabled = false; }
  });

  // Sarvam Vision Multi-Photo / PDF Upload
  const dz = $("#visionDropzone");
  const fi = $("#visionFileInput");
  const setFiles = (fileList) => {
    const arr = Array.from(fileList || []);
    if (!arr.length) return;
    state.visionFiles = arr;
    $("#visionFileLabel").textContent = arr.length === 1 ? arr[0].name : `${arr.length} pages selected (${arr[0].name}…)`;
  };
  $("#visionBrowseBtn").addEventListener("click", () => fi.click());
  fi.addEventListener("change", () => setFiles(fi.files));
  ["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("drag"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("drag"); }));
  dz.addEventListener("drop", (e) => setFiles(e.dataTransfer.files));
  $("#visionExtractBtn").addEventListener("click", async () => {
    if (!state.visionFiles.length) return toast("Choose 1 PDF or book-page photos first.", true);
    const fd = new FormData();
    state.visionFiles.forEach((f) => fd.append("files", f));
    fd.append("language_code", $("#visionLangSelect").value || "en-IN");
    $("#visionExtractBtn").disabled = true;
    $("#visionStatus").textContent = `Reading ${state.visionFiles.length} page(s) faithfully with Sarvam Vision…`;
    try {
      const data = await api("/api/katha/vision/extract", { method: "POST", body: fd });
      state.usedVision = true;
      $("#customTitle").value = state.visionFiles[0].name.replace(/\.[^.]+$/, "");
      $("#customText").value = data.text;
      $("#fidelitySelect").value = "faithful";
      $("#visionStatus").textContent = `Extracted ${data.char_count} chars from ${data.page_count} page(s)! Mode set to Faithful Original Story.`;
      $$(".itab").forEach((b) => b.classList.toggle("active", b.dataset.itab === "paste"));
      $$(".ipane").forEach((p) => p.classList.toggle("active", p.id === "ipane-paste"));
      state.inputTab = "paste";
      toast(`Extracted ${data.page_count} page(s) with Sarvam Vision!`);
    } catch (err) { $("#visionStatus").textContent = ""; toast(err.message, true); }
    finally { $("#visionExtractBtn").disabled = false; }
  });

  // Token Factory Open-Weight Story Spark Brainstormer + Sarvam Dictate Mic
  $("#dictateStoryBtn")?.addEventListener("click", () => toggleMic("dictate"));
  $("#sparkIdeasBtn")?.addEventListener("click", async () => {
    const btn = $("#sparkIdeasBtn");
    const theme = $("#customText").value.trim() || $("#customTitle").value.trim() || "cute friendly animals or kitchen vegetables";
    const model = $("#tfModelSelect")?.value || "gemma4";
    const lang = $("#kathaLangSelect").value || "te-IN";
    btn.disabled = true;
    btn.textContent = "Thinking…";
    try {
      const res = await api("/api/katha/brainstorm", {
        method: "POST",
        body: JSON.stringify({ theme, language_code: lang, model }),
      });
      const list = $("#sparkIdeasList");
      if (list) {
        list.innerHTML = (res.ideas || []).map((it, idx) => `
          <button type="button" class="book-card" data-spark-idx="${idx}" style="--book-accent:#22D3EE;text-align:left;width:100%;">
            <span class="bk-genre">Token Factory · ${esc(res.model)} · ${esc(it.moral)}</span>
            <h4 style="margin:2px 0;">${esc(it.title)}</h4>
            <small>${esc(it.seed)}</small>
          </button>`).join("");
        $$("[data-spark-idx]").forEach((card) => {
          card.addEventListener("click", () => {
            const pick = res.ideas[Number(card.dataset.sparkIdx)];
            if (!pick) return;
            $("#customTitle").value = pick.title;
            $("#customText").value = pick.seed;
            $("#fidelitySelect").value = "creative";
            toast(`Loaded "${pick.title}" — press Direct & Perform!`);
          });
        });
      }
      toast(`Sparked 3 sweet ideas via ${res.model_label}!`);
    } catch (err) { toast(err.message, true); }
    finally { btn.disabled = false; btn.textContent = "Spark Story Ideas"; }
  });

  // One-click instant demo button on the empty stage (great for first-time judges!)
  $("#quickDemoStageBtn")?.addEventListener("click", () => {
    const books = state.library?.starter_books || [];
    if (books.length) state.selectedBookId = books[0].id;
    state.inputTab = "starters";
    $$(".itab").forEach((b) => b.classList.toggle("active", b.dataset.itab === "starters"));
    $$(".ipane").forEach((p) => p.classList.toggle("active", p.id === "ipane-starters"));
    $("#lengthSelect").value = "quick";
    renderStarters();
    $("#generateBtn").click();
  });

  // Generate Fresh Multi-Act Episode
  $("#generateBtn").addEventListener("click", async () => {
    let title = "", sourceText = "", genre = "Story", accent = "#E8A849";
    let fidelity = $("#fidelitySelect").value || "auto";
    if (state.inputTab === "starters") {
      const bk = state.library?.starter_books?.find((b) => b.id === state.selectedBookId);
      if (!bk) return toast("Pick a starter story.", true);
      title = bk.title; sourceText = bk.text; genre = bk.genre; accent = bk.accent;
      if (fidelity === "auto" && bk.fidelity) fidelity = bk.fidelity;
    } else {
      title = $("#customTitle").value.trim() || "My Story";
      sourceText = $("#customText").value.trim();
      if (sourceText.length < 3) return toast("Type at least a few story words (e.g., 'two cats') or paste a chapter.", true);
      genre = state.usedVision ? "Scanned Book" : "Custom Story";
    }
    const langCode = $("#kathaLangSelect").value;
    const lengthPreset = $("#lengthSelect").value || "full";
    const dictId = $("#dictSelect").value || null;
    const clonedVoiceId = $("#cloneSelect")?.value || null;
    $("#generateBtn").disabled = true;
    $("#genStatus").hidden = false;
    $("#genStatus").innerHTML = `<div class="spinner"></div><span>Directing sweet 48 kHz Act 1 through Sweetness Gate (remaining Acts render in background!)…</span>`;
    try {
      const data = await api("/api/katha/episodes/generate", {
        method: "POST",
        body: JSON.stringify({ title, source_text: sourceText, language_code: langCode, mode: state.mode, length_preset: lengthPreset, fidelity, tts_model: state.ttsModel, genre, accent, used_vision: state.usedVision, dict_id: dictId, cloned_voice_id: clonedVoiceId }),
      });
      state.library = { ...data.library, dictionaries: state.library?.dictionaries || [], cloned_voices: state.library?.cloned_voices || [], voice_agent: state.library?.voice_agent };
      state.usedVision = false;
      updateKathaStats();
      renderShelf();
      openEpisode(data.episode);
      playLine(0);
      toast(data.episode.status === "rendering" ? "Act 1 playing now! Remaining Acts render in background." : "Playing your fresh episode now!");
    } catch (err) { toast(err.message, true); }
    finally { $("#generateBtn").disabled = false; $("#genStatus").hidden = true; }
  });

  // JARVIS Controls
  $("#voiceOrb").addEventListener("click", () => toggleMic("jarvis"));
  $("#cmdForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const val = $("#cmdInput").value.trim();
    if (!val) return;
    $("#cmdInput").value = "";
    runJarvisCommand(val);
  });
  $$(".preset-chip").forEach((c) => c.addEventListener("click", () => {
    $("#cmdInput").value = c.dataset.cmd;
    runJarvisCommand(c.dataset.cmd);
  }));
  $("#dryRunBtn").addEventListener("click", async () => {
    try {
      renderJarvisState(await api("/api/settings/dry-run", { method: "POST", body: JSON.stringify({ dry_run: !state.dryRun }) }));
      toast(!state.dryRun ? "LIVE OS ON" : "DRY RUN ON");
    } catch (err) { toast(err.message, true); }
  });
  $("#undoBtn").addEventListener("click", async () => {
    try {
      const res = await api("/api/agent/undo", { method: "POST" });
      renderJarvisState(res.state);
      toast(res.summary, !res.ok);
    } catch (err) { toast(err.message, true); }
  });
  $("#seedSandboxBtn").addEventListener("click", async () => {
    try {
      const res = await api("/api/sandbox/seed", { method: "POST" });
      renderJarvisState(res.state);
      toast("Seeded messy demo files into data/demo_downloads/");
    } catch (err) { toast(err.message, true); }
  });

  // ── Focus Sprint (Resolution 05: Stop Procrastinating) ────────────────────
  $$(".focus-preset").forEach((b) => b.addEventListener("click", () => {
    $("#focusGoalInput").value = b.dataset.goal || "";
  }));
  $("#planFocusBtn")?.addEventListener("click", planFocusSprintUi);
  $("#focusGoalInput")?.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); planFocusSprintUi(); }
  });
}

const FOCUS_STORAGE_KEY = "taskmitra_focus_plan_v1";

function saveFocusPlan(plan) {
  try {
    if (!plan) { localStorage.removeItem(FOCUS_STORAGE_KEY); return; }
    // Keep localStorage lean (skip large base64 coach audio on persistence)
    const { coach_audio, ...rest } = plan;
    localStorage.setItem(FOCUS_STORAGE_KEY, JSON.stringify({ plan: rest, activeIdx: focusState.activeIdx }));
  } catch (_) {}
}

function loadSavedFocusPlan() {
  try {
    const raw = localStorage.getItem(FOCUS_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed?.plan?.sprints?.length) {
      focusState.activeIdx = Math.max(0, Math.min(Number(parsed.activeIdx || 0), parsed.plan.sprints.length - 1));
      return parsed.plan;
    }
  } catch (_) {}
  return null;
}

function exportFocusPlanTxt(plan) {
  const lines = [
    `${plan.plan_title || plan.goal} — TaskMitra Focus Sprint (Resolution 05)`,
    `Goal: ${plan.goal}`,
    `Barrier: ${plan.friction?.friction_label || "Focus"} (${plan.friction?.risk_pct ?? 0}% risk) · Planned: ${plan.total_planned_min || 0} min`,
    `2-Minute Starter: ${plan.two_minute_starter || ""}`,
    "",
  ];
  (plan.sprints || []).forEach((s, i) => {
    lines.push(`${s.done ? "[x]" : "[ ]"} ${i + 1}. ${s.title} (${s.minutes}m${s.break_after_min ? ` + ${s.break_after_min}m break` : ""})`);
    if (s.micro_tip) lines.push(`    Tip: ${s.micro_tip}`);
  });
  const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "taskmitra_focus_sprint.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

const focusState = { plan: null, timerId: null, remainingSec: 0, activeIdx: 0, running: false };

function fmtTimer(sec) {
  const s = Math.max(0, Math.floor(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function stopFocusTimer() {
  if (focusState.timerId) { clearInterval(focusState.timerId); focusState.timerId = null; }
  focusState.running = false;
}

function playGentleBell() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.frequency.value = 528;
    g.gain.setValueAtTime(0.18, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.9);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(); osc.stop(ctx.currentTime + 0.95);
  } catch (_) {}
}

function renderFocusPlan(plan) {
  focusState.plan = plan;
  saveFocusPlan(plan);
  $("#focusEmptyStage").hidden = true;
  const view = $("#focusActiveView");
  view.hidden = false;
  const doneCount = (plan.sprints || []).filter((s) => s.done).length;
  const totalCount = (plan.sprints || []).length || 1;
  const pct = Math.round((doneCount / totalCount) * 100);
  if ($("#focusDoneCount")) $("#focusDoneCount").textContent = `${doneCount}/${totalCount}`;
  if ($("#focusTotalMin")) $("#focusTotalMin").textContent = `${plan.total_planned_min || 0}m`;
  if ($("#focusRiskPct")) $("#focusRiskPct").textContent = plan.friction ? `${plan.friction.risk_pct}%` : "—";
  const activeSprint = (plan.sprints || [])[focusState.activeIdx] || (plan.sprints || [])[0];
  if (!focusState.running && focusState.remainingSec <= 0 && activeSprint) {
    focusState.remainingSec = (activeSprint.minutes || 20) * 60;
  }
  const coachSrc = plan.coach_audio?.audio_base64 ? `data:audio/mp3;base64,${plan.coach_audio.audio_base64}` : "";

  view.innerHTML = `
    <div class="ep-head">
      <div>
        <span class="eyebrow mint">${esc(plan.friction?.friction_label || "Focus Plan")} · ${esc(plan.model_used || "sarvam-105b")}</span>
        <h2>${esc(plan.plan_title || plan.goal)}</h2>
        <div class="ep-meta">
          <span class="meta-chip">${totalCount} sprints</span>
          <span class="meta-chip">${plan.total_planned_min || 0} min total</span>
          <span class="meta-chip" style="color:var(--mint)">Prism Risk: ${plan.friction?.risk_pct ?? 65}%</span>
          <span class="meta-chip">${pct}% complete</span>
        </div>
      </div>
      <div class="player-controls">
        <button type="button" class="btn btn-amber btn-xs" id="focusReplanBtn">I Fell Behind · Replan</button>
        <button type="button" class="btn btn-outline btn-xs" id="focusExportBtn">Export</button>
        <button type="button" class="btn btn-outline btn-xs" id="focusClearBtn">Clear</button>
      </div>
    </div>

    <div class="reply-banner" style="margin:10px 0;">
      <div class="tiny-note" style="margin:0 0 4px;"><strong>2-Minute Anti-Paralysis Starter:</strong> ${esc(plan.two_minute_starter)}</div>
      <p style="margin:4px 0;">${esc(plan.coach_script_native)}</p>
      ${plan.coach_script_english && plan.coach_script_english !== plan.coach_script_native ? `<small style="color:var(--muted)">EN: ${esc(plan.coach_script_english)}</small>` : ""}
      ${coachSrc ? `<audio controls src="${coachSrc}" style="width:100%;height:34px;margin-top:8px;"></audio>` : ""}
    </div>

    <div class="focus-timer-box">
      <div>
        <div class="tiny-note" style="margin:0;">ACTIVE SPRINT: <strong>${esc(activeSprint?.title || "Done")}</strong></div>
        <div class="timer-digits" id="focusTimerDigits">${fmtTimer(focusState.remainingSec)}</div>
      </div>
      <div class="player-controls">
        <button type="button" class="btn btn-cyan btn-sm" id="focusTimerToggleBtn">${focusState.running ? "❚❚ Pause" : "▶ Start Timer"}</button>
        <button type="button" class="btn btn-outline btn-xs" id="focusTimerResetBtn">Reset</button>
      </div>
    </div>

    <div class="bar" style="margin-bottom:12px;"><i style="width:${pct}%"></i></div>

    <div class="stack">
      ${(plan.sprints || []).map((sp, i) => `
        <div class="sprint-card ${sp.done ? "done" : ""}" style="${i === focusState.activeIdx ? "border-color:rgba(34,211,238,0.55);" : ""}">
          <div class="sprint-top">
            <label class="sprint-check"><input type="checkbox" class="focus-cb" data-idx="${i}" ${sp.done ? "checked" : ""} /><span>${i + 1}. ${esc(sp.title)}</span></label>
            <span class="mono" style="color:var(--amber)">${sp.minutes}m${sp.break_after_min ? ` + ${sp.break_after_min}m break` : ""}</span>
          </div>
          <small style="color:var(--muted)">${esc(sp.micro_tip)}</small>
          <div class="inline-row">
            <button type="button" class="btn btn-outline btn-xs focus-load-btn" data-idx="${i}">Load Timer</button>
            <button type="button" class="btn btn-outline btn-xs focus-katha-btn" data-idx="${i}">Turn into Katha Study Recap</button>
          </div>
        </div>`).join("")}
    </div>
    <div class="model-badges" style="margin-top:12px;">${(plan.models_used || []).map((m) => `<span class="m-badge">${esc(m)}</span>`).join("")}</div>
  `;

  $$(".focus-cb").forEach((cb) => cb.addEventListener("change", (e) => {
    const idx = Number(e.target.dataset.idx);
    plan.sprints[idx].done = e.target.checked;
    if (e.target.checked && idx === focusState.activeIdx) {
      const nextIdx = plan.sprints.findIndex((s) => !s.done);
      if (nextIdx >= 0) { focusState.activeIdx = nextIdx; focusState.remainingSec = (plan.sprints[nextIdx].minutes || 20) * 60; stopFocusTimer(); }
    }
    renderFocusPlan(plan);
  }));
  $$(".focus-load-btn").forEach((btn) => btn.addEventListener("click", () => {
    stopFocusTimer();
    focusState.activeIdx = Number(btn.dataset.idx);
    focusState.remainingSec = (plan.sprints[focusState.activeIdx]?.minutes || 20) * 60;
    renderFocusPlan(plan);
  }));
  $$(".focus-katha-btn").forEach((btn) => btn.addEventListener("click", () => {
    const sp = plan.sprints[Number(btn.dataset.idx)];
    if (!sp) return;
    switchView("katha");
    state.inputTab = "paste";
    $$(".itab").forEach((b) => b.classList.toggle("active", b.dataset.itab === "paste"));
    $$(".ipane").forEach((p) => p.classList.toggle("active", p.id === "ipane-paste"));
    $("#customTitle").value = sp.title;
    $("#customText").value = sp.katha_recap_prompt || sp.title;
    state.mode = "Study Recap";
    $$("#modeChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.mode === "Study Recap"));
    $("#kathaLangSelect").value = plan.language_code || "en-IN";
    renderCastPreview();
    toast(`Loaded "${sp.title}" into Katha Studio — press Direct & Perform!`);
  }));
  $("#focusTimerToggleBtn")?.addEventListener("click", () => {
    if (focusState.running) { stopFocusTimer(); renderFocusPlan(plan); return; }
    focusState.running = true;
    focusState.timerId = setInterval(() => {
      focusState.remainingSec -= 1;
      const d = $("#focusTimerDigits");
      if (d) d.textContent = fmtTimer(focusState.remainingSec);
      if (focusState.remainingSec <= 0) {
        stopFocusTimer();
        playGentleBell();
        toast("Sprint complete! Check it off and enjoy your short break.");
        renderFocusPlan(plan);
      }
    }, 1000);
    renderFocusPlan(plan);
  });
  $("#focusTimerResetBtn")?.addEventListener("click", () => {
    stopFocusTimer();
    focusState.remainingSec = (plan.sprints[focusState.activeIdx]?.minutes || 20) * 60;
    renderFocusPlan(plan);
  });
  $("#focusExportBtn")?.addEventListener("click", () => { exportFocusPlanTxt(plan); toast("Exported focus sprint plan!"); });
  $("#focusClearBtn")?.addEventListener("click", () => {
    stopFocusTimer();
    focusState.plan = null;
    focusState.activeIdx = 0;
    focusState.remainingSec = 0;
    saveFocusPlan(null);
    $("#focusActiveView").hidden = true;
    $("#focusEmptyStage").hidden = false;
    if ($("#focusDoneCount")) $("#focusDoneCount").textContent = "0";
    if ($("#focusTotalMin")) $("#focusTotalMin").textContent = "0m";
    if ($("#focusRiskPct")) $("#focusRiskPct").textContent = "—";
    toast("Cleared saved plan — ready for your next goal.");
  });
  $("#focusReplanBtn")?.addEventListener("click", async () => {
    const rem = Math.max(15, Math.round((plan.sprints || []).filter((s) => !s.done).reduce((a, b) => a + b.minutes, 0) * 0.7));
    const btn = $("#focusReplanBtn");
    btn.disabled = true; btn.textContent = "Replanning…";
    try {
      const res = await api("/api/focus/replan", {
        method: "POST",
        body: JSON.stringify({ goal: plan.goal, remaining_sprints: plan.sprints, minutes_left: rem, language_code: plan.language_code }),
      });
      stopFocusTimer();
      const doneOnes = (plan.sprints || []).filter((s) => s.done);
      focusState.activeIdx = doneOnes.length;
      focusState.remainingSec = (res.sprints?.[0]?.minutes || 15) * 60;
      renderFocusPlan({ ...plan, sprints: [...doneOnes, ...(res.sprints || [])], total_planned_min: res.total_planned_min, two_minute_starter: res.two_minute_starter, coach_script_native: res.coach_script_native, coach_script_english: res.coach_script_english, coach_audio: res.coach_audio, models_used: res.models_used });
      toast("Plan adjusted with zero guilt! Fresh short sprints ready.");
    } catch (err) { toast(err.message, true); }
    finally { btn.disabled = false; btn.textContent = "I Fell Behind · Replan"; }
  });
}

async function planFocusSprintUi() {
  const goal = ($("#focusGoalInput").value || "").trim();
  if (goal.length < 3) return toast("Tell TaskMitra what you want to accomplish first.", true);
  const btn = $("#planFocusBtn");
  btn.disabled = true;
  $("#focusStatus").hidden = false;
  $("#focusStatus").innerHTML = `<div class="spinner"></div><span>Sarvam Prism + 105B + Bulbul v4-flash building your zero-guilt sprint plan…</span>`;
  try {
    stopFocusTimer();
    focusState.activeIdx = 0;
    focusState.remainingSec = 0;
    const plan = await api("/api/focus/plan", {
      method: "POST",
      body: JSON.stringify({
        goal,
        hours_available: Number($("#focusHoursSelect").value || 2),
        language_code: $("#focusLangSelect").value || "en-IN",
        model: $("#focusModelSelect").value || "sarvam-105b",
      }),
    });
    renderFocusPlan(plan);
    toast("Your Focus Sprint plan & voice coach are ready!");
  } catch (err) { toast(err.message, true); }
  finally { btn.disabled = false; $("#focusStatus").hidden = true; }
}

function renderAuditStatus(aud) {
  if (!aud) return;
  const latest = aud.latest;
  const overall = latest?.overall || "pass";
  $("#auditBadge").textContent = overall === "pass" ? "Audit OK" : overall === "warn" ? "Audit Warn" : "Audit Fail";
  $("#auditDot").style.background = overall === "pass" ? "#34d399" : overall === "warn" ? "#f3b760" : "#ef4444";
  const nextStr = aud.next_run_at ? new Date(aud.next_run_at).toLocaleString() : "scheduled";
  $("#auditMeta").textContent = `Schedule: every ${aud.interval_hours || 24}h · Total runs: ${aud.total_runs || 0} · Next: ${nextStr}`;
  const checks = latest?.checks || [];
  $("#auditChecksList").innerHTML = checks.map((c) => `
    <div class="audit-row">
      <div><strong>${esc(c.name)}</strong><small>${esc(c.detail)}</small></div>
      <span class="risk-badge risk-${c.status === "pass" ? "safe" : c.status === "warn" ? "caution" : "dangerous"}">${esc(c.status)}</span>
    </div>`).join("");
  const hist = aud.history || [];
  $("#auditHistoryList").innerHTML = hist.map((h) => `
    <div class="audit-row">
      <div><strong>${esc(h.trigger)}</strong><small>${new Date(h.timestamp).toLocaleString()} · ${h.duration_ms}ms</small></div>
      <span class="risk-badge risk-${h.overall === "pass" ? "safe" : h.overall === "warn" ? "caution" : "dangerous"}">${esc(h.overall)}</span>
    </div>`).join("");
}

async function init() {
  bindEvents();
  try {
    const [health, lib, st, tele, aud] = await Promise.all([
      api("/api/health"),
      api("/api/katha/library"),
      api("/api/state"),
      api("/api/telemetry"),
      api("/api/audit/status"),
    ]);
    state.health = health;
    state.library = lib;
    $("#modelsBadge").textContent = `${health.models?.length || 13} Sarvam Products`;
    $("#modelsModalList").innerHTML = (health.models || [])
      .map((m) => `<div class="model-tile"><code>${esc(m.id)}</code><span>${esc(m.role)}</span></div>`)
      .join("");
    renderLanguages();
    renderStarters();
    renderDictionaries();
    renderClonedVoices();
    renderVoiceAgentSummary();
    updateKathaStats();
    renderShelf();
    renderJarvisState(st);
    renderTelemetry(tele);
    renderAuditStatus(aud);
    // Poll telemetry ONLY when user is viewing JARVIS Core (cuts unnecessary reads!)
    setInterval(() => { if (state.view === "jarvis") refreshTelemetry(); }, 10000);
    if (lib.episodes?.length) {
      const first = await api(`/api/katha/episodes/${encodeURIComponent(lib.episodes[0].id)}`);
      openEpisode(first.episode);
    }
    const savedFocus = loadSavedFocusPlan();
    if (savedFocus) renderFocusPlan(savedFocus);
  } catch (err) {
    toast(`Startup error: ${err.message}`, true);
  }
}

init();
