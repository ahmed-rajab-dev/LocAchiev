# 01. System Architecture & Lifecycle

## High-Level Component Architecture

LocAchievs is structured as a **file-backed, stage-driven CLI pipeline**. Each stage is an independent executable Python script that reads and writes `games.json` for metadata, while interacting with the local filesystem, the Steam Store public API, the Goldberg Steam Emulator (GSE) generator, GSE runtime save directories, and the persistent achievement store.

Two rules keep the stages independent:

- **Deployment is decided by the record, not by a status value.** `prepare_games.py` offers every record with an `appid` and no `deployment` record; `reset.py` reverts exactly the paths a `deployment` record names.
- **Building is decided by the store, not by a status value.** `build.py` builds a page for every store directory that holds `metadata.json` and `progress.json`.

```mermaid
flowchart TD
    subgraph Discovery ["Stage 1: Discovery (scan_games.py)"]
        GamesDir["Target Games Root (e.g. D:\games)"] -->|resolve_execution_root + is_excluded_dir| Scanner["scan_games.py"]
        SteamAPI["Steam Store API (appdetails)"] -->|Metadata + AppID validation| Scanner
        Scanner -->|Write/Append| DB[("games.json")]
    end

    subgraph Deployment ["Stage 2: Hybrid Deployment (prepare_games.py)"]
        DB -->|"appid set, no deployment record"| Prep["prepare_games.py"]
        Prep -->|Cache miss| GBE["gbe_settings_generator (_OUTPUT -> _OUTPUT_DONE)"]
        GBE -->|steam_settings + regular DLL| Prep
        Prep -->|Engine + PE Scoring| GameInstall["Game Installation Folder"]
        GameInstall --> ApiOld["api_old/ (Original DLLs)"]
        GameInstall --> Dll["steam_api(64).dll + conditional companions"]
        GameInstall --> ApiNew["api_new/ (Deployed Copies)"]
        GameInstall --> Settings["steam_settings/ + steam_interfaces.txt (exe_dir)"]
        Prep -->|"deployment record + status='prepared' (advisory)"| DB
    end

    subgraph Runtime ["Stage 3: Gameplay Runtime"]
        GameInstall -->|Game Execution| GSESaves["%APPDATA%\GSE Saves\<AppID>\achievements.json"]
    end

    subgraph Compilation ["Stage 4: Persistent Store, Sync & Web Build (build.py + achievement_store.py)"]
        DB & GSESaves & Settings -->|Update / Store| LocalStore["LocAchiev_Data/Achievements/<AppID>/"]
        LocalStore <-->|Bidirectional Most-Comprehensive Sync| AppDataStore["%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/"]
        LocalStore -->|"Managed store dirs (metadata.json + progress.json)"| Builder["build.py"]
        Template["template.html"] -->|Placeholder Injection| Builder
        Builder --> HOF["Hall of Fame/<Game>.html"]
        Builder --> Index["index.html (existing file only)"]
    end

    subgraph Rollback ["Stage 5: Reversion (reset.py)"]
        DB & GameInstall & HOF -->|"deployment record, else bottom-up os.walk"| Reset["reset.py"]
        Reset -->|Restore api_old, purge api_new| GameInstall
        Reset -->|"status='active', deployment record removed"| DB
    end
```

---

## The `status` Field: Advisory Breadcrumbs

`games.json` still carries a `status` string for human readers and for older tooling, but **no stage gates on it**. It is written as a breadcrumb and can be stale without affecting behaviour.

```mermaid
stateDiagram-v2
    [*] --> scanned: scan_games.py (DLL found, AppID missing or rejected)
    [*] --> active: scan_games.py (DLL + validated AppID)
    scanned --> active: Manual AppID assignment in games.json
    active --> prepared: prepare_games.py (deployed, deployment record written)
    prepared --> active: reset.py (reverted, deployment record removed)
    prepared --> done: older builds only, current build.py never writes it
```

### Status Values

| Status | Meaning |
| :--- | :--- |
| `scanned` | Binary (`steam_api64.dll` or `steam_api.dll`) found, but the AppID was missing, conflicting, or rejected by validation. |
| `active` | Validated AppID and `raw_path`. Not yet deployed, or already reverted. |
| `prepared` | `steam_settings` and emulator DLL deployed; `api_old`/`api_new` created; generator output archived in `_OUTPUT_DONE`; `deployment` record present. |
| `done` | Legacy value. Current `build.py` does not write it and no stage reads it. |

### Deployment Eligibility

`prepare_games.py` filters on the record's shape rather than on status:

```python
active_games = [g for g in games.values()
                if g.get("appid") and not isinstance(g.get("deployment"), dict)]
```

Consequences:

- A game whose status says `prepared` but has no deployment record is still offered for deployment.
- A deployed game is not offered a second time until `reset.py` removes the record, which also removes the files it names.
- Unity games are hidden by the startup prompt (`y/N`, default exclude) rather than by status.

### Build Eligibility

`build.py` asks the store, through `achievement_store.is_managed_store_dir()`: a directory under `LocAchiev_Data/Achievements/<AppID>/` holding both `metadata.json` and `progress.json` is a managed game and gets a page. `games.json` is a metadata lookup (title, genres, cover URL, AppID) that may be missing entirely; a page without a record still renders with the title and AppID from the store's `metadata.json`.

This is what makes a fresh clone work: the committed store holds the achievement data, so `python build.py` regenerates `Hall of Fame/` without any game installed and without any status in the database.

---

## Scheduled Invocation

1. **Continuous watcher (`watch.py`)**: runs the pipeline in-process on a fixed interval (default `900` seconds / 15 minutes). Each cycle reads GSE Saves, refreshes the persistent store, syncs the AppData mirror, and republishes pages. `--once` executes one cycle and exits. A PID lock (`LocAchiev_Data/watch.pid`) prevents two watchers or an overlapping scheduled cycle, and `LocAchiev_Data/watch_status.json` exposes the last run, next run, duration, stats and pause state. Cycles are logged to `LocAchiev_Data/logs/watch.log`, rotated to `watch.log.1` when the file exceeds 5 MB.
2. **Single-cycle scheduler (`run_build.bat`)**: invokes `watch.py --once`, appends standard output and standard error to `build.log`, and skips the cycle when a `.pause` file exists in the project root. This is the recommended entry point for Windows Task Scheduler at a 15-minute interval.

Incremental behavior: when the watcher calls `build.py` with `incremental=True`, each page's template, `progress.json`, `schema.json` and icons directory are fingerprinted (size + nanosecond mtime). Pages whose fingerprint is unchanged since the last successful build are skipped, and `games.json` / `index.html` are only rewritten when their rendered content differs. Fingerprints persist in `LocAchiev_Data/build_state.json`; `watch.py --force` disables skipping for a full rebuild.

Operational flags are plain files in the project root: `.pause` keeps the watcher alive but skips cycles, while `.stop` makes the continuous watcher exit cleanly (the flag is removed on exit). `stop_watcher.bat` stops a running watcher by PID. `start_watcher_hidden.vbs` launches the watcher through `pythonw.exe` with no console window.

---

## Base Directory Resolution (`BASE_DIR`)

All five core scripts (`scan_games.py`, `prepare_games.py`, `build.py`, `watch.py`, `reset.py`) support both direct Python execution and PyInstaller-frozen `.exe` execution using the same `BASE_DIR` resolution pattern:

```python
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent.resolve()
else:
    BASE_DIR = Path(__file__).parent.resolve()
```

This ensures relative lookups for `games.json`, `template.html`, `Hall of Fame/`, `LocAchiev_Data/` and `gbe_settings_generator/` remain anchored to the application directory regardless of the caller's current working directory. `game_path_utils.py` and `achievement_store.py` are import-only modules and take their paths as arguments.

---

## External Integrations

1. **Steam Store Public API (`store.steampowered.com/api/appdetails`)**
   - Used in `scan_games.py` (`fetch_steam_metadata(appid)`) with a 5-second timeout and a browser `User-Agent` header.
   - Requires no API key. Returns `api_status: "ok"` with metadata, `api_status: "not_found"` when the API answers that the AppID has no store entry, or `{}` when the request itself failed (offline/timeout).
   - `validate_appid()` uses that distinction: an unreachable API is never grounds for rejecting an AppID, while a `not_found` answer is.
2. **Goldberg Settings Generator (`gbe_settings_generator/`) & Emulator Assets**
   - Invoked as a subprocess from `prepare_games.py` with `cwd=gbe_dir` and `shell=True`.
   - Resolution order for the executable: `generate_emu_config.bat` -> `generate_emu_config.exe` -> `generate_emu_config.cmd` -> `"generate_emu_config"`.
   - Outputs into `_OUTPUT/<AppID>/`, which `prepare_games.py` subsequently archives to `_OUTPUT_DONE/<SafeGameName>/`.
   - `_DEFAULT/0/` supplies the `regular` Goldberg DLLs (`steam_api.dll` `9,189,288` bytes and `steam_api64.dll` `11,429,288` bytes, updated from `emu-win-release/release/regular/`), plus the bundled `gse_*` helper executables. The previous binaries (`16,284,584` and `18,231,208` bytes) are archived in `archive/older dlls/`.
   - `_DEFAULT/1/steam_settings/` supplies base INI templates (`configs.main.ini`, `configs.overlay.ini`, `configs.app.ini`, `configs.user.ini`) with `local_save_path=` empty so runtime saves route to `%APPDATA%\GSE Saves\`.
3. **Interface Generator (`generate_interface/`) & Companion DLLs (`emu_companions/`)**
   - `generate_interface/` contains `generate_interfaces.exe` (32-bit) and `generate_interfaces64.exe` (64-bit) invoked automatically by `prepare_games.py` to extract `steam_interfaces.txt` from authentic original `steam_api(64).dll` binaries (checking `api_old/`, `.rne`/`.cdx`/`.bak`/`.org`/`_orig.dll`/`_legit.dll` crack backups, or the current non-emulator DLL).
   - `emu_companions/` holds `steamclient.dll`, `steamclient64.dll`, `GameOverlayRenderer.dll`, `GameOverlayRenderer64.dll`, and legacy `Steam.dll` for conditional deployment by `prepare_games.py` only when matching binaries already exist in the target game directory.
4. **Goldberg Runtime Save Directory (`%APPDATA%\GSE Saves`)**
   - Resolved via `os.environ.get("APPDATA")` with fallback to `Path.home() / "AppData" / "Roaming" / "GSE Saves"`.
   - Read by `build.py` to ingest live `earned` and `earned_time` values per achievement into the persistent store.
5. **Persistent Achievement Store (`LocAchiev_Data/Achievements/` & `%APPDATA%\LocAchievs\UserData\Achievements\`)**
   - Managed by `achievement_store.py` and unaffected by `reset.py` or game deletion.
   - Stores `progress.json`, `schema.json`, `metadata.json`, `playtime.txt` and `icons/` per `<AppID>` in `LocAchiev_Data/Achievements/`, and bidirectionally syncs `progress.json`, `schema.json`, `metadata.json` and `playtime.txt` with `%APPDATA%\LocAchievs\UserData\Achievements/` using a most-comprehensive merge (`icons/` are kept strictly local in `LocAchiev_Data` and never synced to `AppData`).
