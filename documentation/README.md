# LocAchievs Software Engineering Documentation

Welcome to the technical software engineering documentation for **LocAchievs**, an automated local Steam achievement tracking, Goldberg Steam Emulator (GSE) deployment, and standalone offline web dashboard pipeline.

## Documentation Index

| Document | Scope |
| :--- | :--- |
| [01-architecture.md](./01-architecture.md) | System architecture, pipeline stages, the advisory status field, external dependencies, and deployment topology |
| [02-data-model.md](./02-data-model.md) | `games.json` schema including the deployment record, achievement store layout, external achievement JSON formats, and watcher runtime files |
| [03-modules-and-apis.md](./03-modules-and-apis.md) | Deep-dive into `game_path_utils.py`, `scan_games.py`, `prepare_games.py`, `build.py`, `achievement_store.py`, `watch.py`, and `reset.py` algorithms and functions |
| [04-frontend-and-templating.md](./04-frontend-and-templating.md) | `template.html` standalone compiler injection, client-side JS architecture, and `index.html` dashboard generation |
| [05-testing-and-quality.md](./05-testing-and-quality.md) | QA test suite, regression scripts, coding conventions, and known edge cases / caveats |
| [06-future-recommendations.md](./06-future-recommendations.md) | Prioritized backlog of future enhancements and the items still open from the issue #3 audit |
| [06-gbe-references-and-compatibility.md](./06-gbe-references-and-compatibility.md) | GBE-fork references, stability notes, and game-specific compatibility threads |

## Technology Stack

- **Runtime & CLI:** Python 3.10+ (Windows 10/11 target)
- **CLI UI & Logging:** `rich` (`Console`, `Panel`, `Table`), the only third-party Python dependency
- **HTTP Client:** Standard library `urllib.request` (Steam Store API & cover image fetching)
- **Binary Inspection:** Standard library `struct` (PE COFF `Machine` header parsing in `game_path_utils.read_pe_bitness`)
- **External Toolchain:**
  - Goldberg Settings Generator (`gbe_settings_generator/generate_emu_config.exe` / `.bat` / `.cmd`)
  - Goldberg Emulator `regular` binaries (`gbe_settings_generator/_DEFAULT/0/`, sourced from `emu-win-release/release/regular/`; previous DLLs archived in `archive/older dlls/`)
  - Interface Generator (`generate_interface/generate_interfaces.exe` and `generate_interfaces64.exe`)
- **Frontend Output:** Zero-dependency HTML5 / CSS3 / Vanilla ES6+ JavaScript with Base64-inlined achievement icons
- **QA & Verification:** Python QA scripts + `node --check` + headless Microsoft Edge (`msedge.exe --headless=new --dump-dom`)

## Core Pipeline at a Glance

1. **Discovery (`scan_games.py` + `game_path_utils.py`):** Walks a target games directory, unwraps single-game wrapper folders, recursively detects `steam_api64.dll` / `steam_api.dll` and Unity `*_Data` structures (skipping redistributable/installer folders), extracts AppIDs from local configs, validates them against the Steam Store API (rejecting placeholder IDs and name mismatches), enriches metadata, and persists records to `games.json`.
2. **Deployment (`prepare_games.py` + `game_path_utils.py`):** Offers every record that has an AppID and no deployment record (status is not consulted), invokes `gbe_settings_generator` (with pre-cache skip), and runs the Hybrid Option 4 pipeline: dynamically resolves the execution root, fingerprints the engine, matches PE bitness, scores DLL targets (defaulting to 64-bit with `[NOTICE]`, always including `exe_dir`), deploys `steam_settings/` at `exe_dir`, writes dual `steam_appid.txt`, generates `steam_interfaces.txt` via `generate_interface/`, and atomically deploys `regular` DLLs plus conditional `emu_companions/` binaries with `api_old/`/`api_new/` tracking. The run writes a `deployment` record naming every path it touched.
3. **Runtime (Game + GSE):** When the user plays the game, the emulated Steamworks DLL writes unlocked achievement state to `%APPDATA%\GSE Saves\<AppID>\achievements.json`.
4. **Compilation & Persistent Sync (`build.py` + `achievement_store.py`):** Updates the store (`progress.json`, `schema.json`, `icons/`, `metadata.json`, `playtime.txt`) for every AppID with save data or an existing store directory, bidirectionally syncs it with `%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/` using the most comprehensive state, builds a page for every managed store directory (a directory holding `metadata.json` and `progress.json`), caches covers, and republishes `index.html`.
5. **Background Automation (`watch.py` + `run_build.bat`):** Runs the compilation pipeline every 15 minutes by default, either as a resident process (with `--once` support for Task Scheduler), while skipping unchanged pages through `LocAchiev_Data/build_state.json`, honoring `.pause` / `.stop`, and logging to `LocAchiev_Data/logs/watch.log`.
6. **Reversion (`reset.py` + `game_path_utils.py`):** Reverts a game from its recorded `deployment` paths (delete deployed binaries, restore `api_old/`, remove created files, optionally delete `steam_settings/`), falls back to a bottom-up `os.walk(..., topdown=False)` sweep for games deployed by older versions, and resets the record to `active`.
