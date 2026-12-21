# 01. System Architecture & Lifecycle

## High-Level Component Architecture

LocAchievs is structured as a **file-backed, stage-driven CLI pipeline** centered around a single JSON state store (`games.json`). Each stage is implemented as an independent executable Python script that reads and mutates `games.json` while interacting with the local filesystem, the Steam Store public API, the Goldberg Steam Emulator (GSE) generator, and GSE runtime save directories.

```mermaid
flowchart TD
    subgraph Discovery ["Stage 1: Discovery (scan_games.py)"]
        GamesDir["Target Games Root (e.g. D:\games)"] -->|resolve_execution_root + is_excluded_dir| Scanner["scan_games.py"]
        SteamAPI["Steam Store API (appdetails)"] -->|Metadata JSON| Scanner
        Scanner -->|Write/Append| DB[("games.json")]
    end

    subgraph Deployment ["Stage 2: Hybrid Deployment (prepare_games.py)"]
        DB -->|Filter status='active'| Prep["prepare_games.py"]
        Prep -->|Cache miss| GBE["gbe_settings_generator (_OUTPUT -> _OUTPUT_DONE)"]
        GBE -->|steam_settings + regular DLL| Prep
        Prep -->|Engine + PE Scoring| GameInstall["Game Installation Folder"]
        GameInstall --> ApiOld["api_old/ (Original DLLs)"]
        GameInstall --> Dll["steam_api(64).dll + conditional companions"]
        GameInstall --> ApiNew["api_new/ (Deployed Copies)"]
        GameInstall --> Settings["steam_settings/ + steam_interfaces.txt (exe_dir)"]
        Prep -->|status='prepared'| DB
    end

    subgraph Runtime ["Stage 3: Gameplay Runtime"]
        GameInstall -->|Game Execution| GSESaves["%APPDATA%\GSE Saves\<AppID>\achievements.json"]
    end

    subgraph Compilation ["Stage 4: Persistent Store, Sync & Web Build (build.py + achievement_store.py)"]
        DB & GSESaves & Settings -->|Update / Store| LocalStore["LocAchiev_Data/Achievements/<AppID>/"]
        LocalStore <-->|Bidirectional Most-Comprehensive Sync| AppDataStore["%APPDATA%\LocAchievs\UserData\Achievements/<AppID>/"]
        LocalStore -->|"Compile + Base64 Icons (status in prepared, done)"| Builder["build.py"]
        Template["template.html"] -->|Placeholder Injection| Builder
        Builder -->|status='done'| DB
        Builder --> HOF["Hall of Fame/<Game>.html"]
        Builder --> Index["index.html (if exists)"]
    end

    subgraph Rollback ["Stage 5: Reversion (reset.py)"]
        DB & GameInstall & HOF -->|Bottom-up os.walk| Reset["reset.py"]
        Reset -->|Restore api_old, purge api_new| GameInstall
        Reset -->|status='active' or 'prepared'| DB
    end
```

---

## Game Lifecycle State Machine

Every game entry in `games.json` progresses through a deterministic `status` state machine:

```mermaid
stateDiagram-v2
    [*] --> scanned: scan_games.py (DLL found, no valid AppID)
    [*] --> active: scan_games.py (DLL + valid AppID found)
    scanned --> active: Manual AppID assignment in games.json
    active --> prepared: prepare_games.py (Deployed & archived)
    prepared --> done: build.py (Hall of Fame HTML compiled)
    done --> done: build.py (page recompiled on later runs)
    done --> prepared: reset.py Option 1 (Web/Testing Reset)
    prepared --> active: reset.py Option 2 or 3 (Revert Game Folder)
    done --> active: reset.py Option 2 or 3 (Revert Game Folder)
```

### State Definitions

| Status | Meaning | Eligible Next Action |
| :--- | :--- | :--- |
| `scanned` | Binary (`steam_api64.dll` or `steam_api.dll`) found, but AppID could not be uniquely resolved locally. | Manual AppID fix in `games.json` -> `active`. |
| `active` | Validated AppID and `raw_path`. Ready for emulator generation and deployment. | `prepare_games.py` -> `prepared`. |
| `prepared` | `steam_settings` and emulator DLL deployed; `api_old`/`api_new` created; generator output archived in `_OUTPUT_DONE`. | Play game -> `build.py` -> `done`, or `reset.py` -> `active`. |
| `done` | Standalone achievement page generated in `Hall of Fame/` and cover cached in `_OUTPUT_DONE`. | `build.py` (updates `index.html`), or `reset.py` -> `prepared`/`active`. |

### Build Eligibility and Scheduled Invocation

`build.py` selects every entry whose `status` is `prepared` or `done` and whose `appid` is set. Because `done` entries remain eligible, later runs recompile their achievement pages, so newly unlocked achievements continue to reach `Hall of Fame/` and `index.html` without a manual status reset.

Two invocation models are supported:

1. **Continuous watcher (`watch.py`)** — runs the pipeline in-process on a fixed interval (default `900` seconds / 15 minutes). Each cycle reads GSE Saves, refreshes the persistent store, syncs the AppData mirror, and republishes pages. `--once` executes one cycle and exits. A PID lock (`LocAchiev_Data/watch.pid`) prevents two watchers or an overlapping scheduled cycle, and `LocAchiev_Data/watch_status.json` exposes the last run, next run, duration, stats, and pause state. Cycles are logged to `LocAchiev_Data/logs/watch.log`, rotated to `watch.log.1` when the file exceeds 5 MB.
2. **Single-cycle scheduler (`run_build.bat`)** — invokes `watch.py --once`, appends standard output and standard error to `build.log`, and skips the cycle when a `.pause` file exists in the project root. This is the recommended entry point for Windows Task Scheduler at a 15-minute interval.

Incremental behavior: when the watcher calls `build.py` with `incremental=True`, each page's template, `progress.json`, `schema.json`, and icons directory are fingerprinted (size + nanosecond mtime). Pages whose fingerprint is unchanged since the last successful build are skipped, and `games.json` / `index.html` are only rewritten when their rendered content differs. Fingerprints persist in `LocAchiev_Data/build_state.json`; `watch.py --force` disables skipping for a full rebuild.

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

This ensures relative lookups for `games.json`, `template.html`, `Hall of Fame/`, and `gbe_settings_generator/` remain anchored to the application directory regardless of the caller's current working directory.

---

## External Integrations

1. **Steam Store Public API (`store.steampowered.com/api/appdetails`)**
   - Used in `scan_games.py` (`fetch_steam_metadata(appid)`) with a 5-second timeout and browser `User-Agent` header.
   - Requires no API key. Gracefully falls back to local folder names if offline or rate-limited.
2. **Goldberg Settings Generator (`gbe_settings_generator/`) & Emulator Assets**
   - Invoked as a subprocess from `prepare_games.py` with `cwd=gbe_dir` and `shell=True`.
   - Resolution order for the executable: `generate_emu_config.bat` -> `generate_emu_config.exe` -> `generate_emu_config.cmd` -> `"generate_emu_config"`.
   - Outputs into `_OUTPUT/<AppID>/`, which `prepare_games.py` subsequently archives to `_OUTPUT_DONE/<SafeGameName>/`.
   - `_DEFAULT/0/` supplies the `regular` Goldberg DLLs (`steam_api.dll` `9,189,288` bytes and `steam_api64.dll` `11,429,288` bytes, updated from `emu-win-release/release/regular/`). The previous binaries (`16,284,584` and `18,231,208` bytes) are archived in `archive/older dlls/`.
   - `_DEFAULT/1/steam_settings/` supplies base INI templates (`configs.main.ini`, `configs.overlay.ini`, `configs.app.ini`, `configs.user.ini`) with `local_save_path=` empty so runtime saves route to `%APPDATA%\GSE Saves\`.
3. **Interface Generator (`generate_interface/`) & Companion DLLs (`emu_companions/`)**
   - `generate_interface/` contains `generate_interfaces.exe` (32-bit) and `generate_interfaces64.exe` (64-bit) invoked automatically by `prepare_games.py` to extract `steam_interfaces.txt` from authentic original `steam_api(64).dll` binaries (checking `api_old/`, `.rne`/`.cdx`/`.bak`/`.org`/`_orig.dll` crack backups, or the current non-emulator DLL).
   - `emu_companions/` holds `steamclient.dll`, `steamclient64.dll`, `GameOverlayRenderer.dll`, `GameOverlayRenderer64.dll`, and legacy `Steam.dll` for conditional deployment by `prepare_games.py` only when matching binaries already exist in the target game directory.
4. **Goldberg Runtime Save Directory (`%APPDATA%\GSE Saves`)**
   - Resolved via `os.environ.get("APPDATA")` with fallback to `Path.home() / "AppData" / "Roaming" / "GSE Saves"`.
   - Read by `build.py` to ingest live `earned` and `earned_time` values per achievement into the persistent store.
5. **Persistent Achievement Store (`LocAchiev_Data/Achievements/` & `%APPDATA%\LocAchievs\UserData\Achievements\`)**
   - Managed by `achievement_store.py` and unaffected by `reset.py` or game deletion.
   - Stores `progress.json`, `schema.json`, `metadata.json`, `playtime.txt`, and `icons/` per `<AppID>` in `LocAchiev_Data/Achievements/`, and bidirectionally syncs `progress.json`, `schema.json`, `metadata.json`, and `playtime.txt` with `%APPDATA%\LocAchievs\UserData\Achievements/` using a most-comprehensive merge (`icons/` are kept strictly local in `LocAchiev_Data` and never synced to `AppData`).
