(() => {
  'use strict';

  /* =========================================================
     Configuración
     ========================================================= */

  // Backend desplegado en Modal. Se puede sobreescribir con
  // <meta name="rastro-api" content="https://..."> en index.html o con
  // `?rastro-api=http://...` en la URL (por ejemplo para usar el backend
  // local de Termux en http://127.0.0.1:8000).
  const API_BASE = (
    new URLSearchParams(window.location.search).get('rastro-api')
    || document.querySelector('meta[name="rastro-api"]')?.content
    || 'https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run'
  ).replace(/\/+$/, '');

  /* =========================================================
     Referencias del DOM
     ========================================================= */

  const $ = (selector, scope = document) => scope.querySelector(selector);

  const els = {
    form: $('#search-form'),
    dropzone: $('#dropzone'),
    photoInput: $('#photo-input'),
    uploadTrigger: $('#upload-trigger'),
    dropzoneEmpty: $('#dropzone-empty'),
    dropzonePreview: $('#dropzone-preview'),
    photoPreview: $('#photo-preview'),
    changePhoto: $('#change-photo'),
    removePhoto: $('#remove-photo'),
    name: $('#name-input'),
    email: $('#email-input'),
    phone: $('#phone-input'),
    city: $('#city-input'),
    accordion: $('#more-accordion'),
    moreToggle: $('#more-toggle'),
    morePanel: $('#more-panel'),
    formError: $('#form-error'),
    searchBtn: $('#search-btn'),
    searchBtnLabel: $('#search-btn-label'),
    progressPanel: $('#progress-panel'),
    progressTitle: $('#progress-title'),
    progressSub: $('#progress-sub'),
    overallPercent: $('#overall-percent'),
    overallTrack: $('#overall-track'),
    overallBar: $('#overall-bar'),
    engineList: $('#engine-list'),
    synthesisCard: $('#synthesis-card'),
    synthesisSub: $('#synthesis-sub'),
    synthesisStatus: $('#synthesis-status'),
    synthesisBody: $('#synthesis-body'),
    resultsCount: $('#results-count'),
    resultsList: $('#results-list'),
    sortNote: $('#sort-note'),
    resetBtn: $('#reset-btn'),
    modePill: $('#mode-pill'),
    modePillLabel: $('#mode-pill-label'),
    srStatus: $('#sr-status'),
  };

  /* =========================================================
     Datos de demostración
     ========================================================= */

  const ENGINES = [
    { id: 'facial', name: 'Reconocimiento facial', glyph: 'F', tone: 'blue', duration: 1500 },
    { id: 'google', name: 'Google', glyph: 'G', tone: 'red', duration: 1200 },
    { id: 'bing', name: 'Bing Visual', glyph: 'B', tone: 'cyan', duration: 1350 },
    { id: 'yandex', name: 'Yandex Images', glyph: 'Y', tone: 'amber', duration: 1100 },
    { id: 'sunat', name: 'SUNAT / Web', glyph: 'S', tone: 'green', duration: 1700 },
  ];

  const PLATFORMS = {
    linkedin: { id: 'linkedin', name: 'LinkedIn', type: 'Red profesional', glyph: 'in', color: '#0A66C2', domain: 'linkedin.com', url: 'https://www.linkedin.com' },
    sunat: { id: 'sunat', name: 'SUNAT', type: 'Entidad tributaria', glyph: 'S', color: '#0F766E', domain: 'sunat.gob.pe', url: 'https://www.sunat.gob.pe' },
    instagram: { id: 'instagram', name: 'Instagram', type: 'Red social', glyph: 'ig', color: '#BE185D', domain: 'instagram.com', url: 'https://www.instagram.com' },
    github: { id: 'github', name: 'GitHub', type: 'Desarrollo', glyph: 'gh', color: '#0F172A', domain: 'github.com', url: 'https://github.com' },
    facebook: { id: 'facebook', name: 'Facebook', type: 'Red social', glyph: 'f', color: '#1D4ED8', domain: 'facebook.com', url: 'https://www.facebook.com' },
    x: { id: 'x', name: 'X', type: 'Red social', glyph: 'X', color: '#0F172A', domain: 'x.com', url: 'https://x.com' },
    gob: { id: 'gob', name: 'Portal público', type: 'Directorio de egresados', glyph: 'P', color: '#6D28D9', domain: 'gob.pe', url: 'https://www.gob.pe' },
    directory: { id: 'directory', name: 'Páginas Amarillas', type: 'Directorio comercial', glyph: 'D', color: '#B45309', domain: 'paginasamarillas.com.pe', url: 'https://www.paginasamarillas.com.pe' },
  };

  const RESULT_DEFS = [
    { platform: 'linkedin', base: 96, clues: ['photo', 'name', 'email', 'web'], title: ({ name }) => `${name} · Perfil profesional` },
    { platform: 'sunat', base: 93, clues: ['name', 'city', 'web'], title: ({ name }) => `Contribuyente: ${name}` },
    { platform: 'instagram', base: 90, clues: ['photo', 'name'], title: ({ handle }) => `@${handle}` },
    { platform: 'github', base: 86, clues: ['photo', 'name', 'email'], title: ({ handle }) => `${handle}-dev` },
    { platform: 'facebook', base: 82, clues: ['photo', 'name', 'city'], title: ({ name }) => name },
    { platform: 'x', base: 78, clues: ['photo', 'name'], title: ({ handle }) => `@${handle.replace(/\./g, '')}` },
    { platform: 'gob', base: 74, clues: ['name', 'city', 'web'], title: ({ name }) => `Egresados · ${name}` },
    { platform: 'directory', base: 71, clues: ['name', 'phone', 'city'], title: ({ name }) => `${name} · Ficha de contacto` },
  ];

  const BADGE_ORDER = ['photo', 'name', 'email', 'phone', 'city', 'web'];

  // Estilo visual de los módulos que llegan por SSE desde el backend.
  const MODULE_STYLES = {
    reverse_image: { glyph: 'L', tone: 'red' },
    social: { glyph: 'R', tone: 'blue' },
    email: { glyph: '@', tone: 'cyan' },
    phone: { glyph: 'T', tone: 'amber' },
    web: { glyph: 'W', tone: 'green' },
    face: { glyph: 'F', tone: 'blue' },
    server: { glyph: 'S', tone: 'blue' },
  };

  // Pistas que emite el backend en español -> etiqueta visible.
  const CLUE_LABELS = {
    imagen: 'Foto',
    rostro: 'Rostro',
    nombre: 'Nombre',
    correo: 'Correo',
    telefono: 'Teléfono',
    ciudad: 'Ciudad',
    web: 'Web',
    registro: 'Registro',
    alias: 'Alias',
  };

  // Pistas del backend -> claves internas usadas por la síntesis.
  const CLUE_TO_BADGE = {
    imagen: 'photo',
    rostro: 'photo',
    nombre: 'name',
    correo: 'email',
    telefono: 'phone',
    ciudad: 'city',
  };

  const MATCH_LEVEL_LABELS = {
    muy_alta: 'Muy alta',
    alta: 'Alta',
    media: 'Media',
    baja: 'Baja',
  };

  const BADGE_LABELS = {
    photo: 'Foto',
    name: 'Nombre',
    email: 'Correo',
    phone: 'Teléfono',
    city: 'Ciudad',
    web: 'Web',
  };

  const AVATAR_PALETTES = [
    ['#2563EB', '#7C3AED'],
    ['#0EA5E9', '#2563EB'],
    ['#F59E0B', '#EF4444'],
    ['#10B981', '#0EA5E9'],
    ['#8B5CF6', '#EC4899'],
    ['#F97316', '#F43F5E'],
  ];

  /* =========================================================
     Estado
     ========================================================= */

  const state = {
    running: false,
    starting: false,
    mode: 'unknown',
    lastHealthCheck: 0,
    photoURL: null,
    clues: null,
    engines: new Map(),
    timeouts: [],
    intervals: [],
    abortController: null,
    realResults: [],
  };

  const prefersReducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isMobile = () => window.matchMedia('(max-width: 900px)').matches;

  /* =========================================================
     Utilidades
     ========================================================= */

  const escapeHTML = (value = '') => String(value).replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[character]));

  const icon = (name) => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;

  function cleanText(value = '') {
    return value
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, ' ')
      .trim()
      .replace(/\s+/g, ' ');
  }

  function makeHandle(name = '') {
    const words = cleanText(name).split(' ').filter(Boolean);
    if (!words.length) return 'usuario';
    return words[0] + (words[1] ? `.${words[1][0]}` : '');
  }

  function initials(value = '') {
    const words = value.trim().split(/\s+/).filter(Boolean);
    if (!words.length) return 'RA';
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }

  function paletteFor(seed = '') {
    let hash = 0;
    for (const character of seed) hash = (hash * 31 + character.charCodeAt(0)) % 997;
    return AVATAR_PALETTES[hash % AVATAR_PALETTES.length];
  }

  function announce(message) {
    els.srStatus.textContent = message;
  }

  /* =========================================================
     Conexión con el backend local
     ========================================================= */

  function timeoutSignal(ms) {
    if (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) {
      return AbortSignal.timeout(ms);
    }
    const controller = new AbortController();
    setTimeout(() => controller.abort(), ms);
    return controller.signal;
  }

  function setMode(online) {
    state.mode = online ? 'online' : 'demo';
    els.modePill.classList.toggle('demo-pill--online', online);
    els.modePill.classList.toggle('demo-pill--demo', !online);
    els.modePill.classList.remove('demo-pill--connecting');
    els.modePillLabel.textContent = online ? 'Conectado' : 'Modo demostración';
    els.modePill.title = online
      ? `Backend conectado en ${API_BASE}`
      : `Sin respuesta de ${API_BASE}: se usan resultados simulados`;
  }

  async function checkHealth(force = false) {
    if (!force && Date.now() - state.lastHealthCheck < 8000) {
      return state.mode === 'online';
    }
    state.lastHealthCheck = Date.now();
    try {
      const response = await fetch(`${API_BASE}/api/health`, {
        cache: 'no-store',
        signal: timeoutSignal(3500),
      });
      setMode(response.ok);
    } catch {
      setMode(false);
    }
    return state.mode === 'online';
  }

  /* =========================================================
     Foto: carga, arrastre y vista previa
     ========================================================= */

  function showError(message) {
    els.formError.innerHTML = `${icon('alert')}<span>${escapeHTML(message)}</span>`;
    els.formError.hidden = false;
  }

  function hideError() {
    els.formError.hidden = true;
    els.formError.textContent = '';
  }

  function handleFile(file) {
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      showError('Selecciona un archivo de imagen (JPG, PNG o WEBP).');
      els.dropzone.classList.add('has-error');
      els.photoInput.value = '';
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      showError('La imagen supera los 10 MB. Elige una foto más ligera.');
      els.dropzone.classList.add('has-error');
      els.photoInput.value = '';
      return;
    }

    if (state.photoURL) URL.revokeObjectURL(state.photoURL);

    state.photoURL = URL.createObjectURL(file);
    els.photoPreview.src = state.photoURL;
    els.photoPreview.alt = `Vista previa de ${file.name}`;
    els.dropzoneEmpty.hidden = true;
    els.dropzonePreview.hidden = false;
    els.dropzone.classList.add('has-photo');
    els.dropzone.classList.remove('has-error');
    hideError();
    announce('Foto cargada correctamente.');
  }

  function removePhoto() {
    if (state.photoURL) URL.revokeObjectURL(state.photoURL);
    state.photoURL = null;
    els.photoInput.value = '';
    els.photoPreview.removeAttribute('src');
    els.photoPreview.alt = 'Vista previa de la foto cargada';
    els.dropzonePreview.hidden = true;
    els.dropzoneEmpty.hidden = false;
    els.dropzone.classList.remove('has-photo');
  }

  /* =========================================================
     Acordeón de pistas
     ========================================================= */

  function setAccordion(open) {
    els.accordion.classList.toggle('is-open', open);
    els.moreToggle.setAttribute('aria-expanded', String(open));
    els.morePanel.toggleAttribute('inert', !open);
  }

  /* =========================================================
     Motores y progreso
     ========================================================= */

  function addEngineEntry(id, config = {}) {
    const style = MODULE_STYLES[id] || {};
    const name = config.name || id;
    const glyph = config.glyph || style.glyph || name.slice(0, 1).toUpperCase();
    const tone = config.tone || style.tone || 'blue';

    const item = document.createElement('li');
    item.className = 'engine';
    item.dataset.engine = id;
    item.innerHTML = `
      <span class="engine-icon engine-icon--${tone}" aria-hidden="true">${escapeHTML(glyph)}</span>
      <div class="engine-info">
        <div class="engine-line">
          <span class="engine-name">${escapeHTML(name)}</span>
          <span class="engine-status">En espera</span>
        </div>
        <div class="engine-track" role="progressbar" aria-label="${escapeHTML(name)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
          <span class="engine-bar"></span>
        </div>
      </div>`;

    els.engineList.appendChild(item);

    const engine = {
      id,
      name,
      glyph,
      tone,
      duration: config.duration || 0,
      el: item,
      bar: $('.engine-bar', item),
      status: $('.engine-status', item),
      track: $('.engine-track', item),
      progress: 0,
      done: false,
      timer: null,
    };
    state.engines.set(id, engine);
    return engine;
  }

  function buildEngines() {
    els.engineList.innerHTML = '';
    state.engines.clear();
    ENGINES.forEach((engine) => addEngineEntry(engine.id, engine));
  }

  function clearTimers() {
    state.timeouts.forEach((id) => clearTimeout(id));
    state.intervals.forEach((id) => clearInterval(id));
    state.engines.forEach((engine) => {
      if (engine.timer) {
        clearInterval(engine.timer);
        engine.timer = null;
      }
    });
    state.timeouts = [];
    state.intervals = [];
  }

  function updateOverall() {
    const engines = [...state.engines.values()];
    if (!engines.length) return;

    const percentage = Math.round(engines.reduce((sum, engine) => sum + engine.progress, 0) / engines.length);
    const completed = engines.filter((engine) => engine.done).length;

    els.overallPercent.textContent = `${percentage}%`;
    els.overallBar.style.width = `${percentage}%`;
    els.overallTrack.setAttribute('aria-valuenow', String(percentage));
    els.progressSub.textContent = completed === engines.length
      ? `${engines.length} de ${engines.length} motores · rastreo completo`
      : `${completed} de ${engines.length} motores completados`;
  }

  function resetEnginesUI() {
    state.engines.forEach((engine) => {
      if (engine.timer) {
        clearInterval(engine.timer);
        engine.timer = null;
      }
      engine.progress = 0;
      engine.done = false;
      engine.el.classList.remove('is-running', 'is-done', 'is-error');
      engine.bar.style.width = '0%';
      engine.track.setAttribute('aria-valuenow', '0');
      engine.status.textContent = 'En espera';
    });

    els.progressTitle.textContent = 'Rastreando fuentes';
    els.overallPercent.textContent = '0%';
    els.overallBar.style.width = '0%';
    els.overallTrack.setAttribute('aria-valuenow', '0');
    els.progressSub.textContent = `0 de ${state.engines.size || 5} motores completados`;
  }

  function runEngine(engineId) {
    const engine = state.engines.get(engineId);
    if (!engine) return;

    engine.el.classList.add('is-running');
    engine.status.textContent = '0%';

    const duration = engine.duration + Math.random() * 350;
    const startedAt = performance.now();

    const interval = setInterval(() => {
      const elapsed = Math.min(1, (performance.now() - startedAt) / duration);
      const eased = 1 - Math.pow(1 - elapsed, 2.4);
      engine.progress = Math.round(eased * 100);

      engine.bar.style.width = `${engine.progress}%`;
      engine.track.setAttribute('aria-valuenow', String(engine.progress));
      engine.status.textContent = `${engine.progress}%`;
      updateOverall();

      if (elapsed >= 1) {
        clearInterval(interval);
        engine.progress = 100;
        engine.done = true;
        engine.el.classList.remove('is-running');
        engine.el.classList.add('is-done');
        engine.bar.style.width = '100%';
        engine.track.setAttribute('aria-valuenow', '100');
        engine.status.textContent = 'Listo';
        updateOverall();
        checkFinished();
      }
    }, 70);

    state.intervals.push(interval);
  }

  function checkFinished() {
    const engines = [...state.engines.values()];
    if (!state.running || !engines.every((engine) => engine.done)) return;

    state.running = false;
    els.progressTitle.textContent = 'Rastreo completado';
    els.searchBtn.disabled = false;
    els.searchBtn.setAttribute('aria-busy', 'false');
    els.searchBtn.classList.remove('is-loading');
    els.searchBtnLabel.textContent = 'Actualizar búsqueda';

    const clues = state.clues;
    const results = buildResults(clues);

    const finishTimer = setTimeout(() => {
      renderSynthesis(results, clues);
      renderResults(results);
      els.resetBtn.hidden = false;
      els.sortNote.hidden = false;
      announce(`Rastreo completado. ${results.length} coincidencias encontradas.`);

      if (isMobile()) {
        els.synthesisCard.scrollIntoView({
          behavior: prefersReducedMotion() ? 'auto' : 'smooth',
          block: 'start',
        });
      }
    }, 320);

    state.timeouts.push(finishTimer);
  }

  /* =========================================================
     Modo real: motores en vivo por SSE
     ========================================================= */

  function setupLiveEngines(modules) {
    clearTimers();
    state.engines.clear();
    els.engineList.innerHTML = '';
    modules.forEach((module) => addEngineEntry(module.id, { name: module.label }));
    addEngineEntry('face', { name: 'Comparación facial' });
    updateOverall();
  }

  function startEngineProgress(engine) {
    if (engine.timer) clearInterval(engine.timer);
    engine.el.classList.add('is-running');
    engine.el.classList.remove('is-done', 'is-error');
    engine.status.textContent = 'Rastreando…';
    engine.timer = setInterval(() => {
      engine.progress = Math.min(92, engine.progress + 1.5 + Math.random() * 3);
      engine.bar.style.width = `${engine.progress}%`;
      engine.track.setAttribute('aria-valuenow', String(Math.round(engine.progress)));
      updateOverall();
    }, 180);
  }

  function finishEngine(engine, status, label) {
    if (engine.timer) {
      clearInterval(engine.timer);
      engine.timer = null;
    }
    engine.progress = 100;
    engine.done = status === 'done';
    engine.el.classList.remove('is-running');
    engine.el.classList.toggle('is-done', status === 'done');
    engine.el.classList.toggle('is-error', status === 'error');
    engine.bar.style.width = '100%';
    engine.track.setAttribute('aria-valuenow', '100');
    engine.status.textContent = label;
    updateOverall();
  }

  function handleServerEvent({ type, data }) {
    if (type === 'session') {
      setupLiveEngines(data.modules || []);
      els.progressTitle.textContent = 'Rastreando fuentes reales';
      return;
    }

    if (type === 'plan') {
      const active = (data.clues || []).filter((clue) => clue.active).map((clue) => clue.label);
      els.progressSub.textContent = active.length
        ? `${active.join(' + ')} · hasta ${data.max_certainty_label || 'confianza base'}`
        : 'Sin pistas activas';
      return;
    }

    if (type === 'cross') {
      els.progressSub.textContent = `${data.with_two_or_more_clues || 0} resultados con 2 o más pistas cruzadas`;
      return;
    }

    if (type === 'module') {
      const engine = state.engines.get(data.id);
      if (!engine) return;
      if (data.status === 'running') {
        startEngineProgress(engine);
      } else if (data.status === 'done') {
        finishEngine(engine, 'done', data.count ? `${data.count} hallazgos` : 'Listo');
      } else if (data.status === 'error') {
        finishEngine(engine, 'error', data.error === 'timeout' ? 'Tiempo agotado' : 'Error');
      }
      return;
    }

    if (type === 'face') {
      const engine = state.engines.get('face');
      if (!engine) return;
      let label;
      if (data.comparable) label = `Motor ${data.engine}`;
      else if (data.engine === 'unavailable') label = 'Sin motor facial';
      else if (data.detected) label = `${data.engine} · rostro`;
      else label = `${data.engine} · sin rostro`;
      finishEngine(engine, 'done', label);
      return;
    }

    if (type === 'result') {
      state.realResults.push(data);
      return;
    }

    if (type === 'complete') {
      finishRealSearch(data);
    }
  }

  function parseSSE(raw) {
    let type = 'message';
    const dataLines = [];

    raw.split('\n').forEach((line) => {
      if (line.startsWith(':')) return;
      if (line.startsWith('event:')) type = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
    });

    if (!dataLines.length) return null;
    try {
      return { type, data: JSON.parse(dataLines.join('\n')) };
    } catch {
      return null;
    }
  }

  async function consumeSSE(body) {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let boundary;
      while ((boundary = buffer.indexOf('\n\n')) >= 0) {
        const raw = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const event = parseSSE(raw);
        if (event) handleServerEvent(event);
      }
    }
  }

  function finishRealSearch(summary) {
    if (!state.running) return;
    state.running = false;
    state.abortController = null;
    els.searchBtn.disabled = false;
    els.searchBtn.setAttribute('aria-busy', 'false');
    els.searchBtn.classList.remove('is-loading');
    els.searchBtnLabel.textContent = 'Actualizar búsqueda';
    els.progressTitle.textContent = 'Rastreo completado';
    els.progressSub.textContent = `Resultados del servidor en ${Math.round((summary?.elapsed_ms || 0) / 100) / 10}s`;

    const results = state.realResults.map(normalizeServerResult);
    const finishTimer = setTimeout(() => {
      renderSynthesis(results, state.clues, { real: true });
      renderResults(results);
      els.resetBtn.hidden = false;
      els.sortNote.hidden = false;
      announce(`Rastreo completado. ${results.length} coincidencias reales.`);

      if (isMobile()) {
        els.synthesisCard.scrollIntoView({
          behavior: prefersReducedMotion() ? 'auto' : 'smooth',
          block: 'start',
        });
      }
    }, 250);
    state.timeouts.push(finishTimer);
  }

  function failRealSearch(message) {
    state.running = false;
    state.abortController = null;
    clearTimers();
    els.searchBtn.disabled = false;
    els.searchBtn.setAttribute('aria-busy', 'false');
    els.searchBtn.classList.remove('is-loading');
    els.searchBtnLabel.textContent = 'Iniciar Búsqueda';
    showError(message);
    els.synthesisStatus.className = 'status-pill status-pill--idle';
    els.synthesisStatus.innerHTML = '<span class="status-dot" aria-hidden="true"></span> Error';
    els.synthesisSub.textContent = 'No se pudo completar la búsqueda real';
    setResultsIdle();
    announce('La búsqueda real falló.');
  }

  function platformFromResult(result) {
    const name = result.platform || 'Fuente pública';
    let domain = name;
    try {
      domain = new URL(result.url).hostname.replace(/^www\./, '');
    } catch {
      // URL relativa o inválida: se conserva el nombre.
    }
    const [color] = paletteFor(name);
    return {
      id: cleanText(name).replace(/\s+/g, '-') || 'fuente',
      name,
      type: result.metadata?.provider ? `Vía ${result.metadata.provider}` : 'Fuente pública',
      glyph: initials(name),
      color,
      domain,
      url: result.url,
    };
  }

  const CERTAINTY_SHORT = {
    base: 'Confianza base',
    alta: 'Alta certeza',
    maxima: 'Máxima certeza',
  };

  const EVIDENCE_LABELS = {
    nombre: 'Nombre',
    alias: 'Alias',
    correo: 'Correo',
    telefono: 'Teléfono',
    ciudad: 'Ciudad',
    web: 'Web',
    registro: 'Registro',
  };

  function evidenceSummary(result) {
    const parts = [];
    if (result.similarity > 0) parts.push(`Rostro ${Math.round(result.similarity)}%`);
    for (const clue of result.evidence) {
      if (clue === 'rostro' || clue === 'imagen') continue;
      if (EVIDENCE_LABELS[clue] && !parts.includes(EVIDENCE_LABELS[clue])) {
        parts.push(EVIDENCE_LABELS[clue]);
      }
    }
    return parts.length ? parts.join(' + ') : 'Sin cruce de pistas';
  }

  function normalizeServerResult(result) {
    const platform = platformFromResult(result);
    const similarity = Number(result.similarity) || 0;
    const confidence = Number(result.confidence) || 0;
    const rawClues = Array.isArray(result.matched_clues) ? result.matched_clues : [];
    const matched = [...new Set(rawClues.map((clue) => CLUE_TO_BADGE[clue] || clue))];
    const evidence = Array.isArray(result.evidence) && result.evidence.length ? result.evidence : rawClues;
    const certaintyLevel = result.certainty_level || 'base';
    const evidenceCount = Number(result.evidence_count) || 0;
    const [av1, av2] = paletteFor(result.title || platform.name);

    return {
      platform,
      matched,
      score: Math.round(Math.max(similarity, confidence)),
      similarity,
      confidence,
      matchLevel: result.match_level,
      certaintyLevel,
      certaintyLabel: result.certainty_label || CERTAINTY_SHORT[certaintyLevel] || 'Confianza base',
      certaintyShort: CERTAINTY_SHORT[certaintyLevel] || 'Confianza base',
      evidenceCount,
      evidence,
      evidenceText: evidenceSummary({ similarity, evidence }),
      person: result.title || platform.name,
      title: result.title || 'Coincidencia visual',
      href: result.url,
      snippet: result.snippet || '',
      imageUrl: result.image_url || null,
      av1,
      av2,
    };
  }

  /* =========================================================
     Búsqueda
     ========================================================= */

  function validateForm() {
    const clues = {
      photo: Boolean(state.photoURL),
      name: els.name.value.trim(),
      email: els.email.value.trim(),
      phone: els.phone.value.trim(),
      city: els.city.value.trim(),
    };

    if (!clues.photo && !clues.name && !clues.email && !clues.phone && !clues.city) {
      showError('Agrega una foto o al menos una pista para iniciar la búsqueda.');
      els.name.focus();
      return null;
    }

    if (clues.email && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(clues.email)) {
      showError('Revisa el correo electrónico: parece incompleto.');
      els.email.focus();
      return null;
    }

    return clues;
  }

  async function startSearch(event) {
    event.preventDefault();
    if (state.running || state.starting) return;

    const clues = validateForm();
    if (!clues) return;

    state.starting = true;
    try {
      if (await checkHealth()) {
        await startRealSearch(clues);
        return;
      }
      startDemoSearch(clues);
    } finally {
      state.starting = false;
    }
  }

  async function startRealSearch(clues) {
    const file = (els.photoInput.files || [])[0];
    if (!file) {
      showError('Conectado al servidor: sube una foto de referencia para la búsqueda por rostro.');
      els.uploadTrigger.focus();
      return;
    }

    hideError();
    clearTimers();

    state.running = true;
    state.clues = clues;
    state.realResults = [];
    state.abortController = new AbortController();

    els.searchBtn.disabled = true;
    els.searchBtn.setAttribute('aria-busy', 'true');
    els.searchBtn.classList.add('is-loading');
    els.searchBtnLabel.textContent = 'Consultando el servidor…';
    els.progressPanel.hidden = false;
    els.resetBtn.hidden = true;
    els.sortNote.hidden = true;

    els.engineList.innerHTML = '';
    state.engines.clear();
    const serverEngine = addEngineEntry('server', { name: 'Servidor local' });
    startEngineProgress(serverEngine);
    els.progressTitle.textContent = 'Conectando con el backend';
    els.progressSub.textContent = `API en ${API_BASE}`;

    setSynthesisRunning();
    setResultsLoading();
    announce('Enviando la búsqueda al servidor local.');

    const form = new FormData();
    form.append('image', file);
    if (clues.name) form.append('name', clues.name);
    if (clues.email) form.append('email', clues.email);
    if (clues.phone) form.append('phone', clues.phone);
    if (clues.city) form.append('city', clues.city);

    try {
      const response = await fetch(`${API_BASE}/api/search/stream`, {
        method: 'POST',
        body: form,
        signal: state.abortController.signal,
      });

      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`El servidor respondió ${response.status}. ${detail.slice(0, 180)}`);
      }
      if (!response.body) {
        throw new Error('Este navegador no soporta respuestas en streaming.');
      }

      if (serverEngine) finishEngine(serverEngine, 'done', 'Conectado');
      await consumeSSE(response.body);
    } catch (error) {
      if (error.name === 'AbortError') return;
      // Solo un fallo de red indica que el servidor está apagado.
      if (error instanceof TypeError) setMode(false);
      failRealSearch(error instanceof Error ? error.message : 'No se pudo conectar con el servidor.');
    }
  }

  function startDemoSearch(clues) {
    hideError();
    clearTimers();

    // Los motores pueden venir de una búsqueda real anterior.
    buildEngines();

    state.running = true;
    state.clues = clues;

    els.searchBtn.disabled = true;
    els.searchBtn.setAttribute('aria-busy', 'true');
    els.searchBtn.classList.add('is-loading');
    els.searchBtnLabel.textContent = 'Rastreando fuentes…';
    els.progressPanel.hidden = false;
    els.resetBtn.hidden = true;
    els.sortNote.hidden = true;

    resetEnginesUI();
    setSynthesisRunning();
    setResultsLoading();

    announce('Iniciando rastreo en cinco motores.');

    ENGINES.forEach((engine, index) => {
      const timeout = setTimeout(() => runEngine(engine.id), 250 + index * 160);
      state.timeouts.push(timeout);
    });
  }

  function buildResults(clues) {
    const name = clues.name || 'Coincidencia visual';
    const handle = makeHandle(clues.name);
    const [av1, av2] = paletteFor(name);

    return RESULT_DEFS
      .map((definition) => {
        const platform = PLATFORMS[definition.platform];
        const matched = BADGE_ORDER.filter((clue) => (
          definition.clues.includes(clue) && (clue === 'web' || Boolean(clues[clue]))
        ));

        let score = definition.base;
        if (!clues.photo) score -= 4;
        if (clues.email && matched.includes('email')) score += 2;
        if (clues.phone && matched.includes('phone')) score += 1;
        if (clues.city && matched.includes('city')) score += 1;
        score = Math.max(56, Math.min(99, score));

        return {
          platform,
          matched,
          score,
          person: name,
          title: definition.title({ name, handle }),
          av1,
          av2,
        };
      })
      .sort((a, b) => b.score - a.score);
  }

  /* =========================================================
     Render: síntesis
     ========================================================= */

  function idleSynthesisMarkup() {
    return `
      <div class="synthesis-empty">
        <div class="radar-art" aria-hidden="true"></div>
        <div class="synthesis-empty-copy">
          <h3>Todo listo para rastrear</h3>
          <p>Sube una foto o escribe un nombre. Cruzaremos las pistas en cinco fuentes y resumiremos lo importante aquí.</p>
          <div class="source-chips" aria-label="Fuentes de rastreo">
            <span>Facial</span><span>Google Lens</span><span>Redes</span><span>Correo</span><span>Teléfono</span><span>Web</span>
          </div>
        </div>
      </div>`;
  }

  function setSynthesisIdle() {
    els.synthesisStatus.className = 'status-pill status-pill--idle';
    els.synthesisStatus.innerHTML = '<span class="status-dot" aria-hidden="true"></span> En espera';
    els.synthesisSub.textContent = 'Esperando una búsqueda';
    els.synthesisBody.innerHTML = idleSynthesisMarkup();
  }

  function setSynthesisRunning() {
    els.synthesisStatus.className = 'status-pill status-pill--running';
    els.synthesisStatus.innerHTML = '<span class="status-dot" aria-hidden="true"></span> Analizando';
    els.synthesisSub.textContent = 'Cruzando las pistas en 5 fuentes';
    els.synthesisBody.innerHTML = `
      <div class="synthesis-empty is-searching">
        <div class="radar-art" aria-hidden="true"></div>
        <div class="synthesis-empty-copy">
          <h3>Rastreando coincidencias…</h3>
          <p>Estamos comparando rasgos faciales, nombres y datos de contacto en las fuentes seleccionadas.</p>
          <div class="source-chips">
            ${ENGINES.map((engine) => `<span>${engine.name}</span>`).join('')}
          </div>
        </div>
      </div>`;
  }

  function renderSynthesis(results, clues, options = {}) {
    if (!results.length) {
      els.synthesisStatus.className = 'status-pill status-pill--done';
      els.synthesisStatus.innerHTML = '<span class="status-dot" aria-hidden="true"></span> Sin coincidencias';
      els.synthesisSub.textContent = options.real
        ? 'El backend no devolvió coincidencias'
        : 'Sin resultados';
      els.synthesisBody.innerHTML = `
        <div class="synthesis-empty">
          <div class="radar-art" aria-hidden="true"></div>
          <div class="synthesis-empty-copy">
            <h3>Sin coincidencias esta vez</h3>
            <p>Prueba con otra foto o añade más pistas (nombre, correo o teléfono). Si no hay claves en el .env, la búsqueda inversa no puede consultar Google Lens.</p>
          </div>
        </div>`;
      return;
    }

    const best = results[0];
    const hasFaceScore = results.some((result) => Number(result.similarity) > 0);
    const sources = new Set(results.map((result) => result.platform.name)).size;
    const nameMatches = results.filter((result) => result.matched.includes('name')).length;
    const emailMatches = results.filter((result) => result.matched.includes('email')).length;
    const cityMatches = results.filter((result) => result.matched.includes('city')).length;
    const maxCertainty = results.filter((result) => result.certaintyLevel === 'maxima').length;
    const highCertainty = results.filter((result) => result.certaintyLevel === 'alta').length;
    const bestEvidence = Number(best.evidenceCount) || 0;

    const sentences = [];
    sentences.push(clues.photo && hasFaceScore
      ? `La mayor similitud facial apareció en <strong>${best.platform.name}</strong>.`
      : `La coincidencia más relevante provino de <strong>${best.platform.name}</strong>.`);

    if (clues.name && nameMatches) sentences.push(`${nameMatches} resultados comparten el nombre ingresado.`);
    if (clues.email && emailMatches) sentences.push(`${emailMatches} exponen el correo en fuentes públicas.`);
    if (clues.city && cityMatches) sentences.push(`${cityMatches} coinciden con la ubicación indicada.`);
    if (maxCertainty) {
      sentences.push(`${maxCertainty} alcanzan <strong>máxima certeza</strong> al cruzar tres o más pistas.`);
    } else if (highCertainty) {
      sentences.push(`${highCertainty} cruzan dos pistas (alta certeza).`);
    }

    const chips = [];
    if (clues.photo) chips.push('Foto');
    if (clues.name) chips.push('Nombre');
    if (clues.email) chips.push('Correo');
    if (clues.phone) chips.push('Teléfono');
    if (clues.city) chips.push('Ciudad');

    const gaugeLabel = hasFaceScore ? 'mejor foto' : 'mejor match';
    const scoreLabel = hasFaceScore ? 'Mejor similitud' : 'Mejor puntaje';

    els.synthesisStatus.className = 'status-pill status-pill--done';
    els.synthesisStatus.innerHTML = '<span class="status-dot" aria-hidden="true"></span> Completado';
    els.synthesisSub.textContent = 'Actualizado hace un momento';

    els.synthesisBody.innerHTML = `
      <div class="synthesis-hero">
        <div class="score-gauge" style="--p:${best.score}" role="img" aria-label="Mejor coincidencia: ${best.score} por ciento en ${best.platform.name}">
          <div class="score-gauge-inner">
            <strong>${best.score}%</strong>
            <span>${gaugeLabel}</span>
          </div>
        </div>
        <div class="synthesis-copy">
          <h3>${results.length} coincidencias en ${sources} fuentes</h3>
          <p>${sentences.join(' ')}</p>
        </div>
      </div>
      <div class="synthesis-stats">
        <div class="stat"><strong>${results.length}</strong><span>Coincidencias</span></div>
        <div class="stat"><strong>${best.score}%</strong><span>${scoreLabel}</span></div>
        <div class="stat"><strong>${bestEvidence}</strong><span>Pistas del mejor</span></div>
        <div class="stat"><strong>${sources}</strong><span>Fuentes</span></div>
      </div>
      <div class="synthesis-clues">
        <span class="clues-label">Pistas usadas</span>
        ${chips.map((chip) => `<span class="clue-chip">${chip}</span>`).join('')}
        ${best.certaintyLabel ? `<span class="clue-chip clue-chip--certainty">${escapeHTML(best.certaintyLabel)}</span>` : ''}
      </div>`;
  }

  /* =========================================================
     Render: resultados
     ========================================================= */

  function emptyResultsMarkup() {
    return `
      <div class="results-empty">
        <span class="empty-icon" aria-hidden="true">${icon('globe')}</span>
        <h3>Aún no hay coincidencias</h3>
        <p>Los hallazgos aparecerán aquí, ordenados por relevancia.</p>
      </div>`;
  }

  function setResultsIdle() {
    els.resultsCount.textContent = '0';
    els.resultsList.removeAttribute('aria-busy');
    els.resultsList.innerHTML = emptyResultsMarkup();
  }

  function setResultsLoading() {
    els.resultsCount.textContent = '…';
    els.resultsList.setAttribute('aria-busy', 'true');
    els.resultsList.innerHTML = Array.from({ length: 3 }).map(() => `
      <div class="result-card skeleton-card" aria-hidden="true">
        <div class="sk sk-avatar"></div>
        <div class="sk-lines">
          <div class="sk sk-line w-30"></div>
          <div class="sk sk-line w-60"></div>
          <div class="sk sk-line w-45"></div>
        </div>
        <div class="sk sk-ring"></div>
      </div>`).join('');
  }

  function badgeLabel(clue, platform) {
    if (clue === 'web') return platform.id === 'sunat' ? 'Web/SUNAT' : 'Web';
    return BADGE_LABELS[clue]
      || CLUE_LABELS[clue]
      || (clue.charAt(0).toUpperCase() + clue.slice(1));
  }

  function resultCardMarkup(result, index) {
    const { platform } = result;
    const scoreLabel = Number(result.similarity) > 0 ? 'Similitud' : 'Confianza';
    const level = result.matchLevel
      ? `<span class="badge badge--level">${MATCH_LEVEL_LABELS[result.matchLevel] || escapeHTML(result.matchLevel)}</span>`
      : '';

    const badges = result.matched.map((clue) => {
      const label = clue === 'photo' && result.similarity > 0
        ? `Rostro ${Math.round(result.similarity)}%`
        : badgeLabel(clue, platform);
      return `<span class="badge">${icon('check')}${escapeHTML(label)}</span>`;
    }).join('') + level;

    const certainty = result.certaintyLevel
      ? `<span class="badge badge--certainty badge--certainty-${escapeHTML(result.certaintyLevel)}">${icon('check')}${escapeHTML(result.certaintyShort)}${result.evidenceCount >= 2 ? ` · ${result.evidenceCount} pistas` : ''}</span>`
      : '';

    const evidenceLine = result.evidenceCount >= 2
      ? `<p class="evidence-line"><span class="evidence-count">${result.evidenceCount} pistas unidas</span>${escapeHTML(result.evidenceText)}</p>`
      : '';

    const avatar = result.imageUrl
      ? `<img src="${escapeHTML(result.imageUrl)}" alt="" loading="lazy" referrerpolicy="no-referrer">`
      : escapeHTML(initials(result.person));

    const href = result.href || platform.url;
    const snippet = result.snippet
      ? `<p class="result-snippet">${escapeHTML(result.snippet)}</p>`
      : '';

    return `
      <article class="result-card" style="--delay:${Math.min(index * 55, 330)}ms; --av1:${result.av1}; --av2:${result.av2}; --platform-color:${platform.color}">
        <div class="result-avatar" aria-hidden="true">
          ${avatar}
          <span class="avatar-platform">${escapeHTML(platform.glyph)}</span>
        </div>
        <div class="result-main">
          <div class="result-meta">
            <span class="platform-name"><span class="platform-dot"></span>${escapeHTML(platform.name)}</span>
            <span class="entity-type">${escapeHTML(platform.type)}</span>
          </div>
          <h3 class="result-title" title="${escapeHTML(result.title)}">${escapeHTML(result.title)}</h3>
          <a class="result-link" href="${escapeHTML(href)}" target="_blank" rel="noopener noreferrer">
            ${escapeHTML(platform.domain)} ${icon('arrow-up-right')}<span class="sr-only"> (se abre en una pestaña nueva)</span>
          </a>
          ${snippet}
          <div class="badges">${certainty}${badges}</div>
          ${evidenceLine}
        </div>
        <div class="result-score" role="img" aria-label="${scoreLabel} ${result.score} por ciento">
          <div class="score-ring" style="--score:${result.score}"><span>${result.score}%</span></div>
          <small>${scoreLabel}</small>
        </div>
      </article>`;
  }

  function renderResults(results) {
    els.resultsCount.textContent = String(results.length);
    els.resultsList.removeAttribute('aria-busy');
    els.resultsList.innerHTML = results.map(resultCardMarkup).join('');
  }

  /* =========================================================
     Reinicio
     ========================================================= */

  function resetAll() {
    if (state.abortController) {
      state.abortController.abort();
      state.abortController = null;
    }
    clearTimers();
    state.running = false;
    state.clues = null;
    state.realResults = [];

    els.form.reset();
    removePhoto();
    setAccordion(false);
    hideError();

    els.progressPanel.hidden = true;
    resetEnginesUI();

    els.searchBtn.disabled = false;
    els.searchBtn.setAttribute('aria-busy', 'false');
    els.searchBtn.classList.remove('is-loading');
    els.searchBtnLabel.textContent = 'Iniciar Búsqueda';

    setSynthesisIdle();
    setResultsIdle();

    els.sortNote.hidden = true;
    els.resetBtn.hidden = true;

    announce('Búsqueda restablecida.');
  }

  /* =========================================================
     Eventos
     ========================================================= */

  els.form.addEventListener('submit', startSearch);

  els.uploadTrigger.addEventListener('click', () => els.photoInput.click());

  els.photoInput.addEventListener('change', () => {
    const [file] = els.photoInput.files || [];
    handleFile(file);
  });

  els.changePhoto.addEventListener('click', () => els.photoInput.click());

  els.removePhoto.addEventListener('click', () => {
    removePhoto();
    announce('Foto eliminada.');
  });

  ['dragenter', 'dragover'].forEach((type) => {
    els.dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      els.dropzone.classList.add('is-dragging');
    });
  });

  ['dragleave', 'drop'].forEach((type) => {
    els.dropzone.addEventListener(type, () => els.dropzone.classList.remove('is-dragging'));
  });

  els.dropzone.addEventListener('drop', (event) => {
    event.preventDefault();
    const [file] = event.dataTransfer?.files || [];
    handleFile(file);
  });

  // Evita que el navegador abra la imagen si se suelta fuera de la zona.
  window.addEventListener('dragover', (event) => event.preventDefault());
  window.addEventListener('drop', (event) => event.preventDefault());

  els.moreToggle.addEventListener('click', () => {
    setAccordion(!els.accordion.classList.contains('is-open'));
  });

  els.resetBtn.addEventListener('click', resetAll);

  window.addEventListener('beforeunload', () => {
    if (state.photoURL) URL.revokeObjectURL(state.photoURL);
  });

  /* =========================================================
     Inicio
     ========================================================= */

  buildEngines();
  resetEnginesUI();
  setAccordion(false);
  checkHealth(true);
  setInterval(() => checkHealth(true), 20000);
  window.addEventListener('online', () => checkHealth(true));
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) checkHealth(true);
  });
})();
