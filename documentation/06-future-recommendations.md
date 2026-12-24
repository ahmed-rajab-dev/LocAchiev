# 06. Prioritized Future Recommendations

This document tracks architectural and algorithmic enhancements identified during codebase and game-library analysis, ordered by implementation priority for future iterations. The status of each item was checked against the code at `18768d6`.

---

## Priority 1 (Open): Launcher Deprioritization in Executable Detection

- **Context:** Some pre-packaged or repacked games (e.g., `Slotbound`) include both a loader/launcher executable (`__Launcher.exe`, `Launcher.exe`) and the actual game executable (`Slotbound.exe`) in the same folder or separate folders.
- **Current Behavior:** `detect_engine_and_exe_dir()` ranks executables by preferred engine directory, shipping suffix, token overlap with the game name, depth and size, and relies on generic installer/tool exclusions (`unins*.exe`, `UnityCrashHandler*.exe`, etc.). It does not deprioritize `*Launcher*.exe`.
- **Proposed Enhancement:** Add `*launcher*.exe` (and `*loader*.exe`) as a soft-deprioritization tier in `_exe_rank()` so `<GameName>.exe` is always preferred over wrapper launchers when both exist, while still falling back to the launcher if no other executable is present.

---

## Priority 2 (Completed): Synchronize Dynamic Root Detection in `scan_games.py` and `reset.py`

- **Status:** Implemented via [game_path_utils.py](../game_path_utils.py), imported by `scan_games.py`, `prepare_games.py` and `reset.py`.

---

## Priority 3 (Open): Support Non-Standard Multi-Mode Crack Layouts

- **Context:** Legacy multi-mode releases (e.g., `Call of Duty - Black Ops 2`) ship renamed binaries such as `steam_api.dll_sp` and `steam_api.dll_zmp` instead of `steam_api.dll`.
- **Current Behavior:** Neither `scan_games.py` nor `prepare_games.py` recognises `steam_api*.dll_*` names; such a game is reported as "no DLL found".
- **Proposed Enhancement:** Detect `steam_api*.dll_*` patterns during scanning/preparation and emit an actionable `[WARN]` listing the exact files so the user can decide whether to rename or target a specific mode binary.

---

## Priority 4 (Completed): Remove Legacy Emojis in `build.py` Dashboard Generator

- **Status:** Implemented in `build.py` (replaced the trophy emoji with an inline SVG and removed the search emoji from the placeholder).

---

## Priority 5 (Open): Optional `steam_settings/` Fallback Copy Next to Deeply Nested DLLs

- **Context:** `steam_settings/` is deployed exclusively in `exe_dir` (the game executable directory). For most games (including Unity), the working directory matches `exe_dir`. However, certain Unreal Engine 4/5 titles place `steam_api64.dll` deep inside `Engine/Binaries/ThirdParty/Steamworks/.../Win64/` while the Shipping `.exe` lives in `<Project>/Binaries/Win64/`.
- **Proposed Enhancement:** If any Unreal title fails to load `steam_settings/` from `exe_dir`, add an option to deploy a lightweight `steam_settings/` (excluding `img/` if `build.py` reads from `_OUTPUT_DONE`) alongside the nested DLL directory as well.

---

## Priority 6 (Open): Repository Weight

- **Context:** Working tree is about 310 MB and `.git` about 99 MB. The largest contributors are `gbe_settings_generator/_internal` (~33 MB, a PyInstaller runtime), `emu_companions` (~45 MB), `archive/older dlls` (~33 MB) and `LocAchiev_Data` (~21 MB). A fresh clone downloads all of it, and the first two are not needed to read or change the code.
- **Proposed Enhancement:** Move the emulator binaries and the `_internal` build artifact out of version control (release assets or Git LFS), keep `LocAchiev_Data` if the committed store is meant to seed a fresh clone, and document the download step in `README.md`.

---

## Priority 7 (Open): QA Scripts Depend on Gitignored Generated Pages

- **Context:** `tests/test_qa_template.py` reads `Hall of Fame/LIMBO.html` and `Hall of Fame/Brotato.html`, and `tests/test_qa_index.py` reads `index_new.html`. `Hall of Fame/` is gitignored and no longer committed, so the template QA script raises on a fresh clone until a build has produced those pages.
- **Proposed Enhancement:** Ship small fixture pages under `tests/fixtures/`, or skip the generation step with an explicit `[SKIP]` message when the fixture is absent, so the compliance and placeholder checks still run on a clean checkout.

---

## Priority 8 (Low): Committed Dashboard References Unbuilt Pages

- **Context:** `index.html` is committed and lists cards for games whose pages live in the gitignored `Hall of Fame/` folder. Until `python build.py` runs, those links point at files that do not exist in a fresh clone.
- **Proposed Enhancement:** Either drop `index.html` from version control and let the first build create it from a committed placeholder, or document in `README.md` that the dashboard becomes functional after one build.
