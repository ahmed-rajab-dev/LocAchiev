const fs = require('fs');
const path = require('path');
const vm = require('vm');

const htmlPath = path.join(__dirname, '..', 'index_new.html');
const html = fs.readFileSync(htmlPath, 'utf-8');

const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/i);
if (!scriptMatch) {
  console.error('[FAIL] Could not extract script from index_new.html');
  process.exit(1);
}

const scriptCode = scriptMatch[1];

const mockLocalStorage = {
  store: {},
  getItem(k) { return this.store[k] !== undefined ? this.store[k] : null; },
  setItem(k, v) { this.store[k] = String(v); },
  removeItem(k) { delete this.store[k]; }
};

class MockElement {
  constructor(id, tag = 'div') {
    this.id = id;
    this.tagName = tag.toUpperCase();
    this.style = {};
    this.classList = {
      _classes: new Set(),
      add(c) { this._classes.add(c); },
      remove(c) { this._classes.delete(c); },
      toggle(c, force) {
        if (force !== undefined) {
          if (force) this._classes.add(c);
          else this._classes.delete(c);
        } else {
          if (this._classes.has(c)) this._classes.delete(c);
          else this._classes.add(c);
        }
      },
      contains(c) { return this._classes.has(c); }
    };
    this.textContent = '';
    this.innerHTML = '';
    this.value = '';
    this.attributes = {};
  }
  getAttribute(attr) { return this.attributes[attr] || null; }
  setAttribute(attr, val) { this.attributes[attr] = val; }
}

const elements = {};
function getEl(id, tag = 'div') {
  if (!elements[id]) elements[id] = new MockElement(id, tag);
  return elements[id];
}

const knownIds = [
  'model-command-matrix', 'model-arcade-holodeck', 'model-synthwave-horizon', 'model-obsidian-codex',
  'btn-model-matrix', 'btn-model-holodeck', 'btn-model-synthwave', 'btn-model-codex',
  'dashboard-search', 'search-clear-btn',
  'btn-sfx', 'btn-crt', 'crt-overlay',
  'matrix-cards-grid', 'cartridge-items-list', 'synthwave-cassette-grid', 'codex-tablets-list',
  'hero-ambient-backdrop', 'hero-cover-img', 'hero-title-text', 'hero-genre-tags',
  'hero-honors-val', 'hero-xp-val', 'hero-appid-val', 'hero-terminal-btn',
  'hero-gauge-pct', 'hero-gauge-circle',
  'm-total-games', 'm-total-honors', 'm-overall-pct', 'm-total-xp',
  'fleet-mastery-pct', 'fleet-mastery-fill',
  'grimoire-cover-art', 'grimoire-tome-title', 'grimoire-genres-row',
  'grimoire-seals-unlocked', 'grimoire-total-seals', 'grimoire-pct-badge',
  'grimoire-essence-xp', 'grimoire-relic-appid', 'grimoire-launch-cta',
  'astrolabe-gauge-circle', 'astrolabe-gauge-pct'
];
knownIds.forEach(id => getEl(id));

const mockDocument = {
  getElementById(id) { return getEl(id); },
  querySelectorAll(sel) {
    if (sel === '.chip-btn') {
      return ['ALL', 'Action', 'Indie', 'RPG', 'Strategy', 'Simulation', 'Casual'].map(g => {
        const el = new MockElement('', 'button');
        el.setAttribute('data-genre', g);
        return el;
      });
    }
    if (sel === '.cartridge-card') return [new MockElement('', 'div')];
    if (sel === '.cassette-unit') return [new MockElement('', 'div')];
    if (sel === '.tablet-card') return [new MockElement('', 'div')];
    if (sel === '.sort-btn') return [new MockElement('', 'button')];
    if (sel === '.model-switch-btn') return [new MockElement('', 'button')];
    return [];
  },
  title: ''
};

const domCallbacks = [];

const context = {
  console,
  setTimeout(cb, d) { return setTimeout(cb, d); },
  setInterval(cb, d) { return setInterval(cb, d); },
  clearInterval(id) { return clearInterval(id); },
  clearTimeout,
  localStorage: mockLocalStorage,
  document: mockDocument,
  window: {
    addEventListener(evt, cb) {
      if (evt === 'DOMContentLoaded') domCallbacks.push(cb);
    },
    location: { pathname: '/index_new.html' },
    AudioContext: class {
      constructor() { this.state = 'running'; this.currentTime = 0; }
      createOscillator() {
        return {
          type: 'sine',
          frequency: { setValueAtTime() {}, exponentialRampToValueAtTime() {}, linearRampToValueAtTime() {} },
          connect() {},
          start() {},
          stop() {}
        };
      }
      createGain() {
        return {
          gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} },
          connect() {}
        };
      }
      resume() { return Promise.resolve(); }
    }
  }
};
context.window.document = mockDocument;
context.window.localStorage = mockLocalStorage;

vm.createContext(context);
vm.runInContext(scriptCode, context);

// Fire DOMContentLoaded
domCallbacks.forEach(cb => cb());

function evalInCtx(expr) {
  return vm.runInContext(expr, context);
}

try {
  console.log('[INFO] Verifying GAMES_CATALOG data in index_new.html...');
  const catalog = evalInCtx('GAMES_CATALOG');
  if (!Array.isArray(catalog) || catalog.length !== 11) {
    throw new Error(`Expected 11 games in catalog, got ${catalog ? catalog.length : 0}`);
  }
  console.log(`[OK] Catalog contains 11 verified games: ${catalog.map(g => g.title).join(', ')}`);

  // Verify all links point to existing files in Hall of Fame
  catalog.forEach(g => {
    const targetPath = path.join(__dirname, '..', g.href);
    if (!fs.existsSync(targetPath)) {
      throw new Error(`Target HTML file does not exist: ${g.href}`);
    }
  });
  console.log('[OK] All 11 game links point to verified existing files in Hall of Fame/');

  // Verify Procedural Audio Engine with all 10 sound profiles
  console.log('[INFO] Testing RetroAudio engine with all 10 sound profiles...');
  const soundProfiles = [
    'hover', 'click', 'toggle', 'switch_model', 'select_cartridge',
    'crt', 'synthwave_chord', 'tape_click', 'relic_bell', 'runic_chime'
  ];
  soundProfiles.forEach(snd => {
    evalInCtx(`RetroAudio.play('${snd}')`);
  });
  const initMute = evalInCtx('RetroAudio.isMuted()');
  evalInCtx('RetroAudio.toggleMute()');
  if (evalInCtx('RetroAudio.isMuted()') === initMute) throw new Error('RetroAudio toggleMute failed');
  evalInCtx('RetroAudio.toggleMute()');
  console.log('[OK] All 10 procedural sound profiles and mute toggle verified');

  // Verify 4-Way Model Switching & Persistence
  console.log('[INFO] Testing 4-Way Model Switching...');
  const models = ['holodeck', 'synthwave', 'codex', 'matrix'];
  models.forEach(m => {
    evalInCtx(`switchModel('${m}')`);
    if (evalInCtx('activeModel') !== m) throw new Error(`switchModel('${m}') failed`);
    if (mockLocalStorage.getItem('locachievs_dashboard_layout') !== m) {
      throw new Error(`localStorage persistence failed for '${m}'`);
    }
    console.log(`  [OK] Model '${m}' activated and persisted in localStorage`);
  });

  // Verify Universal Search
  console.log('[INFO] Testing Search across models...');
  getEl('dashboard-search').value = 'limbo';
  evalInCtx('onSearchInput()');
  let filtered = evalInCtx('getFilteredAndSortedGames()');
  if (filtered.length !== 1 || filtered[0].title !== 'LIMBO') {
    throw new Error(`Search failed for 'limbo': ${JSON.stringify(filtered)}`);
  }
  console.log(`[OK] Search filter verified: found '${filtered[0].title}'`);
  evalInCtx('clearSearch()');

  // Verify Genre Filtering
  console.log('[INFO] Testing Genre Filtering...');
  evalInCtx("setGenreFilter('Action', null)");
  filtered = evalInCtx('getFilteredAndSortedGames()');
  if (!filtered.every(g => g.genres.includes('Action'))) {
    throw new Error('Genre filter Action returned non-action game');
  }
  console.log(`[OK] Genre filter 'Action' verified (${filtered.length} matching games)`);
  evalInCtx("setGenreFilter('ALL', null)");

  // Verify Multi-Sort
  console.log('[INFO] Testing Multi-Criteria Sorting...');
  evalInCtx("setSortMode('title')");
  filtered = evalInCtx('getFilteredAndSortedGames()');
  const titles = filtered.map(g => g.title.toLowerCase());
  for (let i = 1; i < titles.length; i++) {
    if (titles[i-1] > titles[i]) throw new Error(`Sort by title failed: ${titles.join(', ')}`);
  }
  console.log('[OK] Title A-Z sorting verified');

  // Verify Selection in Holo-Deck and Obsidian Codex
  console.log('[INFO] Testing Cartridge/Tablet Selection...');
  evalInCtx('selectCartridge(2)');
  if (evalInCtx('activeHeroGameIndex') !== 2) throw new Error('selectCartridge failed');
  console.log(`[OK] Holo-Deck selection verified: ${evalInCtx('GAMES_CATALOG[activeHeroGameIndex].title')}`);

  evalInCtx('selectCodexTablet(4)');
  if (evalInCtx('activeCodexGameIndex') !== 4) throw new Error('selectCodexTablet failed');
  console.log(`[OK] Codex Grimoire selection verified: ${evalInCtx('GAMES_CATALOG[activeCodexGameIndex].title')}`);

  // Verify CRT Toggle
  console.log('[INFO] Testing CRT toggle...');
  const initCrt = evalInCtx('crtEnabled');
  evalInCtx('toggleCrt()');
  if (evalInCtx('crtEnabled') === initCrt) throw new Error('toggleCrt failed');
  evalInCtx('toggleCrt()');
  console.log('[OK] CRT overlay toggle verified');

  console.log('\n============================================================');
  console.log('[SUCCESS] ALL 4 MODELS AND INTERACTIVE FEATURES PASS QA');
  console.log('============================================================');
} catch (err) {
  console.error('[FAIL] Interactive index test failure:', err);
  process.exit(1);
}
