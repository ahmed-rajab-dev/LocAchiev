# 05. Testing, Quality Assurance & Known Edge Cases

## 1. QA & Test Suite (`tests/`)

The `tests/` directory contains automated verification scripts targeting template integrity, dashboard output, interactive JS behavior, and repository compliance rules:

| File | Purpose |
| :--- | :--- |
| `tests/test_qa_template.py` | Verifies placeholder uniqueness (`/*JSON_DATA_PLACEHOLDER*/{}`, `/*RAW_DATA_PLACEHOLDER*/[]`, `/*ICON_MAP_PLACEHOLDER*/{}`), checks `AGENTS.md` compliance (no Arabic characters or emojis), tests substitution against `Hall of Fame` data, validates JS syntax via `node --check`, and runs headless Edge (`msedge.exe --headless=new --dump-dom`) render checks. |
| `tests/test_qa_index.py` | Validates `index_new.html` compliance, verifies all expected library games are present, checks UI feature keywords (Matrix, Holo-Deck, Web Audio, CRT, search, genre filters, sort), runs `node --check`, and tests headless Edge rendering. |
| `tests/test_qa_index_new.py` & `tests/test_qa_4models.py` | Extended QA harnesses for multi-layout dashboard prototypes. |
| `tests/test_interactive_*.js` | Node/browser interactive feature verification scripts. |
| `tests/_compile_dashboard_data.py` & `tests/_generate_index_new.py` | Helper scripts for compiling `tests/compiled_games_data.json` and generating `index_new.html`. |

---

## 2. Engineering & Compliance Standards (`AGENTS.md`)

1. **English-Only Policy:** Code, comments, UI strings, and terminal logs must be strictly technical English (no Arabic characters).
2. **ASCII-Only Terminal Logging:** Avoid emojis in CLI output; use structured ASCII tags (`[SUCCESS]`, `[ERROR]`, `[SKIP]`, `[INFO]`, `[EXEC]`, `[DEPLOY]`) rendered with `rich`.
3. **README Synchronization Gate:** `README.md` must not be modified autonomously without explicit user confirmation.

---

## 3. Critical Edge Cases & Implementation Caveats

1. **Windows File Locks During Rollback (`WinError 32`):**
   - If a game or mod loader (e.g., `StardewModdingAPI.exe`) is running, Windows locks `steam_api(64).dll`. `reset.py` catches exceptions per-file and logs `[ERROR REMOVING]` / `[ERROR RESTORING]` without crashing the remaining rollback loop.
2. **Backup Overwrite Protection (`prepare_games.py`):**
   - Before backing up any replaced binary to `api_old/`, `prepare_games.py` checks both whether `api_old/<file>` already exists and whether the existing file's size matches any binary in `collect_known_emu_sizes()` (scanning `_DEFAULT/0/`, `emu_companions/`, and `archive/older dlls/`). This prevents an already-deployed emulator binary (current or legacy) from overwriting the authentic original DLL.
3. **Unity & Multi-Target Path Handling (`game_path_utils.py`, `prepare_games.py`, `scan_games.py`, `build.py`):**
   - `prepare_games.py` deploys `steam_settings/` at `exe_dir` only and always includes `exe_dir` alongside trusted engine binary/plugin directories (`<Game>_Data/Plugins/...`, `Binaries/Win64/`, etc.) in `target_dirs`. `scan_games.py` uses `resolve_execution_root()` to unwrap single-game wrapper folders and detect Unity `*_Data` recursively, while `build.py` traverses parent directories when resolving `steam_settings/achievements.json`.
4. **`index.html` Existence Guard in `build.py`:**
   - `build.py` checks `if index_file.exists():` before writing `index.html`. If `index.html` does not already exist in `BASE_DIR` (for example, on a fresh clone or after deletion), `build.py` skips publishing `index.html` and prints a warning. Creating an empty `index.html` placeholder enables publishing.
5. **Zero-Emoji Dashboard Output (`build.py`):**
   - `build.py`'s inline `index.html` generator uses an inline SVG trophy icon and ASCII placeholder text, matching `template.html` and `AGENTS.md`'s zero-emoji standard.
6. **Sanitization Mismatch Edge Case:**
   - `scan_games.py` / `build.py` use `re.sub(r"[^a-zA-Z0-9]", "_", name)` for HTML filenames, whereas `prepare_games.py` uses `re.sub(r'[\\/:*?"<>|]', "_", name)` for `_OUTPUT_DONE` folders. `build.py` compensates for this in `get_or_create_game_done_folder()` via exact + substring matching.
7. **Watcher Single-Instance Lock (`watch.py`):**
   - `LocAchiev_Data/watch.pid` prevents a continuous watcher and a scheduled `--once` cycle from running concurrently. A stale PID file is ignored after the process liveness check fails; the watcher then rewrites the file with its own PID.
8. **Incremental Rebuild Invalidation (`build.py`):**
   - A page is skipped only when `build_state.json` matches the current template/progress/schema/icons fingerprints and the output HTML exists. Deleting `LocAchiev_Data/build_state.json` forces a full rebuild on the next cycle. `watch.py --force` also disables skipping.
9. **Pause and Stop Flags (`watch.py`):**
   - `.pause` is user-controlled and never modified by the watcher. `.stop` is consumed on exit; `stop_watcher.bat` additionally kills the PID directly when possible.

---

## 4. Background Watcher Verification

Run these checks after modifying the build pipeline or watcher:

1. **Syntax:** `python -m py_compile build.py watch.py`
2. **Single cycle:** `python watch.py --once --quiet`; confirm exit code `0`, a new `Cycle finished` line in `LocAchiev_Data/logs/watch.log`, and `running: false` in `LocAchiev_Data/watch_status.json`.
3. **Incremental skip:** run `python watch.py --once --quiet` twice without changing game data; the second summary must report `pages_written=0` and `pages_unchanged` equal to the eligible page count.
4. **Change invalidation:** modify `%APPDATA%\GSE Saves\<AppID>\achievements.json` (or an icon / `template.html`) and run one cycle; the affected page must be rebuilt and exported again.
5. **Pause flag:** create `.pause`, run `python watch.py --once --quiet`, confirm the log contains `Cycle skipped because .pause is present.`, then delete `.pause`.
6. **Task Scheduler path:** run `run_build.bat`; confirm `build.log` receives output and the `.pause` guard prevents execution while paused.
