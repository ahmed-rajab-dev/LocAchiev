# 06. GBE-Fork References, Stability Notes, and Game Compatibility

This document catalogs the official repositories, documentation files, community discussions, and issue tracker references consulted while evaluating `Detanup01/gbe_fork` (`regular`, `experimental`, and `experimental_steamclient` builds) and game-specific compatibility for **LocAchievs**.

---

## 1. Official Repositories & Core Documentation

| Resource | URL | Purpose / Notes |
| :--- | :--- | :--- |
| **GBE-Fork Main Repository** | https://github.com/Detanup01/gbe_fork | Primary community-maintained fork of Goldberg Steam Emulator |
| **GBE-Fork Release (2026-09-27)** | https://github.com/Detanup01/gbe_fork/releases/tag/release-2026_09_27 | Reference release containing exit deadlock (`#611`) and `Init(false)` SteamInput fixes (`#614`) |
| **GBE-Fork Issue Tracker** | https://github.com/Detanup01/gbe_fork/issues | Bug reports, regressions, and troubleshooting threads |
| **Experimental Build Docs** | https://raw.githubusercontent.com/Detanup01/gbe_fork/dev/post_build/README.experimental.md | Covers non-LAN IP blocking (`disable_lan_only`), `load_dlls/`, and CPY crack support |
| **ColdClientLoader Docs** | https://raw.githubusercontent.com/Detanup01/gbe_fork/dev/post_build/README.experimental_steamclient.md | Documents `steamclient(64).dll`, `ColdClientLoader.ini`, and `GameOverlayRenderer(64).dll` |
| **Main Config Example** | https://raw.githubusercontent.com/Detanup01/gbe_fork/dev/post_build/steam_settings.EXAMPLE/configs.main.EXAMPLE.ini | Authoritative reference for `[main::general]`, `[main::stats]`, `[main::connectivity]`, and `[main::misc]` |
| **Overlay Config Example** | https://raw.githubusercontent.com/Detanup01/gbe_fork/dev/post_build/steam_settings.EXAMPLE/configs.overlay.EXAMPLE.ini | Authoritative reference for `enable_experimental_overlay`, `hook_delay_sec`, and appearance options |
| **Overlay Update Commit** | https://github.com/Detanup01/gbe_fork/commit/909ff8023cdd3130a59e6a9 | Upstream update to `overlay_experimental` (2026-10-18) |
| **Upstream Goldberg Emulator** | https://gitlab.com/Mr_Goldberg/goldberg_emulator | Original Mr_Goldberg repository |
| **Upstream Issue Tracker** | https://gitlab.com/Mr_Goldberg/goldberg_emulator/-/issues | Legacy Goldberg issues (e.g., `#256` controller config notes) |

---

## 2. Experimental Build Stability & Known Issue References

### A. Experimental Overlay & Renderer Hook Conflicts

- **Official Support Stance:** https://github.com/Detanup01/gbe_fork/issues/100 (Pinned issue explaining `Nemirtingas/ingame_overlay` integration and why most `overlay` issues are low priority / `wontfix`)
- **Post-April 2026 `hook_delay_sec` / DX12 Crash:**
  - https://github.com/Detanup01/gbe_fork/issues/607
  - https://github.com/Detanup01/gbe_fork/issues/632
- **Windows 11 + Epic Online Services (EOS) Overlay Crash:** https://github.com/Detanup01/gbe_fork/issues/621
- **MSI Afterburner / RivaTuner (RTSS) Conflicts:**
  - https://github.com/Detanup01/gbe_fork/issues/603
  - https://www.reddit.com/r/GoldbergEmu/comments/1u5yn7y/
  - https://www.reddit.com/r/GoldbergEmu/comments/1wo5w5o/
- **Audio Glitches & Missing Cutscene Sound:**
  - https://github.com/Detanup01/gbe_fork/issues/544
  - https://github.com/Detanup01/gbe_fork/issues/542
- **Alt-Tab, Lag, Exit & Linux/Proton Freezes:**
  - https://github.com/Detanup01/gbe_fork/issues/345 (Alt-Tab crash)
  - https://github.com/Detanup01/gbe_fork/issues/53 (Overlay lag and crash)
  - https://github.com/Detanup01/gbe_fork/issues/528 (Source Engine cursor snap on exit)
  - https://github.com/Detanup01/gbe_fork/issues/652 (Linux/Proton startup freeze)
  - https://github.com/Detanup01/gbe_fork/issues/518 (WINE/Linux ~60s freeze)
  - https://github.com/Detanup01/gbe_fork/issues/611 (Exit deadlock fixed in `release-2026_09_27`)

### B. Networking (`disable_lan_only`), Controllers & Loaders

- **Non-LAN Blocking vs. VPN Ranges (Hamachi `25.x` / `26.x`):**
  - https://github.com/Detanup01/gbe_fork/issues/610
  - https://github.com/Detanup01/gbe_fork/issues/465
- **Controller / SteamInput Regressions & Edge Cases:**
  - https://github.com/Detanup01/gbe_fork/issues/600 (`release-2026_08_23` SteamInput regression)
  - https://github.com/Detanup01/gbe_fork/issues/656 (`LJOY`/`RJOY` regression in `release-2026_09_27`)
  - https://github.com/Detanup01/gbe_fork/issues/404 (`Init(false)` SteamInput mapping issue)
  - https://github.com/Detanup01/gbe_fork/issues/413 (*No Man's Sky* SteamInput issue)
  - https://github.com/Detanup01/gbe_fork/issues/510 (`SteamOverlayGameId` conflict when launched as Non-Steam Game)
  - https://github.com/Detanup01/gbe_fork/issues/500 (Linux `GamepadUpdate` polling stutter)
- **ColdClientLoader Usage & Compatibility:**
  - https://github.com/Detanup01/gbe_fork/issues/403 (Special K `SteamInput007` popup workaround)
  - https://www.reddit.com/r/PiratedGames/comments/zepfc2/
  - https://www.reddit.com/r/PiratedGames/comments/1xppj7b/

### C. Antivirus False Positives & Security Warnings

- **False Positives on Official Releases / `ColdClientLoader`:**
  - https://github.com/Detanup01/gbe_fork/issues/645
  - https://github.com/Detanup01/gbe_fork/issues/624
  - https://github.com/Detanup01/gbe_fork/issues/235
  - https://www.reddit.com/r/PiratedGames/comments/1n35iji/
- **Third-Party Trojanized `gbe_fork` DLL Warning (Always use official builds):**
  - https://github.com/Detanup01/gbe_fork/issues/654

---

## 3. Game-Specific Compatibility Threads

| Game | Source URL | Observed Finding |
| :--- | :--- | :--- |
| **Borderlands 2** | https://github.com/Detanup01/gbe_fork/issues/544 | Continuous Windows error beeps and missing cutscene audio when `enable_experimental_overlay=1` (resolved by keeping overlay disabled) |
| **Dead Cells** | https://github.com/Detanup01/gbe_fork/issues/44 | `Unknown runtime error` on `experimental` in some builds; `experimental_steamclient` required Steamless unpacking first |
| **Spec Ops: The Line** | https://github.com/Detanup01/gbe_fork/issues/74 | `experimental` worked properly for LAN lobby cleanup where `regular` previously hung on exit (later fixed in PR `#85`) |
| **Hollow Knight** | https://www.reddit.com/r/GoldbergEmu/comments/1v4dcph/ | Replacing `steam_api64.dll` caused a black screen with cursor only; DRM-free Steam build launches with `steam_appid.txt` alone |
| **DARK SOULS REMASTERED** | https://www.reddit.com/r/PiratedGames/comments/1lq2m75/ | Runs with `ColdClientLoader`, though `Shift+Tab` overlay failed to open (see also upstream GitLab `#256` for controller config notes) |
| **Metal Gear Solid V: TPP** | https://www.reddit.com/r/PiratedGames/comments/1vg7fxx/ | Silent launch failure on Windows 11 unrelated to `gbe_fork`; requires Win11-compatible binary/crack |
| **Hearts of Iron IV** | https://www.reddit.com/r/PiratedGames/comments/1xkho05/ | Menu DLC/Wiki icon crashes in misconfigured setups |
| **Hades II** *(related note)* | https://github.com/Detanup01/gbe_fork/issues/390 | Infinite splash screen / script modification detection with DLL replacement or `experimental_steamclient` |

---

## 4. Related Ecosystem Tools & Steamworks References

| Tool / Reference | URL | Role in Workflow |
| :--- | :--- | :--- |
| **Ingame Overlay** | https://github.com/Nemirtingas/ingame_overlay | Third-party overlay library used by `gbe_fork` `experimental` |
| **Achievement Watcher** | https://github.com/xan105/Achievement-Watcher | External desktop achievement tracker compatible with `GSE Saves` |
| **ColdClientLoader (Upstream)** | https://github.com/Rat431/ColdAPI_Steam/tree/master/src/ColdClientLoader | Base loader adapted for `experimental_steamclient` |
| **SteamDB** | https://steamdb.info/ | Lookup for AppIDs, achievement unlock percentages, depots, and controller VDF IDs |
| **Steamworks Languages** | https://partner.steamgames.com/doc/store/localization/languages | Valid API language codes for `supported_languages.txt` and `configs.user.ini` |
| **Steam Cloud Setup Docs** | https://partner.steamgames.com/doc/features/cloud#setup | Reserved directory identifiers for `configs.app.ini` cloud save overrides |
| **SteamLadder** | https://steamladder.com/ladder/games/ | Source for public `top_owners_ids.txt` profiles used by `generate_emu_config` |
