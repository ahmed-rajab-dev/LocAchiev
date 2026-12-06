const fs = require('fs');
const path = require('path');
const vm = require('vm');

const limboHtml = fs.readFileSync(path.join(__dirname, 'test_output_limbo.html'), 'utf-8');

const scriptMatch = limboHtml.match(/<script>([\s\S]*?)<\/script>/i);
if (!scriptMatch) {
  console.error('[FAIL] Could not extract script from test_output_limbo.html');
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

['stats-bar', 's-done', 's-total', 's-pct', 's-xp', 's-cats', 'header-title', 'header-sub',
 'prog-pct', 'prog-fill', 'rank-badge', 'cat-btns', 'search-input', 'search-clear-btn',
 'btn-spoilers', 'btn-sfx', 'btn-crt', 'crt-overlay', 'achievements-container',
 'tick-0', 'tick-25', 'tick-50', 'tick-75', 'tick-100'].forEach(id => getEl(id));

const mockDocument = {
  getElementById(id) { return getEl(id); },
  querySelectorAll(sel) {
    if (sel === '.view-btn') {
      return ['grid', 'compact', 'showcase'].map(m => {
        const el = new MockElement('', 'button');
        el.setAttribute('data-view', m);
        return el;
      });
    }
    if (sel === '.status-btn' || sel === '.cat-chip' || sel === '.sort-btn') {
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
    location: { pathname: '/Hall%20of%20Fame/LIMBO.html' },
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

// Trigger DOMContentLoaded
domCallbacks.forEach(cb => cb());

function evalInCtx(expr) {
  return vm.runInContext(expr, context);
}

try {
  const achievements = evalInCtx('achievements');
  if (!Array.isArray(achievements) || achievements.length === 0) {
    throw new Error('Achievements array is empty');
  }
  console.log(`[OK] Achievements parsed: ${achievements.length} items`);

  // GamerScore XP
  const totalXP = achievements.reduce((s, a) => s + (a.xp || 0), 0);
  console.log(`[OK] GamerScore XP calculated: ${totalXP} G total (base per ach: ${achievements[0].xp})`);

  // Audio engine
  console.log('[INFO] Testing RetroAudio engine...');
  evalInCtx("RetroAudio.play('hover')");
  evalInCtx("RetroAudio.play('click')");
  evalInCtx("RetroAudio.play('toggle')");
  evalInCtx("RetroAudio.play('crt')");
  evalInCtx("RetroAudio.play('unlock')");
  const initialMute = evalInCtx("RetroAudio.isMuted()");
  evalInCtx("RetroAudio.toggleMute()");
  if (evalInCtx("RetroAudio.isMuted()") === initialMute) throw new Error('toggleMute failed');
  evalInCtx("RetroAudio.toggleMute()");
  console.log('[OK] RetroAudio functions verified');

  // View modes
  console.log('[INFO] Testing View Modes...');
  evalInCtx("setViewMode('compact')");
  if (evalInCtx('viewMode') !== 'compact') throw new Error('setViewMode compact failed');
  evalInCtx("setViewMode('showcase')");
  if (evalInCtx('viewMode') !== 'showcase') throw new Error('setViewMode showcase failed');
  evalInCtx("setViewMode('grid')");
  if (evalInCtx('viewMode') !== 'grid') throw new Error('setViewMode grid failed');
  console.log('[OK] View modes verified (grid, compact, showcase)');

  // Filters & Search
  console.log('[INFO] Testing Filters & Search...');
  evalInCtx("setStatusFilter('unlocked', null)");
  if (evalInCtx('activeStatusFilter') !== 'unlocked') throw new Error('setStatusFilter failed');
  evalInCtx("setStatusFilter('locked', null)");
  evalInCtx("setStatusFilter('all', null)");

  getEl('search-input').value = 'Wrong';
  evalInCtx('onSearchInput()');
  const searchResults = evalInCtx('getFilteredAndSorted()');
  if (searchResults.length === 0 || !searchResults[0].name.includes('Wrong')) {
    throw new Error('Search failed to find Wrong Way');
  }
  console.log(`[OK] Search filter verified: found '${searchResults[0].name}'`);
  evalInCtx('clearSearch()');

  // Spoilers
  console.log('[INFO] Testing Spoilers...');
  const initSpoilers = evalInCtx('globalSpoilersShown');
  evalInCtx('toggleSpoilers()');
  if (evalInCtx('globalSpoilersShown') === initSpoilers) throw new Error('toggleSpoilers failed');
  evalInCtx('toggleSpoilers()');
  evalInCtx(`revealSecret('${achievements[0].id}')`);
  if (!evalInCtx(`revealedSecrets.has('${achievements[0].id}')`)) throw new Error('revealSecret failed');
  console.log('[OK] Spoilers toggle & secret reveal verified');

  // CRT Toggle
  console.log('[INFO] Testing CRT Toggle...');
  const initCrt = evalInCtx('crtEnabled');
  evalInCtx('toggleCrt()');
  if (evalInCtx('crtEnabled') === initCrt) throw new Error('toggleCrt failed');
  evalInCtx('toggleCrt()');
  console.log('[OK] CRT overlay toggle verified');

  console.log('\n============================================================');
  console.log('[SUCCESS] ALL JAVASCRIPT FUNCTIONS EXECUTE WITH ZERO RUNTIME ERRORS');
  console.log('============================================================');
} catch (e) {
  console.error('[FAIL] Interactive test failure:', e);
  process.exit(1);
}
