#!/usr/bin/env python3
"""Chronos Sandbox (AppID 9990001) — Playable Fake Steam Game for LocAchievs.

Writes real Goldberg Steam Emulator runtime saves directly to:
    %APPDATA%\\GSE Saves\\9990001\\achievements.json
    %APPDATA%\\GSE Saves\\9990001\\playtime.txt

Works both inside LocAchievs_FakeGame_TestKit/ (auto-syncing achievements_toggle.txt)
AND standalone if you move/copy the Chronos_Sandbox/ folder into your games library!
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent
KIT_DIR = GAME_DIR.parent
if (KIT_DIR / "gse_core.py").exists():
    sys.path.insert(0, str(KIT_DIR))
    import gse_core as _core  # type: ignore
else:
    _core = None


def _read_appid() -> int:
    for p in (GAME_DIR / "steam_appid.txt", GAME_DIR / "steam_settings" / "steam_appid.txt"):
        if p.exists():
            txt = p.read_text(encoding="utf-8-sig").strip()
            if txt.isdigit():
                return int(txt)
    return 9990001


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_p = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
        os.replace(tmp_p, path)
    finally:
        if tmp_p.exists():
            try:
                tmp_p.unlink()
            except OSError:
                pass


class StandaloneBridge:
    """Self-contained GSE writer used if Chronos_Sandbox/ is moved away from the TestKit."""

    def __init__(self) -> None:
        self.appid = _read_appid()
        self.schema_path = GAME_DIR / "steam_settings" / "achievements.json"
        env = os.environ.get("LOCACHIEVS_TEST_APPDATA") or os.environ.get("APPDATA")
        appdata = Path(env) if env else (Path.home() / "AppData" / "Roaming")
        self.gse_dir = appdata / "GSE Saves" / str(self.appid)
        self.ach_path = self.gse_dir / "achievements.json"
        self.pt_path = self.gse_dir / "playtime.txt"
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8-sig"))
        self.progress = self._load_progress()

    def _load_progress(self) -> dict[str, dict]:
        raw = {}
        if self.ach_path.exists():
            try:
                raw = json.loads(self.ach_path.read_text(encoding="utf-8-sig"))
            except Exception:
                raw = {}
        out = {}
        for item in self.schema:
            k = item["name"]
            v = raw.get(k, {})
            out[k] = {
                "earned": bool(v.get("earned", False)),
                "earned_time": int(v.get("earned_time", 0) or 0),
            }
        return out

    def is_earned(self, key: str) -> bool:
        v = self.progress.get(key, {})
        return bool(v.get("earned") is True or int(v.get("earned_time", 0) or 0) > 0)

    def unlock(self, key: str) -> bool:
        if self.is_earned(key):
            return False
        self.progress[key] = {"earned": True, "earned_time": int(time.time())}
        _atomic_write(self.ach_path, json.dumps(self.progress, indent=2, ensure_ascii=False) + "\n")
        return True

    def get_playtime(self) -> int:
        if not self.pt_path.exists():
            return 0
        try:
            return max(0, int(float(self.pt_path.read_text(encoding="utf-8-sig").strip())))
        except Exception:
            return 0

    def add_playtime(self, delta: int) -> int:
        val = self.get_playtime() + max(0, delta)
        _atomic_write(self.pt_path, f"{val}\n")
        return val

    def title_of(self, key: str) -> str:
        for it in self.schema:
            if it["name"] == key:
                dn = it.get("displayName", key)
                return dn.get("english", key) if isinstance(dn, dict) else str(dn)
        return key

    def desc_of(self, key: str) -> str:
        for it in self.schema:
            if it["name"] == key:
                ds = it.get("description", "")
                return ds.get("english", "") if isinstance(ds, dict) else str(ds)
        return ""

    def is_hidden(self, key: str) -> bool:
        for it in self.schema:
            if it["name"] == key:
                return bool(int(it.get("hidden", 0)))
        return False


class CoreBridge(StandaloneBridge):
    """Uses gse_core so custom test_config.json paths & achievements_toggle.txt stay synced."""

    def __init__(self) -> None:
        assert _core is not None
        self.paths = _core.resolve_paths(_core.load_config())
        self.appid = self.paths.appid
        self.ach_path = self.paths.gse_achievements_path
        self.pt_path = self.paths.gse_playtime_path
        self.schema = _core.load_schema(self.paths)
        self.progress = _core.load_progress(self.paths, self.schema)

    def unlock(self, key: str) -> bool:
        assert _core is not None
        self.progress = _core.load_progress(self.paths, self.schema)
        if _core.is_achievement_earned(self.progress.get(key)):
            return False
        self.progress[key] = {"earned": True, "earned_time": int(time.time())}
        _core.save_progress(self.paths, self.progress, sync_txt=True, schema=self.schema)
        return True

    def get_playtime(self) -> int:
        assert _core is not None
        return _core.load_playtime(self.paths)

    def add_playtime(self, delta: int) -> int:
        assert _core is not None
        cur = _core.load_playtime(self.paths)
        return _core.save_playtime(self.paths, cur + max(0, delta), sync_txt=True)


def make_bridge() -> StandaloneBridge:
    return CoreBridge() if _core is not None else StandaloneBridge()


def main() -> int:
    use_color = _core.enable_ansi_colors() if _core else (sys.stdout.isatty() and os.name != "nt")

    def c(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if use_color else text

    bridge = make_bridge()
    started_at = time.time()
    shards = 0
    has_relic = False
    visited: set[int] = set()
    sectors = {
        1: ("Glass Atrium", "Sunbeams refract through silent brass pendulums."),
        2: ("Pendulum Foundry", "Molten gears cool beneath humming conveyor rails."),
        3: ("Archive of Seconds", "Shelves of tiny hourglasses whisper half-remembered times."),
        4: ("Hall of Mirrors", "Wait... a faint draft slips behind the tall mirror. (Try typing 'mirror', 'chronos', or 'cafe'!)"),
    }

    def toast(key: str) -> None:
        title = bridge.title_of(key)
        desc = bridge.desc_of(key)
        width = max(56, len(title) + 28, len(desc) + 6)
        border = "=" * width
        print()
        print(c("1;33", f"+{border}+"))
        print(c("1;33", f"|  * ACHIEVEMENT UNLOCKED: {title:<{width - 27}}|"))
        print(c("36", f"|  {desc:<{width - 2}}|"))
        print(c("90", f"|  Saved -> {str(bridge.ach_path):<{width - 11}}|") if len(str(bridge.ach_path)) < width - 11 else c("90", f"|  Saved to GSE Saves ({bridge.appid})"))
        print(c("1;33", f"+{border}+"))
        print()

    def award(key: str) -> None:
        if bridge.unlock(key):
            toast(key)
            # Check Platinum auto-unlock when all 11 other achievements are earned
            others = [it["name"] for it in bridge.schema if it["name"] != "ACH_PLATINUM"]
            if all(bridge.is_earned(k) for k in others) and not bridge.is_earned("ACH_PLATINUM"):
                if bridge.unlock("ACH_PLATINUM"):
                    toast("ACH_PLATINUM")

    print(c("1;36", r"""
   ______ __  __ ____   ____   _   __ ____   _____
  / ____// / / // __ \ / __ \ / | / // __ \ / ___/
 / /    / /_/ // /_/ // / / //  |/ // / / / \__ \
/ /___ / __  // _, _// /_/ // /|  // /_/ / ___/ /
\____//_/ /_//_/ |_| \____//_/ |_/ \____/ /____/   SANDBOX
"""))
    print(c("90", f"  Fake Steam Game (AppID {bridge.appid})  |  GSE Save: {bridge.ach_path}"))
    print()

    # Boot achievement!
    award("ACH_FIRST_BOOT")

    while True:
        unlocked = sum(1 for it in bridge.schema if bridge.is_earned(it["name"]))
        total = len(bridge.schema)
        print(c("1", f"--- Vault Hub ---  Shards: {shards} | Relic: {'YES' if has_relic else 'no'} | Sectors: {len(visited)}/4 | Achievements: {unlocked}/{total} | Playtime: {bridge.get_playtime()}"))
        print("  [1] Mine Chronos Shard   (tip: type 'm5' to mine 5 at once)")
        print("  [2] Explore Vault Sector (1-4)")
        print("  [3] Craft Temporal Relic (costs 5 shards)")
        print("  [4] Sprint Trial         (type a short code in < 10s)")
        print("  [5] Clockwork Wave       (dodge 2 attacks without getting hit)")
        print("  [6] Fight Boss           (Clockwork Sovereign)")
        print("  [T] Add +5 to playtime.txt   [A] View achievements   [Q] Save & Quit")
        print()
        try:
            choice = input(c("36", "chronos> ")).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not choice:
            continue
        if choice in {"q", "quit", "exit"}:
            elapsed = max(1, int((time.time() - started_at) // 60))
            total_pt = bridge.add_playtime(elapsed)
            print(c("32", f"Session saved (+{elapsed} -> playtime={total_pt}). Thanks for testing!"))
            break

        if choice in {"1", "m", "mine"}:
            gain = 1
            shards += gain
            print(c("33", f"  * Clink! You mined {gain} Chronos Shard (total: {shards})."))
            award("ACH_FIRST_SPARK")
            if shards >= 10:
                award("ACH_SHARD_SEEKER")
        elif choice == "m5":
            shards += 5
            print(c("33", f"  * Jackpot! You mined 5 Chronos Shards (total: {shards})."))
            award("ACH_FIRST_SPARK")
            if shards >= 10:
                award("ACH_SHARD_SEEKER")

        elif choice in {"2", "explore"}:
            unvisited = [s for s in (1, 2, 3, 4) if s not in visited]
            pick = input(f"  Choose sector 1-4 (Enter = next {unvisited[0] if unvisited else 'random'}): ").strip()
            sec = int(pick) if pick in {"1", "2", "3", "4"} else (unvisited[0] if unvisited else random.randint(1, 4))
            visited.add(sec)
            name, flavor = sectors[sec]
            print(c("36", f"  -> Sector {sec}: {name}"))
            print(f"     {flavor}")
            if len(visited) == 4:
                award("ACH_CARTOGRAPHER")

        elif choice in {"3", "craft"}:
            if has_relic:
                print("  You already forged the Temporal Relic!")
            elif shards < 5:
                print(c("33", f"  Need 5 shards to craft a Temporal Relic (you have {shards}). Try 'm5'!"))
            else:
                shards -= 5
                has_relic = True
                print(c("32", "  * Whirrr! You forged the Temporal Relic! (+2x boss damage)"))
                award("ACH_TINKERER")

        elif choice in {"4", "sprint"}:
            code = random.choice(["tick", "gear", "flux", "warp", "sync"])
            print(c("33", f"  SPRINT! Type '{code}' in under 10 seconds:"))
            t0 = time.perf_counter()
            ans = input("  > ").strip().lower()
            dt = time.perf_counter() - t0
            if ans == code and dt < 10.0:
                print(c("32", f"  Blazing fast! Completed in {dt:.2f}s!"))
                award("ACH_BLINK_SPEEDRUN")
            elif ans != code:
                print(c("31", f"  Oops, typed '{ans}' instead of '{code}'. Try again!"))
            else:
                print(c("33", f"  Took {dt:.2f}s (need < 10.0s). Try again!"))

        elif choice in {"5", "wave"}:
            print("  Clockwork Drones incoming! Counter their telegraphed swings:")
            prompts = [
                ("Drone sweeps HIGH — type [d]uck or [j]ump: ", "d"),
                ("Drone lunges LOW  — type [d]uck or [j]ump: ", "j"),
            ]
            hits = 0
            for q, expected in prompts:
                ans = input(f"  {q}").strip().lower()
                if ans.startswith(expected):
                    print(c("32", "    Dodged!"))
                else:
                    print(c("31", "    Grazed!"))
                    hits += 1
            if hits == 0:
                print(c("32", "  Flawless wave! Zero damage taken!"))
                award("ACH_UNTOUCHABLE")
            else:
                print(c("33", f"  Survived with {hits} hit(s). Try again for zero hits!"))

        elif choice in {"6", "boss"}:
            hp = 12
            dmg = 6 if has_relic else 4
            print(c("1;31", f"  *** CLOCKWORK SOVEREIGN AWAKENS (HP: {hp}) ***"))
            while hp > 0:
                act = input(f"  Boss HP: {hp} | Press Enter to strike ({dmg} dmg) or 'f' to flee: ").strip().lower()
                if act == "f":
                    print("  You slipped back into the Vault Hub.")
                    break
                hp = max(0, hp - dmg)
                print(c("33", f"    CRACK! Dealt {dmg} damage! (Boss HP: {hp})"))
            if hp == 0:
                print(c("1;32", "  VICTORY! The Clockwork Sovereign shatters into golden gears!"))
                award("ACH_BOSS_SLAYER")

        # Secret commands for the 3 hidden achievements!
        elif choice == "chronos":
            print(c("35", "  [OVERRIDE ACCEPTED] Midnight Protocol engaged..."))
            award("ACH_MIDNIGHT_PROTOCOL")
        elif choice == "mirror":
            print(c("35", "  You step through Sector 4's frosted glass into a quiet developer room..."))
            award("ACH_BEHIND_CURTAIN")
        elif choice in {"cafe", "café"}:
            print(c("35", '  A warm espresso awaits at Café "Naïve" & Co. — 100% pure Unicode!'))
            award("ACH_UNICODE_CAFE")

        elif choice in {"t", "time"}:
            nv = bridge.add_playtime(5)
            print(c("32", f"  playtime.txt updated -> {nv}"))

        elif choice in {"a", "ach", "achievements"}:
            print()
            for idx, it in enumerate(bridge.schema, start=1):
                k = it["name"]
                earned = bridge.is_earned(k)
                hid = bridge.is_hidden(k)
                mark = c("32", "[x]") if earned else c("90", "[ ]")
                if hid and not earned:
                    print(f"  {idx:2d}. {mark} [HIDDEN] ??? (keep exploring Sector 4!)")
                else:
                    tag = " [HIDDEN]" if hid else ""
                    print(f"  {idx:2d}. {mark} {bridge.title_of(k)}{tag} — {bridge.desc_of(k)}")
            print()
        else:
            print(c("90", "  Unknown action. Pick 1-6, m5, T, A, or Q (or discover a secret word!)."))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
