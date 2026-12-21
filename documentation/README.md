# LocAchievs Software Engineering Documentation

Welcome to the technical software engineering documentation for **LocAchievs** — an automated local Steam achievement tracking, Goldberg Steam Emulator (GSE) deployment, and standalone offline web dashboard pipeline.

## Documentation Index

| Document | Scope |
| :--- | :--- |
| [01-architecture.md](./01-architecture.md) | System architecture, pipeline stages, state machine, external dependencies, and deployment topology |
| [02-data-model.md](./02-data-model.md) | `games.json` central database schema, key conventions, and external achievement JSON formats |
| [03-modules-and-apis.md](./03-modules-and-apis.md) | Deep-dive into `game_path_utils.py`, `scan_games.py`, `prepare_games.py`, `build.py`, `achievement_store.py`, `watch.py`, and `reset.py` algorithms and functions |
| [04-frontend-and-templating.md](./04-frontend-and-templating.md) | `template.html` standalone compiler injection, client-side JS architecture, and `index.html` dashboard generation |
| [05-testing-and-quality.md](./05-testing-and-quality.md) | QA test suite, automated syntax/DOM checks, coding conventions, and known edge cases / caveats |
| [06-future-recommendations.md](./06-future-recommendations.md) | Prioritized backlog of future enhancements (launcher deprioritization, shared root resolver, non-standard layouts) |

## Technology Stack

- **Runtime & CLI:** Python 3.10+ (Windows 10/11 target)
- **CLI UI & Logging:** `rich` (`Console`, `Panel`, `Table`)
- **HTTP Client:** Standard library `urllib.request` (Steam Store API & cover image fetching)
- **External Toolchain:**
  - Goldberg Settings Generator (`gbe_settings_generator/generate_emu_config.exe` / `.bat` / `.cmd`)
  - Goldberg Emulator `regular` binaries (`gbe_settings_generator/_DEFAULT/0/`, sourced from `emu-win-release/release/regular/`; previous DLLs archived in `archive/older dlls/`)
  - Interface Generator (`generate_interface/generate_interfaces.exe` and `generate_interfaces64.exe`)
- **Frontend Output:** Zero-dependency HTML5 / CSS3 / Vanilla ES6+ JavaScript with Base64-inlined achievement icons
- **QA & Verification:** Python QA scripts + `node --check` + headless Microsoft Edge (`msedge.exe --headless=new --dump-dom`)

## Core Pipeline at a Glance

1. **Discovery (`scan_games.py` + `game_path_utils.py`):** Walks a target games directory, unwraps single-game wrapper folders, recursively detects `steam_api64.dll` / `steam_api.dll` and Unity `*_Data` structures (skipping redistributable/installer folders), extracts AppIDs from local configs, enriches metadata via Steam Store API, and persists records to `games.json`.
2. **Deployment (`prepare_games.py` + `game_path_utils.py`):** Invokes `gbe_settings_generator` (with pre-cache skip) and runs the Hybrid Option 4 pipeline: dynamically resolves execution root, fingerprints the engine, matches PE bitness, scores DLL targets (defaulting to 64-bit with `[NOTICE]`, always including `exe_dir`), deploys `steam_settings/` at `exe_dir`, writes dual `steam_appid.txt`, generates `steam_interfaces.txt` via `generate_interface/`, and atomically deploys `regular` DLLs plus conditional `emu_companions/` binaries with `api_old/`/`api_new/` tracking.
3. **Runtime (Game + GSE):** When the user plays the game, the emulated Steamworks DLL writes unlocked achievement state to `%APPDATA%\GSE Saves\<AppID>\achievements.json`.
4. **Compilation & Persistent Sync (`build.py` + `achievement_store.py`):** Updates/stores achievement data (`progress.json`, `schema.json`, `icons/`, `metadata.json`, `playtime.txt`) for `prepared` and `done` games in `LocAchiev_Data/Achievements/<AppID>/`, bidirectionally syncs with `%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/` based on the most comprehensive state, imports stored data to compile self-contained `Hall of Fame/<Game>.html` pages, caches covers, and publishes zero-emoji `index.html`.
5. **Background Automation (`watch.py` + `run_build.bat`):** Runs the compilation pipeline every 15 minutes by default, either as a resident process (with `--once` support for Task Scheduler), while skipping unchanged pages through `LocAchiev_Data/build_state.json`, honoring `.pause` / `.stop`, and logging to `LocAchiev_Data/logs/watch.log`.
6. **Reversion (`reset.py` + `game_path_utils.py`):** Resolves the game root dynamically via `resolve_execution_root()`, performs bottom-up directory traversal (`os.walk(..., topdown=False)`) to remove `api_new`-tracked emulator DLLs, restore original DLLs from `api_old`, purge backup directories, optionally delete `steam_settings`, and reset database states.
