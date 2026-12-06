#!/usr/bin/env python3
"""Achievement Modifier Tool & Watcher Test Harness for LocAchievs.

Run with no arguments for the interactive console dashboard, or invoke subcommands:
  status, unlock, unlock-next, unlock-random, unlock-all, lock, lock-all, toggle,
  edge, playtime, apply-txt, export-txt, watch-txt, scenario,
  watcher-status, watcher-log, watcher-pause, watcher-resume, watcher-stop, verify
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import time
from pathlib import Path

from gse_core import (
    TestPaths,
    apply_toggle_txt,
    count_earned,
    enable_ansi_colors,
    entry_mode,
    export_toggle_txt,
    format_ts,
    is_achievement_earned,
    is_hidden,
    load_config,
    load_playtime,
    load_progress,
    load_schema,
    localized_text,
    mutate_icon_swap,
    mutate_schema_touch,
    parse_ts_token,
    read_watcher_summary,
    resolve_paths,
    resolve_targets,
    restore_backups,
    save_playtime,
    save_progress,
    tail_watch_log,
    toggle_schema_localized,
    verify_pipeline,
    write_text_atomic,
)


class UI:
    def __init__(self, use_color: bool) -> None:
        self.color = use_color

    def c(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def ok(self, text: str) -> str:
        return self.c("32", text)

    def warn(self, text: str) -> str:
        return self.c("33", text)

    def err(self, text: str) -> str:
        return self.c("31", text)

    def info(self, text: str) -> str:
        return self.c("36", text)

    def dim(self, text: str) -> str:
        return self.c("90", text)

    def bold(self, text: str) -> str:
        return self.c("1", text)


def _progress_bar(done: int, total: int, width: int = 24) -> str:
    if total <= 0:
        return "[" + ("-" * width) + "] 0.0%"
    ratio = max(0.0, min(1.0, done / total))
    filled = int(round(ratio * width))
    bar = "#" * filled + "-" * (width - filled)
    return f"[{bar}] {done}/{total} ({ratio * 100:.1f}%)"


def print_status(paths: TestPaths, ui: UI, *, show_watcher: bool = True) -> None:
    schema = load_schema(paths)
    progress = load_progress(paths, schema)
    unlocked, total = count_earned(progress, schema)
    pt = load_playtime(paths)
    exists_tag = ui.ok("exists") if paths.gse_achievements_path.exists() else ui.warn("not yet written")

    print(ui.bold(ui.info(f"=== {paths.game_name} (AppID {paths.appid}) ===")))
    print(f"Progress : {ui.ok(_progress_bar(unlocked, total))}   |   Playtime: {ui.bold(str(pt))}")
    print(f"GSE JSON : {paths.gse_achievements_path} ({exists_tag})")
    print(f"Checklist: {paths.txt_path}")

    if show_watcher:
        ws = read_watcher_summary(paths)
        if not ws.get("linked"):
            print(f"Watcher  : {ui.dim('not linked (run setup_fake_game.py or pass --locachievs)')}")
        else:
            if ws["pid_alive"]:
                badge = ui.warn("PAUSED") if ws["pause_flag"] else ui.ok("RUNNING")
                pid_s = f"PID {ws['pid']}"
            elif ws["stale_pid"]:
                badge = ui.err("STALE PID")
                pid_s = f"PID {ws['pid']}"
            else:
                badge = ui.dim("STOPPED")
                pid_s = "no active pid"
            st = ws.get("status") or {}
            outcome = st.get("last_outcome", "-")
            lastrun = st.get("last_run_at", "-")
            flags = []
            if ws["pause_flag"]:
                flags.append(".pause")
            if ws["stop_flag"]:
                flags.append(".stop")
            flag_s = f"  flags={','.join(flags)}" if flags else ""
            print(f"Watcher  : {badge} ({pid_s}) | last={outcome} @ {lastrun}{flag_s}")

    print("-" * 92)
    print(f"{'#':>2}  {'State':<5} {'Mode':<11} {'API Key':<23} {'Title':<24} {'Unlocked At'}")
    print("-" * 92)
    for idx, item in enumerate(schema, start=1):
        key = str(item["name"])
        title = localized_text(item.get("displayName", key))
        if is_hidden(item):
            title = f"* {title}"
        if len(title) > 23:
            title = title[:22] + "…"
        entry = progress.get(key, {"earned": False, "earned_time": 0})
        mode = entry_mode(entry)
        ts = int(entry.get("earned_time", 0) or 0)
        ts_str = format_ts(ts)

        if mode == "locked":
            state_col = ui.dim("[ ]  ")
            mode_col = ui.dim("locked     ")
            key_col = key
        elif mode == "normal":
            state_col = ui.ok("[x]  ")
            mode_col = ui.ok("normal     ")
            key_col = ui.bold(key)
        else:
            state_col = ui.warn("[x]  ")
            mode_col = ui.warn(f"{mode:<11}")
            key_col = ui.warn(key)

        print(f"{idx:>2}  {state_col} {mode_col} {key_col:<23} {title:<24} {ts_str}")
    print("-" * 92)
    print(ui.dim("* = hidden achievement (hidden: 1)"))


def set_achievements_state(
    paths: TestPaths,
    keys: list[str],
    action: str,
    *,
    mode: str = "normal",
    timestamp: int | None = None,
    non_atomic: bool = False,
    sync_txt: bool = True,
) -> list[tuple[str, str]]:
    schema = load_schema(paths)
    progress = load_progress(paths, schema)
    now = int(time.time()) if timestamp is None else int(timestamp)
    changes: list[tuple[str, str]] = []

    for key in keys:
        cur = progress.get(key, {"earned": False, "earned_time": 0})
        cur_earned = is_achievement_earned(cur)
        want_unlock = (
            True
            if action == "unlock"
            else False
            if action == "lock"
            else (not cur_earned)
        )
        if want_unlock:
            if mode == "time-only":
                new_val = {"earned": False, "earned_time": now}
                label = f"UNLOCKED [time-only @ {now}]"
            elif mode == "earned-only":
                new_val = {"earned": True, "earned_time": 0}
                label = "UNLOCKED [earned-only, ts=0]"
            else:
                new_val = {"earned": True, "earned_time": now}
                label = f"UNLOCKED [@ {format_ts(now)}]"
        else:
            new_val = {"earned": False, "earned_time": 0}
            label = "LOCKED"

        progress[key] = new_val
        changes.append((key, label))

    save_progress(paths, progress, non_atomic=non_atomic, sync_txt=sync_txt, schema=schema)
    return changes


def cmd_unlock_next(paths: TestPaths, ui: UI, *, count: int = 1, random_pick: bool = False, mode: str = "normal") -> int:
    schema = load_schema(paths)
    progress = load_progress(paths, schema)
    locked = [str(item["name"]) for item in schema if not is_achievement_earned(progress.get(str(item["name"])))]
    if not locked:
        print(ui.warn("All achievements are already unlocked!"))
        return 0
    if random_pick:
        random.shuffle(locked)
    chosen = locked[: max(1, count)]
    changes = set_achievements_state(paths, chosen, "unlock", mode=mode)
    for k, label in changes:
        print(ui.ok(f"[WRITE] {k} -> {label}"))
    u, t = count_earned(load_progress(paths, schema), schema)
    print(f"Now {u}/{t} unlocked in {paths.gse_achievements_path}")
    return 0


def cmd_playtime(paths: TestPaths, ui: UI, value_spec: str) -> int:
    cur = load_playtime(paths)
    spec = value_spec.strip()
    if spec.startswith("+") and spec[1:].isdigit():
        new_val = cur + int(spec[1:])
    elif spec.startswith("-") and spec[1:].isdigit():
        new_val = max(0, cur - int(spec[1:]))
    elif spec.isdigit():
        new_val = int(spec)
    else:
        print(ui.err(f"Invalid playtime value '{value_spec}'. Use e.g. 120, +15, or -10."))
        return 1
    saved = save_playtime(paths, new_val)
    print(ui.ok(f"[PLAYTIME] {cur} -> {saved} ({paths.gse_playtime_path})"))
    return 0


def cmd_watch_txt(paths: TestPaths, ui: UI, interval: float = 0.5) -> int:
    if not paths.txt_path.exists():
        export_toggle_txt(paths)
        print(ui.info(f"[INIT] Created {paths.txt_path}"))
    print(ui.bold(ui.info(f"Watching checklist for edits (Ctrl+C to stop)...")))
    print(f"  Checklist : {paths.txt_path}")
    print(f"  Target    : {paths.gse_achievements_path}")
    print(f"  Poll rate : {interval:.2f}s")
    print()

    last_sig: tuple[int, int] | None = None
    try:
        st = paths.txt_path.stat()
        last_sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        pass

    try:
        while True:
            time.sleep(max(0.1, interval))
            try:
                st = paths.txt_path.stat()
            except OSError:
                continue
            sig = (st.st_mtime_ns, st.st_size)
            if sig == last_sig:
                continue
            # Tiny debounce so Notepad / VS Code finishes flushing
            time.sleep(0.12)
            try:
                res = apply_toggle_txt(paths, rewrite_txt=True)
            except Exception as exc:
                print(ui.err(f"[{time.strftime('%H:%M:%S')}] Error applying checklist: {exc}"))
                last_sig = sig
                continue
            try:
                st2 = paths.txt_path.stat()
                last_sig = (st2.st_mtime_ns, st2.st_size)
            except OSError:
                last_sig = sig

            now_s = time.strftime("%H:%M:%S")
            if res["changed_json"] or res["changed_playtime"]:
                parts = []
                if res["newly_unlocked"]:
                    parts.append(ui.ok("+" + ", +".join(res["newly_unlocked"])))
                if res["newly_locked"]:
                    parts.append(ui.warn("-" + ", -".join(res["newly_locked"])))
                if res["modified_meta"]:
                    parts.append(ui.info("~" + ", ~".join(res["modified_meta"])))
                if res["changed_playtime"]:
                    parts.append(ui.info(f"playtime={res['playtime']}"))
                print(f"[{now_s}] Synced -> {res['unlocked_count']}/{res['total_count']} unlocked ({'; '.join(parts)})")
            else:
                print(ui.dim(f"[{now_s}] Saved with no effective achievement changes."))
            for w in res["warnings"]:
                print(ui.warn(f"  [WARN] {w}"))
    except KeyboardInterrupt:
        print("\nStopped watching checklist.")
    return 0


def run_scenario(
    paths: TestPaths,
    ui: UI,
    name: str,
    *,
    count: int = 3,
    interval: float = 5.0,
) -> int:
    schema = load_schema(paths)

    if name == "drip":
        progress = load_progress(paths, schema)
        locked = [str(it["name"]) for it in schema if not is_achievement_earned(progress.get(str(it["name"])))]
        if not locked:
            print(ui.warn("No locked achievements left for drip test. Lock some first (e.g. `lock-all`)."))
            return 0
        picks = locked[: max(1, count)]
        print(ui.info(f"[SCENARIO: drip] Unlocking {len(picks)} achievement(s), 1 every {interval:.1f}s (Ctrl+C to stop)..."))
        try:
            for i, key in enumerate(picks, start=1):
                set_achievements_state(paths, [key], "unlock")
                print(ui.ok(f"  [{time.strftime('%H:%M:%S')}] ({i}/{len(picks)}) Unlocked {key}"))
                if i < len(picks):
                    time.sleep(max(0.05, interval))
        except KeyboardInterrupt:
            print("\nDrip interrupted.")
        return 0

    if name == "burst":
        progress = load_progress(paths, schema)
        locked = [str(it["name"]) for it in schema if not is_achievement_earned(progress.get(str(it["name"])))]
        if not locked:
            print(ui.warn("No locked achievements left for burst test. Lock some first."))
            return 0
        picks = locked[: max(1, count)]
        print(ui.info(f"[SCENARIO: burst] Rapidly writing {len(picks)} sequential unlocks (0.15s apart)..."))
        for i, key in enumerate(picks, start=1):
            set_achievements_state(paths, [key], "unlock")
            print(ui.ok(f"  [{time.strftime('%H:%M:%S')}] ({i}/{len(picks)}) Unlocked {key}"))
            if i < len(picks):
                time.sleep(0.15)
        print(ui.dim("Check watch.log to confirm watcher coalesced or cleanly rebuilt without corruption."))
        return 0

    if name == "noop":
        progress = load_progress(paths, schema)
        save_progress(paths, progress, sync_txt=False)
        os.utime(paths.gse_achievements_path, None)
        print(ui.info(f"[SCENARIO: noop] Re-wrote identical JSON & bumped mtime on {paths.gse_achievements_path}"))
        print(ui.dim("Expected: build_state.json fingerprint matches -> watcher skips HTML regeneration!"))
        return 0

    if name == "edge-unlocks":
        now = int(time.time())
        progress = load_progress(paths, schema)
        # Pick two achievements (prefer locked ones, else indices 2 and 3)
        locked = [str(it["name"]) for it in schema if not is_achievement_earned(progress.get(str(it["name"])))]
        if len(locked) >= 2:
            k_time, k_flag = locked[0], locked[1]
        else:
            k_time, k_flag = str(schema[2]["name"]), str(schema[3]["name"])
        progress[k_time] = {"earned": False, "earned_time": now}
        progress[k_flag] = {"earned": True, "earned_time": 0}
        save_progress(paths, progress, schema=schema)
        print(ui.warn(f"[SCENARIO: edge-unlocks] Wrote both LocAchievs unlock predicate edge cases:"))
        print(f"  - {k_time}: {{\"earned\": false, \"earned_time\": {now}}}  (earned_time > 0)")
        print(f"  - {k_flag}: {{\"earned\": true,  \"earned_time\": 0}}           (earned is True)")
        print(ui.dim("Expected: BOTH count as unlocked in achievement_store.py and build.py!"))
        return 0

    if name == "schema-touch":
        msg = mutate_schema_touch(paths)
        print(ui.info(f"[SCENARIO: schema-touch] {msg}"))
        print(ui.dim("Expected: schema fingerprint changes -> watcher regenerates HTML. Run `scenario restore` to undo."))
        return 0

    if name == "schema-localized":
        msg = toggle_schema_localized(paths)
        print(ui.info(f"[SCENARIO: schema-localized] {msg}"))
        print(ui.dim("Expected: parser handles both strings & localized dicts. Run again or `scenario restore` to revert."))
        return 0

    if name == "icon-swap":
        msg = mutate_icon_swap(paths)
        print(ui.info(f"[SCENARIO: icon-swap] {msg}"))
        print(ui.dim("Expected: icon fingerprint changes -> watcher re-embeds Base64 icons. Run `scenario restore` to undo."))
        return 0

    if name == "reset-gse":
        all_keys = [str(it["name"]) for it in schema]
        set_achievements_state(paths, all_keys, "lock")
        save_playtime(paths, 0)
        print(ui.warn("[SCENARIO: reset-gse] Locked all achievements & set playtime=0 in GSE Saves ONLY."))
        print(ui.dim("Expected: LocAchiev_Data & AppData stores KEEP previously unlocked achievements & max playtime (union merge)!"))
        return 0

    if name == "corrupt-json":
        bak = paths.backup_dir / "gse_achievements.json.bak"
        paths.backup_dir.mkdir(parents=True, exist_ok=True)
        if paths.gse_achievements_path.exists():
            bak.write_text(paths.gse_achievements_path.read_text(encoding="utf-8"), encoding="utf-8")
        write_text_atomic(paths.gse_achievements_path, '{"ACH_FIRST_BOOT": {"earned": true, BROKEN_JSON')
        print(ui.err(f"[SCENARIO: corrupt-json] Wrote deliberately invalid JSON to {paths.gse_achievements_path}"))
        print(ui.dim(f"Expected: watcher logs a clean error and stays alive. Run `scenario restore` to recover valid JSON!"))
        return 0

    if name == "restore":
        restored = restore_backups(paths)
        gse_bak = paths.backup_dir / "gse_achievements.json.bak"
        if gse_bak.exists():
            write_text_atomic(paths.gse_achievements_path, gse_bak.read_text(encoding="utf-8"))
            gse_bak.unlink()
            restored.append("GSE Saves achievements.json")
            export_toggle_txt(paths)
        if restored:
            print(ui.ok(f"[RESTORE] Restored: {', '.join(restored)}"))
        else:
            print(ui.dim("Nothing to restore (no active scenario backups found)."))
        return 0

    print(ui.err(f"Unknown scenario: {name}"))
    return 1


def cmd_watcher_status(paths: TestPaths, ui: UI) -> int:
    ws = read_watcher_summary(paths)
    if not ws.get("linked"):
        print(ui.warn("LocAchievs root is not linked. Run setup_fake_game.py or pass --locachievs <path>."))
        return 1
    print(ui.bold(ui.info("=== LocAchievs Watcher Status ===")))
    print(f"Root         : {ws['locachievs_root']}")
    if ws["pid_alive"]:
        st_lbl = ui.warn("PAUSED") if ws["pause_flag"] else ui.ok("RUNNING")
        print(f"Process      : {st_lbl} (PID {ws['pid']})")
    elif ws["stale_pid"]:
        print(f"Process      : {ui.err('STALE watch.pid')} (PID {ws['pid']} not running)")
    else:
        print(f"Process      : {ui.dim('STOPPED (no watch.pid)')}")
    print(f"Flags        : .pause={'YES' if ws['pause_flag'] else 'no'}   .stop={'YES' if ws['stop_flag'] else 'no'}")
    st = ws.get("status") or {}
    if st:
        print("watch_status.json:")
        for k, v in st.items():
            print(f"  {k:<22}: {v}")
    else:
        print(ui.dim("watch_status.json not found yet."))
    fp = ws.get("fingerprint")
    if fp is not None:
        print(f"build_state.json[{paths.appid}]: {fp}")
    return 0


def cmd_watcher_flag(paths: TestPaths, ui: UI, action: str) -> int:
    if not paths.locachievs_root:
        print(ui.warn("LocAchievs root is not linked. Pass --locachievs <path> or run setup_fake_game.py."))
        return 1
    assert paths.pause_flag_path and paths.stop_flag_path
    if action == "pause":
        paths.pause_flag_path.write_text(f"paused by ach_modifier at {time.strftime('%Y-%m-%d %H:%M:%S')}\n", encoding="utf-8")
        print(ui.warn(f"[FLAG] Created {paths.pause_flag_path} — watcher should skip cycles while staying alive."))
    elif action == "resume":
        if paths.pause_flag_path.exists():
            paths.pause_flag_path.unlink()
            print(ui.ok(f"[FLAG] Removed {paths.pause_flag_path} — watcher resumed."))
        else:
            print(ui.dim(".pause file was not present."))
    elif action == "stop":
        paths.stop_flag_path.write_text(f"stop requested by ach_modifier at {time.strftime('%Y-%m-%d %H:%M:%S')}\n", encoding="utf-8")
        print(ui.warn(f"[FLAG] Created {paths.stop_flag_path} — watcher should exit cleanly and remove it."))
    return 0


def cmd_verify(paths: TestPaths, ui: UI) -> int:
    print(ui.bold(ui.info(f"=== Pipeline Verification ({paths.game_name} / AppID {paths.appid}) ===")))
    checks = verify_pipeline(paths)
    fails = 0
    for level, name, detail in checks:
        if level == "PASS":
            badge = ui.ok("[PASS]")
        elif level == "WARN":
            badge = ui.warn("[WARN]")
        elif level == "FAIL":
            badge = ui.err("[FAIL]")
            fails += 1
        else:
            badge = ui.info("[INFO]")
        print(f"  {badge} {name:<26} {detail}")
    return 1 if fails else 0


def interactive_loop(paths: TestPaths, ui: UI) -> int:
    schema = load_schema(paths)
    while True:
        print()
        print_status(paths, ui)
        print()
        print(ui.bold("Commands:"))
        print("  t <nums/keys>   Toggle (e.g. `t 3 5`, `t 3-6`, `t boss`, `t -1 -2`)")
        print("  u <nums/keys>   Unlock |  l <nums/keys>  Lock |  n  Unlock next |  r  Unlock random")
        print("  all / none      Unlock all / Lock all (in GSE Saves)")
        print("  p <val|+N>      Set or bump playtime.txt (e.g. `p +15` or `p 120`)")
        print("  txt             Apply achievements_toggle.txt  |  wt  Auto-watch .txt file")
        print("  s               Run a watcher test scenario (drip/burst/noop/edge/schema/icon/corrupt/restore)")
        print("  w / log         Watcher status / tail watch.log | pause / resume / stop  Toggle watcher flags")
        print("  v               Verify full pipeline (GSE -> Local -> AppData -> HTML -> build_state)")
        print("  q               Quit")
        print()
        try:
            raw = input(ui.info("ach> ")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue

        parts = raw.split()
        cmd = parts[0].lower()
        rest = parts[1:]

        if cmd in {"q", "quit", "exit"}:
            break
        if cmd in {"n", "next"}:
            cnt = int(rest[0]) if rest and rest[0].isdigit() else 1
            cmd_unlock_next(paths, ui, count=cnt)
        elif cmd in {"r", "rand", "random"}:
            cnt = int(rest[0]) if rest and rest[0].isdigit() else 1
            cmd_unlock_next(paths, ui, count=cnt, random_pick=True)
        elif cmd == "all":
            keys = [str(it["name"]) for it in schema]
            set_achievements_state(paths, keys, "unlock")
            print(ui.ok(f"Unlocked all {len(keys)} achievements."))
        elif cmd == "none":
            keys = [str(it["name"]) for it in schema]
            set_achievements_state(paths, keys, "lock")
            print(ui.warn(f"Locked all {len(keys)} achievements in GSE Saves."))
        elif cmd in {"t", "toggle", "u", "unlock", "l", "lock"}:
            if not rest:
                print(ui.warn("Provide achievement numbers or names (e.g. `u 3 4` or `t -1`)."))
                continue
            action = "toggle" if cmd in {"t", "toggle"} else ("unlock" if cmd in {"u", "unlock"} else "lock")
            keys, errs = resolve_targets(rest, schema)
            for e in errs:
                print(ui.warn(f"  [WARN] {e}"))
            if keys:
                for k, lbl in set_achievements_state(paths, keys, action):
                    print(ui.ok(f"  [WRITE] {k} -> {lbl}"))
        elif cmd[0].isdigit() or (cmd.startswith("-") and cmd[1:].isdigit()):
            # Convenience shorthand: typing just `3 5` toggles #3 and #5!
            keys, errs = resolve_targets(parts, schema)
            for e in errs:
                print(ui.warn(f"  [WARN] {e}"))
            if keys:
                for k, lbl in set_achievements_state(paths, keys, "toggle"):
                    print(ui.ok(f"  [WRITE] {k} -> {lbl}"))
        elif cmd in {"p", "playtime"}:
            if not rest:
                print(f"Current playtime: {load_playtime(paths)}")
            else:
                cmd_playtime(paths, ui, rest[0])
        elif cmd == "txt":
            res = apply_toggle_txt(paths)
            print(ui.ok(f"Applied {paths.txt_path.name}: {res['unlocked_count']}/{res['total_count']} unlocked (json_changed={res['changed_json']}, playtime={res['playtime']})."))
            for w in res["warnings"]:
                print(ui.warn(f"  [WARN] {w}"))
        elif cmd in {"wt", "watch-txt"}:
            cmd_watch_txt(paths, ui)
        elif cmd in {"s", "scenario"}:
            if rest:
                run_scenario(paths, ui, rest[0].lower())
            else:
                print("  [1] drip             Unlock 3 achievements, 1 every 5s")
                print("  [2] burst            Unlock 3 achievements rapidly (0.15s apart)")
                print("  [3] noop             Re-write identical JSON + touch mtime (test fingerprint skip)")
                print("  [4] edge-unlocks     Write time-only & earned-only unlock edge cases")
                print("  [5] schema-touch     Modify description tag in steam_settings/achievements.json")
                print("  [6] schema-localized Toggle plain string vs localized dict schema format")
                print("  [7] icon-swap        Swap ach_01 icon bytes (test icon fingerprint)")
                print("  [8] reset-gse        Lock all in GSE Saves + playtime=0 (test union merge!)")
                print("  [9] corrupt-json     Write broken JSON to test watcher resilience")
                print("  [0] restore          Restore original schema, icon & GSE backup")
                pick = input("Pick scenario [1-9, 0]: ").strip().lower()
                mapping = {
                    "1": "drip",
                    "2": "burst",
                    "3": "noop",
                    "4": "edge-unlocks",
                    "5": "schema-touch",
                    "6": "schema-localized",
                    "7": "icon-swap",
                    "8": "reset-gse",
                    "9": "corrupt-json",
                    "0": "restore",
                }
                sc = mapping.get(pick, pick)
                if sc:
                    run_scenario(paths, ui, sc)
        elif cmd in {"w", "watcher"}:
            cmd_watcher_status(paths, ui)
        elif cmd == "log":
            n = int(rest[0]) if rest and rest[0].isdigit() else 20
            lines = tail_watch_log(paths, n)
            if not lines:
                print(ui.dim("watch.log not found or empty."))
            else:
                print(ui.info(f"--- Last {len(lines)} line(s) of watch.log ---"))
                for ln in lines:
                    print(ln)
        elif cmd in {"pause", "resume", "stop"}:
            cmd_watcher_flag(paths, ui, cmd)
        elif cmd in {"v", "verify"}:
            cmd_verify(paths, ui)
        elif cmd in {"refresh", "ls", "status"}:
            continue
        else:
            print(ui.warn(f"Unknown command: '{cmd}'. Try `t 3`, `n`, `all`, `s`, `v`, or `q`."))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="LocAchievs fake achievement modifier tool & watcher test harness.",
    )
    parser.add_argument("--locachievs", type=Path, help="Override path to LocAchievs root directory.")
    parser.add_argument("--gse-root", type=Path, help="Override GSE Saves parent directory.")
    parser.add_argument("--appid", type=int, help="Override AppID (default from test_config.json).")
    parser.add_argument("--txt", type=Path, help="Override achievements_toggle.txt path.")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color output.")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Display current achievement progress and watcher status.")

    p_u = sub.add_parser("unlock", help="Unlock selected achievements (indices, ranges, keys, substrings, or -exclusions).")
    p_u.add_argument("targets", nargs="+")
    p_u.add_argument("--mode", choices=("normal", "time-only", "earned-only"), default="normal")
    p_u.add_argument("--time", dest="ts", help="Timestamp: 'now', unix epoch, or 'YYYY-MM-DD HH:MM:SS'.")
    p_u.add_argument("--non-atomic", action="store_true", help="Write directly without temp+replace (for stress testing).")

    p_un = sub.add_parser("unlock-next", help="Unlock the next N locked achievement(s).")
    p_un.add_argument("-n", "--count", type=int, default=1)
    p_un.add_argument("--mode", choices=("normal", "time-only", "earned-only"), default="normal")

    p_ur = sub.add_parser("unlock-random", help="Unlock N random locked achievement(s).")
    p_ur.add_argument("-n", "--count", type=int, default=1)

    sub.add_parser("unlock-all", help="Unlock all 12 achievements.")

    p_l = sub.add_parser("lock", help="Lock selected achievements in GSE Saves.")
    p_l.add_argument("targets", nargs="+")

    sub.add_parser("lock-all", help="Lock all achievements in GSE Saves.")

    p_t = sub.add_parser("toggle", help="Toggle selected achievements.")
    p_t.add_argument("targets", nargs="+")

    p_e = sub.add_parser("edge", help="Write an explicit edge-case unlock state for one or more achievements.")
    p_e.add_argument("targets", nargs="+")
    p_e.add_argument("--mode", choices=("time-only", "earned-only", "normal"), required=True)
    p_e.add_argument("--time", dest="ts", help="Optional explicit timestamp.")

    p_pt = sub.add_parser("playtime", help="Read, set (e.g. 120), or adjust (+15 / -10) playtime.txt.")
    p_pt.add_argument("value", nargs="?")

    p_at = sub.add_parser("apply-txt", help="Apply achievements_toggle.txt -> GSE Saves achievements.json + playtime.txt.")
    p_at.add_argument("--no-rewrite", action="store_true", help="Do not normalize timestamps back into the .txt file.")

    sub.add_parser("export-txt", help="Regenerate achievements_toggle.txt from current GSE Saves state.")

    p_wt = sub.add_parser("watch-txt", help="Auto-watch achievements_toggle.txt and sync every save immediately.")
    p_wt.add_argument("--interval", type=float, default=0.5, help="Polling interval in seconds (default: 0.5).")

    p_sc = sub.add_parser("scenario", help="Run a prebuilt automated watcher test scenario.")
    p_sc.add_argument(
        "name",
        choices=(
            "drip",
            "burst",
            "noop",
            "edge-unlocks",
            "schema-touch",
            "schema-localized",
            "icon-swap",
            "reset-gse",
            "corrupt-json",
            "restore",
        ),
    )
    p_sc.add_argument("-n", "--count", type=int, default=3, help="Number of unlocks for drip/burst (default: 3).")
    p_sc.add_argument("--interval", type=float, default=5.0, help="Seconds between unlocks for drip (default: 5.0).")

    sub.add_parser("watcher-status", help="Inspect watch.pid, watch_status.json, flags, and build_state.json.")

    p_wl = sub.add_parser("watcher-log", help="Tail LocAchiev_Data/logs/watch.log.")
    p_wl.add_argument("-n", "--lines", type=int, default=20)

    sub.add_parser("watcher-pause", help="Create .pause flag in LocAchievs root.")
    sub.add_parser("watcher-resume", help="Remove .pause flag from LocAchievs root.")
    sub.add_parser("watcher-stop", help="Create .stop flag in LocAchievs root.")

    sub.add_parser("verify", help="Verify end-to-end sync across GSE Saves, Local Store, AppData Store, HTML, and watcher.")
    return parser


def _preprocess_negative_targets(argv: list[str]) -> list[str]:
    """Allow LocAchievs-style `-1 -2` exclusions without requiring `--` on the CLI."""
    target_cmds = {"unlock", "lock", "toggle", "edge", "playtime"}
    out: list[str] = []
    in_targets = False
    skip_next = False
    for tok in argv:
        if skip_next:
            out.append(tok)
            skip_next = False
            continue
        if tok == "--":
            in_targets = False
            out.append(tok)
            continue
        if not in_targets and tok in target_cmds:
            in_targets = True
            out.append(tok)
            continue
        if in_targets:
            if tok in {"--mode", "--time"}:
                out.append(tok)
                skip_next = True
                continue
            if tok.startswith("--"):
                out.append(tok)
                continue
            if tok.startswith("-") and len(tok) > 1 and tok not in {"-h", "--help"}:
                out.append("~" + tok[1:])
                continue
        out.append(tok)
    return out


def _unmask_targets(tokens: list[str]) -> list[str]:
    return [("-" + t[1:]) if t.startswith("~") else t for t in tokens]


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(_preprocess_negative_targets(raw_argv))
    if hasattr(args, "targets") and args.targets is not None:
        args.targets = _unmask_targets(args.targets)
    if getattr(args, "command", None) == "playtime" and getattr(args, "value", None):
        if args.value.startswith("~"):
            args.value = "-" + args.value[1:]
    use_color = False if args.no_color else enable_ansi_colors()
    ui = UI(use_color)

    cfg = load_config()
    paths = resolve_paths(
        cfg,
        locachievs_root=args.locachievs,
        gse_root=args.gse_root,
        appid=args.appid,
        txt_path=args.txt,
    )

    if not args.command:
        return interactive_loop(paths, ui)

    cmd = args.command
    schema = load_schema(paths)

    if cmd == "status":
        print_status(paths, ui)
        return 0
    if cmd == "unlock":
        keys, errs = resolve_targets(args.targets, schema)
        for e in errs:
            print(ui.warn(f"[WARN] {e}"))
        if not keys:
            print(ui.err("No matching achievements."))
            return 1
        ts = parse_ts_token(args.ts) if args.ts else None
        for k, lbl in set_achievements_state(paths, keys, "unlock", mode=args.mode, timestamp=ts, non_atomic=args.non_atomic):
            print(ui.ok(f"[WRITE] {k} -> {lbl}"))
        return 0
    if cmd == "unlock-next":
        return cmd_unlock_next(paths, ui, count=args.count, mode=args.mode)
    if cmd == "unlock-random":
        return cmd_unlock_next(paths, ui, count=args.count, random_pick=True)
    if cmd == "unlock-all":
        keys = [str(it["name"]) for it in schema]
        set_achievements_state(paths, keys, "unlock")
        print(ui.ok(f"[WRITE] Unlocked all {len(keys)} achievements -> {paths.gse_achievements_path}"))
        return 0
    if cmd == "lock":
        keys, errs = resolve_targets(args.targets, schema)
        for e in errs:
            print(ui.warn(f"[WARN] {e}"))
        if not keys:
            print(ui.err("No matching achievements."))
            return 1
        for k, lbl in set_achievements_state(paths, keys, "lock"):
            print(ui.warn(f"[WRITE] {k} -> {lbl}"))
        return 0
    if cmd == "lock-all":
        keys = [str(it["name"]) for it in schema]
        set_achievements_state(paths, keys, "lock")
        print(ui.warn(f"[WRITE] Locked all {len(keys)} achievements -> {paths.gse_achievements_path}"))
        return 0
    if cmd == "toggle":
        keys, errs = resolve_targets(args.targets, schema)
        for e in errs:
            print(ui.warn(f"[WARN] {e}"))
        if not keys:
            print(ui.err("No matching achievements."))
            return 1
        for k, lbl in set_achievements_state(paths, keys, "toggle"):
            print(ui.info(f"[WRITE] {k} -> {lbl}"))
        return 0
    if cmd == "edge":
        keys, errs = resolve_targets(args.targets, schema)
        for e in errs:
            print(ui.warn(f"[WARN] {e}"))
        if not keys:
            print(ui.err("No matching achievements."))
            return 1
        ts = parse_ts_token(args.ts) if args.ts else None
        for k, lbl in set_achievements_state(paths, keys, "unlock", mode=args.mode, timestamp=ts):
            print(ui.warn(f"[EDGE] {k} -> {lbl}"))
        return 0
    if cmd == "playtime":
        if args.value is None:
            print(load_playtime(paths))
            return 0
        return cmd_playtime(paths, ui, args.value)
    if cmd == "apply-txt":
        res = apply_toggle_txt(paths, rewrite_txt=not args.no_rewrite)
        print(
            ui.ok(
                f"[APPLY-TXT] {res['unlocked_count']}/{res['total_count']} unlocked | "
                f"json_changed={res['changed_json']} | playtime={res['playtime']}"
            )
        )
        if res["newly_unlocked"]:
            print("  Unlocked :", ", ".join(res["newly_unlocked"]))
        if res["newly_locked"]:
            print("  Locked   :", ", ".join(res["newly_locked"]))
        if res["modified_meta"]:
            print("  Modified :", ", ".join(res["modified_meta"]))
        for w in res["warnings"]:
            print(ui.warn(f"  [WARN] {w}"))
        return 0
    if cmd == "export-txt":
        export_toggle_txt(paths)
        print(ui.ok(f"[EXPORT-TXT] Wrote {paths.txt_path}"))
        return 0
    if cmd == "watch-txt":
        return cmd_watch_txt(paths, ui, interval=args.interval)
    if cmd == "scenario":
        return run_scenario(paths, ui, args.name, count=args.count, interval=args.interval)
    if cmd == "watcher-status":
        return cmd_watcher_status(paths, ui)
    if cmd == "watcher-log":
        lines = tail_watch_log(paths, args.lines)
        if not lines:
            print(ui.dim("watch.log not found or empty."))
        else:
            for ln in lines:
                print(ln)
        return 0
    if cmd == "watcher-pause":
        return cmd_watcher_flag(paths, ui, "pause")
    if cmd == "watcher-resume":
        return cmd_watcher_flag(paths, ui, "resume")
    if cmd == "watcher-stop":
        return cmd_watcher_flag(paths, ui, "stop")
    if cmd == "verify":
        return cmd_verify(paths, ui)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
