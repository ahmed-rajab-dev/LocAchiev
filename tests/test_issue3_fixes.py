"""Behaviour checks for the issue #3 fixes. Run from the repo root."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import build
import scan_games
import achievement_store

fails = []

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)

tmp = Path(tempfile.mkdtemp())
done = tmp / "_OUTPUT_DONE"
(done / "Brotato" / "cover").mkdir(parents=True)
(done / "Brotato" / "cover" / "cover.jpg").write_bytes(b"x")
(done / "Cuphead").mkdir()
(done / "Chill Pulse").mkdir()

# --- item 2: empty record must not resolve to another game's folder
check("empty record -> None", build.find_game_done_folder(done, {}) is None)
check("empty record creates nothing", build.get_or_create_game_done_folder(done, {}) is None)
before = sorted(p.name for p in done.iterdir())
build.get_or_create_game_done_folder(done, {})
check("no folder littered for empty record", sorted(p.name for p in done.iterdir()) == before)

# short names must not hit the substring tier
check("2-char name -> None", build.find_game_done_folder(done, {"name": "UP"}) is None)

# exact match still works
check("exact match", build.find_game_done_folder(done, {"name": "Cuphead"}).name == "Cuphead")
check("safe-name match", build.find_game_done_folder(done, {"name": "Chill Pulse"}).name == "Chill Pulse")

# real substring match still works (>=3 chars, unique)
check("substring match", build.find_game_done_folder(done, {"name": "Brotato Deluxe"}).name == "Brotato")

# get_or_create still creates for a genuinely new named game
made = build.get_or_create_game_done_folder(done, {"name": "New Game"})
check("creates for new named game", made is not None and made.exists() and made.name == "New_Game")

# --- item 12: JSON embedded in a script must not close the element
payload = [{"description": "</script><img src=x onerror=alert(1)>"}]
enc = build._json_for_script(payload)
check("escapes </", "</script>" not in enc and "<\\/" in enc)
check("still valid JSON", json.loads(enc) == payload)

# --- item 6: AppID validation
check("480 rejected", scan_games.validate_appid(480, "Party Animals", {}) is not None)
check("not_found rejected",
      scan_games.validate_appid(1234, "Some Game", {"api_status": "not_found"}) is not None)
check("offline (empty meta) not rejected",
      scan_games.validate_appid(1234, "Some Game", {}) is None)
check("matching name accepted",
      scan_games.validate_appid(1234, "Hollow Knight", {"api_status": "ok", "steam_name": "Hollow Knight"}) is None)
check("mismatched name rejected",
      scan_games.validate_appid(1234, "Party Animals", {"api_status": "ok", "steam_name": "Spacewar"}) is not None)

# --- item 5: store writes schema.json even when the array is not longer
store = tmp / "store"
raw_schema = tmp / "achievements.json"
raw_schema.write_text(json.dumps([{"name": "ACH_ONE"}, {"name": "ACH_TWO"}]), encoding="utf-8")
progress = tmp / "progress.json"
progress.write_text(json.dumps({"ACH_ONE": {"earned": True}}), encoding="utf-8")
achievement_store.save_game_achievements(
    store, "999", game_name="Test Game", html_file="Test_Game.html",
    gse_ach_path=progress, raw_schema_path=raw_schema,
)
check("schema.json written", (store / "999" / "schema.json").exists())

# --- item 10: a corrupt source playtime is never persisted
pt = tmp / "playtime.txt"
pt.write_text("not-a-number", encoding="utf-8")
achievement_store.save_game_achievements(
    store, "999", game_name="Test Game", gse_ach_path=progress,
    raw_schema_path=raw_schema, playtime_path=pt,
)
stored_pt = store / "999" / "playtime.txt"
check("corrupt playtime not stored", not stored_pt.exists())

pt.write_text("12.5", encoding="utf-8")
achievement_store.save_game_achievements(
    store, "999", game_name="Test Game", gse_ach_path=progress,
    raw_schema_path=raw_schema, playtime_path=pt,
)
check("valid playtime stored", stored_pt.exists() and stored_pt.read_text() == "12.5")

print()
print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
