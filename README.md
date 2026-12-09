# LocAchievs

> **Local Steam Achievement Tracking, Emulator Deployment, and Standalone Offline Web Dashboard**

LocAchievs is an automated pipeline designed for offline gamers and modders who want full Steam achievement tracking without connecting to Steam servers or running third-party launchers. It bridges game installations, the Goldberg Steam Emulator (GSE), and a local standalone web dashboard to provide a zero-dependency, self-contained achievement showcase for offline gaming.

---

## The Core Concept

When playing offline, DRM-free, or backed-up games, achievement progression is typically lost. Goldberg Steam Emulator solves this by emulating the Steamworks API locally and logging unlocked achievements directly to `%APPDATA%\GSE Saves\<AppID>\achievements.json`.

**LocAchievs automates the entire lifecycle around this emulator:**
1. **Discovers & Analyzes** your local games library (detects architecture, Unity engines, and Steam AppIDs).
2. **Deploys & Hooks** Goldberg Emulator DLLs with atomic backups (`api_old` / `api_new`) and generates exact game schema configs.
3. **Monitors & Compiles** live save progress into high-performance, single-file HTML achievement pages with zero external dependencies (icons and assets are fully Base64-embedded).
4. **Restores & Cleans** game installations back to their pristine, untouched state with a single command whenever needed.

---

## System Architecture

```mermaid
flowchart TD
    subgraph Discovery ["1. Discovery & Metadata"]
        A["Local Games Folder (e.g. F:\1.games)"] -->|scan_games.py| B["games.json Central Database"]
        C["Steam Store Public API"] -->|Metadata Enrichment| B
    end

    subgraph Preparation ["2. Emulator Generation & Deployment"]
        B -->|prepare_games.py| D{"Filter & Select (Positive / Inverted)"}
        D -->|Invoke GBE Generator| E["gbe_settings_generator (_OUTPUT / _OUTPUT_DONE)"]
        E -->|Atomic Deployment| F["Game Installation Folders"]
        F -->|Backup Original DLL| G["api_old/"]
        F -->|Deploy Emulator DLL| H["steam_api(64).dll"]
        F -->|Deploy Emitted Copy| I["api_new/"]
        F -->|Deploy Config| J["steam_settings/"]
    end

    subgraph Runtime ["3. Gameplay & Progress"]
        F -->|Player Launches Game| K["Game Executable (Uses Emulated DLL)"]
        K -->|Writes Unlocked Achievements| L["%APPDATA%\GSE Saves\<AppID>\achievements.json"]
    end

    subgraph Publishing ["4. Persistent Store, Sync & Hall of Fame"]
        B & L & J -->|build.py + achievement_store.py| S1["LocAchiev_Data/Achievements/<AppID>/"]
        S1 <-->|"Bidirectional Sync (No Icons)"| S2["%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/"]
        S1 -->|build.py| M["Hall of Fame/ Standalone Game HTMLs"]
        M -->|Base64 Asset Ingestion| N["Zero-Asset Offline HTML Pages"]
        B & S1 -->|build.py| O["index.html (Central Sketch UI Dashboard)"]
    end

    subgraph Rollback ["5. Reversion & Maintenance"]
        F -->|reset.py| P["Bottom-Up Traversal"]
        P -->|Purge api_new & Restore api_old| F
        P -->|Reset Status to 'active'| B
    end
```

---

## File & Logic Breakdown

### 1. `games.json`
The central state database and metadata hub for the entire system. Every tool reads from and writes to this file.
- **Key Fields**:
  - `appid`: Unique Steam AppID.
  - `status`: Current game lifecycle stage (`scanned`, `active`, `prepared`, `done`).
  - `raw_path`: Resolved directory path to the DLL location (or game root).
  - `steam_api`: Architecture (`64` for 64-bit `steam_api64.dll`, `86` for 32-bit `steam_api.dll`).
  - `is_unity`: Boolean flag determining whether the game requires specialized Unity dual-path handling.
  - `html_file`: Output filename inside `Hall of Fame/`.
  - `header_image`: Steam CDN cover URL.
  - `cover_local`: Cached offline cover image path inside `_OUTPUT_DONE/<game>/cover/cover.jpg`.
  - `total_achievements`, `genres`, `release_date`: Scraped public store metadata.

---

### 2. `scan_games.py`
**The Library Auditor.** Scans target game root directories, identifies engine structures, and enriches game metadata without modifying files.
- **Deep Architecture Detection**:
  - Recursively walks target directories to locate `steam_api64.dll` or `steam_api.dll`.
  - Distinguishes 64-bit and 32-bit binaries.
- **Engine Awareness (Unity Detection)**:
  - Scans for directories ending in `*_Data`. When found, flags `is_unity = True` and links the exact plugin directory (`<GameName>_Data/Plugins/x86_64` or `Plugins/`).
- **AppID Resolver**:
  - Automatically parses configuration files inside game installations (`steam_appid.txt`, `steam_api.ini`, `steam_emu.ini`) using regular expressions to extract and validate the AppID.
- **Steam Store API Enrichment**:
  - Hits the public Steam Store API (`store.steampowered.com/api/appdetails`) to pull cover banners, genre tags, release dates, and total achievement counts.
- **Safe State Tracking**:
  - If a valid AppID is found, status is set to `active`.
  - If AppID cannot be extracted locally, flags the entry as `scanned` with a `pending_<folder_name>` placeholder so the user can easily map it manually.

---

### 3. `prepare_games.py`
**The Deployment & Hooking Engine.** Prepares selected games by generating Goldberg emulator configurations and deploying them with atomic backups.
- **Interactive Game Selector**:
  - Supports positive multi-selection (e.g., `1 3 5`).
  - Supports `all` to select every pending game.
  - **Inverted / Negative Selection (`-1 -2 -6`)**: Selects all displayed games *except* the specified numbers, allowing rapid exclusions.
  - Filters out Unity games on demand via startup toggle.
- **GBE Generator Pre-Cache Skip**:
  - Checks if configurations already exist in `gbe_settings_generator/_OUTPUT` or `_OUTPUT_DONE`. If present, skips invoking the external generator completely, eliminating redundant Steam scrapes.
- **Updated Emulator Baseline (`regular` Build)**:
  - `gbe_settings_generator/_DEFAULT/0/` uses the updated `regular` Goldberg binaries (`steam_api.dll` and `steam_api64.dll` from `emu-win-release/release/regular/`), while legacy binaries are preserved in `archive/older dlls/`.
  - `gbe_settings_generator/_DEFAULT/1/steam_settings/` includes updated `configs.main.ini` and `configs.overlay.ini` options while keeping `local_save_path=` unset so saves continue writing to `%APPDATA%\GSE Saves\<AppID>`.
- **Unity Dual-Path Routing**:
  - **`steam_settings/`**: Placed in the **Game Root Directory** (alongside `Game.exe` and `<GameName>_Data`), where the game process initializes.
  - **`steam_api(64).dll`**: Placed strictly in the internal plugin directory (`<GameName>_Data/Plugins/...`), preventing binary conflicts in the root.
- **Sequential 4-Step Verification Pipeline**:
  1. `steam_settings`: Checked first. If it already exists and is populated, it is skipped (`[SKIP]`).
  2. `api_old`: Backs up the authentic original Steamworks DLL. If `api_old` already exists, backup is skipped to prevent emulator binaries from overwriting the original file. Automatically migrates legacy `old_api` folders if present.
  3. `steam_api(64).dll`: Verifies file size. If target already matches the emulator binary size, deployment is skipped. Otherwise, copies the emulator DLL.
  4. `api_new`: Stores a deployed copy of the emulator binary inside `api_new/` for exact tracking during rollback.
- **Planned Deployment & Discovery Upgrades (Option 4 — Hybrid Specification)**:
  - **Hybrid Option 4 Target Discovery**: Engine-fingerprint routing (Unity / Unreal / Legacy / Flat-Custom) combined with PE-header architecture matching, weighted candidate scoring, and 64-bit priority when both x64 and x86 targets exist.
  - **Automatic `steam_interfaces.txt` Generation**: Invoke `generate_interface/generate_interfaces64.exe` (or `generate_interfaces.exe`) against the original DLL (or existing `.rne` / `.cdx` / `.bak` / `api_old` backup) before/during backup.
  - **Dual `steam_appid.txt` Placement**: Deploy `steam_appid.txt` both inside `steam_settings/` and beside the game executable.
  - **Conditional Companion DLLs**: Deploy `steamclient(64).dll` and `GameOverlayRenderer(64).dll` only when `steamclient(64).dll` already exists in the game directory (and `Steam.dll` only when legacy `steam.dll` exists).
  - **Executable-Adjacent `steam_settings/`**: Place `steam_settings/` beside the game executable only, while treating pre-cracked/ColdClient files as standard legacy files for backup (`api_old/`) and replacement.
- **Archive & DB Promotion**:
  - Moves generator artifacts into `_OUTPUT_DONE/<GameName>/`.
  - Sets game status to `prepared` in `games.json`.

---

### 4. `build.py` & `achievement_store.py`
**The Persistent Achievement Store, Sync Engine & Offline Web Compiler.** Generates standalone achievement showcase pages, persists achievement data across game deletions/resets, and publishes the central library dashboard.
- **Persistent Dual-Path Storage (`achievement_store.py`)**:
  - Stores per-game achievement data inside `LocAchiev_Data/Achievements/<AppID>/` (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`, and `icons/`).
  - Mirrors lightweight achievement data (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`) to `%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/`. Achievement `icons/` are stored **only** in `LocAchiev_Data` and are never synced to `AppData`.
  - Unaffected by `reset.py` or uninstalling/deleting game directories.
- **Most-Comprehensive Bidirectional Sync**:
  - On every `build.py` run, compares `LocAchiev_Data` and `AppData` and merges each game's data to the most comprehensive state (union of all unlocked achievements, richest schema, and highest playtime).
- **3-Stage Build Execution Flow**:
  1. Scans `prepared` games in `games.json` and updates/stores their achievement data into `LocAchiev_Data/Achievements/<AppID>/`.
  2. Runs bidirectional sync between `LocAchiev_Data/Achievements` and `%APPDATA%\LocAchievs\UserData\Achievements`.
  3. Imports achievement data and `icons/` from `LocAchiev_Data/Achievements` to compile self-contained `Hall of Fame/<Game>.html` pages and update `index.html`.
- **Zero-Dependency Base64 Encoding**:
  - Reads achievement icons from `LocAchiev_Data/Achievements/<AppID>/icons/` (with fallback to `steam_settings/img/*`) and encodes them directly into Data URIs (`data:image/png;base64,...`).
- **Smart Path Resolver (`find_game_steam_settings`)**:
  - Automatically resolves the location of `steam_settings/achievements.json` whether it lives in the root directory (Unity games), nested binary folders, or falls back to archived configs in `_OUTPUT_DONE`.
- **Local Cover Caching**:
  - Automatically downloads and caches game cover headers into `gbe_settings_generator/_OUTPUT_DONE/<Game>/cover/cover.jpg`.
  - Skips downloading if the cover is already cached.
- **Sketch Layout UI Dashboard (`index.html`)**:
  - Generates the main library view displaying game cover thumbnails, genre pills, unlocked achievement counts (sourced from `LocAchiev_Data`), completion percentages, and CSS-animated gradient progress bars.
  - Automatically flips game status in `games.json` to `done` once an achievement page is compiled.

---

### 5. `reset.py`
**The Reversion & Maintenance Center.** Restores game folders to their pristine pre-emulator state and manages testing environments.
- **Interactive Operations**:
  - `[1] Reset Web/Testing Environment`: Empties `Hall of Fame/` and resets `done` games back to `prepared`.
  - `[2] Revert Game Folders to Clean State`: Lists `prepared` and `done` games (`#`, `Game Name`, `AppID`, `Status`, `Root Path`) using the same selection syntax as `prepare_games.py`, restores original DLLs, and purges emulator modifications.
  - `[3] Complete Factory Reset`: Executes Option 2 followed by Option 1.
  - `[4] Delete games.json Only`: Prompts for confirmation (`y/N`) and permanently deletes `games.json` without touching game directories or `Hall of Fame/`.
- **Safe Bottom-Up Traversal (`os.walk(..., topdown=False)`)**:
  - Traverses game directory trees from leaf folders to the root.
  - Compares files against `api_new` and removes deployed emulator binaries.
  - Restores original DLLs from `api_old` back to their exact locations.
  - Deletes `api_new` and `api_old` directories.
  - **Configurable `steam_settings` Handling**: After selecting games, asks the user whether to delete or keep `steam_settings` (preserving achievement configs and controller mappings).
  - Updates `games.json` status back to `active`.
  - Fully supports negative / exclusion selection (`-1 -2`).

---

### 6. `template.html`
The standalone HTML5/CSS3/JS template for individual game achievement pages.
- Contains placeholders (`/*JSON_DATA_PLACEHOLDER*/`, `/*RAW_DATA_PLACEHOLDER*/`, `/*ICON_MAP_PLACEHOLDER*/`) injected by `build.py`.
- Features client-side search, filtering (All / Unlocked / Locked / Hidden), completion percentage gauges, and responsive grid cards.

---

### 7. `desktop_app/` (PySide6 Desktop Application)
A native desktop front end for the same achievement store, so the library can be
browsed and inspected without a browser. It reads `games.json` and
`LocAchiev_Data/Achievements/<AppID>/` directly and never modifies achievement
data.

- **Pages**: Overview (totals, completion donut, recent progress), Library
  (searchable game cards with status filters and six sort orders), Game Detail
  (filterable achievement list with icons and unlock dates), Statistics
  (completion chart plus library table), and Settings (theme picker, layout
  direction, live design-token table).
- **Four selectable themes**, applied instantly across every widget:
  Arctic (base theme from the unified dark Arctic UI guide), Zaytoun, Sahara,
  and Nocturne (from the three-directions UI lab).
- **Layout direction toggle** mirrors the whole interface between LTR and RTL.
- **Persistent preferences** (theme, direction, last page) live in
  `LocAchiev_Data/ui_settings.json`.

| Theme | Mood | Background | Accent | Corner radius |
| :--- | :--- | :--- | :--- | :--- |
| Arctic (default) | Editorial, matte, high contrast | `#131921` | `#D48E6A` | 3 px |
| Zaytoun | Geometric, technical, sharp | `#0E1410` | `#C8E06A` | 0 px |
| Sahara | Editorial, warm, daylight | `#EDE4D2` | `#1F4E9C` | 10 px |
| Nocturne | Night, glowing, soft | `#100D15` | `#FFAA7A` | 12 px |

Themes can be switched from the header segmented control, from the cards on the
Settings page, or with `Ctrl+T`. Open the app with:

```powershell
pip install -r requirements.txt
python main.py
```

`run_desktop.bat` (Windows) and `run_desktop.sh` (Linux/macOS) are thin wrappers
around the same entry point. See `desktop_app/README.md` for the full token
model and keyboard shortcuts.

---

## Selection Syntax (Negative / Inverted Filtering)

Both `prepare_games.py` and `reset.py` feature a smart CLI selection parser:

| Input Example | Behavior |
| :--- | :--- |
| `all` | Selects all displayed games. |
| `1 3 5` | Selects games #1, #3, and #5. |
| `-1 -2` | **All games EXCEPT #1 and #2.** |
| `-1 -4 -7` | **All games EXCEPT #1, #4, and #7.** |
| `all -3` | Selects all games except #3. |
| `Enter` (Empty) | Cancels or skips the step cleanly. |

---

## Getting Started

### Prerequisites
- Windows 10/11
- Python 3.10+
- Required packages:
  ```powershell
  pip install rich requests pillow
  ```
- Optional desktop interface (PySide6):
  ```powershell
  pip install -r requirements.txt
  ```

### Standard Workflow

```powershell
# 1. Scan your games directory (e.g. F:\1.games)
python scan_games.py

# 2. Select games and deploy Goldberg emulator & configs
python prepare_games.py

# 3. Launch and play your games!
# Achievements unlock live in %APPDATA%\GSE Saves\<AppID>\achievements.json

# 4. Compile your achievements & update the Web Dashboard
python build.py

# 5. Open index.html in any browser to inspect your library and achievements
```

### Reverting Games

To uninstall emulator files from one or all games:
```powershell
python reset.py
# Select Option [2], choose games (e.g. 'all' or '-1'), and confirm steam_settings preference.
```

---

## Directory Structure

```text
LocAchievs/
├── games.json                     # Central database of games & metadata
├── scan_games.py                  # Library scanner & Steam Store metadata scraper
├── prepare_games.py               # GBE emulator generator & deployment manager
├── build.py                       # Standalone HTML builder & web publisher
├── achievement_store.py           # Persistent dual-path achievement store & sync engine
├── reset.py                       # Safe uninstaller & rollback tool
├── template.html                  # Achievement page template (Base64 injection)
├── main.py                        # Launcher for the PySide6 desktop application
├── requirements.txt               # Desktop dependencies (PySide6, rich)
├── run_desktop.bat                # Windows launcher for the desktop application
├── run_desktop.sh                 # Linux/macOS launcher for the desktop application
├── desktop_app/                   # PySide6 desktop interface (4 themes, LTR/RTL)
│   ├── themes.py                  # Theme tokens, QSS/palette builders, settings I/O
│   ├── data.py                    # games.json & achievement-store readers
│   ├── widgets.py                 # Themed cards, badges, charts, toasts, combo box
│   ├── main_window.py             # Header, navigation rail and all pages
│   ├── app.py                     # Application bootstrap
│   └── render_previews.py         # Offscreen screenshot generator
├── tests/                         # Offline test suites (QA, desktop themes/data/UI)
├── index.html                     # Generated local web dashboard (Sketch UI)
├── LocAchiev_Data/                # Persistent local achievement store (survives reset/uninstall)
│   └── Achievements/              # Per-AppID progress.json, schema.json, metadata.json, icons/
├── archive/                       # Archived legacy components
│   └── older dlls/                # Previous _DEFAULT/0/ Goldberg DLLs + README.md
├── documentation/                 # Technical software engineering documentation
├── emu_companions/                # Conditional companion & legacy DLLs (steamclient, GameOverlayRenderer, Steam.dll)
├── generate_interface/            # Tools to generate steam_interfaces.txt from original DLLs
├── Hall of Fame/                  # Generated standalone single-file game pages
│   ├── Cuphead.html
│   ├── Dead_Cells.html
│   └── ...
└── gbe_settings_generator/        # Goldberg settings generator subsystem
    ├── generate_emu_config.exe
    ├── _DEFAULT/                  # Regular GBE DLLs & base steam_settings INI templates
    ├── _OUTPUT/                   # Temporary generation staging
    └── _OUTPUT_DONE/              # Archived game configurations & covers
```

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
