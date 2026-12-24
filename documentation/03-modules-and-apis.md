# 03. Core Modules & Algorithms

## 0. `game_path_utils.py`: Shared Path, Engine & PE Utilities

Imported by `scan_games.py`, `prepare_games.py` and `reset.py` so every stage agrees on game boundaries and exclusions:
- **`EXCLUDED_DIR_NAMES` / `EXCLUDED_DIR_PREFIXES` / `is_excluded_dir(dir_path)`:** Excludes backup/tracking folders (`api_old`, `api_new`, `old_api`, `steam_settings`), redistributables and installers (`_redist`, `_commonredist`, `redist`, `directx`, `dotnet`, `vcredist`, `prerequisites`, `support`, `__installer`, `installer`, `installers`, `md5`), repair/mod/server tools (`fix repair`, `modtools`, `sdk`, `bonus content`, `_bonus content`, `dedicatedserver`, `server`, `x360ce`-style helpers via the exe list), engine asset directories (`streamingassets`, `content`, `res`, `assets`, `managed`, `monobleedingedge`, `resources`), and any path segment pair `internal/linux` or `internal/macos`. Prefixes (`smapi `) cover SMAPI installer folders.
- **`EXCLUDED_EXE_PATTERNS` / `is_excluded_exe(exe_name)`:** Filters out uninstallers (`unins*.exe`, `unwise.exe`), crash handlers (`UnityCrashHandler*.exe`, `createdump.exe`), setup utilities (`dxwebsetup.exe`, `dotnet*.exe`, `vcredist*.exe`, `vc_redist*.exe`, `setup*.exe`, `regsetup.exe`, `setupreg.exe`), and known helper executables (`modtools.exe`, `storyteller.exe`, `terrariaserver.exe`, `x360ce*.exe`, `quicksfv.exe`).
- **`read_pe_bitness(file_path) -> "64" | "86" | None`:** Reads the DOS header (`MZ`), follows `e_lfanew`, checks the `PE\0\0` signature, and maps the COFF `Machine` value (`0x8664` -> `"64"`, `0x014C` -> `"86"`). Pure standard library (`struct`).
- **`_has_direct_game_markers(directory)` / `_looks_like_game_folder(directory)`:** A directory looks like a game when it directly holds an executable (excluding installers), `unityplayer.dll`, `steam_api.dll`, `steam_api64.dll`, `steam.dll`, a `*_Data` directory, `engine` or `binaries`; the second helper also checks one level of subdirectories.
- **`resolve_execution_root(raw_path) -> Path`:** Walks upward from `raw_path`. It steps out of architecture/engine subdirectories (`win32`, `win64`, `x64`, `x86`, `bin`, `binaries`, `engine`, `plugins`, `thirdparty`, `steamworks`, `*_Data`, `steamv*`), then stops as soon as the parent directory contains at least one sibling folder that looks like a game (i.e. the current folder is one game among many). Finally it unwraps single-game wrapper folders, up to two levels, using `_looks_like_game_folder()`. Nothing here depends on hardcoded category folder names.
- **`detect_engine_and_exe_dir(game_root, game_name) -> (engine_type, exe_dir, main_exe, exe_bitness)`:** Classifies the game as `unity` (a `*_Data` directory or `unityplayer.dll` was found), `unreal` (a `-win64-shipping.exe` / `-win32-shipping.exe` binary, or an `Engine` directory at the root), or `standard`. The main executable is chosen by rank: inside the preferred engine directory, then shipping binaries, then token overlap with the game name, then shallower depth, then larger file size. `exe_dir` is the preferred engine directory when one exists, otherwise the executable's folder, otherwise the game root.

---

## 1. `scan_games.py`: Library Auditor & Metadata Enricher

### Key Functions
- `fetch_steam_metadata(appid) -> dict`: Queries `https://store.steampowered.com/api/appdetails?appids={appid}` with a 5-second timeout and a browser `User-Agent`. Returns `{"api_status": "ok", steam_name, header_image, total_achievements, genres, release_date, short_description}` on success, `{"api_status": "not_found"}` when the API answers `success: false`, and `{}` when the request itself failed.
- `_name_tokens(value) -> set[str]`: Lowercase word tokens of 3+ characters.
- `validate_appid(app_id, folder_name, steam_meta) -> str | None`: Returns a rejection reason, or `None` when the AppID may be trusted. Rejects `PLACEHOLDER_APPIDS` (`480`, Steam's Spacewar test app), an AppID the API reports as `not_found`, and an AppID whose Steam name shares no word with the folder name (only compared when both sides have a token of 3+ characters, so short folder names are not penalised). An empty `steam_meta` (offline) never rejects.
- `scan_games_directory(games_path_input=None) -> bool`: Main entry point. Accepts a path via function argument, `sys.argv[1]`, or interactive `console.input()`.

### Core Algorithms
1. **Deduplication:** Builds `existing_names` from both `name` and `folder_name` (lowercased) of existing `games.json` entries and skips already-indexed folders.
2. **Wrapper Unwrapping & Unity Detection:** Calls `resolve_execution_root(folder_path)` and walks non-excluded directories (`is_excluded_dir`) for `*_Data`. Sets `is_unity = True` if found.
3. **Architecture-Prioritized DLL Discovery:**
   - Walks `effective_root` with `os.walk`, skipping `is_excluded_dir`.
   - Records the first `steam_api64.dll` and the first `steam_api.dll`, and stops walking once the 64-bit binary is found. This guarantees 64-bit priority when both binaries exist.
4. **Multi-Source AppID Resolution & Conflict Detection:**
   - Walks `effective_root` (skipping `is_excluded_dir`) to locate `steam_appid.txt`, `steam_api.ini` and `steam_emu.ini`.
   - Parses `steam_appid.txt` with `r"(\d+)"` and `.ini` files with `r"^\s*AppId\s*=\s*0*(\d+)\s*$"`.
   - Collects every non-null value into `detected_values`. Only when exactly one unique value exists is `final_app_id` set; otherwise `[APPID-MISMATCH]` is logged and the game is recorded without an AppID.
5. **AppID Validation:** `validate_appid()` runs before the record is written. A rejection logs `[APPID-REJECTED]`, clears the AppID and metadata, and stores the folder as `scanned`.
6. **Key Collision Guard:** If the computed key already exists with a different `raw_path`, the scan logs `[APPID-DUPLICATE]`, keeps the first record and skips the folder, so a second game can no longer silently overwrite the first.
7. **Persisted Record:** `name` (Steam name or folder name), `folder_name`, `appid`, `status` (`active` when an AppID survived, otherwise `scanned`), `raw_path` (DLL folder), `steam_api`, `is_unity`, `html_file`, `header_image`, `total_achievements`, `genres`, `release_date`. The database is written only when at least one record was added or the file did not exist.
8. **Summary Counters:** total directories scanned, new games added, games enriched via the Steam API, AppID mismatches, AppIDs rejected, AppID duplicates, skipped (already present), skipped (no DLL).

---

## 2. `prepare_games.py`: Hybrid Deployment & Hooking Engine

### Key Functions
- `discover_dll_targets(game_root, engine_type, exe_dir, exe_bitness) -> ([(target_dir, mode)], chosen_bitness)`: Scans non-excluded directories for `steam_api64.dll`, `steam_api.dll` and legacy `steam.dll`. When only `steam.dll` exists it returns `steam_old` targets (plus `exe_dir`) and bitness `"86"`. Otherwise it picks the architecture (64-bit wins when both exist, with a `[NOTICE]`), scores candidates (`+50` in `exe_dir`, `+40` in a trusted engine location, `+35` PE bitness match, `+25` 64-bit, `+20` sibling `steam_appid.txt` / `steam_emu.ini` / `.rne` / `.cdx`, `+10` depth <= 1), keeps every candidate within 10 points of the top score plus all trusted engine locations, and always appends `exe_dir`.
- `_is_trusted_engine_dll_dir(dll_dir, game_root, engine_type)`: `plugins` for Unity, `binaries` for Unreal, `bin/x64` / `bin/win64` / `x64` / `win64` / `bin` for standard layouts.
- `find_authentic_dll_for_interfaces(target_dirs, dll_file_name, known_emu_sizes)`: Locates the cleanest original DLL: `api_old/<dll>` first, then crack backups (`<stem>.rne`, `<stem>.cdx`, `<dll>.bak`, `<stem>.bak`, `<dll>.org`, `<stem>.org`, `<stem>_orig.dll`, `<stem>_legit.dll`), then the current DLL when its size is not a known emulator size.
- `generate_steam_interfaces_file(gen_iface_dir, steam_settings_dir, original_dll, bitness)`: Skips when a non-empty `steam_interfaces.txt` already exists or no original DLL was found; otherwise runs `generate_interfaces64.exe` (or `generate_interfaces.exe`) with the `steam_settings/` folder as the working directory and reports whether the file appeared.
- `deploy_binary_with_backup(src_bin_path, target_dir, target_filename, known_emu_sizes, backup_only_if_exists=True)`: The per-file primitive.
  1. Backup: skip when `api_old/<file>` exists; migrate a legacy `old_api/<file>` when present; otherwise copy the current file into `api_old/` unless its size already matches the source or any known emulator binary (that guard is what stops an emulator DLL from being "backed up" over the authentic original).
  2. Deploy: copy the replacement, skipping when the target already matches the source size.
  3. Track: copy the deployed binary into `api_new/` so the fallback rollback walk can find it.
- `collect_known_emu_sizes(default_dll_dir, companions_dir, archive_dir) -> set[int]`: Every `*.dll` size found recursively in `_DEFAULT/0/`, `emu_companions/` and `archive/older dlls/`.
- `prepare_and_deploy_games() -> bool`: Main orchestrator.

### Core Algorithms (Hybrid Option 4)
1. **Workspace Check (`[1/4]`):** Requires `games.json` and `gbe_settings_generator/`; reports the optional `emu_companions/` and `generate_interface/` folders when present; collects the known emulator sizes.
2. **Candidate List & Interactive Selection (`[2/4]`):** Candidates are records with an `appid` and no `deployment` record. An optional Unity prompt (`y/N`, default exclude) narrows the list. The parser supports `all`, positive integers (`1 3`), negative exclusions (`-1 -2`), `all -3`, or an empty `Enter` to skip generation and audit any pending `_OUTPUT/` folders.
3. **Pre-Cache Skip:** A selected game is dropped from generation when `gbe_settings_generator/_OUTPUT/<AppID>` or `_OUTPUT_DONE/<safe_game_name>` already exists, so the external generator is not invoked twice for the same game.
4. **Generator Invocation (`[EXEC]`):** Runs `generate_emu_config` (`.bat` -> `.exe` -> `.cmd` -> bare name) with the AppIDs as arguments, `cwd=gbe_settings_generator`, `shell=True`.
5. **Audit & Deployment (`[3/4]`):** Audit candidates are every folder in `_OUTPUT/` plus `_OUTPUT_DONE/<safe_name>` folders for the selected games that have no matching `_OUTPUT/<AppID>`. Each is matched back to a `games.json` record by AppID (for `_OUTPUT`) or by sanitized name (for `_OUTPUT_DONE`). For each game:
   - `resolve_execution_root()` -> `detect_engine_and_exe_dir()` -> `discover_dll_targets()`, all logged as `[DISCOVERY]` lines.
   - **Step 1 (`steam_settings`, `steam_appid.txt`, `steam_interfaces.txt`):** copies `steam_settings/` into `exe_dir` only (skips when the target already holds files); writes `steam_appid.txt` into both `steam_settings/` and `exe_dir` when missing (recorded in `created_files`); generates `steam_interfaces.txt` before any DLL is replaced.
   - **Steps 2-4 (per target directory):** `deploy_binary_with_backup()` for `steam_api(64).dll` (or `Steam.dll` in `steam_old` mode), then for `steamclient(64).dll` and `GameOverlayRenderer(64).dll` when `steamclient(64).dll` already exists at that target. Each deployed path is appended to `deployment["binaries"]`.
   - **Archive:** moves `_OUTPUT/<AppID>` to `_OUTPUT_DONE/<safe_game_name>` (replacing an existing folder).
   - **Record:** keeps only paths that exist after the run, stores `deployment`, sets `status = "prepared"`.
6. **Database Save & Summary (`[4/4]`):** Writes `games.json` and prints a summary table (status, games with a deployment record, archived folders in `_OUTPUT_DONE`, database updated).

---

## 3. `build.py` & `achievement_store.py`: Persistent Store, Sync & Offline Web Compiler

### Key Functions (`achievement_store.py`)
- `get_store_paths(base_dir) -> (local_root, appdata_root)`: `LocAchiev_Data/Achievements` and `%APPDATA%\LocAchievs\UserData\Achievements` (falling back to `~/AppData/Roaming` when `APPDATA` is unset).
- `is_achievement_earned(entry) -> bool`: `earned is True` or `earned_time > 0`.
- `count_unlocked(progress_data) -> (unlocked, total)`: Counts earned entries against every key in the progress dict.
- `merge_progress_dicts(dict_a, dict_b) -> dict`: Union of keys; an earned entry beats an unearned one; when both are earned the richer entry wins and the earliest non-zero `earned_time` is kept; when neither is earned the entry with the higher `progress` wins, then the richer one.
- `STORE_REQUIRED_FILES` / `is_managed_store_dir(store_dir) -> bool`: `("metadata.json", "progress.json")`: the only definition of a managed game.
- `scan_store_records(local_root) -> list[dict]`: One record per store directory (`appid`, `name`, `html_file`, `unlocked_count`, `total_count`, `store_dir`, `managed`), sorted by directory name; a missing root returns an empty list.
- `save_game_achievements(...) -> (changed, action)`: Writes or updates `<store>/<app_id>/`. Merges progress, writes `schema.json` whenever the store has none or the incoming array is longer, copies missing icons, copies `playtime.txt` only when the source parses to `>= 0` and beats the stored value, and rewrites `metadata.json` only on a meaningful change. Returns `"created"`, `"updated"`, `"unchanged"` or `"skipped"`.
- `sync_achievement_stores(local_root, appdata_root) -> dict`: Per-AppID bidirectional sync. A directory present on one side only is copied across (`progress.json`, `schema.json`, `metadata.json`, `playtime.txt`); when both exist, progress is merged, the longer schema wins, the higher playtime wins, and metadata is rebuilt from the merged state. Returns `total_games`, `synced_to_appdata`, `synced_to_local`, `merged_both`, `in_sync` and a per-AppID `details` map.
- `load_game_from_store(local_root, app_id) -> (progress, schema, icons_dir, metadata)`.
- `get_store_achievement_stats(local_root, app_id, default_total=0) -> (unlocked, total, pct)`.

### Key Functions (`build.py`)
- `_file_signature(path)` / `_directory_signature(path)`: Compact fingerprints (size + nanosecond mtime; icon count + total bytes + newest mtime) for incremental page skipping.
- `_json_for_script(value)`: `json.dumps` with compact separators and `</` escaped to `<\/`, so embedded JSON cannot close the surrounding `<script>` element.
- `_find_game_record(games, app_id)`: Record by key, then by the record's own `appid` value; `{}` when absent.
- `_html_file_for(record, store_record, game_name)`: Page filename, taking the store's `html_file` first, `games.json` second, and a sanitized title last.
- `_load_store_metadata(local_store_root)`: Maps lowercase `html_file` to the store's `name`, `appid` and achievement total (`total_achievements`, taken from the store's `total_count`), used for pages with no `games.json` record.
- `_load_build_state(state_file)` / `_save_build_state(state_file, state)`: Read and persist `LocAchiev_Data/build_state.json`.
- `download_cover_image(image_url, dest_file) -> bool`: 8-second timeout, browser `User-Agent`, skips when the file already exists.
- `find_game_done_folder(output_done_dir, game) -> Path | None`: Read-only `_OUTPUT_DONE` lookup (exact match on `folder_name` / `name` / sanitized name, then a substring match only for names of 3+ characters, otherwise `None`).
- `get_or_create_game_done_folder(output_done_dir, game) -> Path | None`: The lookup above, or a new `_OUTPUT_DONE/<sanitized_name>` folder for a named record; `None` for a record with no name.
- `ensure_game_cover_in_output_done(output_done_dir, game) -> (rel_path | None, downloaded)`: Reuses `cover/cover.jpg` or any existing `.jpg`/`.png` in `cover/`, otherwise downloads `header_image`.
- `find_game_steam_settings(game) -> (achievements_json_path, img_dir)`: Walks up from `raw_path` at most `MAX_STEAM_SETTINGS_WALK_UP = 8` levels, stopping at a folder named `1.games`, `games`, `steamapps` or `common`, then falls back to `_OUTPUT_DONE/<safe_name>/steam_settings` and `_OUTPUT/<app_id>/steam_settings`.
- `get_game_achievement_stats(gse_base_path, app_id, default_total=0)`: Fallback reader for `%APPDATA%\GSE Saves\<AppID>\achievements.json`, used by the dashboard only when the store reports nothing.
- `build_achievements(incremental=False, console_override=None) -> dict | None`: Main build orchestrator. Returns cycle statistics for the watcher, or `None` when `games.json` or `template.html` is missing.

### Build Execution Flow
1. `[1/6]` Loads `template.html` and `games.json` and snapshots the database for change detection.
2. `[2/6]` Builds the candidate set from the union of store directories (`scan_store_records`) and `games.json` records that have an AppID. Each candidate is skipped when it has neither a GSE Saves `achievements.json` nor a stored `progress.json`; otherwise `save_game_achievements()` ingests it.
3. `[3/6]` Runs `sync_achievement_stores()` and prints the sync totals.
4. `[4/6]` Asks the store for managed records (`metadata.json` + `progress.json`). For each: load `progress.json` and `schema.json`; fall back to the live `steam_settings/achievements.json` when the store has no schema; skip with `[ERROR]` when there is no progress or no schema at all. Icons come from the store's `icons/` when populated, otherwise the game's `img/` folder. The page is written to `Hall of Fame/<html_file>` after replacing the three template placeholders. With `incremental=True`, a page whose template/progress/schema/icons fingerprints match `build_state.json` and whose output already exists is skipped.
5. `[5/6]` Caches covers for managed games that have a `header_image` and writes `games.json` only when the serialized content changed (page names, cover paths).
6. `[6/6]` Republishes `index.html`: it is skipped when `index.html` exists, pages exist, and the store reports no managed games (that combination would rebuild every card from partial data); otherwise it is regenerated when `index.html` already exists, and a warning is printed when it does not. `build.py` never creates `index.html`.

Returned statistics: `eligible_games`, `managed_games`, `store_created`, `store_updated`, `pages_written`, `pages_unchanged`, `pages_skipped`, `covers_downloaded`, `covers_cached`, `index_published`, `synced_games`.

Scheduled automation invokes `run_build.bat` from the project root. The wrapper runs one `watch.py --once` cycle, appends standard output and standard error to `build.log`, and skips the cycle when a `.pause` file exists in the project root.

---

## 4. `watch.py`: Background Watcher & Scheduler

### Key Functions
- `CycleLogger`: Writes timestamped lines to the log file and mirrors build output to the terminal when one is attached; with `--quiet` or under `pythonw.exe` (no stdout) all output goes to the log.
- `rotate_log(log_file)`: Renames the log to `watch.log.1` once it exceeds 5 MB.
- `read_status()` / `write_status(updates)`: Atomically merge and persist `LocAchiev_Data/watch_status.json` (write to `.tmp`, then `os.replace`).
- `is_pid_running(pid)`: `OpenProcess` on Windows, `os.kill(pid, 0)` elsewhere.
- `acquire_lock()` / `release_lock()`: Single-instance enforcement through `LocAchiev_Data/watch.pid`; a stale PID file is replaced.
- `run_cycle(logger, incremental) -> bool`: Runs `build.build_achievements()`, records duration and stats, logs one summary line, and records `ok`, `crashed` or `critical-error`.
- `main()`: CLI entry point with `--interval SECONDS` (default `900`, minimum `30`), `--once`, `--force`, `--quiet`, `--log-file PATH`.

### Runtime Semantics
1. Continuously repeats `run_cycle()` every `--interval` seconds, or executes exactly one cycle when `--once` is set (Task Scheduler mode).
2. `--once` with `.pause` present logs `Cycle skipped because .pause is present.`, writes `paused: true` with `last_outcome: "paused"` and returns without running a cycle, so an external monitor sees the skip.
3. Honors `.stop` in the continuous loop by exiting cleanly and deleting the flag on the way out.
4. Catches per-cycle exceptions so a transient file lock or unreadable save does not kill the watcher; the traceback goes to the log and the status records `crashed`.

---

## 5. `reset.py`: Rollback & Maintenance Center

### Key Functions
- `find_game_root_directory(raw_path_str) -> Path | None`: Delegates to `game_path_utils.resolve_execution_root(path)` when the path exists, otherwise returns the path unchanged so the caller can report it as missing.
- `reset_web_testing_environment(games_json_file, hof_dir)`: **Option 1**: Empties `Hall of Fame/` and rewrites any legacy `"done"` entry to `"prepared"` (current builds never write `done`, so this part is normally a no-op).
- `revert_recorded_deployment(deployment, clean_steam_settings) -> (restored, removed, cleaned_folders, settings_deleted)`: Reverts exactly the recorded paths. For each `binaries[]` entry it deletes the deployed file, restores `api_old/<name>` when a backup exists, then removes the `api_new/` and `api_old/` folders. It then deletes every `created_files[]` entry and, when asked, the recorded `steam_settings/` folder.
- `revert_game_modifications(games_json_file) -> bool`: **Option 2**: Lists records whose `status` is `prepared`/`done` **or** that carry a `deployment` record, reverts the selection, drops the `deployment` record and sets status to `"active"`.
- `delete_games_json(games_json_file) -> bool`: **Option 4**: Prompts for `y/N` confirmation and permanently deletes `games.json` only.
- `main_menu()`: Interactive menu offering Option `1`, Option `2`, Option `3` (Factory Reset: Option 2 followed by Option 1), Option `4` (Delete `games.json` Only), or `0` (Exit).

### Reversion Algorithm (`revert_game_modifications`)
1. Filters `games.json` for deployed entries and displays a selection table (`#`, `Game Name`, `AppID`, `Status`, `Root Path`) using the same positive/negative selection parser as `prepare_games.py`.
2. After valid game selection, prompts whether to delete `steam_settings` (`y/N`, default preserve).
3. For a game with a `deployment` record: `revert_recorded_deployment()` handles it and the loop moves on.
4. For a game without one (deployed by an older version): walks `game_root` with `os.walk(game_root, topdown=False)` (leaf-to-root). In every folder holding `api_new/` it deletes the matching deployed filenames, restores every file from `api_old/` with `shutil.copy2`, and removes both folders. If `clean_steam_settings` is set it also deletes each `steam_settings/` folder it meets.
5. Sets `game["status"] = "active"`, writes `games.json`, and prints a summary (games reverted, originals restored, deployed files removed, backup folders purged, `steam_settings` folders deleted).
