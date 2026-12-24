# 05. Testing, Quality Assurance & Known Edge Cases

## 1. QA & Test Suite (`tests/`)

The `tests/` directory contains automated verification scripts targeting template integrity, dashboard output, interactive JS behavior, pipeline regressions and repository compliance rules:

| File | Purpose |
| :--- | :--- |
| `tests/test_qa_template.py` | Verifies placeholder uniqueness (`/*JSON_DATA_PLACEHOLDER*/{}`, `/*RAW_DATA_PLACEHOLDER*/[]`, `/*ICON_MAP_PLACEHOLDER*/{}`) in `template.html`, checks language compliance (no Arabic characters or emojis), substitutes real data into the template, validates JS syntax via `node --check`, and runs headless Edge (`msedge.exe --headless=new --dump-dom`) render checks. |
| `tests/test_qa_index.py` | Validates `index_new.html` compliance, verifies the expected library games are present, checks UI feature keywords (Matrix, Holo-Deck, Web Audio, CRT, search, genre filters, sort), runs `node --check`, and tests headless Edge rendering. |
| `tests/test_qa_index_new.py` & `tests/test_qa_4models.py` | Extended QA harnesses for multi-layout dashboard prototypes. |
| `tests/test_interactive_*.js` | Node/browser interactive feature verification scripts. |
| `tests/test_issue3_fixes.py` | Regression checks for the issue #3 audit fixes: `find_game_done_folder` returns `None` for an empty or 2-character record and creates no folder, exact/substring matching still works, `_json_for_script` escapes `</` and stays valid JSON, `validate_appid` rejects `480` / `not_found` / name mismatches while accepting an offline scan, `schema.json` is written when the store has none, and a corrupt playtime is never persisted. |
| `tests/test_status_derivation.py` | Checks the status-free pipeline: the managed-store definition, `scan_store_records`, `_find_game_record`, `_html_file_for` precedence, `reset.revert_recorded_deployment` (restore, purge, created-file removal, `steam_settings` handling, counters) and the deployment record round-tripping through JSON. |
| `tests/_compile_dashboard_data.py` & `tests/_generate_index_new.py` | Helper scripts for compiling `tests/compiled_games_data.json` and generating `index_new.html`. |

Run the two regression scripts from the repository root (they only need `rich`, which `build.py` imports):

```powershell
python tests/test_issue3_fixes.py
python tests/test_status_derivation.py
```

Both exit `0` and print `all checks passed` / `FAILURES: none` on a clean checkout of `18768d6` with Python 3.10.

**Fixture caveat:** `test_qa_template.py` and `test_qa_index.py` read generated pages (`Hall of Fame/LIMBO.html`, `Hall of Fame/Brotato.html`, `index_new.html`). `Hall of Fame/` is gitignored and no longer committed, so on a fresh clone the template QA script fails at its generation step until `python build.py` has produced those pages locally. Build first, then run the QA scripts.

---

## 2. Engineering & Compliance Standards (`AGENTS.md`)

1. **English-Only Policy:** Code, comments, UI strings, and terminal logs must be strictly technical English (no Arabic characters).
2. **ASCII-Only Terminal Logging:** Avoid emojis in CLI output; use structured ASCII tags (`[SUCCESS]`, `[ERROR]`, `[SKIP]`, `[INFO]`, `[EXEC]`, `[DEPLOY]`) rendered with `rich`.
3. **README Synchronization Gate:** `README.md` must not be modified autonomously without explicit user confirmation.
4. **Documentation Synchronization:** `documentation/` must be reviewed and updated alongside any feature, algorithm, schema or layout change.

---

## 3. Critical Edge Cases & Implementation Caveats

1. **Windows File Locks During Rollback (`WinError 32`):**
   - If a game or mod loader (e.g., `StardewModdingAPI.exe`) is running, Windows locks `steam_api(64).dll`. `reset.py` catches exceptions per file and logs `[ERROR REMOVING]` / `[ERROR RESTORING]` without crashing the remaining rollback loop.
2. **Backup Overwrite Protection (`prepare_games.py`):**
   - Before backing up any replaced binary to `api_old/`, `deploy_binary_with_backup()` checks both whether `api_old/<file>` already exists and whether the existing file's size matches the source or any binary in `collect_known_emu_sizes()` (scanning `_DEFAULT/0/`, `emu_companions/`, and `archive/older dlls/`). This prevents an already-deployed emulator binary (current or legacy) from overwriting the authentic original DLL.
3. **Unity & Multi-Target Path Handling (`game_path_utils.py`, `prepare_games.py`, `scan_games.py`, `build.py`):**
   - `prepare_games.py` deploys `steam_settings/` at `exe_dir` only and always includes `exe_dir` alongside trusted engine binary/plugin directories (`<Game>_Data/Plugins/...`, `Binaries/Win64/`, etc.) in `target_dirs`, so a Unity game gets the emulator DLL in `Plugins/` **and** beside the executable. `scan_games.py` uses `resolve_execution_root()` to unwrap single-game wrapper folders and detect Unity `*_Data` recursively, while `build.py` traverses parent directories when resolving `steam_settings/achievements.json`.
4. **`index.html` Publishing Guard in `build.py`:**
   - `build.py` never creates `index.html`. It rewrites an existing file, skips the rewrite when the store reports no managed games (which would rebuild every card from partial data), and prints a warning when the file is absent. Creating an empty `index.html` placeholder enables publishing on a fresh setup.
5. **Zero-Emoji Dashboard Output (`build.py`):**
   - The inline `index.html` generator uses an inline SVG trophy icon and ASCII placeholder text, matching `template.html` and the `AGENTS.md` zero-emoji standard.
6. **Sanitization Mismatch Edge Case:**
   - `scan_games.py` / `build.py` use `re.sub(r"[^a-zA-Z0-9]", "_", name)` for HTML filenames, whereas `prepare_games.py` uses `re.sub(r'[\\/:*?"<>|]', "_", name)` for `_OUTPUT_DONE` folders. `build.py` compensates through `find_game_done_folder()`, which matches `folder_name`, `name` and the sanitized name, applies the substring tier only for names of 3+ characters, and returns `None` rather than guessing.
7. **Watcher Single-Instance Lock (`watch.py`):**
   - `LocAchiev_Data/watch.pid` prevents a continuous watcher and a scheduled `--once` cycle from running concurrently. A stale PID file is ignored after the process liveness check fails; the watcher then rewrites the file with its own PID.
8. **Incremental Rebuild Invalidation (`build.py`):**
   - A page is skipped only when `build_state.json` matches the current template/progress/schema/icons fingerprints and the output HTML exists. Deleting `LocAchiev_Data/build_state.json` forces a full rebuild on the next cycle. `watch.py --force` also disables skipping.
9. **Pause and Stop Flags (`watch.py`):**
   - `.pause` is user-controlled and never modified by the watcher. `.stop` is consumed on exit; `stop_watcher.bat` additionally kills the PID directly when possible. A paused `--once` cycle records `paused: true` and `last_outcome: "paused"` before returning.
10. **Script Injection Through Achievement Text (`build.py`):**
    - Progress and schema JSON are embedded with `</` escaped, so a description containing `</script>` cannot terminate the page's script block.
11. **AppID Rejection and Duplicate Keys (`scan_games.py`):**
    - Placeholder AppIDs, unknown AppIDs and AppIDs whose Steam name shares no word with the folder are rejected and stored as `scanned`. A key already claimed by another folder is kept as-is and the new folder is skipped with `[APPID-DUPLICATE]`.
12. **Bounded Config Walk-Up (`build.py`):**
    - `find_game_steam_settings()` climbs at most 8 levels and stops at library roots (`1.games`, `games`, `steamapps`, `common`), so an unusual layout cannot adopt a different game's `achievements.json`.
13. **Corrupt Playtime (`achievement_store.py`):**
    - A `playtime.txt` that does not parse reads as `-1.0` and is never copied into the store.

---

## 4. Background Watcher Verification

Run these checks after modifying the build pipeline or watcher:

1. **Syntax:** `python -m py_compile build.py watch.py reset.py scan_games.py prepare_games.py achievement_store.py game_path_utils.py`
2. **Single cycle:** `python watch.py --once --quiet`; confirm exit code `0`, a new `Cycle finished` line in `LocAchiev_Data/logs/watch.log`, and `running: false` in `LocAchiev_Data/watch_status.json`.
3. **Incremental skip:** run `python watch.py --once --quiet` twice without changing game data; the second summary must report `pages_written=0` and `pages_unchanged` equal to the managed page count.
4. **Change invalidation:** modify `%APPDATA%\GSE Saves\<AppID>\achievements.json` (or an icon / `template.html`) and run one cycle; the affected page must be rebuilt and exported again.
5. **Pause flag:** create `.pause`, run `python watch.py --once --quiet`, confirm the log contains `Cycle skipped because .pause is present.` and `watch_status.json` reports `paused: true`, then delete `.pause`.
6. **Task Scheduler path:** run `run_build.bat`; confirm `build.log` receives output and the `.pause` guard prevents execution while paused.
