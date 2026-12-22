"""Checks for the status-free pipeline. Run from the repo root.

A game is managed when its store directory holds metadata.json and progress.json.
Nothing may gate on games.json's status field, and reset.py must revert from the
deployment record rather than from a status value.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import achievement_store
import build
import reset

fails = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


tmp = Path(tempfile.mkdtemp())
store = tmp / "Achievements"
write_json(store / "111" / "metadata.json", {"appid": "111", "name": "Alpha", "html_file": "Alpha.html"})
write_json(store / "111" / "progress.json", {"A": {"earned": True, "earned_time": 5}})
write_json(store / "222" / "metadata.json", {"appid": "222", "name": "Beta", "html_file": "Beta.html"})
write_json(store / "333" / "progress.json", {"B": {"earned": False, "earned_time": 0}})

# --- managed definition
check("metadata + progress -> managed", achievement_store.is_managed_store_dir(store / "111"))
check("metadata only -> not managed", not achievement_store.is_managed_store_dir(store / "222"))
check("progress only -> not managed", not achievement_store.is_managed_store_dir(store / "333"))
check("missing dir -> not managed", not achievement_store.is_managed_store_dir(store / "999"))

records = achievement_store.scan_store_records(store)
by_id = {r["appid"]: r for r in records}
check("scan sees all three dirs", len(records) == 3, str(len(records)))
check("scan managed flag", by_id["111"]["managed"] and not by_id["222"]["managed"] and not by_id["333"]["managed"])
check("scan keeps name and html_file", by_id["111"]["name"] == "Alpha" and by_id["111"]["html_file"] == "Alpha.html")
check("scan appid falls back to dir name", by_id["333"]["appid"] == "333")
check("scan on missing root is empty", achievement_store.scan_store_records(tmp / "nope") == [])

# --- games.json lookups
games = {
    "111": {"name": "Alpha", "appid": 111, "status": "active"},
    "pending_X": {"name": "Gamma", "appid": 444, "status": "scanned"},
}
check("record by key", build._find_game_record(games, "111")["name"] == "Alpha")
check("record by appid value", build._find_game_record(games, "444")["name"] == "Gamma")
check("record missing -> {}", build._find_game_record(games, "777") == {})
check("record with empty appid -> {}", build._find_game_record(games, "") == {})

# --- page filename precedence
check(
    "store html_file wins",
    build._html_file_for({"html_file": "from_games.json.html"}, {"html_file": "Alpha.html"}, "Alpha") == "Alpha.html",
)
check(
    "games.json html_file is the fallback",
    build._html_file_for({"html_file": "From_Games.html"}, {}, "Alpha") == "From_Games.html",
)
check(
    "sanitized title is the last resort",
    build._html_file_for({}, {}, "Some Game: Name") == "Some_Game__Name.html",
)

# --- reset reverts the recorded paths
game_dir = tmp / "games" / "Alpha_Data" / "Plugins" / "x86_64"
game_dir.mkdir(parents=True)
deployed = game_dir / "steam_api64.dll"
original = game_dir / "api_old" / "steam_api64.dll"
tracking = game_dir / "api_new" / "steam_api64.dll"
original.parent.mkdir(parents=True)
tracking.parent.mkdir(parents=True)
deployed.write_bytes(b"emulator")
original.write_bytes(b"original")
tracking.write_bytes(b"emulator")
settings = tmp / "games" / "Alpha" / "steam_settings"
settings.mkdir(parents=True)
(settings / "steam_appid.txt").write_text("111", encoding="utf-8")
appid_beside_exe = tmp / "games" / "Alpha" / "steam_appid.txt"
appid_beside_exe.write_text("111", encoding="utf-8")

deployment = {
    "deployed_at": "2026-12-22T00:00:00+00:00",
    "game_root": str(tmp / "games" / "Alpha"),
    "exe_dir": str(tmp / "games" / "Alpha"),
    "steam_settings": str(settings),
    "binaries": [{"path": str(deployed), "mode": "64"}],
    "created_files": [str(settings / "steam_appid.txt"), str(appid_beside_exe)],
}

restored, removed, cleaned, settings_deleted = reset.revert_recorded_deployment(deployment, True)
check("original DLL restored", deployed.read_bytes() == b"original")
check("api_old purged", not original.parent.exists())
check("api_new purged", not tracking.parent.exists())
check("created appid files removed", not appid_beside_exe.exists() and not (settings / "steam_appid.txt").exists())
check("steam_settings deleted when asked", not settings.exists() and settings_deleted == 1)
check("counters", (restored, removed, cleaned) == (1, 3, 2), str((restored, removed, cleaned)))

# steam_settings is kept when the user says no
settings2 = tmp / "games" / "Beta" / "steam_settings"
settings2.mkdir(parents=True)
(settings2 / "steam_appid.txt").write_text("222", encoding="utf-8")
deployment2 = {"steam_settings": str(settings2), "binaries": [], "created_files": []}
r2 = reset.revert_recorded_deployment(deployment2, False)
check("steam_settings kept when not asked", settings2.exists() and r2[3] == 0, str(r2))

# --- the record survives a round trip through games.json
record = {"name": "Alpha", "appid": 111, "status": "active", "deployment": deployment}
round_tripped = json.loads(json.dumps(record))
check("deployment record round-trips", round_tripped["deployment"]["binaries"][0]["path"] == str(deployed))

print()
if fails:
    print(f"{len(fails)} FAILED: {', '.join(fails)}")
    sys.exit(1)
print("all checks passed")
