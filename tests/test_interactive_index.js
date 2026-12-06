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
  'model-1-matrix', 'model-2-holodeck',
  'btn-model-1', 'btn-model-2',
  'dashboard-search', 'search-clear-btn',
  'btn-sfx', 'btn-crt', 'crt-overlay',
  'matrix-cards-grid', 'cartridge-items-list',
  'hero-ambient-backdrop', 'hero-cover-img', 'hero-title-text', 'hero-genre-tags',
  'hero-honors-val', 'hero-xp-val', 'hero-appid-val', 'hero-terminal-btn',
  'hero-gauge-pct', 'hero-gauge-circle',
  'm-total-games', 'm-total-honors', 'm-overall-pct', 'm-total-xp',
  'fleet-mastery-pct', 'fleet-mastery-fill'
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
    if (sel === '.cartridge-card') {
      return [new MockElement('', 'div')];
    }
    if (sel === '.sort-btn') {
      return [new MockElement('', 'button')];
    }
    return [];
  },
  title: ''
};

const domCallbacks = [];

const context = {
  console,
  setTimeout(cb, d) { return setTimeout(cb, d); },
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
  console.log(`[OK] Catalog contains exact 11 games: ${catalog.map(g => g.title).join(', ')}`);

  // Verify all links point to existing files in Hall of Fame
  catalog.forEach(g => {
    const targetPath = path.join(__dirname, '..', g.href);
    if (!fs.existsSync(targetPath)) {
      throw new Error(`Target HTML file does not exist: ${g.href}`);
    }
  });
  console.log('[OK] All 11 game links point to verified existing files in Hall of Fame/');

  // Verify RetroAudio
  console.log('[INFO] Testing RetroAudio engine...');
  ['hover', 'click', 'toggle', 'switch_model', 'select_cartridge', 'crt'].forEach(snd => {
    evalInCtx(`RetroAudio.play('${snd}')`);
  });
  const initMute = evalInCtx('RetroAudio.isMuted()');
  evalInCtx('RetroAudio.toggleMute()');
  if (evalInCtx('RetroAudio.isMuted()') === initMute) throw new Error('RetroAudio toggleMute failed');
  evalInCtx('RetroAudio.toggleMute()');
  console.log('[OK] All 6 audio profiles & mute toggle verified');

  // Verify Layout Switching
  console.log('[INFO] Testing Dual-Model Layout Switcher...');
  evalInCtx("switchModel('holodeck')");
  if (evalInCtx('activeModel') !== 'holodeck') throw new Error('Switch to holodeck failed');
  if (mockLocalStorage.getItem('locachievs_dashboard_layout') !== 'holodeck') throw new Error('Persistence failed for holodeck');

  evalInCtx("switchModel('matrix')");
  if (evalInCtx('activeModel') !== 'matrix') throw new Error('Switch to matrix failed');
  if (mockLocalStorage.getItem('locachievs_dashboard_layout') !== 'matrix') throw new Error('Persistence failed for matrix');
  console.log('[OK] Model 1 (Matrix) and Model 2 (Holo-Deck) switching verified with localStorage');

  // Verify Search & Filtering
  console.log('[INFO] Testing Search & Genre Filtering...');
  getEl('dashboard-search').value = 'limbo';
  evalInCtx('onSearchInput()');
  let filtered = evalInCtx('getFilteredAndSortedGames()');
  if (filtered.length !== 1 || filtered[0].title !== 'LIMBO') {
    throw new Error(`Search failed for 'limbo': ${JSON.stringify(filtered)}`);
  }
  console.log(`[OK] Search filter verified: found '${filtered[0].title}'`);
  evalInCtx('clearSearch()');

  evalInCtx("setGenreFilter('Action', null)");
  filtered = evalInCtx('getFilteredAndSortedGames()');
  if (!filtered.every(g => g.genres.includes('Action'))) {
    throw new Error('Genre filter Action returned non-action game');
  }
  console.log(`[OK] Genre filter 'Action' verified (${filtered.length} matching games)`);
  evalInCtx("setGenreFilter('ALL', null)");

  // Verify Sorting
  console.log('[INFO] Testing Multi-Criteria Sorting...');
  evalInCtx("setSortMode('title')");
  filtered = evalInCtx('getFilteredAndSortedGames()');
  const titles = filtered.map(g => g.title.toLowerCase());
  for (let i = 1; i < titles.length; i++) {
    if (titles[i-1] > titles[i]) throw new Error(`Sort by title failed: ${titles.join(', ')}`);
  }
  console.log('[OK] Title A-Z sorting verified');

  // Verify Cartridge Selection in Holo-Deck
  console.log('[INFO] Testing Cartridge Selection in Holo-Deck...');
  evalInCtx('selectCartridge(0)');
  if (evalInCtx('activeHeroGameIndex') !== 0) throw new Error('selectCartridge failed');
  evalInCtx('selectCartridge(5)');
  if (evalInCtx('activeHeroGameIndex') !== 5) throw new Error('selectCartridge index 5 failed');
  console.log(`[OK] Holo-Deck cartridge selection verified (Active: ${evalInCtx('GAMES_CATALOG[activeHeroGameIndex].title')})`);

  // Verify CRT Toggle
  console.log('[INFO] Testing CRT toggle...');
  const initCrt = evalInCtx('crtEnabled');
  evalInCtx('toggleCrt()');
  if (evalInCtx('crtEnabled') === initCrt) throw new Error('toggleCrt failed');
  evalInCtx('toggleCrt()');
  console.log('[OK] CRT overlay toggle verified');

  console.log('\n============================================================');
  console.log('[SUCCESS] ALL JAVASCRIPT LOGIC & DUAL-MODELS VERIFIED CLEANLY');
  console.log('============================================================');
} catch (err) {
  console.error('[FAIL] Interactive index test failure:', err);
  process.exit(1);
}
