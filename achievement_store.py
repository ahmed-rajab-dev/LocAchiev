import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path


def get_store_paths(base_dir: Path):
    """
    Returns (local_store_root, appdata_store_root) for persistent achievement storage.
    """
    local_root = Path(base_dir) / "LocAchiev_Data" / "Achievements"

    appdata = os.environ.get("APPDATA")
    if appdata:
        appdata_base = Path(appdata)
    else:
        appdata_base = Path.home() / "AppData" / "Roaming"

    appdata_root = appdata_base / "LocAchievs" / "UserData" / "Achievements"
    return local_root, appdata_root


def is_achievement_earned(entry) -> bool:
    """
    Returns True if a GSE achievement entry represents an unlocked achievement.
    """
    if not isinstance(entry, dict):
        return False
    return entry.get("earned") is True or (entry.get("earned_time") or 0) > 0


def count_unlocked(progress_data) -> tuple[int, int]:
    """
    Returns (unlocked_count, total_count) from a progress dict.
    """
    if not isinstance(progress_data, dict):
        return 0, 0
    unlocked = sum(1 for v in progress_data.values() if is_achievement_earned(v))
    return unlocked, len(progress_data)


def _read_json_safe(path: Path, default):
    if not path or not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json_safe(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def merge_progress_dicts(dict_a: dict, dict_b: dict) -> dict:
    """
    Merges two GSE achievement progress dictionaries, preserving the most
    comprehensive state (union of all unlocked achievements and highest progress).
    """
    if not isinstance(dict_a, dict):
        dict_a = {}
    if not isinstance(dict_b, dict):
        dict_b = {}

    merged = {}
    all_keys = set(dict_a.keys()) | set(dict_b.keys())

    for key in sorted(all_keys):
        val_a = dict_a.get(key)
        val_b = dict_b.get(key)

        if not isinstance(val_a, dict):
            if isinstance(val_b, dict):
                merged[key] = dict(val_b)
            continue
        if not isinstance(val_b, dict):
            merged[key] = dict(val_a)
            continue

        earned_a = is_achievement_earned(val_a)
        earned_b = is_achievement_earned(val_b)

        if earned_a and not earned_b:
            merged[key] = dict(val_a)
        elif earned_b and not earned_a:
            merged[key] = dict(val_b)
        elif earned_a and earned_b:
            # Both earned: start from the richer entry and keep earliest valid earned_time
            base = dict(val_a) if len(val_a) >= len(val_b) else dict(val_b)
            t_a = val_a.get("earned_time") or 0
            t_b = val_b.get("earned_time") or 0
            if t_a > 0 and t_b > 0:
                base["earned_time"] = min(t_a, t_b)
            else:
                base["earned_time"] = max(t_a, t_b)
            base["earned"] = True
            merged[key] = base
        else:
            # Neither earned: keep whichever has higher progress or more metadata
            prog_a = val_a.get("progress") or 0
            prog_b = val_b.get("progress") or 0
            if prog_b > prog_a:
                merged[key] = dict(val_b)
            elif prog_a > prog_b:
                merged[key] = dict(val_a)
            else:
                merged[key] = dict(val_a) if len(val_a) >= len(val_b) else dict(val_b)

    return merged


def _copy_missing_icons(src_icons_dir: Path, dst_icons_dir: Path) -> int:
    if not src_icons_dir or not src_icons_dir.exists() or not src_icons_dir.is_dir():
        return 0
    dst_icons_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for item in src_icons_dir.iterdir():
        if item.is_file() and item.stat().st_size > 0:
            target = dst_icons_dir / item.name
            if not target.exists() or target.stat().st_size == 0:
                shutil.copy2(item, target)
                copied += 1
    return copied


def _read_playtime(path: Path) -> float:
    if not path or not path.exists():
        return -1.0
    try:
        return float(path.read_text(encoding="utf-8").strip())
    except Exception:
        return -1.0


STORE_REQUIRED_FILES = ("metadata.json", "progress.json")


def is_managed_store_dir(store_dir: Path) -> bool:
    """
    True when a store directory holds metadata.json and progress.json.

    This is the only definition of "a game the tool manages". Nothing in the
    pipeline reads a status field out of games.json to decide what to build.
    """
    directory = Path(store_dir)
    return all((directory / name).is_file() for name in STORE_REQUIRED_FILES)


def scan_store_records(local_root: Path) -> list[dict]:
    """
    Describes every AppID directory under local_root.

    Each record carries appid, name, html_file, achievement counts, the store path
    and a `managed` flag from is_managed_store_dir(). A directory without a usable
    metadata.json is still listed (managed=False) so a caller can report it rather
    than pretend it does not exist.
    """
    records = []
    root = Path(local_root)
    try:
        store_dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.name)
    except OSError:
        return records

    for store_dir in store_dirs:
        meta = _read_json_safe(store_dir / "metadata.json", {})
        if not isinstance(meta, dict):
            meta = {}
        records.append(
            {
                "appid": str(meta.get("appid") or store_dir.name).strip(),
                "name": str(meta.get("name") or "").strip(),
                "html_file": str(meta.get("html_file") or "").strip(),
                "unlocked_count": meta.get("unlocked_count", 0),
                "total_count": meta.get("total_count", 0),
                "store_dir": str(store_dir),
                "managed": is_managed_store_dir(store_dir),
            }
        )
    return records


def save_game_achievements(
    store_root: Path,
    app_id: str,
    game_name: str = "",
    html_file: str = "",
    gse_ach_path: Path = None,
    raw_schema_path: Path = None,
    img_dir: Path = None,
    playtime_path: Path = None,
    progress_override: dict = None,
    schema_override: list = None,
) -> tuple[bool, str]:
    """
    Stores or updates a game's achievement data inside store_root/<app_id>/.
    Returns (changed_or_created, action_label) where action_label is 'created', 'updated', or 'unchanged'.
    """
    app_id = str(app_id).strip()
    if not app_id:
        return False, "skipped"

    game_dir = store_root / app_id
    existed_before = (game_dir / "progress.json").exists()

    progress_file = game_dir / "progress.json"
    schema_file = game_dir / "schema.json"
    meta_file = game_dir / "metadata.json"
    icons_dir = game_dir / "icons"
    stored_playtime = game_dir / "playtime.txt"

    existing_progress = _read_json_safe(progress_file, {})
    incoming_progress = progress_override if isinstance(progress_override, dict) else _read_json_safe(gse_ach_path, {})

    if not incoming_progress and not existing_progress:
        return False, "skipped"

    merged_progress = merge_progress_dicts(existing_progress, incoming_progress)
    progress_changed = (merged_progress != existing_progress) or not existed_before

    if progress_changed:
        _write_json_safe(progress_file, merged_progress)

    # Schema (raw steam_settings/achievements.json)
    existing_schema = _read_json_safe(schema_file, [])
    incoming_schema = schema_override if isinstance(schema_override, list) else _read_json_safe(raw_schema_path, [])
    schema_changed = False
    if isinstance(incoming_schema, list) and len(incoming_schema) > 0:
        # Also write when the store has no schema yet: a missing schema.json is what
        # makes build.py fall back to a raw_path that only exists on the owner's machine.
        if (
            not isinstance(existing_schema, list)
            or len(existing_schema) == 0
            or len(incoming_schema) > len(existing_schema)
        ):
            _write_json_safe(schema_file, incoming_schema)
            existing_schema = incoming_schema
            schema_changed = True

    # Icons
    icons_copied = _copy_missing_icons(img_dir, icons_dir)

    # Playtime
    playtime_changed = False
    if playtime_path and playtime_path.exists():
        inc_pt = _read_playtime(playtime_path)
        cur_pt = _read_playtime(stored_playtime)
        # A corrupt source playtime reads as -1.0; never persist that as a real value.
        if inc_pt >= 0 and (not stored_playtime.exists() or inc_pt > cur_pt):
            game_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(playtime_path, stored_playtime)
            playtime_changed = True

    # Metadata
    existing_meta = _read_json_safe(meta_file, {})
    unlocked, total = count_unlocked(merged_progress)
    if total == 0 and isinstance(existing_schema, list):
        total = len(existing_schema)

    new_meta = {
        "appid": app_id,
        "name": game_name or existing_meta.get("name", ""),
        "html_file": html_file or existing_meta.get("html_file", ""),
        "unlocked_count": unlocked,
        "total_count": total,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    meta_meaningful_change = (
        new_meta["name"] != existing_meta.get("name")
        or new_meta["html_file"] != existing_meta.get("html_file")
        or new_meta["unlocked_count"] != existing_meta.get("unlocked_count")
        or new_meta["total_count"] != existing_meta.get("total_count")
        or not meta_file.exists()
    )

    if progress_changed or schema_changed or icons_copied > 0 or playtime_changed or meta_meaningful_change:
        _write_json_safe(meta_file, new_meta)
        return True, ("created" if not existed_before else "updated")

    return False, "unchanged"


def _sync_pair(dir_local: Path, dir_appdata: Path) -> str:
    """
    Bidirectionally syncs a single <app_id> directory between local and AppData stores
    based on the most comprehensive data across both.
    Note: Achievement icons (icons/) are kept strictly in the local store and are
    never synced to AppData.
    Returns: 'synced_to_appdata', 'synced_to_local', 'merged_both', or 'in_sync'.
    """
    local_exists = (dir_local / "progress.json").exists() or (dir_local / "schema.json").exists()
    appdata_exists = (dir_appdata / "progress.json").exists() or (dir_appdata / "schema.json").exists()

    syncable_files = ("progress.json", "schema.json", "metadata.json", "playtime.txt")

    if local_exists and not appdata_exists:
        dir_appdata.mkdir(parents=True, exist_ok=True)
        for fname in syncable_files:
            src = dir_local / fname
            if src.exists():
                shutil.copy2(src, dir_appdata / fname)
        return "synced_to_appdata"

    if appdata_exists and not local_exists:
        dir_local.mkdir(parents=True, exist_ok=True)
        for fname in syncable_files:
            src = dir_appdata / fname
            if src.exists():
                shutil.copy2(src, dir_local / fname)
        return "synced_to_local"

    # Both exist: merge to the most comprehensive state
    prog_local = _read_json_safe(dir_local / "progress.json", {})
    prog_appdata = _read_json_safe(dir_appdata / "progress.json", {})
    merged_prog = merge_progress_dicts(prog_local, prog_appdata)

    local_changed = merged_prog != prog_local
    appdata_changed = merged_prog != prog_appdata

    if local_changed:
        _write_json_safe(dir_local / "progress.json", merged_prog)
    if appdata_changed:
        _write_json_safe(dir_appdata / "progress.json", merged_prog)

    # Schema
    schema_local = _read_json_safe(dir_local / "schema.json", [])
    schema_appdata = _read_json_safe(dir_appdata / "schema.json", [])
    len_l = len(schema_local) if isinstance(schema_local, list) else 0
    len_a = len(schema_appdata) if isinstance(schema_appdata, list) else 0
    best_schema = schema_local if len_l >= len_a else schema_appdata

    if len_l > len_a:
        _write_json_safe(dir_appdata / "schema.json", best_schema)
        appdata_changed = True
    elif len_a > len_l:
        _write_json_safe(dir_local / "schema.json", best_schema)
        local_changed = True

    # Playtime
    pt_l = _read_playtime(dir_local / "playtime.txt")
    pt_a = _read_playtime(dir_appdata / "playtime.txt")
    if pt_l > pt_a and (dir_local / "playtime.txt").exists():
        shutil.copy2(dir_local / "playtime.txt", dir_appdata / "playtime.txt")
        appdata_changed = True
    elif pt_a > pt_l and (dir_appdata / "playtime.txt").exists():
        shutil.copy2(dir_appdata / "playtime.txt", dir_local / "playtime.txt")
        local_changed = True

    # Metadata
    if local_changed or appdata_changed or not (dir_local / "metadata.json").exists() or not (dir_appdata / "metadata.json").exists():
        meta_l = _read_json_safe(dir_local / "metadata.json", {})
        meta_a = _read_json_safe(dir_appdata / "metadata.json", {})
        unlocked, total = count_unlocked(merged_prog)
        if total == 0 and isinstance(best_schema, list):
            total = len(best_schema)

        merged_meta = {
            "appid": dir_local.name,
            "name": meta_l.get("name") or meta_a.get("name") or "",
            "html_file": meta_l.get("html_file") or meta_a.get("html_file") or "",
            "unlocked_count": unlocked,
            "total_count": total,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if local_changed or not (dir_local / "metadata.json").exists():
            _write_json_safe(dir_local / "metadata.json", merged_meta)
        if appdata_changed or not (dir_appdata / "metadata.json").exists():
            _write_json_safe(dir_appdata / "metadata.json", merged_meta)

    if local_changed and appdata_changed:
        return "merged_both"
    if local_changed:
        return "synced_to_local"
    if appdata_changed:
        return "synced_to_appdata"
    return "in_sync"


def sync_achievement_stores(local_root: Path, appdata_root: Path) -> dict:
    """
    Compares local_root and appdata_root and bidirectionally syncs every game
    based on the most comprehensive achievement data.
    Returns summary statistics dict.
    """
    local_root.mkdir(parents=True, exist_ok=True)
    appdata_root.mkdir(parents=True, exist_ok=True)

    local_ids = {d.name for d in local_root.iterdir() if d.is_dir()}
    appdata_ids = {d.name for d in appdata_root.iterdir() if d.is_dir()}
    all_ids = sorted(local_ids | appdata_ids)

    stats = {
        "total_games": len(all_ids),
        "synced_to_appdata": 0,
        "synced_to_local": 0,
        "merged_both": 0,
        "in_sync": 0,
        "details": {},
    }

    for app_id in all_ids:
        status = _sync_pair(local_root / app_id, appdata_root / app_id)
        stats[status] += 1
        stats["details"][app_id] = status

    return stats


def load_game_from_store(local_root: Path, app_id: str):
    """
    Loads stored achievement data from local_root/<app_id>/.
    Returns (progress_dict, schema_list, icons_dir, metadata_dict).
    """
    if not app_id:
        return None, None, None, {}
    game_dir = local_root / str(app_id).strip()
    if not game_dir.exists():
        return None, None, None, {}

    progress = _read_json_safe(game_dir / "progress.json", None)
    schema = _read_json_safe(game_dir / "schema.json", None)
    meta = _read_json_safe(game_dir / "metadata.json", {})
    icons_dir = game_dir / "icons"
    return progress, schema, icons_dir, meta


def get_store_achievement_stats(local_root: Path, app_id: str, default_total: int = 0) -> tuple[int, int, int]:
    """
    Calculates (unlocked, total, percentage) from the app's persistent store.
    """
    if not app_id:
        return 0, default_total, 0

    progress, schema, _, _ = load_game_from_store(local_root, str(app_id))
    if isinstance(progress, dict) and len(progress) > 0:
        unlocked, total = count_unlocked(progress)
        if total == 0:
            total = len(schema) if isinstance(schema, list) and len(schema) > 0 else default_total
        pct = round((unlocked / total) * 100) if total > 0 else 0
        return unlocked, total, pct

    return 0, default_total, 0
