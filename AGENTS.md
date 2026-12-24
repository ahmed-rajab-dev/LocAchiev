# Developer & AI Handover Guide: LocAchievs

> **Internal Onboarding & System Mechanics Reference**  
> *Target Audience:* AI coding agents and human developers maintaining or extending this codebase.

---

## 1. Core Mission & Philosophy

LocAchievs is an automated pipeline that brings full Steam achievement tracking to offline, DRM-free, or backed-up games without requiring a running Steam client or external launchers. It bridges game installations, the Goldberg Steam Emulator (GSE), and a zero-dependency, self-contained local web dashboard.

---

## 2. Mandatory Rules & Behavioral Constraints

Any AI agent interacting with this repository **MUST** adhere strictly to the following rules:

1. **Language Policy: English Only in Code, UI, and Comments**
   - **No Arabic characters or comments** in any script, template, output HTML, or console message.
   - All code, variable names, docstrings, console logs, and UI strings must be written strictly in clean, technical English.

2. **No Emojis Anywhere**
   - Do **NOT** use emojis anywhere in the codebase, terminal logs, CLI prompts, generated HTML, or CSS.
   - Use clean, structured ASCII tags (e.g., `[SUCCESS]`, `[ERROR]`, `[SKIP]`, `[INFO]`, `[EXEC]`, `[DEPLOY]`).

3. **Terminal Logging Standard (Rich CLI)**
   - All Python scripts must use `rich.console.Console` and `rich.panel.Panel` / `rich.table.Table` for clean, professional, visually polished output.
   - **Color Convention:**
     - **Success:** `[bold green][SUCCESS][/bold green]` or `[bold green][OK][/bold green]`
     - **Failure / Error:** `[bold red][ERROR][/bold red]` or `[bold red][FAILED][/bold red]`
     - **Skipped Operations:** `[bold green][SKIP][/bold green]` or `[dim yellow][SKIP][/dim yellow]`
     - **Actions & Prompts:** `[bold cyan]` or `[bold yellow]`
   - Every operation must output **granular, step-by-step progress** detailing exactly which file was inspected, backed up, restored, or removed. This makes debugging effortless for the user.

4. **README Synchronization Protocol**
   - Whenever you (the AI) add new features, refactor existing logic, or modify project behavior:
     - You **MUST explicitly ask the user** whether they want the `README.md` file updated to reflect the latest changes.
     - **Do NOT update `README.md` autonomously without user confirmation.** This rule applies even if Antigravity Turbo mode or autonomous tool execution is enabled.
     - Once the user gives consent, thoroughly inspect `README.md` and update/rephrase the relevant sections with precision.
     - If a major system refactoring or architectural update occurred, you may overhaul large portions of `README.md`, but **only after confirming with the user first**.

5. **Documentation Synchronization Protocol (`documentation/`)**
   - Whenever you (the AI) add new features, refactor algorithms, change architecture, modify data schemas, or alter directory layouts in the application:
     - You **MUST review all relevant files inside `documentation/`** (`README.md`, `01-architecture.md`, `02-data-model.md`, `03-modules-and-apis.md`, `04-frontend-and-templating.md`, `05-testing-and-quality.md`, `06-future-recommendations.md`) and update them alongside your changes so they accurately reflect the implemented state.
     - Verify that newly implemented features are not left marked as "pending" or "planned", and that replaced/refactored logic is updated across every affected document.
     - Keep all `documentation/` updates strictly in clean technical English with zero emojis.

---

## 3. High-Level Architecture & Lifecycle

```
[Installed Game Folders]
         │
         ▼
[scan_games.py] ────────► [games.json] (Status: 'scanned' -> 'active')
                                │
                                ▼
                       [prepare_games.py]
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
       [gbe_settings_generator]       [Game Folder Deployment]
      (_OUTPUT -> _OUTPUT_DONE)       - steam_settings/ (Root/Data parent)
                                      - steam_api(64).dll (Plugins or Root)
                                      - api_old/ (Original DLL backup)
                                      - api_new/ (Deployed emulator copy)
                                      (Status: 'active' -> 'prepared')
                                │
                                ▼
                        [Player Plays Game]
                                │
                                ▼
                   [%APPDATA%\GSE Saves\<AppID>]
                         achievements.json
                                │
                                ▼
                           [build.py]
                    (manual, or watch.py every 15 min
                     with unchanged-page skipping)
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
     [Hall of Fame/<Game>.html]           [index.html]
    (Base64 embedded icons & data)     (Central Sketch UI Dashboard)
    (Store: LocAchiev_Data/Achievements/<AppID>)
                                │
                                ▼
       [reset.py] (Revert & Cleanup Engine -> Back to 'active')
```

---

## 4. File-by-File Breakdown & Internal Mechanics

### `games.json` (Central Database)
The metadata and deployment ledger for the application. It is not the source of truth for what gets built: the achievement store decides that, and `games.json` is a lookup for titles, genres and cover URLs.
- **Key Schema Properties**:
  - `appid` (int/str): Steam AppID.
  - `name` (str): Clean game title.
  - `status` (str): Last known lifecycle stage, advisory only. Nothing reads it to decide what to build, deploy or revert:
    - `scanned`: Discovered by scanner, awaiting manual AppID verification.
    - `active`: Verified AppID and valid filesystem path, ready for preparation.
    - `prepared`: Emulator binaries and configs deployed, awaiting gameplay.
    - `done`: Written by older versions only; current builds do not set it.
  - `deployment` (dict): Written by `prepare_games.py`. Holds `deployed_at`, `game_root`, `exe_dir`, `engine`, `steam_settings`, `binaries` (path + mode per DLL) and `created_files` (e.g. `steam_appid.txt`). `reset.py` reverts these paths directly, and removes the record once reverted.
  - `raw_path` (str): Exact filesystem path to the DLL location (or game root).
  - `steam_api` (str): `"64"` for `steam_api64.dll`, `"86"` for 32-bit `steam_api.dll`.
  - `is_unity` (bool): Engine detection flag triggering Unity dual-path handling.
  - `html_file` (str): Name of the generated achievement file in `Hall of Fame/`.
  - `cover_local` (str): Relative path to the cached local cover in `_OUTPUT_DONE/<Game>/cover/cover.jpg`.
  - `header_image`, `genres`, `release_date`, `total_achievements`: Steam Store API metadata.

---

### `scan_games.py` (Library Discovery)
- **Role**: Discovers installed games in a user-provided root directory (e.g. `F:\1.games`), detects architecture, validates AppIDs, and queries Steam API.
- **Logic**:
  1. Iterates subfolders in the target directory, skipping any folder whose name or `folder_name` is already in `games.json`.
  2. Resolves the effective root with `resolve_execution_root()` (unwraps single-game wrapper folders) and detects Unity engine presence by checking for `*_Data` directories.
  3. Walks the directory tree to find `steam_api64.dll` or `steam_api.dll`, determining architecture (`64` vs `86`). The walk stops once a 64-bit DLL is found, so 64-bit wins when both exist. Sets `raw_path` to the folder containing the DLL.
  4. Scans for configuration files (`steam_appid.txt`, `steam_api.ini`, `steam_emu.ini`) using regex and only accepts the AppID when every detected value agrees; conflicts log `[APPID-MISMATCH]`.
  5. Validates the AppID with `validate_appid()`: placeholder IDs (`480` = Spacewar), AppIDs the Store API reports as unknown, and AppIDs whose Steam name shares no word with the folder name are rejected and recorded without an AppID. An offline scan (API unreachable) is never rejected.
  6. Hits the Steam Store API (`store.steampowered.com/api/appdetails?appids=<AppID>`) to fetch public metadata (genres, cover URL, total achievement count).
  7. Writes new entries to `games.json`. If the AppID is valid, status is `active`; otherwise `scanned` under a `pending_<sanitized_name>` key. A key already claimed by another folder logs `[APPID-DUPLICATE]` and keeps the first record. The run summary reports added, enriched, mismatch, rejected, duplicate, skipped and DLL-not-found counts.

---

### `prepare_games.py` (Deployment & Hooking Engine)
- **Role**: Generates Goldberg Emulator configurations via `gbe_settings_generator` and deploys them to game folders with atomic backups.
- **Critical Mechanics**:
  - **Negative / Inverted Selection**:
    - Users can input numbers e.g. `1 3` (positive selection) or `-1 -2 -6` (select all displayed games *except* #1, #2, and #6).
    - Also supports `all`, `all -2`, or empty `Enter` to skip.
  - **Pre-Cache Skipping**:
    - Before invoking the external generator, it checks if `gbe_settings_generator/_OUTPUT/<AppID>` or `gbe_settings_generator/_OUTPUT_DONE/<SafeGameName>` already exists.
    - If either exists, generator execution is completely skipped, eliminating redundant network scrapes.
  - **Unity Dual-Path Architecture**:
    - *Unity Root Directory*: The folder containing `Game.exe` and `<GameName>_Data`. `steam_settings` **MUST** be deployed here so the executable sees it on startup.
    - *Unity Plugins Directory*: `<GameName>_Data/Plugins/x86_64` (or `Plugins/`). `steam_api(64).dll`, `api_old`, and `api_new` **MUST** be deployed here, and are also placed beside the executable at the game root: `discover_dll_targets()` always includes the main executable directory, and the duplicate copy is intentional (some wrappers load the DLL from the root).
  - **Sequential 4-Step Verification Pipeline**:
    1. `steam_settings`: If target `steam_settings` exists and is non-empty, skip copying (`[SKIP]`). Otherwise copy from generator output.
    2. `api_old` (Backup): If `api_old` already exists, skip (`[SKIP]`) to protect the authentic backup. Otherwise, if current DLL is not the emulator binary size, copy it to `api_old/`.
    3. `steam_api(64).dll` (Deploy): If target DLL matches emulator binary size, skip (`[SKIP]`). Otherwise deploy.
    4. `api_new` (Tracking): If `api_new` already contains a matching binary, skip (`[SKIP]`). Otherwise place a copy inside `api_new/`.
  - **Candidate List**: every record with an `appid` and no `deployment` record. `status` is not consulted, so a reverted game (record removed) is offered again and a deployed game is not offered twice.
  - **Finalize**: Archives generator output to `_OUTPUT_DONE/<SafeGameName>`, writes the `deployment` record (`deployed_at`, `config_source`, `game_root`, `exe_dir`, `engine`, `steam_settings`, `binaries`, `created_files`, filtered to paths that exist after the run), and updates status to `prepared` (advisory).
  - **Hybrid Option 4 (implemented)**: uses `_DEFAULT/0/` `regular` DLLs (`emu-win-release/release/regular/`), generates `steam_interfaces.txt` via `generate_interface/` from the cleanest original DLL, places `steam_appid.txt` both in `steam_settings/` and beside the game executable, deploys `steam_settings/` at `exe_dir` only, conditionally deploys `steamclient(64).dll` / `GameOverlayRenderer(64).dll` (only when `steamclient(64).dll` already exists) and `Steam.dll` (only when `steam.dll` exists, in `steam_old` mode), treats pre-cracked/ColdClient files as legacy backups, and defaults to 64-bit when both architectures exist (`[NOTICE]`). The phase is labelled `[3/4]` in the console output.

---

### `build.py` (Web Publisher & Compiler)
- **Role**: Compiles unlocked achievements into standalone HTML pages and publishes the central dashboard.
- **Critical Mechanics**:
  - **Base64 Asset Inlining**: Reads icons from `LocAchiev_Data/Achievements/<AppID>/icons/` (falling back to the game's `steam_settings/img/*` when the store has none) and encodes them into Base64 Data URIs (`data:image/png;base64,...`). Injects them into `template.html` (`/*ICON_MAP_PLACEHOLDER*/`). Resulting files inside `Hall of Fame/<Game>.html` are 100% self-contained and work completely offline.
  - **Script-Safe JSON**: `_json_for_script()` escapes `</` to `<\/` before embedding, so a Steam description containing `</script>` cannot close the script element.
  - **`find_game_steam_settings(game)` Resolver**:
    - Resolves where `steam_settings/achievements.json` lives:
      1. Directly in `raw_path/steam_settings`.
      2. Traverses parent directories up to game root (crucial for Unity games where `raw_path` points to `Plugins/` but `steam_settings` is in the root), capped at 8 levels and stopped at `1.games` / `games` / `steamapps` / `common`.
      3. Fallback to `gbe_settings_generator/_OUTPUT_DONE/<SafeName>/steam_settings`, then `_OUTPUT/<AppID>/steam_settings`.
  - **GSE Save Ingestion**:
    - Reads `%APPDATA%\Roaming\GSE Saves\<AppID>\achievements.json` into the store; the page itself is built from the store's `progress.json` and `schema.json`.
    - Unlocked achievements are marked with `earned: true` or `earned_time > 0`.
    - Injects stored progress into `/*JSON_DATA_PLACEHOLDER*/` and the stored schema into `/*RAW_DATA_PLACEHOLDER*/`. A missing `schema.json` falls back to the live `steam_settings/achievements.json`, and a game without either is reported and skipped.
  - **Cover Image Caching**:
    - Downloads game cover headers once and stores them in `gbe_settings_generator/_OUTPUT_DONE/<Game>/cover/cover.jpg`.
    - Subsequent builds read directly from disk with zero network requests.
  - **Dashboard (`index.html`)**:
    - Renders the custom Sketch Layout UI displaying game cards, progress bars, genre pills, unlocked counts, and links to `Hall of Fame/<Game>.html`.
    - Writes `html_file` back to `games.json` for compatibility. It no longer sets `status`.
  - **Build Eligibility**: The store decides. A game is built when `LocAchiev_Data/Achievements/<AppID>/` holds both `metadata.json` and `progress.json`; titles and AppIDs come from that `metadata.json` first and `games.json` second. `games.json` status values are never consulted, so a game whose status was never promoted still gets a page.
  - **Incremental Output**: `build_achievements(incremental=True, console_override=...)` fingerprints `template.html`, `progress.json`, `schema.json`, and the icons directory per AppID, skips unchanged pages, and writes `games.json` / `index.html` only when their content actually changed. Fingerprints persist in `LocAchiev_Data/build_state.json`.

---

### `watch.py` (Background Watcher & Scheduler)
- **Role**: Keeps the pipeline running without manual intervention, by default every 15 minutes.
- **Modes**:
  - Continuous loop: `python watch.py` (default `--interval 900`).
  - One cycle: `python watch.py --once` (used by `run_build.bat` and Task Scheduler).
  - Full rebuild: `--force` disables incremental page skipping.
- **Cycle Work**: Calls `build.build_achievements(incremental=True)`, which ingests `%APPDATA%\GSE Saves\<AppID>`, updates `LocAchiev_Data/Achievements/<AppID>/`, syncs the AppData mirror, rebuilds changed `Hall of Fame/<Game>.html` pages, and republishes `index.html` when needed.
- **Operational Controls**:
  - `LocAchiev_Data/watch.pid`: single-instance lock (stale PIDs are detected and replaced).
  - `LocAchiev_Data/watch_status.json`: running state, last outcome, last run time, duration, stats, and next run time.
  - `LocAchiev_Data/logs/watch.log`: timestamped lifecycle and cycle summaries; rotated to `watch.log.1` at 5 MB.
  - `.pause` in the project root skips cycles while keeping the process alive; `.stop` makes the continuous watcher exit cleanly.
- **Launchers**: `start_watcher_hidden.vbs` starts it through `pythonw.exe` with no console window; `stop_watcher.bat` stops it by PID; `run_build.bat` performs one scheduled cycle with a `.pause` guard and appends output to `build.log`.

---

### `reset.py` (Rollback & Uninstaller)
- **Role**: Safely uninstalls emulator binaries, restores games to clean original state, and manages database/testing resets.
- **Logic**:
  - Main menu offers:
    - `[1]` Reset Web/Testing Environment (clears `Hall of Fame/`, resets `done` -> `prepared`).
    - `[2]` Revert Game Folders to Clean State (lists deployed games with `#`, `Game Name`, `AppID`, `Status`, and `Root Path`; uses the same selection syntax as `prepare_games.py`; uninstalls emulator files from selected game installations). A game with a `deployment` record is reverted from those exact paths; a game without one falls back to the bottom-up `api_new`/`api_old` walk below.
    - `[3]` Complete Factory Reset (both 2 and 1).
    - `[4]` Delete `games.json` Only (prompts `y/N` confirmation and permanently deletes `games.json`).
  - Traversal is strictly **bottom-up** using `os.walk(game_root, topdown=False)`:
    - In every folder containing `api_new` and `api_old`:
      1. Reads files in `api_new` and deletes those deployed files from the current directory.
      2. Reads files in `api_old` and restores the original files back to the current directory.
      3. Deletes `api_new` and `api_old` directories.
    - After game selection, prompts user whether to delete or keep `steam_settings`. If user chooses `y`, deletes `steam_settings/`.
    - Resets game status in `games.json` to `active`.
  - Fully supports negative selection syntax (`-1 -2`).

---

## 5. Critical Edge Cases & Common Pitfalls

1. **Unity Game Engine Paths**:
   - *Mistake*: Putting `steam_api64.dll` in the game root, or putting `steam_settings` only in `Plugins/`.
   - *Correction*: Always put `steam_settings` in the Game Root (next to `<Game>_Data` and `Game.exe`). Always put `steam_api(64).dll` inside `<Game>_Data/Plugins/x86_64` (or `Plugins/`); the deployment also places a copy next to the executable, which is intended.

2. **File Locks During Reset**:
   - If a game or modding API (e.g., `StardewModdingAPI.exe`) is running in the background, Windows locks `steam_api64.dll` with `WinError 32 (Access Denied)`.
   - Always catch this gracefully and advise the user to close the game process before attempting rollback.

3. **Backup Overwrite Protection**:
   - Never copy target `steam_api64.dll` to `api_old` if `api_old` already exists or if the file size already matches the Goldberg emulator binary (~18 MB). Doing so overwrites the user's authentic original DLL with the emulator binary.

4. **Negative Selection Input Edge Cases**:
   - When parsing inputs like `-1 -3`: start with a full set of all game indices and discard indices `0` and `2`.
   - When inputs combine positive and negative (e.g. `1 2 3 -2`): positive numbers add to set, negative numbers discard from set.

---

## 6. Directory Structure at a Glance

```
LocAchievs/
├── games.json                     # Primary JSON database
├── scan_games.py                  # Library scanner & AppID/metadata extractor
├── prepare_games.py               # GBE emulator generator & deployment manager
├── build.py                       # Standalone HTML builder & web publisher
├── watch.py                       # Background watcher & incremental build scheduler
├── run_build.bat                  # Single-cycle Task Scheduler entry point (.pause aware)
├── start_watcher_hidden.vbs       # Hidden pythonw launcher for the continuous watcher
├── stop_watcher.bat               # Stops the continuous watcher by PID
├── reset.py                       # Safe uninstaller & rollback tool
├── achievement_store.py           # Persistent dual-path store & sync engine
├── game_path_utils.py             # Shared root / engine / PE helpers
├── template.html                  # Injected HTML achievement template
├── index.html                     # Generated library dashboard (Sketch UI)
├── archive/                       # Archived older binaries (e.g., archive/older dlls/)
├── documentation/                 # Technical engineering documentation
├── emu_companions/                # Conditional companion & legacy DLLs (steamclient, GameOverlayRenderer, Steam.dll)
├── generate_interface/            # generate_interfaces.exe & generate_interfaces64.exe
├── tests/                         # QA and regression scripts
├── LocAchievs_FakeGame_TestKit/   # Fake game and watcher test harness
├── Hall of Fame/                  # Generated single-file game pages (gitignored)
├── AGENTS.md                      # This handover document (tracked)
└── gbe_settings_generator/        # Goldberg settings generator subsystem
    ├── generate_emu_config.exe
    ├── _DEFAULT/                  # Regular GBE DLLs & base steam_settings INI templates
    ├── _OUTPUT/                   # Temporary generator staging
    └── _OUTPUT_DONE/              # Archived game configurations & covers
```
