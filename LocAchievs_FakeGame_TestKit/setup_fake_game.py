#!/usr/bin/env python3
"""Safe installer, resetter, and uninstaller for the Chronos Sandbox fake game.

Registers Chronos Sandbox (AppID 9990001 by default) inside your LocAchievs
installation without touching any real games, seeds %APPDATA%\\GSE Saves\\<AppID>,
caches cover.jpg in _OUTPUT_DONE, and creates a timestamped backup of games.json.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from gse_core import (
    CONFIG_PATH,
    DEFAULT_PLAYTIME,
    STARTER_UNLOCKED,
    auto_detect_locachievs_root,
    build_initial_progress,
    enable_ansi_colors,
    export_toggle_txt,
    load_config,
    load_schema,
    looks_like_locachievs_root,
    read_json,
    resolve_paths,
    restore_backups,
    sanitize_dir_name,
    sanitize_html_name,
    save_config,
    write_json_atomic,
    write_text_atomic,
)


def _c(code: str, text: str, use_color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if use_color else text


def _confirm(prompt: str, *, assume_yes: bool = False, default_no: bool = True) -> bool:
    if assume_yes:
        return True
    suffix = " [y/N]: " if default_no else " [Y/n]: "
    try:
        ans = input(prompt + suffix).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if not ans:
        return not default_no
    return ans in {"y", "yes"}


def _sync_appid_files(game_dir: Path, appid: int) -> None:
    write_text_atomic(game_dir / "steam_appid.txt", f"{appid}\n")
    write_text_atomic(game_dir / "steam_settings" / "steam_appid.txt", f"{appid}\n")


def _ensure_dummy_dlls(game_dir: Path, appid: int) -> None:
    emu_text = (
        "# Dummy placeholder file for LocAchievs watcher & scanner testing ONLY.\n"
        "# This is NOT an executable DLL or real Steamworks / Goldberg binary.\n"
        "# Role: deployed (emulated) copy — matches api_new/steam_api64.dll.\n"
        f"LOCACHIEVS_TEST_PLACEHOLDER=EMULATED_64\nAPPID={appid}\n"
    )
    orig_text = (
        "# Dummy placeholder file for LocAchievs watcher & scanner testing ONLY.\n"
        "# This is NOT an executable DLL or real Steamworks / Goldberg binary.\n"
        "# Role: original pre-emulator backup — restored if reset.py reverts this game.\n"
        f"LOCACHIEVS_TEST_PLACEHOLDER=ORIGINAL_64\nAPPID={appid}\n"
    )
    write_text_atomic(game_dir / "steam_api64.dll", emu_text)
    write_text_atomic(game_dir / "api_new" / "steam_api64.dll", emu_text)
    write_text_atomic(game_dir / "api_old" / "steam_api64.dll", orig_text)


def install_fake_game(
    *,
    locachievs_root: Path | None,
    gse_root: Path | None,
    appid: int,
    status: str,
    empty_saves: bool,
    playtime: int,
    gse_only: bool,
    use_color: bool,
) -> int:
    cfg = load_config()
    cfg["appid"] = int(appid)
    cfg["html_file"] = f"{sanitize_html_name(cfg['game_name'])}.html"
    if locachievs_root is not None:
        cfg["locachievs_root"] = str(locachievs_root.resolve())
    if gse_root is not None:
        cfg["custom_gse_root"] = str(gse_root.resolve())

    paths = resolve_paths(cfg, locachievs_root=locachievs_root, gse_root=gse_root, appid=appid)
    if not paths.schema_path.exists():
        print(_c("31", f"[ERROR] Achievement schema missing: {paths.schema_path}", use_color))
        return 1

    schema = load_schema(paths)
    _sync_appid_files(paths.game_dir, appid)
    _ensure_dummy_dlls(paths.game_dir, appid)

    # 1. Seed GSE Saves runtime directory
    unlock_keys = () if empty_saves else STARTER_UNLOCKED
    progress = build_initial_progress(schema, unlock_keys=unlock_keys, base_ts=int(time.time()))
    write_json_atomic(paths.gse_achievements_path, progress)
    write_text_atomic(paths.gse_playtime_path, f"{max(0, int(playtime))}\n")
    export_toggle_txt(paths, progress=progress, schema=schema, playtime=playtime)

    print(_c("32", f"[OK] Seeded GSE Saves ({len(unlock_keys)}/{len(schema)} unlocked):", use_color))
    print(f"     {paths.gse_achievements_path}")
    print(f"     {paths.gse_playtime_path} (value={playtime})")
    print(_c("32", f"[OK] Synced editable checklist:", use_color))
    print(f"     {paths.txt_path}")

    # 2. Register into LocAchievs (unless --gse-only)
    if not gse_only and paths.locachievs_root is not None:
        la_root = paths.locachievs_root
        la_root.mkdir(parents=True, exist_ok=True)
        games_path = la_root / "games.json"

        # Backup existing games.json before touching it
        if games_path.exists():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = la_root / f"games.json.bak_before_fake_game_{stamp}"
            shutil.copy2(games_path, backup_path)
            print(_c("36", f"[BACKUP] Saved existing games.json -> {backup_path.name}", use_color))
            games = read_json(games_path, default=None)
            if not isinstance(games, dict):
                print(_c("31", f"[ERROR] Existing {games_path} is not a valid JSON object; aborting edit.", use_color))
                return 1
        else:
            games = {}

        safe_dir = sanitize_dir_name(paths.game_name)
        done_folder = la_root / "gbe_settings_generator" / "_OUTPUT_DONE" / safe_dir
        cover_rel = f"gbe_settings_generator/_OUTPUT_DONE/{safe_dir}/cover/cover.jpg"

        # Cache cover.jpg and fallback steam_settings inside _OUTPUT_DONE
        if paths.cover_src_path.exists():
            (done_folder / "cover").mkdir(parents=True, exist_ok=True)
            shutil.copy2(paths.cover_src_path, done_folder / "cover" / "cover.jpg")
            print(_c("32", f"[OK] Cached offline cover -> {done_folder / 'cover' / 'cover.jpg'}", use_color))

        dst_settings = done_folder / "steam_settings"
        if dst_settings.exists():
            shutil.rmtree(dst_settings)
        shutil.copytree(paths.steam_settings_dir, dst_settings)
        print(_c("32", f"[OK] Archived steam_settings -> {dst_settings}", use_color))

        # Write game record matching 02-data-model.md exactly
        games[str(appid)] = {
            "name": paths.game_name,
            "folder_name": paths.folder_name,
            "appid": int(appid),
            "status": status,
            "raw_path": str(paths.game_dir),
            "steam_api": "64",
            "is_unity": False,
            "html_file": paths.html_file,
            "header_image": None,
            "total_achievements": len(schema),
            "genres": ["Indie", "Simulation", "Sandbox"],
            "release_date": "7 Dec, 2026",
            "cover_local": cover_rel,
        }
        write_json_atomic(games_path, games)
        print(_c("32", f"[OK] Registered AppID {appid} (status={status!r}) in {games_path}", use_color))
    elif gse_only:
        print(_c("33", "[INFO] --gse-only selected; skipped editing games.json and _OUTPUT_DONE.", use_color))
    else:
        print(_c("33", "[WARN] No LocAchievs root provided; only GSE Saves + checklist were initialized.", use_color))
        print("       Re-run with --locachievs <path-to-LocAchievs> or paste sample_games_entry.json.")

    save_config(cfg, CONFIG_PATH)
    print(_c("32", f"[OK] Saved settings to {CONFIG_PATH.name}", use_color))
    print()
    print(_c("1;36", "Next steps:", use_color))
    print("  1. Start your LocAchievs background watcher.")
    print("  2. Trigger achievement unlocks using ANY of these:")
    print("     - Edit achievements_toggle.txt + run:  python ach_modifier.py watch-txt")
    print("     - Interactive CLI & scenarios:         python ach_modifier.py")
    print("     - Desktop GUI checkboxes:              python ach_modifier_gui.py")
    print("     - Play the mini-game:                  python Chronos_Sandbox/ChronosSandbox.py")
    print("  3. Verify the full sync pipeline:         python ach_modifier.py verify")
    return 0


def reset_fake_game_stores(
    *,
    locachievs_root: Path | None,
    gse_root: Path | None,
    appid: int | None,
    empty_saves: bool,
    playtime: int,
    assume_yes: bool,
    use_color: bool,
) -> int:
    """Wipe ONLY the fake game's persistent stores, HTML, and build_state entry for a clean re-test."""
    cfg = load_config()
    paths = resolve_paths(cfg, locachievs_root=locachievs_root, gse_root=gse_root, appid=appid)
    print(_c("1;33", f"Resetting test state for {paths.game_name} (AppID {paths.appid})...", use_color))
    targets = [paths.gse_game_dir, paths.appdata_store_dir]
    if paths.local_store_dir:
        targets.append(paths.local_store_dir)
    if paths.hof_html_path:
        targets.append(paths.hof_html_path)
    for t in targets:
        print(f"  - will clear: {t}")
    if not _confirm("Proceed with resetting fake game stores (real games are untouched)?", assume_yes=assume_yes):
        print("Cancelled.")
        return 0

    for folder in (paths.local_store_dir, paths.appdata_store_dir):
        if folder and folder.exists():
            shutil.rmtree(folder)
            print(_c("32", f"[DEL] {folder}", use_color))

    if paths.hof_html_path and paths.hof_html_path.exists():
        paths.hof_html_path.unlink()
        print(_c("32", f"[DEL] {paths.hof_html_path}", use_color))

    if paths.build_state_path and paths.build_state_path.exists():
        bs = read_json(paths.build_state_path, default={})
        if isinstance(bs, dict) and str(paths.appid) in bs:
            del bs[str(paths.appid)]
            write_json_atomic(paths.build_state_path, bs)
            print(_c("32", f"[OK] Removed key '{paths.appid}' from build_state.json", use_color))

    if paths.games_json_path and paths.games_json_path.exists():
        games = read_json(paths.games_json_path, default={})
        if isinstance(games, dict) and str(paths.appid) in games:
            games[str(paths.appid)]["status"] = "prepared"
            write_json_atomic(paths.games_json_path, games)
            print(_c("32", f"[OK] Set games.json['{paths.appid}'].status = 'prepared'", use_color))

    restored = restore_backups(paths)
    if restored:
        print(_c("32", f"[OK] Restored backups: {', '.join(restored)}", use_color))

    schema = load_schema(paths)
    unlock_keys = () if empty_saves else STARTER_UNLOCKED
    progress = build_initial_progress(schema, unlock_keys=unlock_keys, base_ts=int(time.time()))
    write_json_atomic(paths.gse_achievements_path, progress)
    write_text_atomic(paths.gse_playtime_path, f"{max(0, int(playtime))}\n")
    export_toggle_txt(paths, progress=progress, schema=schema, playtime=playtime)
    print(_c("32", f"[OK] Re-seeded GSE Saves ({len(unlock_keys)}/{len(schema)} unlocked, playtime={playtime}).", use_color))
    return 0


def uninstall_fake_game(
    *,
    locachievs_root: Path | None,
    gse_root: Path | None,
    appid: int | None,
    assume_yes: bool,
    use_color: bool,
) -> int:
    """Remove ALL traces of the fake game from LocAchievs and %APPDATA% safely."""
    cfg = load_config()
    paths = resolve_paths(cfg, locachievs_root=locachievs_root, gse_root=gse_root, appid=appid)
    print(_c("1;31", f"Uninstalling fake game {paths.game_name} (AppID {paths.appid})...", use_color))
    print("Only files belonging to this fake AppID will be removed; real games stay intact:")
    print(f"  - GSE Saves:        {paths.gse_game_dir}")
    print(f"  - AppData Store:    {paths.appdata_store_dir}")
    if paths.locachievs_root:
        print(f"  - Local Store:      {paths.local_store_dir}")
        print(f"  - Hall of Fame:     {paths.hof_html_path}")
        print(f"  - _OUTPUT_DONE:     {paths.done_folder}")
        print(f"  - games.json entry: key '{paths.appid}' in {paths.games_json_path}")
        print(f"  - build_state key:  key '{paths.appid}' in {paths.build_state_path}")
    print()

    if not _confirm("Proceed with uninstall?", assume_yes=assume_yes):
        print("Cancelled.")
        return 0

    for folder in (paths.gse_game_dir, paths.appdata_store_dir, paths.local_store_dir, paths.done_folder):
        if folder and folder.exists():
            shutil.rmtree(folder)
            print(_c("32", f"[DEL] {folder}", use_color))

    if paths.hof_html_path and paths.hof_html_path.exists():
        paths.hof_html_path.unlink()
        print(_c("32", f"[DEL] {paths.hof_html_path}", use_color))

    if paths.games_json_path and paths.games_json_path.exists():
        games = read_json(paths.games_json_path, default={})
        if isinstance(games, dict) and str(paths.appid) in games:
            del games[str(paths.appid)]
            write_json_atomic(paths.games_json_path, games)
            print(_c("32", f"[OK] Removed key '{paths.appid}' from {paths.games_json_path}", use_color))

    if paths.build_state_path and paths.build_state_path.exists():
        bs = read_json(paths.build_state_path, default={})
        if isinstance(bs, dict) and str(paths.appid) in bs:
            del bs[str(paths.appid)]
            write_json_atomic(paths.build_state_path, bs)
            print(_c("32", f"[OK] Removed key '{paths.appid}' from {paths.build_state_path}", use_color))

    restored = restore_backups(paths)
    if restored:
        print(_c("32", f"[OK] Restored backups: {', '.join(restored)}", use_color))

    print(_c("32", "\n[DONE] Fake game cleanly removed. You can re-install anytime or delete this TestKit folder.", use_color))
    return 0


def interactive_wizard(use_color: bool) -> int:
    cfg = load_config()
    detected = auto_detect_locachievs_root(str(cfg.get("locachievs_root", "")))
    print(_c("1;36", "=== LocAchievs Fake Game Setup (Chronos Sandbox) ===", use_color))
    print()
    print("  [1] Install / Register fake game into LocAchievs (recommended)")
    print("  [2] Initialize GSE Saves only (don't touch games.json)")
    print("  [3] Reset fake game persistent stores & HTML for a fresh 0->12 re-test")
    print("  [4] Uninstall fake game cleanly from LocAchievs & %APPDATA%")
    print("  [Q] Quit")
    print()
    choice = input("Select action [1]: ").strip().lower() or "1"
    if choice in {"q", "quit", "exit"}:
        return 0

    la_root: Path | None = detected
    if choice in {"1", "3", "4"}:
        hint = f" [{detected}]" if detected else ""
        entered = input(f"Path to your LocAchievs folder{hint}: ").strip().strip('"').strip("'")
        if entered:
            la_root = Path(entered).expanduser().resolve()
        if la_root and not looks_like_locachievs_root(la_root):
            print(_c("33", f"[WARN] '{la_root}' doesn't contain standard LocAchievs files (build.py / games.json / template.html).", use_color))
            if not _confirm("Use this folder anyway?", default_no=True):
                print("Cancelled.")
                return 0

    if choice == "4":
        return uninstall_fake_game(
            locachievs_root=la_root,
            gse_root=None,
            appid=None,
            assume_yes=False,
            use_color=use_color,
        )

    if choice == "3":
        empty = _confirm("Start with 0 unlocked achievements (instead of 2 starter ones)?", default_no=False)
        return reset_fake_game_stores(
            locachievs_root=la_root,
            gse_root=None,
            appid=None,
            empty_saves=empty,
            playtime=0 if empty else DEFAULT_PLAYTIME,
            assume_yes=False,
            use_color=use_color,
        )

    appid_str = input(f"Fake Steam AppID [{cfg['appid']}]: ").strip()
    appid = int(appid_str) if appid_str.isdigit() else int(cfg["appid"])
    status = "prepared"
    if choice == "1":
        st_in = input("Initial games.json status — 'prepared' (watcher ready) or 'active' [prepared]: ").strip().lower()
        if st_in in {"prepared", "active", "scanned"}:
            status = st_in

    empty = _confirm("Start with 0 unlocked achievements? (No = 2 starter achievements unlocked)", default_no=True)
    return install_fake_game(
        locachievs_root=la_root if choice == "1" else None,
        gse_root=None,
        appid=appid,
        status=status,
        empty_saves=empty,
        playtime=0 if empty else DEFAULT_PLAYTIME,
        gse_only=(choice == "2"),
        use_color=use_color,
    )


def main(argv: list[str] | None = None) -> int:
    use_color = enable_ansi_colors()
    parser = argparse.ArgumentParser(
        description="Install, reset, or uninstall the Chronos Sandbox fake game for LocAchievs watcher testing.",
    )
    parser.add_argument("--locachievs", type=Path, help="Path to your LocAchievs project root directory.")
    parser.add_argument("--gse-root", type=Path, help="Override GSE Saves parent directory (default: %%APPDATA%%\\GSE Saves).")
    parser.add_argument("--appid", type=int, help="Fake numeric Steam AppID (default: 9990001).")
    parser.add_argument("--status", choices=("prepared", "active", "scanned"), default="prepared", help="Initial status in games.json (default: prepared).")
    parser.add_argument("--empty", action="store_true", help="Start with 0 unlocked achievements instead of 2 starters.")
    parser.add_argument("--playtime", type=int, default=None, help="Initial integer value for playtime.txt (default: 42, or 0 with --empty).")
    parser.add_argument("--gse-only", action="store_true", help="Only initialize GSE Saves and achievements_toggle.txt; skip games.json.")
    parser.add_argument("--reset-stores", action="store_true", help="Wipe fake game's persistent stores, HTML, and build_state entry for a clean re-test.")
    parser.add_argument("--uninstall", action="store_true", help="Cleanly remove the fake game from LocAchievs and %%APPDATA%%.")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompts.")
    args = parser.parse_args(argv)

    has_action_flag = any(
        [
            args.locachievs is not None,
            args.gse_root is not None,
            args.gse_only,
            args.reset_stores,
            args.uninstall,
            args.empty,
            args.appid is not None,
            args.playtime is not None,
            args.yes,
        ]
    )
    if not has_action_flag:
        return interactive_wizard(use_color)

    pt = args.playtime if args.playtime is not None else (0 if args.empty else DEFAULT_PLAYTIME)

    if args.uninstall:
        return uninstall_fake_game(
            locachievs_root=args.locachievs,
            gse_root=args.gse_root,
            appid=args.appid,
            assume_yes=args.yes,
            use_color=use_color,
        )
    if args.reset_stores:
        return reset_fake_game_stores(
            locachievs_root=args.locachievs,
            gse_root=args.gse_root,
            appid=args.appid,
            empty_saves=args.empty,
            playtime=pt,
            assume_yes=args.yes,
            use_color=use_color,
        )

    cfg = load_config()
    appid = int(args.appid if args.appid is not None else cfg["appid"])
    la_root = args.locachievs
    if la_root is None and not args.gse_only:
        la_root = auto_detect_locachievs_root(str(cfg.get("locachievs_root", "")))

    return install_fake_game(
        locachievs_root=la_root,
        gse_root=args.gse_root,
        appid=appid,
        status=args.status,
        empty_saves=args.empty,
        playtime=pt,
        gse_only=args.gse_only,
        use_color=use_color,
    )


if __name__ == "__main__":
    raise SystemExit(main())
