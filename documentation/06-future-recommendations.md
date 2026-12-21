# 06. Prioritized Future Recommendations

This document tracks architectural and algorithmic enhancements identified during codebase and game-library analysis, ordered by implementation priority for future iterations.

---

## Priority 1 (High) — Launcher Deprioritization in Executable Detection

- **Context:** Some pre-packaged or repacked games (e.g., `Slotbound`) include both a loader/launcher executable (`__Launcher.exe`, `Launcher.exe`) and the actual game executable (`Slotbound.exe`) in the same folder or separate folders.
- **Current Behavior:** `prepare_games.py` relies on generic installer/tool exclusions (`unins*.exe`, `UnityCrashHandler*.exe`, etc.) and filename/size heuristics without explicitly deprioritizing `*Launcher*.exe`.
- **Proposed Enhancement:** Add `*launcher*.exe` (and `*loader*.exe`) to a soft-deprioritization tier when ranking `Main Executable` candidates so `<GameName>.exe` is always preferred over wrapper launchers when both exist, while still falling back to the launcher if no other executable is present.

---

## Priority 2 (Completed) — Synchronize Dynamic Root Detection in `scan_games.py` and `reset.py`

- **Status:** Implemented via [game_path_utils.py](../game_path_utils.py), imported by `scan_games.py`, `prepare_games.py`, and `reset.py`.

---

## Priority 3 (Medium) — Support Non-Standard Multi-Mode Crack Layouts

- **Context:** Legacy multi-mode releases (e.g., `Call of Duty - Black Ops 2`) ship renamed binaries such as `steam_api.dll_sp` and `steam_api.dll_zmp` instead of `steam_api.dll`.
- **Proposed Enhancement:** Detect `steam_api*.dll_*` patterns during scanning/preparation and emit an actionable `[WARN]` listing the exact files so the user can decide whether to rename or target a specific mode binary.

---

## Priority 4 (Completed) — Remove Legacy Emojis in `build.py` Dashboard Generator

- **Status:** Implemented in `build.py` (replaced trophy emoji with inline SVG and removed search emoji from placeholder).

---

## Priority 5 (Low) — Optional `steam_settings/` Fallback Copy Next to Deeply Nested DLLs

- **Context:** Currently `steam_settings/` is deployed exclusively in `exe_dir` (the game executable directory). For most games (including Unity), the working directory matches `exe_dir`. However, certain Unreal Engine 4/5 titles place `steam_api64.dll` deep inside `Engine/Binaries/ThirdParty/Steamworks/.../Win64/` while the Shipping `.exe` lives in `<Project>/Binaries/Win64/`.
- **Proposed Enhancement:** If any Unreal title fails to load `steam_settings/` from `exe_dir`, add an option to deploy a lightweight `steam_settings/` (excluding `img/` if `build.py` reads from `_OUTPUT_DONE`) alongside the nested DLL directory as well.
