# 04. Frontend & Templating Architecture

LocAchievs produces two distinct web interfaces:
1. **Individual Game Achievement Pages** (`Hall of Fame/<Game>.html`) compiled from `template.html`.
2. **Central Library Dashboard** (`index.html`) generated directly by `build.py`.

---

## 1. Standalone Achievement Page (`template.html`)

Every compiled page in `Hall of Fame/` is a **zero-dependency, single-file HTML5/CSS3/JS application** that runs offline via `file://` or any static server.

### Compile-Time Injection Mechanism
`template.html` defines three JavaScript constants with inline comment markers:

```javascript
const jsonData = /*JSON_DATA_PLACEHOLDER*/{};
const rawData  = /*RAW_DATA_PLACEHOLDER*/[];
const iconMap  = /*ICON_MAP_PLACEHOLDER*/{};
```

`build.py` performs exact string replacements on these three markers:
- `/*JSON_DATA_PLACEHOLDER*/{}` -> `%APPDATA%\GSE Saves\<AppID>\achievements.json`
- `/*RAW_DATA_PLACEHOLDER*/[]` -> `steam_settings/achievements.json`
- `/*ICON_MAP_PLACEHOLDER*/{}` -> JSON dictionary mapping lowercase icon filenames to Base64 Data URIs (`data:image/png;base64,...`)

### Client-Side Architecture (`template.html` Script Layer)
- **Web Audio Synthesizer (`getContext`, `play`, `toggleMute`, `isMuted`):** Synthesizes retro UI sound effects directly via the browser Web Audio API without external `.mp3`/`.wav` assets.
- **Data Normalization (`parseAchievements`, `extractText`, `formatKey`, `getCategory`):** Merges `rawData` schema definitions with `jsonData` unlock timestamps (`earned`, `earned_time`), normalizes localized strings, and categorizes achievements.
- **Icon Resolution (`resolveIcon`):** Maps achievement `icon` / `icongray` filenames (case-insensitively) against the Base64-embedded `iconMap`.
- **Interactive Controls:**
  - Status filtering (`setStatusFilter`): All / Unlocked / Locked / Hidden
  - Category filtering (`setCategoryFilter`)
  - View mode (`setViewMode`) and sorting (`setSortMode`)
  - Real-time search (`onSearchInput`, `clearSearch`)
  - Hidden/secret achievement spoiler protection (`toggleSpoilers`, `revealSecret`)
  - CRT scanline overlay toggle (`toggleCrt`) and SFX toggle (`toggleSfx`)
- **State Persistence (`initStoredPreferences`):** Persists user UI preferences (CRT, SFX, spoilers, view mode) in `localStorage`.
- **Completion Rank (`getRank(pct)`):** Computes player rank tier based on completion percentage.

---

## 2. Central Library Dashboard (`index.html`)

`build.py` (Step 5) generates `index.html` using an embedded HTML/CSS/JS template ("Sketch Layout UI") whenever `index.html` already exists in `BASE_DIR`.

### Card Rendering Pipeline
1. Scans `Hall of Fame/*.html` sorted alphabetically.
2. Matches each HTML file to its `games.json` entry via `html_file` or sanitized `name`.
3. Resolves the cover thumbnail:
   - First checks `game["cover_local"]` on disk.
   - Falls back to `gbe_settings_generator/_OUTPUT_DONE/<folder>/cover/cover.jpg`.
   - Falls back to `game["header_image"]` CDN URL, with an `onerror` fallback to a `+` placeholder box.
4. Renders up to 3 genre pills (`genres[:3]`).
5. Computes live achievement progress (`unlocked / total` with an inline SVG trophy icon) and percentage width for `.progress-bar-fill` via `get_game_achievement_stats()`.
6. Provides instant client-side filtering (`filterGames()`) matching `data-title` and `data-tags` attributes via a zero-emoji search input.
