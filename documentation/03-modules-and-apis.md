# 03. Core Modules & Algorithms

## 0. `game_path_utils.py` — Shared Path, Engine & PE Utilities

Imported by `scan_games.py`, `prepare_games.py`, and `reset.py` so every stage agrees on game boundaries and exclusions:
- **`EXCLUDED_DIR_NAMES` / `EXCLUDED_DIR_PREFIXES` / `is_excluded_dir(dir_path)`:** Excludes backup/tracking folders (`api_old`, `api_new`, `old_api`, `steam_settings`), redistributables/installers (`_Redist`, `_CommonRedist`, `DirectX`, `DotNet`, `vcredist`, `Installer`), repair/mod tools (`Fix Repair`, `ModTools`, `SDK`, `DedicatedServer`, `SMAPI * installer`, `internal/linux`, `internal/macos`), and large asset directories (`StreamingAssets`, `Content`, `res`, `Assets`, `Managed`).
- **`EXCLUDED_EXE_PATTERNS` / `is_excluded_exe(exe_name)`:** Filters out uninstallers, crash handlers (`UnityCrashHandler*.exe`, `createdump.exe`), and setup utilities (`dxwebsetup.exe`, `QuickSFV.EXE`, `vcredist*.exe`).
- **`read_pe_bitness(file_path) -> "64" | "86" | None`:** Parses the PE COFF `Machine` header (`0x8664` vs `0x014C`) directly in pure Python.
- **`resolve_execution_root(raw_path) -> Path`:** Walks upward from `raw_path` without hardcoded category folder lists. Steps out of known engine/architecture subdirectories (`x64`, `win32`, `bin`, `binaries`, `engine`, `plugins`, `*_Data`, `steamv*`) and stops when the parent directory contains at least one sibling game folder (`_looks_like_game_folder`), then unwraps single-game wrapper folders (up to 2 levels).
- **`detect_engine_and_exe_dir(game_root, game_name)`:** Classifies engine (`unity`, `unreal`, or `standard`), selects the main executable and `exe_dir`, and reads `exe_bitness`.

---

## 1. `scan_games.py` — Library Auditor & Metadata Enricher

### Key Functions
- `fetch_steam_metadata(appid) -> dict`: Queries `https://store.steampowered.com/api/appdetails?appids={appid}` with a 5-second timeout. Extracts `steam_name`, `header_image`, `total_achievements`, `genres`, `release_date`, and `short_description`.
- `scan_games_directory(games_path_input=None) -> bool`: Main entry point. Accepts a path via function argument, `sys.argv[1]`, or interactive `console.input()`.

### Core Algorithms
1. **Deduplication:** Builds `existing_names` from both `name` and `folder_name` (lowercased) of existing `games.json` entries and skips already-indexed folders.
2. **Wrapper Unwrapping & Unity Detection:** Calls `resolve_execution_root(folder_path)` and walks non-excluded directories (`is_excluded_dir`) for `*_Data`. Sets `is_unity = True` if found.
3. **Architecture-Prioritized DLL Discovery:**
   - Walks `effective_root` with `os.walk`, skipping `is_excluded_dir`.
   - Tracks `found_64` (`steam_api64.dll`) and `found_86` (`steam_api.dll`).
   - Breaks immediately if `found_64` is discovered; otherwise falls back to `found_86` after completing the walk. This guarantees 64-bit priority when both binaries exist.
4. **Multi-Source AppID Resolution & Conflict Detection:**
   - Walks `effective_root` (skipping `is_excluded_dir`) to locate `steam_appid.txt`, `steam_api.ini`, and `steam_emu.ini`.
   - Parses `steam_appid.txt` with `r"(\d+)"` and `.ini` files with `r"^\s*AppId\s*=\s*0*(\d+)\s*$"`.
   - Collects all non-null extracted values into `detected_values`.
   - **Consensus Check:** Only if `len(set(detected_values)) == 1` is `final_app_id` confirmed (`status = "active"`). If multiple conflicting IDs exist, logs `[APPID-MISMATCH]` and leaves `final_app_id = None` (`status = "scanned"`).

---

## 2. `prepare_games.py` — Hybrid Deployment & Hooking Engine

### Key Functions
- `discover_dll_targets(game_root, engine_type, exe_dir, exe_bitness)`: Scans non-excluded directories for `steam_api64.dll`, `steam_api.dll`, and legacy `steam.dll`, scores candidates, defaults to 64-bit with a `[NOTICE]` when both 64-bit and 32-bit exist, keeps trusted engine locations, and always includes `exe_dir`.
- `find_authentic_dll_for_interfaces(target_dirs, dll_file_name, known_emu_sizes)`: Locates the cleanest original DLL (`api_old/`, `.rne`, `.cdx`, `.bak`, `.org`, `_orig.dll`, `_legit.dll`, or current non-emulator DLL).
- `generate_steam_interfaces_file(gen_iface_dir, steam_settings_dir, original_dll, bitness)`: Invokes `generate_interface/generate_interfaces64.exe` (or `generate_interfaces.exe`) to write `steam_settings/steam_interfaces.txt`.
- `deploy_binary_with_backup(src_bin_path, target_dir, target_filename, known_emu_sizes)`: Atomically backs up to `api_old/` (migrating legacy `old_api/`), deploys the replacement, and records a copy in `api_new/`.
- `collect_known_emu_sizes(...)`: Collects binary sizes from `_DEFAULT/0/`, `emu_companions/`, and `archive/older dlls/` to prevent emulator binaries from overwriting `api_old/` backups.
- `prepare_and_deploy_games() -> bool`: Main orchestrator.

### Core Algorithms (Hybrid Option 4)
1. **Interactive Selection Parser (Positive / Negative / Hybrid):**
   - Filters `games.json` for `status == "active"` and truthy `appid`, with an optional Unity inclusion prompt (`y/N`, default exclude).
   - Supports `all`, positive integers (`1 3`), negative exclusions (`-1 -2`), or empty `Enter` to skip new generation and audit pending `_OUTPUT/` folders.
2. **Pre-Cache Skip:**
   - Skips invoking `generate_emu_config` if `gbe_settings_generator/_OUTPUT/<AppID>` or `gbe_settings_generator/_OUTPUT_DONE/<safe_game_name>` already exists.
3. **Dynamic Root, Engine & Target Resolution:**
   - Calls `resolve_execution_root(target_game_dir)` and `detect_engine_and_exe_dir(game_root, game_name)` from `game_path_utils.py`.
   - Scores DLL candidates without relying on `raw_path` bonuses (`+50` in `exe_dir`, `+40` in trusted engine subdir, `+35` PE bitness match, `+25` 64-bit binary, `+20` sibling `steam_appid.txt`/`steam_emu.ini`/`.rne`/`.cdx`, `+10` shallow depth <= 1).
   - Retains top-scoring candidates and trusted engine plugin/binary locations, and always appends `exe_dir`.
   - Falls back to `steam_old` mode (`emu_companions/Steam.dll`) when no `steam_api*.dll` exists and `steam.dll` is present.
4. **Idempotent Deployment Pipeline:**
   - **Step 1 (`steam_settings` + `steam_appid.txt` + `steam_interfaces.txt`):** Copies `steam_settings/` into `exe_dir` only (if non-empty, skips); ensures `steam_appid.txt` exists in both `exe_dir/steam_settings/` and `exe_dir/`; generates `steam_interfaces.txt` into `exe_dir/steam_settings/`.
   - **Steps 2–4 (Per-Target Binary Deployment):** For each `(dll_target_dir, mode)` in `target_dirs`, backs up to `api_old/`, deploys the `regular` `steam_api(64).dll` (or `Steam.dll` in `steam_old` mode), and tracks in `api_new/`. If `steamclient(64).dll` already exists in `dll_target_dir`, also backs up and deploys `steamclient(64).dll` and `GameOverlayRenderer(64).dll` from `emu_companions/`.
5. **Archive & Promotion:** Moves `_OUTPUT/<AppID>` to `_OUTPUT_DONE/<safe_game_name>` and sets `game["status"] = "prepared"`.

---

## 3. `build.py` & `achievement_store.py` — Persistent Store, Sync & Offline Web Compiler

### Key Functions (`achievement_store.py`)
- `get_store_paths(base_dir) -> tuple[Path, Path]`: Returns `(LocAchiev_Data/Achievements, %APPDATA%\LocAchievs\UserData\Achievements)`.
- `merge_progress_dicts(dict_a, dict_b) -> dict`: Merges two GSE achievement progress dictionaries by taking the union of all unlocked achievements (preserving earliest valid `earned_time`) and highest tracked progress.
- `save_game_achievements(...) -> tuple[bool, str]`: Stores or updates `<store_root>/<app_id>/` (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`, `icons/`), merging with any existing stored progress so unlocked achievements are never lost.
- `sync_achievement_stores(local_root, appdata_root) -> dict`: Compares all `<app_id>` directories across `LocAchiev_Data/Achievements` and `%APPDATA%\LocAchievs\UserData\Achievements` and bidirectionally syncs `progress.json`, `schema.json`, `metadata.json`, and `playtime.txt` based on the most comprehensive data (excluding `icons/`, which remain strictly local in `LocAchiev_Data`).
- `load_game_from_store(local_root, app_id)` & `get_store_achievement_stats(local_root, app_id, default_total=0)`: Reads stored achievement data and stats from `LocAchiev_Data/Achievements` for HTML compilation and dashboard rendering.

### Key Functions (`build.py`)
- `download_cover_image(image_url, dest_file) -> bool`: Downloads cover banner with an 8-second timeout if not already on disk.
- `get_or_create_game_done_folder(output_done_dir, game) -> Path`: Resolves or creates the game's folder in `_OUTPUT_DONE/`.
- `ensure_game_cover_in_output_done(output_done_dir, game) -> tuple[str | None, bool]`: Returns `(relative_cover_path, was_downloaded)`. Checks `cover.jpg` or any `.jpg`/`.png` in `cover/` before downloading.
- `find_game_steam_settings(game) -> tuple[Path | None, Path | None]`: Resolves `(achievements_json_path, img_dir_path)` by walking upward from `raw_path` (essential for Unity games where `raw_path` is in `Plugins/` while `steam_settings` is in the root), with fallbacks to `_OUTPUT_DONE/<safe_name>/steam_settings` and `_OUTPUT/<app_id>/steam_settings`.
- `get_game_achievement_stats(gse_base_path, app_id, default_total=0) -> tuple[int, int, int]`: Fallback reader for `%APPDATA%\GSE Saves\<AppID>\achievements.json` when a game is not yet in `LocAchiev_Data`.
- `_file_signature(path)` / `_directory_signature(path)`: Produce compact fingerprints (size + nanosecond mtime; icon file count + total bytes + newest mtime) used for incremental page skipping.
- `_load_build_state(state_file)` / `_save_build_state(state_file, state)`: Read and persist `LocAchiev_Data/build_state.json`.
- `build_achievements(incremental=False, console_override=None) -> dict | None`: Main build orchestrator. Returns cycle statistics for the watcher, or `None` when a critical prerequisite is missing.

### Build Execution Flow
1. Filters `games.json` for `status in ("prepared", "done")` and valid `appid`.
2. For each eligible (`prepared` or `done`) game, updates existing stored data or stores new achievement data from `%APPDATA%\GSE Saves\<AppID>` and `steam_settings/` into `LocAchiev_Data/Achievements/<AppID>/`.
3. Runs `sync_achievement_stores(local_store_root, appdata_store_root)` to bidirectionally sync `LocAchiev_Data/Achievements` and `%APPDATA%\LocAchievs\UserData\Achievements` based on the most comprehensive data.
4. For each eligible (`prepared` or `done`) game, loads `progress.json`, `schema.json`, and `icons/` from `LocAchiev_Data/Achievements/<AppID>/`, Base64-encodes every icon into `data:image/<ext>;base64,...`, replaces `/*JSON_DATA_PLACEHOLDER*/{}`, `/*RAW_DATA_PLACEHOLDER*/[]`, and `/*ICON_MAP_PLACEHOLDER*/{}` in `template.html`, and writes `Hall of Fame/<safe_name>.html`. With `incremental=True`, a page whose template/progress/schema/icons fingerprints match `build_state.json` and whose output file already exists is skipped.
5. Promotes `game["status"] = "done"` and sets `game["html_file"]`.
6. Caches cover images for all `"done"` games and writes `games.json` only when the serialized data changed.
7. If `index.html` exists in `BASE_DIR`, regenerates `index.html` with the Sketch Layout UI cards for all `.html` files in `Hall of Fame/`, sourcing progress stats from `LocAchiev_Data/Achievements`, and writes it only when the rendered HTML changed.

Scheduled automation invokes `run_build.bat` from the project root. The wrapper runs one `watch.py --once` cycle, appends standard output and standard error to `build.log`, and skips the cycle when a `.pause` file exists in the project root. See section 4 for the watcher itself.

---

## 4. `watch.py` — Background Watcher & Scheduler

### Key Functions
- `run_cycle(logger, incremental) -> bool`: Executes one `build_achievements()` cycle, records duration and statistics, logs a single summary line, and returns success/failure.
- `acquire_lock()` / `release_lock()`: Enforce a single watcher or scheduled cycle through `LocAchiev_Data/watch.pid`; stale PID files are ignored by checking process liveness with `OpenProcess` on Windows.
- `read_status()` / `write_status(updates)`: Atomically maintain `LocAchiev_Data/watch_status.json` (`running`, `pid`, `paused`, `last_outcome`, `last_run_at`, `last_duration_seconds`, `last_stats`, `next_run_at`).
- `rotate_log(log_file)`: Rotates the watcher log to `.1` once it exceeds 5 MB.
- `main()`: CLI entry point with `--interval SECONDS` (default `900`), `--once`, `--force`, `--quiet`, and `--log-file PATH`.

### Runtime Semantics
1. Continuously repeats `run_cycle()` every `--interval` seconds, or executes exactly one cycle when `--once` is set (Task Scheduler mode).
2. Honors `.pause` in the project root by staying alive and skipping cycles; honors `.stop` by exiting cleanly and deleting the flag.
3. Writes timestamped lifecycle and summary lines to `LocAchiev_Data/logs/watch.log`. When `pythonw.exe` is used (no stdout), full build output is redirected into the log; when a terminal is attached, full build output stays in the terminal and the log keeps summaries.
4. Catches per-cycle exceptions so a transient file lock or unreadable save does not kill the watcher.

---

## 5. `reset.py` — Rollback & Maintenance Center

### Key Functions
- `find_game_root_directory(raw_path_str) -> Path | None`: Delegates to `game_path_utils.resolve_execution_root(path)` when `path.exists()`, dynamically locating the game's top-level installation directory without hardcoded category folder names.
- `reset_web_testing_environment(games_json_file, hof_dir)`: **Option 1** — Empties `Hall of Fame/` and reverts all `"done"` entries in `games.json` to `"prepared"`.
- `revert_game_modifications(games_json_file) -> bool`: **Option 2** — Lists `"prepared"` and `"done"` games, reverts selected game installations, and resets their statuses to `"active"`.
- `delete_games_json(games_json_file) -> bool`: **Option 4** — Prompts for `y/N` confirmation and permanently deletes `games.json` only.
- `main_menu()`: Interactive menu offering Option `1`, Option `2`, Option `3` (Factory Reset: Option 2 followed by Option 1), Option `4` (Delete `games.json` Only), or `0` (Exit).

### Bottom-Up Reversion Algorithm (`revert_game_modifications`)
1. Filters `games.json` for entries with `status in ["prepared", "done"]` and displays a selection table (`#`, `Game Name`, `AppID`, `Status`, `Root Path`) using the same positive/negative selection parser as `prepare_games.py`.
2. After valid game selection, prompts whether to delete `steam_settings` (`y/N`, default preserve).
3. Walks `game_root` using `os.walk(game_root, topdown=False)` (leaf-to-root):
   - If `api_new/` exists: deletes each matching filename in `curr_dir`.
   - If `api_old/` exists: restores each original file to `curr_dir` via `shutil.copy2`.
   - Deletes `api_new/` and `api_old/` via `shutil.rmtree`.
   - If `clean_steam_settings` is `True`: deletes `curr_dir / "steam_settings"`.
4. Sets `game["status"] = "active"` and writes `games.json`.
