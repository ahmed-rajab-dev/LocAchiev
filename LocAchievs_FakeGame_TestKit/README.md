# Chronos Sandbox — LocAchievs Fake Game & Watcher Test Kit

A zero-dependency (Python 3.10+ stdlib only) fake Steam game, Goldberg achievement set, editable `.txt` checklist, CLI/GUI modifier tool, and automated watcher test harness tailored to **LocAchievs**.

- **Fake Game:** `Chronos Sandbox`
- **Fake AppID:** `9990001` (safe non-colliding ID; customizable during setup)
- **Achievements:** `12` total (`9` normal + `3` hidden, including UTF-8/quote/ampersand edge cases)
- **Visual Assets:** `24` custom 128×128 PNG icons (12 color unlocked + 12 grayscale locked) + `460×215` offline Steam header `cover.jpg`
- **Runtime Target:** `%APPDATA%\GSE Saves\9990001\achievements.json` and `playtime.txt`

> **Safety Note:** `Chronos_Sandbox/steam_api64.dll` (and copies inside `api_old/` & `api_new/`) are harmless plain-text placeholder files so `scan_games.py` / `reset.py` treat the folder like a prepared 64-bit game with zero executable payload. Real games in your `games.json` are never touched, and `setup_fake_game.py` creates a timestamped backup (`games.json.bak_before_fake_game_<timestamp>`) before editing.

---

## Quick Start (30 Seconds)

1. Extract/place `LocAchievs_FakeGame_TestKit\` anywhere on Windows (dropping it right inside or next to your `LocAchievs\` folder lets setup auto-detect your project).
2. **Register the fake game** — double-click `Setup_Into_LocAchievs.bat`, or run:
   ```powershell
   python setup_fake_game.py --locachievs "C:\path\to\LocAchievs"
   ```
   This automatically:
   - Backs up your existing `games.json`
   - Adds `"9990001"` (`status: "prepared"`, `html_file: "Chronos_Sandbox.html"`, `steam_api: "64"`, `is_unity: false`)
   - Copies `cover.jpg` and `steam_settings/` into `gbe_settings_generator\_OUTPUT_DONE\Chronos Sandbox\`
   - Seeds `%APPDATA%\GSE Saves\9990001\achievements.json` (2 starter achievements unlocked, or pass `--empty` for 0) and `playtime.txt`
   - Syncs `achievements_toggle.txt` and remembers your paths in `test_config.json`
3. **Start your LocAchievs watcher**, then modify achievements using **any of the 4 methods below**.
4. **Verify end-to-end sync** anytime:
   ```powershell
   python ach_modifier.py verify
   ```

---

## 4 Ways to Modify Achievements

### 1. Editable `.txt` Checklist (`achievements_toggle.txt`)
Open `achievements_toggle.txt` in Notepad or VS Code, flip `[ ]` ↔ `[x]`, adjust `PLAYTIME = ...`, and save:
```text
PLAYTIME = 42

[x] ACH_FIRST_BOOT        | Hello, Watcher!                @1796637600
[ ] ACH_SHARD_SEEKER      | Shard Seeker
[x] ACH_BLINK_SPEEDRUN    | Blink and Miss It              @now [time-only]
[x] ACH_UNTOUCHABLE       | Untouchable                    [earned-only]
```
- **Auto-sync on every save:** double-click `Watch_Txt_File.bat` (or `python ach_modifier.py watch-txt`)
- **One-shot apply:** `python ach_modifier.py apply-txt`
- **Re-export from JSON:** `python ach_modifier.py export-txt`

### 2. Interactive CLI & Scriptable Tool (`ach_modifier.py`)
Double-click `Launch_Modifier.bat` (or run `python ach_modifier.py`) for an interactive menu with live watcher status. Supports LocAchievs' selection syntax including ranges (`3-6`) and negative exclusions (`-1 -2`):

```powershell
python ach_modifier.py status
python ach_modifier.py unlock-next              # unlock next locked achievement
python ach_modifier.py unlock-next -n 3         # unlock next 3
python ach_modifier.py unlock-random
python ach_modifier.py unlock 3 5 boss          # by index or substring
python ach_modifier.py unlock -1 -2             # all EXCEPT #1 and #2
python ach_modifier.py toggle 4-7
python ach_modifier.py lock 3
python ach_modifier.py lock-all
python ach_modifier.py unlock-all
python ach_modifier.py playtime +15             # bump playtime.txt by 15
python ach_modifier.py edge 4 --mode time-only  # earned=false, earned_time=now
python ach_modifier.py edge 5 --mode earned-only # earned=true, earned_time=0
python ach_modifier.py watcher-status
python ach_modifier.py watcher-log -n 30
python ach_modifier.py watcher-pause            # creates .pause
python ach_modifier.py watcher-resume           # deletes .pause
python ach_modifier.py watcher-stop             # creates .stop
python ach_modifier.py verify                   # full pipeline contract check
```

### 3. Desktop GUI (`ach_modifier_gui.py`)
Double-click `Launch_Modifier_GUI.bat` (or `python ach_modifier_gui.py`) for a dark-themed Tkinter window featuring:
- Real 32×32 PNG achievement icons (automatically switching color ↔ grayscale)
- Instant checkboxes, progress bar, and playtime editor
- One-click watcher test scenario buttons (including live background drip timer)
- Auto-refreshing watcher monitor (`watch.pid`, `watch_status.json`, `.pause`/`.stop`, live `watch.log` tail) and Pipeline Verification popup

### 4. Playable Mini-Game (`Chronos_Sandbox\ChronosSandbox.py`)
Double-click `Play_Chronos_Sandbox.bat` to play a quick terminal mini-game that prints Steam-style unlock banners and writes real Goldberg saves live as you mine shards, explore sectors, craft a relic, beat a sprint, dodge a wave, defeat the boss, or enter the 3 secret commands (`chronos`, `mirror`, `cafe`). Unlocking the first 11 auto-awards `ACH_PLATINUM` (`Chronos Master`)!

*(You can also copy `Chronos_Sandbox\` standalone into your normal games folder like `F:\1.games\` — it works without the rest of the kit.)*

---

## Watcher Test Playbook

Run these built-in scenarios with `python ach_modifier.py scenario <name>` (or click them in the GUI):

| Scenario Command | What It Does | What Your Watcher Should Do |
| :--- | :--- | :--- |
| `scenario drip -n 3 --interval 10` | Unlocks 1 achievement every 10s (3 total) | Detects each cycle, updates stores, regenerates `Chronos_Sandbox.html` & `index.html` |
| `scenario burst -n 3` | Rapidly writes 3 unlocks (0.15s apart) | Reads valid JSON without partial-write errors; coalesces or cleanly catches up |
| `scenario noop` | Re-writes identical JSON & touches `mtime` | `build_state.json` fingerprint matches → **skips** regenerating HTML |
| `scenario edge-unlocks` | Writes `{earned: false, earned_time: <now>}` and `{earned: true, earned_time: 0}` | Counts **both** as unlocked per `is_achievement_earned` |
| `scenario schema-touch` | Appends a revision tag to `ACH_FIRST_BOOT` description | Detects schema fingerprint change → rebuilds HTML |
| `scenario schema-localized` | Toggles `displayName`/`description` between plain strings and `{"english": "..."}` | Parses both formats without error |
| `scenario icon-swap` | Swaps `ach_01_first_boot.png` icon bytes | Detects icon fingerprint change → re-embeds Base64 icons; keeps `icons/` out of AppData |
| `scenario reset-gse` | Locks all achievements & sets `playtime=0` in GSE Saves only | Union merge **preserves** previously unlocked achievements & highest playtime in both stores |
| `scenario corrupt-json` | Writes deliberately broken JSON (saves backup first) | Logs an error cleanly in `watch.log` and **stays alive** without crashing |
| `scenario restore` | Restores original schema, icon & GSE backup | Returns files cleanly to valid baseline |
| `watcher-pause` / `watcher-resume` | Creates / deletes `.pause` in LocAchievs root | Skips cycles (`paused: true` in `watch_status.json`) while staying alive, then resumes |
| `watcher-stop` | Creates `.stop` in LocAchievs root | Exits cleanly, updates `stopped_at`, and deletes `.stop` |

---

## Achievement List (`AppID 9990001`)

| # | API Key | Title | Hidden | How to Unlock in Mini-Game |
|---:|---|---|:---:|---|
| 1 | `ACH_FIRST_BOOT` | Hello, Watcher! | No | Auto-unlocks on launch |
| 2 | `ACH_FIRST_SPARK` | First Spark | No | `[1]` Mine 1 shard |
| 3 | `ACH_SHARD_SEEKER` | Shard Seeker | No | Reach 10 shards (`m5` twice) |
| 4 | `ACH_BLINK_SPEEDRUN` | Blink and Miss It | No | `[4]` Sprint Trial in < 10s |
| 5 | `ACH_UNTOUCHABLE` | Untouchable | No | `[5]` Clockwork Wave with 0 hits (`d`, then `j`) |
| 6 | `ACH_CARTOGRAPHER` | Cartographer's Oath | No | `[2]` Visit all 4 Vault Sectors |
| 7 | `ACH_TINKERER` | Master Tinkerer | No | `[3]` Craft Temporal Relic (5 shards) |
| 8 | `ACH_BOSS_SLAYER` | Clockwork Sovereign | No | `[6]` Defeat the boss |
| 9 | `ACH_MIDNIGHT_PROTOCOL` | Midnight Protocol | **Yes** | Type `chronos` |
| 10 | `ACH_BEHIND_CURTAIN` | Behind the Curtain | **Yes** | Type `mirror` |
| 11 | `ACH_UNICODE_CAFE` | Café "Naïve" & Co. | **Yes** | Type `cafe` (tests UTF-8, quotes, `&`, `—`) |
| 12 | `ACH_PLATINUM` | Chronos Master | No | Auto-unlocks after the other 11 |

---

## Fresh Re-Test & Clean Uninstall

Because LocAchievs merges achievements persistently (union of unlocks), re-locking in GSE Saves alone won't erase already-stored unlocks.

- **Wipe fake game stores for a clean 0 → 12 re-test** (real games untouched):
  ```powershell
  python setup_fake_game.py --reset-stores --empty
  ```
- **Completely remove the fake game from LocAchievs & `%APPDATA%`**:
  ```powershell
  python setup_fake_game.py --uninstall
  ```

---

## Manual Setup (Optional)

If you prefer not to run `setup_fake_game.py`:
1. Copy the `"9990001"` entry from `sample_games_entry.json` into your `LocAchievs\games.json` and update `raw_path` to your `Chronos_Sandbox` folder path.
2. Copy `sample_gse_achievements.json` to `%APPDATA%\GSE Saves\9990001\achievements.json`.
3. Optionally copy `Chronos_Sandbox\cover\cover.jpg` to `LocAchievs\gbe_settings_generator\_OUTPUT_DONE\Chronos Sandbox\cover\cover.jpg`.
4. Set `"locachievs_root"` in `test_config.json` (optional — needed for `verify` and watcher monitoring).

---

## Files Included

```text
LocAchievs_FakeGame_TestKit/
├── README.md                      # This guide
├── achievements_toggle.txt        # Editable plain-text checklist
├── test_config.json               # Saved paths & AppID configuration
├── gse_core.py                    # Shared stdlib engine (atomic JSON, parser, verifier)
├── setup_fake_game.py             # Safe installer, store resetter & uninstaller
├── ach_modifier.py                # Interactive CLI, subcommands, watch-txt & scenarios
├── ach_modifier_gui.py            # Optional dark-mode Tkinter GUI
├── sample_games_entry.json        # Manual games.json snippet
├── sample_gse_achievements.json   # Reference starter achievements.json
├── Setup_Into_LocAchievs.bat      # Windows wrapper -> setup_fake_game.py
├── Launch_Modifier.bat            # Windows wrapper -> ach_modifier.py
├── Launch_Modifier_GUI.bat        # Windows wrapper -> ach_modifier_gui.py
├── Watch_Txt_File.bat             # Windows wrapper -> ach_modifier.py watch-txt
├── Play_Chronos_Sandbox.bat       # Windows wrapper -> Chronos_Sandbox\ChronosSandbox.py
└── Chronos_Sandbox/
    ├── ChronosSandbox.py          # Playable fake Steam mini-game
    ├── steam_appid.txt            # 9990001
    ├── steam_api64.dll            # Harmless dummy text placeholder
    ├── api_old/steam_api64.dll    # Matching dummy original backup
    ├── api_new/steam_api64.dll    # Matching dummy deployed copy
    ├── cover/cover.jpg            # 460×215 Steam header banner
    └── steam_settings/
        ├── steam_appid.txt        # 9990001
        ├── achievements.json      # 12 Goldberg-format achievements
        ├── configs.main.ini
        ├── configs.overlay.ini
        ├── configs.user.ini
        └── img/                   # 24 PNG icons (12 color + 12 grayscale)
```
