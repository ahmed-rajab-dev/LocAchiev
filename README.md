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
        B -->|prepare_games.py: appid set, no deployment record| D{"Filter & Select (Positive / Inverted)"}
        D -->|Invoke GBE Generator| E["gbe_settings_generator (_OUTPUT / _OUTPUT_DONE)"]
        E -->|"Atomic Deployment (exe_dir + DLL targets)"| F["Game Installation Folders"]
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
        L & J -->|build.py + achievement_store.py| S1["LocAchiev_Data/Achievements/<AppID>/"]
        S1 <-->|"Bidirectional Sync (No Icons)"| S2["%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/"]
        S1 -->|build.py: store decides what is built| M["Hall of Fame/ Standalone Game HTMLs"]
        M -->|Base64 Asset Ingestion| N["Zero-Asset Offline HTML Pages"]
        B & S1 -->|build.py| O["index.html (Central Sketch UI Dashboard)"]
    end

    subgraph Rollback ["5. Reversion & Maintenance"]
        F -->|reset.py: recorded deployment paths| P["Deployment Record Revert"]
        P -->|Purge api_new & Restore api_old| F
        P -->|Reset Status to 'active'| B
    end
```

---

## File & Logic Breakdown

### 1. `games.json`
The central metadata database and lifecycle breadcrumb store. Every tool reads it; the build no longer needs it to decide what to build.
- **Key Fields**:
  - `appid`: Steam AppID, or `null` when the scan could not confirm one.
  - `status`: Last known lifecycle stage (`scanned`, `active`, `prepared`, `done`). Advisory only. No tool gates on it: what gets deployed is decided by "has an AppID and no deployment record", and what gets built is decided by the achievement store.
  - `deployment`: Written by `prepare_games.py` when it deploys a game. Records `deployed_at`, `config_source`, `game_root`, `exe_dir`, `engine`, `steam_settings`, `binaries` (path + mode per DLL) and `created_files`, so `reset.py` can revert exactly those files. Removed again when the game is reverted.
  - `raw_path`: Resolved directory path to the DLL location (or game root).
  - `steam_api`: Architecture (`64` for 64-bit `steam_api64.dll`, `86` for 32-bit `steam_api.dll`).
  - `is_unity`: Boolean flag determining whether the game requires specialized Unity dual-path handling.
  - `html_file`: Output filename inside `Hall of Fame/`.
  - `header_image`: Steam CDN cover URL.
  - `cover_local`: Cached offline cover image path inside `_OUTPUT_DONE/<game>/cover/cover.jpg`.
  - `total_achievements`, `genres`, `release_date`: Scraped public store metadata.
- **Key rule**: the database is a lookup, not the source of truth. A game with a store directory is built and shown even when it has no `games.json` record, and a record is never rewritten from a partial view.

---

### 2. `scan_games.py`
**The Library Auditor.** Scans target game root directories, identifies engine structures, and enriches game metadata without modifying files.
- **Deep Architecture Detection**:
  - Recursively walks target directories to locate `steam_api64.dll` or `steam_api.dll`.
  - Prefers the 64-bit binary: the walk stops as soon as a 64-bit DLL is found, and falls back to 32-bit only when none exists.
- **Engine Awareness (Unity Detection)**:
  - Scans for directories ending in `*_Data`. When found, flags `is_unity = True`.
- **AppID Resolver**:
  - Parses configuration files inside game installations (`steam_appid.txt`, `steam_api.ini`, `steam_emu.ini`) with regular expressions and only accepts the value when every source agrees.
  - Conflicting values log `[APPID-MISMATCH]` and record the game without an AppID (`status = scanned`).
- **AppID Validation**:
  - Rejects placeholder AppIDs (`480`, Steam's Spacewar test app that ships with SDKs and repacks).
  - Rejects an AppID the Store API reports as unknown (`success: false`).
  - Rejects an AppID whose Steam name shares no word with the folder name.
  - An offline scan (API unreachable) is never rejected on a guess.
  - A key collision with an existing record logs `[APPID-DUPLICATE]` and keeps the first record.
- **Steam Store API Enrichment**:
  - Hits the public Steam Store API (`store.steampowered.com/api/appdetails`) to pull cover banners, genre tags, release dates, and total achievement counts.
- **Safe State Tracking**:
  - If a valid, non-rejected AppID is found, status is set to `active`.
  - Otherwise the entry is stored as `scanned` under a `pending_<sanitized_name>` key so the user can map it manually.

---

### 3. `prepare_games.py`
**The Deployment & Hooking Engine.** Prepares selected games by generating Goldberg emulator configurations and deploying them with atomic backups.
- **Candidate List**: every `games.json` record with an `appid` and no `deployment` record. `status` is not consulted, so a game is offered again after a revert (which removes the record) and never re-offered while a deployment is still on disk.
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
- **Hybrid Option 4 Target Discovery (implemented)**:
  - **Dynamic root**: `resolve_execution_root()` in `game_path_utils.py` steps out of engine/architecture subfolders and unwraps single-game wrapper folders.
  - **Engine fingerprint**: `detect_engine_and_exe_dir()` classifies the game as `unity`, `unreal` or `standard`, picks the main executable and its directory, and reads the executable's PE bitness.
  - **Weighted DLL scoring**: `discover_dll_targets()` scores every `steam_api(64).dll` candidate (in `exe_dir` +50, trusted engine location +40, PE bitness match +35, 64-bit +25, sibling `steam_appid.txt` / `steam_emu.ini` / `.rne` / `.cdx` +20, depth <= 1 +10), keeps the top-scoring candidates plus trusted engine locations, and always includes `exe_dir`. When both architectures exist it defaults to 64-bit and prints `[NOTICE]`.
  - **`steam_interfaces.txt`**: `generate_steam_interfaces_file()` runs `generate_interface/generate_interfaces64.exe` (or the 32-bit tool) against the cleanest original DLL it can find (`api_old/`, `.rne`, `.cdx`, `.bak`, `.org`, `_orig.dll`, `_legit.dll`, or the current non-emulator DLL) and writes the result into `steam_settings/`.
  - **Dual `steam_appid.txt`**: written inside `steam_settings/` and beside the main executable.
  - **Conditional companion DLLs**: `steamclient(64).dll` and `GameOverlayRenderer(64).dll` are deployed only when `steamclient(64).dll` already exists in the target directory. Legacy games that ship `steam.dll` instead of `steam_api*.dll` are handled in `steam_old` mode using `emu_companions/Steam.dll`.
  - **Executable-adjacent `steam_settings/`**: `steam_settings/` is deployed to `exe_dir` only.
- **Unity Dual-Path Routing**:
  - **`steam_settings/`**: Placed in the **Game Root Directory** (alongside `Game.exe` and `<GameName>_Data`), where the game process initializes.
  - **`steam_api(64).dll`**: Deployed into the trusted plugin directory (`<GameName>_Data/Plugins/...`) **and** beside the executable, because `discover_dll_targets()` always includes `exe_dir`. `api_old/` and `api_new/` are created next to each deployed binary.
- **Sequential 4-Step Verification Pipeline (per target directory)**:
  1. `steam_settings`: Checked first. If it already exists and is populated, it is skipped (`[SKIP]`).
  2. `api_old`: Backs up the authentic original Steamworks DLL. If `api_old` already exists, backup is skipped to prevent emulator binaries from overwriting the original file. Automatically migrates legacy `old_api` folders if present.
  3. `steam_api(64).dll`: Verifies file size. If target already matches the emulator binary size, deployment is skipped. Otherwise, copies the emulator DLL.
  4. `api_new`: Stores a deployed copy of the emulator binary inside `api_new/` for exact tracking during rollback.
- **Archive & DB Promotion**:
  - Moves generator artifacts into `_OUTPUT_DONE/<GameName>/`.
  - Writes the `deployment` record, keeping only paths that exist after the run, and sets status to `prepared` as an advisory breadcrumb.

---

### 4. `build.py` & `achievement_store.py`
**The Persistent Achievement Store, Sync Engine & Offline Web Compiler.** Generates standalone achievement showcase pages, persists achievement data across game deletions/resets, and publishes the central library dashboard.
- **Persistent Dual-Path Storage (`achievement_store.py`)**:
  - Stores per-game achievement data inside `LocAchiev_Data/Achievements/<AppID>/` (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`, and `icons/`).
  - Mirrors lightweight achievement data (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`) to `%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/`. Achievement `icons/` are stored **only** in `LocAchiev_Data` and are never synced to `AppData`.
  - Unaffected by `reset.py` or uninstalling/deleting game directories.
- **Most-Comprehensive Bidirectional Sync**:
  - On every `build.py` run, compares `LocAchiev_Data` and `AppData` and merges each game's data to the most comprehensive state (union of all unlocked achievements, richest schema, and highest playtime).
- **Managed Game Definition**:
  - A store directory holding both `metadata.json` and `progress.json` is a managed game. That is the only eligibility rule in the pipeline; no status value is read anywhere.
- **6-Stage Build Execution Flow**:
  1. Loads `template.html` and `games.json`.
  2. Imports achievement data into `LocAchiev_Data/Achievements/<AppID>/` for every AppID that has GSE Saves data or an existing store directory, taking the title from the store's `metadata.json` first and `games.json` second.
  3. Runs bidirectional sync between `LocAchiev_Data/Achievements` and `%APPDATA%\LocAchievs\UserData\Achievements`.
  4. Builds a page for every managed store record: progress and schema come from the store, with a live `steam_settings/achievements.json` only as a schema fallback, and icons from `LocAchiev_Data/Achievements/<AppID>/icons/`.
  5. Caches cover images for managed games that have a `header_image`, and writes `games.json` only when its serialized content changed.
  6. Republishes `index.html` from the pages in `Hall of Fame/`.
- **Zero-Dependency Base64 Encoding**:
  - Reads achievement icons from `LocAchiev_Data/Achievements/<AppID>/icons/` (with fallback to the game's `steam_settings/img/*`) and encodes them directly into Data URIs (`data:image/png;base64,...`).
- **Script-Safe JSON Injection**:
  - Embedded JSON escapes `</` to `<\/` so a Steam description containing `</script>` cannot close the script element.
- **Smart Path Resolver (`find_game_steam_settings`)**:
  - Resolves the location of `steam_settings/achievements.json` whether it lives in the root directory (Unity games), nested binary folders, or falls back to archived configs in `_OUTPUT_DONE` or `_OUTPUT`. The walk-up is capped at 8 levels so it cannot adopt a different game's config.
- **Local Cover Caching**:
  - Automatically downloads and caches game cover headers into `gbe_settings_generator/_OUTPUT_DONE/<Game>/cover/cover.jpg`.
  - Skips downloading if the cover is already cached, and never creates a folder for a record it cannot match.
- **Sketch Layout UI Dashboard (`index.html`)**:
  - Generates the main library view displaying game cover thumbnails, genre pills, unlocked achievement counts (sourced from `LocAchiev_Data`), completion percentages, and CSS-animated gradient progress bars.
  - Titles and AppIDs come from `games.json` when a record exists and from the store's `metadata.json` otherwise, so a page never falls back to a mangled filename.
  - `build.py` only rewrites an existing `index.html`; it never creates one. When the store holds no managed game, the existing dashboard is kept rather than republished from partial data.

---

### 5. `watch.py`
**Background Watcher.** Runs the build pipeline on an interval so newly unlocked achievements appear without manual action.
- `python watch.py` runs continuously (default 900 seconds); `--once` runs a single cycle for Task Scheduler; `--force` disables incremental page skipping.
- One instance at a time through `LocAchiev_Data/watch.pid`; status is published to `LocAchiev_Data/watch_status.json`; cycles are logged to `LocAchiev_Data/logs/watch.log` and rotated at 5 MB.
- `.pause` in the project root skips cycles but keeps the process alive; `.stop` makes the continuous watcher exit cleanly.
- Launchers: `start_watcher_hidden.vbs` (hidden `pythonw.exe`), `stop_watcher.bat` (stops by PID), `run_build.bat` (one cycle for Task Scheduler).

---

### 6. `reset.py`
**The Reversion & Maintenance Center.** Restores game folders to their pristine pre-emulator state and manages testing environments.
- **Interactive Operations**:
  - `[1] Reset Web/Testing Environment`: Empties `Hall of Fame/` and resets `done` games back to `prepared` (a legacy status no current build writes).
  - `[2] Revert Game Folders to Clean State`: Lists deployed games (`#`, `Game Name`, `AppID`, `Status`, `Root Path`) using the same selection syntax as `prepare_games.py`. When a game carries a `deployment` record, exactly those recorded paths are reverted and the record is removed; otherwise it falls back to walking the game tree for `api_new`/`api_old`.
  - `[3] Complete Factory Reset`: Executes Option 2 followed by Option 1.
  - `[4] Delete games.json Only`: Prompts for confirmation (`y/N`) and permanently deletes `games.json` without touching game directories or `Hall of Fame/`.
- **Recorded-Path Reversion**: deletes each deployed binary, restores its `api_old/` backup, removes the `api_new/` and `api_old/` folders, deletes the `steam_appid.txt` files the deployment created, and optionally removes `steam_settings/`.
- **Fallback Bottom-Up Traversal (`os.walk(..., topdown=False)`)**:
  - Traverses game directory trees from leaf folders to the root, compares files against `api_new`, removes deployed emulator binaries, restores originals from `api_old`, and deletes both folders.
- Updates `games.json` status back to `active` and fully supports negative / exclusion selection (`-1 -2`).

---

### 7. `game_path_utils.py`
Shared path, engine and PE helpers used by `scan_games.py`, `prepare_games.py` and `reset.py`: excluded directory / executable patterns, PE bitness reading, dynamic execution-root resolution (including single-game wrapper unwrapping), and engine plus executable detection.

---

### 8. `template.html`
The standalone HTML5/CSS3/JS template for individual game achievement pages.
- Contains placeholders (`/*JSON_DATA_PLACEHOLDER*/`, `/*RAW_DATA_PLACEHOLDER*/`, `/*ICON_MAP_PLACEHOLDER*/`) injected by `build.py`.
- Features client-side search, filtering (All / Unlocked / Locked / Hidden), completion percentage gauges, responsive grid cards, a Web Audio sound layer, CRT overlay and persisted UI preferences.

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
- Required package:
  ```powershell
  pip install rich
  ```
  Everything else (Steam Store API calls, cover downloads, JSON, PE parsing) uses the standard library.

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

Optional: run `python watch.py` (or `start_watcher_hidden.vbs`) to rebuild pages automatically every 15 minutes, or point Windows Task Scheduler at `run_build.bat`.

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
├── games.json                     # Central metadata database & deployment records
├── scan_games.py                  # Library scanner & Steam Store metadata scraper
├── prepare_games.py               # GBE emulator generator & deployment manager
├── build.py                       # Standalone HTML builder & web publisher
├── achievement_store.py           # Persistent dual-path achievement store & sync engine
├── game_path_utils.py             # Shared root / engine / PE helpers
├── watch.py                       # Background watcher & incremental build scheduler
├── reset.py                       # Safe uninstaller & rollback tool
├── run_build.bat                  # One Task Scheduler cycle (.pause aware)
├── start_watcher_hidden.vbs       # Hidden pythonw.exe watcher launcher
├── stop_watcher.bat               # Stops the watcher by PID
├── template.html                  # Achievement page template (Base64 injection)
├── index.html                     # Generated local web dashboard (Sketch UI)
├── LocAchiev_Data/                # Persistent local achievement store (survives reset/uninstall)
│   └── Achievements/              # Per-AppID progress.json, schema.json, metadata.json, playtime.txt, icons/
├── archive/                       # Archived legacy components
│   └── older dlls/                # Previous _DEFAULT/0/ Goldberg DLLs + README.md
├── documentation/                 # Technical software engineering documentation
├── emu_companions/                # Conditional companion & legacy DLLs (steamclient, GameOverlayRenderer, Steam.dll)
├── generate_interface/            # Tools to generate steam_interfaces.txt from original DLLs
├── tests/                         # QA and regression scripts
├── LocAchievs_FakeGame_TestKit/   # Fake game and watcher test harness (see its README)
├── Hall of Fame/                  # Generated standalone single-file game pages (gitignored)
└── gbe_settings_generator/        # Goldberg settings generator subsystem
    ├── generate_emu_config.exe
    ├── _DEFAULT/                  # Regular GBE DLLs & base steam_settings INI templates
    ├── _OUTPUT/                   # Temporary generation staging
    └── _OUTPUT_DONE/              # Archived game configurations & covers
```

`Hall of Fame/` is generated output and is gitignored. A fresh clone rebuilds it from the committed achievement store with `python build.py`.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
