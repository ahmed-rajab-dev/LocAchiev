import base64
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from achievement_store import (
    get_store_achievement_stats,
    get_store_paths,
    load_game_from_store,
    save_game_achievements,
    scan_store_records,
    sync_achievement_stores,
)

# Resolve working base directory (works for both .py script and frozen .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent.resolve()
else:
    BASE_DIR = Path(__file__).parent.resolve()

console = Console()

WATCH_STATE_FILENAME = "build_state.json"
# How far find_game_steam_settings() may walk up from a game's raw_path before giving up.
MAX_STEAM_SETTINGS_WALK_UP = 8


def _file_signature(path):
    """
    Returns a compact fingerprint (size + nanosecond mtime) for a file.
    Used by the background watcher to detect unchanged achievement inputs.
    """
    if not path:
        return None
    try:
        stat = Path(path).stat()
        return [int(stat.st_size), int(stat.st_mtime_ns)]
    except OSError:
        return None


def _directory_signature(path):
    """
    Returns a compact fingerprint (file count + total bytes + newest mtime)
    for a directory. Used to detect changed icon sets without hashing every file.
    """
    if not path:
        return None
    directory = Path(path)
    if not directory.is_dir():
        return None

    file_count = 0
    total_size = 0
    newest_mtime = 0
    try:
        for item in directory.iterdir():
            if not item.is_file():
                continue
            stat = item.stat()
            file_count += 1
            total_size += stat.st_size
            newest_mtime = max(newest_mtime, stat.st_mtime_ns)
    except OSError:
        return None
    return [file_count, total_size, newest_mtime]


def _json_for_script(value):
    """
    Serialises a value for inline embedding inside a <script> element.

    json.dumps does not escape "/", so a Steam description containing "</script>"
    would close the block early and break the page. Escaping "</" keeps the payload
    inside the element while staying valid JSON.
    """
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")


def _find_game_record(games, app_id):
    """
    Returns the games.json record for an AppID, matched by key first and then by the
    record's own appid value. Returns {} when games.json has no such entry, which is
    normal: the store is the source of truth and games.json is a lookup that may lag.
    """
    app_id = str(app_id or "").strip()
    if not app_id:
        return {}
    record = games.get(app_id)
    if isinstance(record, dict):
        return record
    for candidate in games.values():
        if isinstance(candidate, dict) and str(candidate.get("appid") or "").strip() == app_id:
            return candidate
    return {}


def _html_file_for(record, store_record, game_name):
    """
    Page filename for a game: store metadata first, games.json second, sanitized
    title last. The store wins because it is written by the run that built the page.
    """
    for value in ((store_record or {}).get("html_file"), (record or {}).get("html_file")):
        value = str(value or "").strip()
        if value:
            return value
    return f"{re.sub(r'[^a-zA-Z0-9]', '_', game_name)}.html"


def _load_store_metadata(local_store_root):
    """
    Maps html_file (lowercase) to the store's own metadata.json record.

    Used for Hall of Fame pages that have no games.json entry, so the card can still
    show the real title, AppID and achievement total instead of a mangled filename.
    """
    meta_by_html = {}
    for store_record in scan_store_records(local_store_root):
        html_file = (store_record.get("html_file") or "").lower()
        if not html_file:
            continue
        meta_by_html.setdefault(
            html_file,
            {
                "name": store_record.get("name") or "",
                "appid": store_record.get("appid") or "",
                "total_achievements": store_record.get("total_count", 0),
            },
        )
    return meta_by_html


def _load_build_state(state_file):
    """Loads the incremental build state dictionary, tolerating missing/corrupt files."""
    try:
        with open(state_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_build_state(state_file, state):
    """Persists the incremental build state so unchanged pages can be skipped."""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    with open(state_file, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False, sort_keys=True)


def download_cover_image(image_url, dest_file):
    """
    Downloads cover banner image locally so games can be viewed completely offline.
    """
    if not image_url or dest_file.exists():
        return dest_file.exists()

    try:
        req = urllib.request.Request(
            image_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            content = resp.read()
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            with open(dest_file, "wb") as f:
                f.write(content)
        return True
    except Exception as e:
        console.print(f"  [dim yellow][IMG-WARN] Failed downloading cover ({dest_file.name}): {e}[/dim yellow]")
        return False


def find_game_done_folder(output_done_dir, game):
    """
    Read-only lookup of the _OUTPUT_DONE/<game> folder that belongs to a game record.

    Returns None when there is no confident match, and never creates a folder, so a
    page without a game record can no longer be pointed at an unrelated game's cover.
    """
    if not output_done_dir or not output_done_dir.exists():
        return None

    name = (game.get("name") or "").strip()
    folder_name = (game.get("folder_name") or "").strip()
    if not name and not folder_name:
        return None

    safe_name = re.sub(r'[^a-zA-Z0-9]', '_', name)
    # Sorted so the match does not depend on filesystem iteration order.
    existing_folders = sorted(
        (d for d in output_done_dir.iterdir() if d.is_dir()),
        key=lambda d: d.name.lower(),
    )

    # 1. Exact match with folder_name or name
    for d in existing_folders:
        d_lower = d.name.lower()
        if folder_name and d_lower == folder_name.lower():
            return d
        if name and (d_lower == name.lower() or d_lower == safe_name.lower()):
            return d

    # 2. Substring match, only for names long enough to mean something
    n_lower = name.lower()
    if len(n_lower) < 3:
        return None
    for d in existing_folders:
        d_lower = d.name.lower()
        if d_lower in n_lower or n_lower in d_lower:
            return d

    return None


def get_or_create_game_done_folder(output_done_dir, game):
    """
    Finds the matching game directory inside _OUTPUT_DONE or creates a safe named one.
    Returns None for a record with no name instead of guessing at a folder.
    """
    found = find_game_done_folder(output_done_dir, game)
    if found is not None:
        return found

    name = (game.get("name") or "").strip()
    if not name:
        return None

    target = output_done_dir / re.sub(r'[^a-zA-Z0-9]', '_', name)
    target.mkdir(parents=True, exist_ok=True)
    return target


def ensure_game_cover_in_output_done(output_done_dir, game):
    """
    Checks if game cover already exists inside _OUTPUT_DONE/<game_folder>/cover/
    If not, downloads it. Returns the relative path for index.html.
    """
    game_folder = get_or_create_game_done_folder(output_done_dir, game)
    if game_folder is None:
        return None, False
    cover_dir = game_folder / "cover"
    cover_file = cover_dir / "cover.jpg"

    rel_path = f"gbe_settings_generator/_OUTPUT_DONE/{game_folder.name}/cover/cover.jpg"

    # Check if cover already exists
    if cover_file.exists():
        return rel_path, False

    # Also check if any existing image is in cover/
    if cover_dir.exists():
        existing_imgs = list(cover_dir.glob("*.jpg")) + list(cover_dir.glob("*.png"))
        if existing_imgs:
            return f"gbe_settings_generator/_OUTPUT_DONE/{game_folder.name}/cover/{existing_imgs[0].name}", False

    # Download if missing and header_image exists
    header_url = game.get("header_image")
    if header_url:
        console.print(f" [dim]Downloading cover for '{game.get('name')}' into {game_folder.name}/cover/...[/dim]")
        if download_cover_image(header_url, cover_file):
            return rel_path, True

    return None, False


def find_game_steam_settings(game):
    """
    Finds the steam_settings directory containing achievements.json.
    Accurately handles Unity games (where steam_settings is located in the game root directory),
    regular games, and fallbacks to _OUTPUT_DONE or _OUTPUT.
    Returns: (raw_achievements_json_path, img_directory_path) or (None, None)
    """
    raw_path_str = game.get("raw_path", "")
    game_name = game.get("name", "")
    app_id = str(game.get("appid", ""))
    safe_name = re.sub(r'[\\/:*?"<>|]', "_", game_name)

    # 1. Search in raw_path and all parent directories up to game root or drive root
    if raw_path_str:
        curr = Path(raw_path_str)
        # Bounded walk-up: a steam_settings folder further up the tree belongs to a
        # different game, so the search must not climb forever.
        for _ in range(MAX_STEAM_SETTINGS_WALK_UP):
            if not curr or curr.parent == curr:
                break
            cand = curr / "steam_settings"
            if cand.exists() and (cand / "achievements.json").exists():
                img_cand = cand / "img"
                if not img_cand.exists() or not img_cand.is_dir():
                    # Fallback to _OUTPUT_DONE for icons if not inside game folder
                    done_img = BASE_DIR / "gbe_settings_generator" / "_OUTPUT_DONE" / safe_name / "steam_settings" / "img"
                    if done_img.exists() and done_img.is_dir():
                        img_cand = done_img
                return cand / "achievements.json", img_cand

            if curr.name.lower() in ["1.games", "games", "steamapps", "common"]:
                break
            curr = curr.parent

    # 2. Fallback: Search in _OUTPUT_DONE/<safe_name>/steam_settings
    done_cand = BASE_DIR / "gbe_settings_generator" / "_OUTPUT_DONE" / safe_name / "steam_settings"
    if done_cand.exists() and (done_cand / "achievements.json").exists():
        return done_cand / "achievements.json", done_cand / "img"

    # 3. Fallback: Search in _OUTPUT/<app_id>/steam_settings
    out_cand = BASE_DIR / "gbe_settings_generator" / "_OUTPUT" / app_id / "steam_settings"
    if out_cand.exists() and (out_cand / "achievements.json").exists():
        return out_cand / "achievements.json", out_cand / "img"

    return None, None


def get_game_achievement_stats(gse_base_path, app_id, default_total=0):
    """
    Calculates unlocked and total achievements from GSE Saves JSON file.
    Returns (unlocked_count, total_count, percentage).
    """
    if not app_id:
        return 0, default_total, 0

    gse_ach_file = gse_base_path / str(app_id) / "achievements.json"
    if gse_ach_file.exists():
        try:
            with open(gse_ach_file, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            if isinstance(data, dict):
                unlocked = sum(
                    1 for v in data.values()
                    if isinstance(v, dict) and (v.get("earned") is True or v.get("earned_time", 0) > 0)
                )
                total = len(data) if len(data) > 0 else default_total
                pct = round((unlocked / total) * 100) if total > 0 else 0
                return unlocked, total, pct
        except Exception:
            pass

    pct = 0
    return 0, default_total, pct


def build_achievements(incremental=False, console_override=None):
    """
    Compiles persistent achievement data into standalone HTML pages and index.html.

    Args:
        incremental: When True (used by the background watcher), pages whose
            progress/schema/icons/template signatures are unchanged since the last
            successful build are skipped instead of being re-encoded and rewritten.
        console_override: Optional rich Console used by the watcher for headless logging.

    Returns:
        dict | None: Cycle statistics, or None when a critical prerequisite is missing.
    """
    global console
    if console_override is not None:
        console = console_override

    console.print(
        Panel.fit(
            "[bold cyan]Achievement Standalone Builder & Web Publisher (Sketch UI)[/bold cyan]\n"
            f"[dim]Base Directory: {BASE_DIR}[/dim]\n"
            f"[dim]Mode: {'Incremental (watcher)' if incremental else 'Full rebuild'}[/dim]",
            border_style="cyan",
        )
    )

    games_json_file = BASE_DIR / "games.json"
    template_file = BASE_DIR / "template.html"
    index_file = BASE_DIR / "index.html"
    output_dir = BASE_DIR / "Hall of Fame"
    output_done_dir = BASE_DIR / "gbe_settings_generator" / "_OUTPUT_DONE"
    local_store_root, appdata_store_root = get_store_paths(BASE_DIR)

    appdata = os.environ.get("APPDATA")
    if appdata:
        gse_base_path = Path(appdata) / "GSE Saves"
    else:
        gse_base_path = Path.home() / "AppData" / "Roaming" / "GSE Saves"

    build_state_file = BASE_DIR / "LocAchiev_Data" / WATCH_STATE_FILENAME
    build_state = _load_build_state(build_state_file) if incremental else {}
    build_state_changed = False

    # -------------------------------------------------------------
    # 0. Check Required Files
    # -------------------------------------------------------------
    missing_files = []
    if not games_json_file.exists():
        missing_files.append(str(games_json_file.name))
    if not template_file.exists():
        missing_files.append(str(template_file.name))

    if missing_files:
        console.print(
            Panel.fit(
                "[bold red]Critical Error: Missing required file(s):[/bold red]\n"
                + "\n".join(f" - {f}" for f in missing_files),
                border_style="red",
            )
        )
        return

    # -------------------------------------------------------------
    # 1. Read main template and games database
    # -------------------------------------------------------------
    console.print("\n[bold cyan][1/6] Loading template and database...[/bold cyan]")
    try:
        with open(template_file, "r", encoding="utf-8") as f:
            template = f.read()
        console.print(" [bold green][OK][/bold green] Template loaded successfully.")
    except Exception as e:
        console.print(f" [bold red][FAILED][/bold red] Error reading template: {e}")
        return

    try:
        with open(games_json_file, "r", encoding="utf-8-sig") as f:
            games = json.load(f)
        console.print(
            f" [bold green][OK][/bold green] Loaded database with {len(games)} game entry(ies)."
        )
    except Exception as e:
        console.print(f" [bold red][FAILED][/bold red] Error reading games.json: {e}")
        return

    games_snapshot = json.dumps(games, sort_keys=True, ensure_ascii=False)

    # -------------------------------------------------------------
    # 2. Import achievement data into the persistent store
    # -------------------------------------------------------------
    console.print("\n[bold cyan][2/6] Updating the persistent store from GSE Saves...[/bold cyan]")
    # Candidates come from both sides: a games.json record may have achievement data
    # waiting in GSE Saves that the store has never seen, and a store directory may
    # exist for a game games.json does not know about. Neither list decides what is
    # built; step 4 asks the store.
    candidates = {}
    for store_record in scan_store_records(local_store_root):
        candidates[store_record["appid"]] = store_record
    for record in games.values():
        if not isinstance(record, dict):
            continue
        record_app_id = str(record.get("appid") or "").strip()
        if not record_app_id:
            continue
        candidates.setdefault(
            record_app_id,
            {
                "appid": record_app_id,
                "name": record.get("name", ""),
                "html_file": record.get("html_file", ""),
                "managed": False,
            },
        )

    console.print(
        f" [bold green][OK][/bold green] Found [bold yellow]{len(candidates)}[/bold yellow] game(s) with an AppID."
    )

    stored_created = 0
    stored_updated = 0
    for app_id, store_record in sorted(candidates.items()):
        game = _find_game_record(games, app_id)
        game_name = store_record.get("name") or game.get("name") or f"AppID {app_id}"
        html_filename = _html_file_for(game, store_record, game_name)

        raw_path, img_path = find_game_steam_settings(game) if game else (None, None)
        gse_ach_path = gse_base_path / app_id / "achievements.json"
        playtime_path = gse_base_path / app_id / "playtime.txt"

        if not gse_ach_path.exists() and not (local_store_root / app_id / "progress.json").exists():
            console.print(
                f"  [dim yellow][SKIP][/dim yellow] {game_name} (AppID: {app_id}): No GSE Saves or stored progress yet."
            )
            continue

        changed, action = save_game_achievements(
            store_root=local_store_root,
            app_id=app_id,
            game_name=game_name,
            html_file=html_filename,
            gse_ach_path=gse_ach_path,
            raw_schema_path=raw_path,
            img_dir=img_path,
            playtime_path=playtime_path,
        )
        if action == "created":
            stored_created += 1
            console.print(f"  [bold green][STORED][/bold green] {game_name} (AppID: {app_id}) -> LocAchiev_Data/Achievements/{app_id}")
        elif action == "updated":
            stored_updated += 1
            console.print(f"  [bold green][UPDATED][/bold green] {game_name} (AppID: {app_id}) -> LocAchiev_Data/Achievements/{app_id}")
        else:
            console.print(f"  [dim][OK][/dim] {game_name} (AppID: {app_id}): Store already up to date.")

    # -------------------------------------------------------------
    # 3. Sync persistent stores (LocAchiev_Data <-> AppData/Roaming)
    # -------------------------------------------------------------
    console.print("\n[bold cyan][3/6] Syncing achievement stores (AppData <-> LocAchiev_Data)...[/bold cyan]")
    console.print(f" [dim]Local Store  : {local_store_root}[/dim]")
    console.print(f" [dim]AppData Store: {appdata_store_root}[/dim]")

    sync_stats = sync_achievement_stores(local_store_root, appdata_store_root)
    console.print(
        f" [bold green][SYNC][/bold green] Total: {sync_stats['total_games']} | "
        f"To AppData: {sync_stats['synced_to_appdata']} | "
        f"To Local: {sync_stats['synced_to_local']} | "
        f"Merged Both: {sync_stats['merged_both']} | "
        f"In Sync: {sync_stats['in_sync']}"
    )

    # -------------------------------------------------------------
    # 4. Build HTML pages for every managed game in the store
    # -------------------------------------------------------------
    # The store decides what gets built. A directory holding metadata.json and
    # progress.json is a managed game; no status value is consulted anywhere.
    store_records = scan_store_records(local_store_root)
    managed_games = [r for r in store_records if r.get("managed")]
    console.print(
        f" [bold green][OK][/bold green] Store reports [bold yellow]{len(managed_games)}[/bold yellow] managed game(s)."
    )

    processed = 0
    unchanged = 0
    skipped = 0

    if managed_games:
        console.print("\n[bold cyan][4/6] Building achievement pages from LocAchiev_Data...[/bold cyan]")
        for store_record in managed_games:
            app_id = store_record["appid"]
            game = _find_game_record(games, app_id)
            game_name = store_record.get("name") or game.get("name") or f"AppID {app_id}"
            console.print(f"\n [bold yellow]--- Processing: {game_name} (AppID: {app_id}) ---[/bold yellow]")

            progress_data, schema_data, store_icons_dir, _ = load_game_from_store(local_store_root, app_id)
            raw_path, fallback_img_path = find_game_steam_settings(game) if game else (None, None)

            if not isinstance(progress_data, dict) or len(progress_data) == 0:
                console.print(f"  [bold red][ERROR][/bold red] Stored progress.json not found for: {game_name} (AppID: {app_id})")
                skipped += 1
                continue

            if not isinstance(schema_data, list) or len(schema_data) == 0:
                if raw_path and raw_path.exists():
                    try:
                        with open(raw_path, "r", encoding="utf-8-sig") as f:
                            schema_data = json.load(f)
                    except Exception:
                        schema_data = None

            if not isinstance(schema_data, list) or len(schema_data) == 0:
                console.print(f"  [bold red][ERROR][/bold red] Achievement schema not found for: {game_name}")
                skipped += 1
                continue

            img_path = store_icons_dir if (store_icons_dir and store_icons_dir.exists() and any(store_icons_dir.iterdir())) else fallback_img_path

            html_filename = _html_file_for(game, store_record, game_name)
            out_file = output_dir / html_filename
            page_signature = None

            if incremental:
                store_dir = local_store_root / app_id
                page_signature = {
                    "template": _file_signature(template_file),
                    "progress": _file_signature(store_dir / "progress.json"),
                    "schema": _file_signature(store_dir / "schema.json"),
                    "icons": _directory_signature(img_path),
                }
                if out_file.exists() and build_state.get(app_id) == page_signature:
                    console.print(
                        f"  [dim green][SKIP][/dim green] {game_name}: inputs unchanged since the last build."
                    )
                    unchanged += 1
                    continue

            json_content = _json_for_script(progress_data)
            raw_content = _json_for_script(schema_data)

            # Base64 icon embedding
            icon_map = {}
            if img_path and img_path.exists() and img_path.is_dir():
                file_count = 0
                for img_file in img_path.iterdir():
                    if img_file.is_file():
                        try:
                            with open(img_file, "rb") as bf:
                                b64 = base64.b64encode(bf.read()).decode("utf-8")
                            ext = img_file.suffix.lstrip(".").lower()
                            if ext == "jpg":
                                ext = "jpeg"
                            mime = f"image/{ext}"
                            icon_map[img_file.name.lower()] = f"data:{mime};base64,{b64}"
                            file_count += 1
                        except Exception as ie:
                            console.print(f"  [yellow][WARN] Failed to encode image {img_file.name}: {ie}[/yellow]")
                console.print(f"  [bold green][OK][/bold green] Embedded {file_count} icon(s) from store.")
            else:
                console.print("  [yellow][WARN] Icon folder not found. No icons embedded.[/yellow]")

            icon_map_json = _json_for_script(icon_map)

            # Build HTML content
            output_html = template
            output_html = output_html.replace("/*JSON_DATA_PLACEHOLDER*/{}", json_content)
            output_html = output_html.replace("/*RAW_DATA_PLACEHOLDER*/[]", raw_content)
            output_html = output_html.replace("/*ICON_MAP_PLACEHOLDER*/{}", icon_map_json)

            output_dir.mkdir(parents=True, exist_ok=True)

            try:
                with open(out_file, "w", encoding="utf-8") as f:
                    f.write(output_html)
                console.print(f"  [bold green][SUCCESS][/bold green] Built page: {out_file.name}")

                # games.json keeps the page name for compatibility. Its status field
                # is advisory and is no longer written by the build.
                if game:
                    game["html_file"] = html_filename
                processed += 1

                if incremental:
                    build_state[app_id] = page_signature
                    build_state_changed = True
            except Exception as e:
                console.print(f"  [bold red][ERROR][/bold red] Failed writing output file: {e}")
                skipped += 1
    else:
        console.print("\n[bold cyan][4/6] No managed games in the store to build HTML pages for.[/bold cyan]")

    if incremental and build_state_changed:
        _save_build_state(build_state_file, build_state)
        console.print(f" [bold green][OK][/bold green] Incremental build state saved to {build_state_file.name}.")

    # -------------------------------------------------------------
    # 5. Check & Download Covers inside _OUTPUT_DONE/<game>/cover/
    # -------------------------------------------------------------
    console.print("\n[bold cyan][5/6] Checking and caching game covers inside _OUTPUT_DONE...[/bold cyan]")
    output_done_dir.mkdir(parents=True, exist_ok=True)
    downloaded_covers = 0
    already_cached = 0

    for store_record in managed_games:
        game = _find_game_record(games, store_record["appid"])
        if not game or not game.get("header_image"):
            continue
        cover_path, was_downloaded = ensure_game_cover_in_output_done(output_done_dir, game)
        if cover_path:
            game["cover_local"] = cover_path
            if was_downloaded:
                downloaded_covers += 1
            else:
                already_cached += 1

    if downloaded_covers > 0:
        console.print(f" [bold green][OK][/bold green] Downloaded {downloaded_covers} new cover(s) to '_OUTPUT_DONE/<game>/cover/'.")
    console.print(f" [bold green][OK][/bold green] {already_cached} cover(s) verified already cached in '_OUTPUT_DONE'.")

    # Save database updates (skip the write when nothing changed)
    updated_snapshot = json.dumps(games, sort_keys=True, ensure_ascii=False)
    if updated_snapshot != games_snapshot:
        try:
            with open(games_json_file, "w", encoding="utf-8") as f:
                json.dump(games, f, indent=2, ensure_ascii=False)
            console.print(" [bold green][OK][/bold green] Database updated with cover paths and statuses.")
        except Exception as e:
            console.print(f" [bold red][ERROR][/bold red] Failed updating database: {e}")
    else:
        console.print(" [dim green][SKIP][/dim green] games.json unchanged; no write needed.")

    # -------------------------------------------------------------
    # 6. Update index.html with Sketch Layout UI
    # -------------------------------------------------------------
    console.print("\n[bold cyan][6/6] Publishing index.html with Sketch Layout UI...[/bold cyan]")
    existing_pages = list(output_dir.glob("*.html")) if output_dir.exists() else []
    if index_file.exists() and existing_pages and not managed_games:
        # The store holds no managed game, so every card would be rebuilt from partial
        # data and lose its title, cover and progress. Keep the committed page.
        console.print(
            " [bold yellow][SKIP][/bold yellow] The store has no managed games; "
            "keeping the existing index.html instead of republishing it from partial data."
        )
    elif index_file.exists():
        html_files = list(output_dir.glob("*.html")) if output_dir.exists() else []

        done_games_map = {}
        for g in games.values():
            if g.get("html_file"):
                done_games_map[g["html_file"].lower()] = g
            safe_k = re.sub(r'[^a-zA-Z0-9]', '_', g.get("name", "")).lower() + ".html"
            done_games_map[safe_k] = g

        store_meta_map = _load_store_metadata(local_store_root)

        if not html_files:
            cards_html = (
                '<div class="empty"><h3>NO GAMES YET</h3><p>No games have been added to the Hall of Fame yet</p></div>'
            )
        else:
            cards_list = []
            for hfile in sorted(html_files, key=lambda p: p.name.lower()):
                file_key = hfile.name.lower()
                game_obj = done_games_map.get(file_key)
                if game_obj is None:
                    # No games.json record: the store's metadata.json still knows the
                    # real title, AppID and achievement total for this page.
                    game_obj = store_meta_map.get(file_key, {})
                display_name = game_obj.get("name") or hfile.stem.replace("_", " ")
                app_id = game_obj.get("appid")
                target_path = f"Hall of Fame/{hfile.name}"

                # Cover Image: verify local path in _OUTPUT_DONE
                cover_rel = game_obj.get("cover_local")
                if not cover_rel or not (BASE_DIR / cover_rel).exists():
                    # Check in _OUTPUT_DONE directly (lookup only, never creates a folder)
                    g_folder = find_game_done_folder(output_done_dir, game_obj)
                    cand = (g_folder / "cover" / "cover.jpg") if g_folder is not None else None
                    if cand is not None and cand.exists():
                        cover_rel = f"gbe_settings_generator/_OUTPUT_DONE/{g_folder.name}/cover/cover.jpg"
                    else:
                        cover_rel = game_obj.get("header_image", "")

                if cover_rel:
                    cover_img_html = f'<img class="card-thumb" src="{cover_rel}" alt="{display_name}" loading="lazy" onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'flex\';"/><div class="card-fallback" style="display:none;">+</div>'
                else:
                    cover_img_html = '<div class="card-fallback">+</div>'

                # Genres
                genres = game_obj.get("genres", [])
                tags_str = " ".join(genres).lower()
                if genres:
                    genres_html = '<div class="game-genres">' + "".join(f'<span class="genre-tag">{g}</span>' for g in genres[:3]) + '</div>'
                else:
                    genres_html = '<div class="game-genres"><span class="genre-tag">Game</span></div>'

                # Calculate progress from LocAchiev_Data store (fallback to GSE Saves)
                default_tot = game_obj.get("total_achievements", 0)
                unlocked, total, pct = get_store_achievement_stats(local_store_root, app_id, default_tot)
                if total == 0 and unlocked == 0:
                    unlocked, total, pct = get_game_achievement_stats(gse_base_path, app_id, default_tot)

                # Layout matching User's Sketch:
                # [ Image Box ]   [ game name ]
                #                 [ game genres (red) ]
                #                                          [ 15 / 121 ]
                #                 [ =================================== ] (progress bar)
                card_str = f"""    <a class="game-card" href="{target_path}" data-title="{display_name.lower()}" data-tags="{tags_str}">
      <div class="card-thumb-wrap">
        {cover_img_html}
      </div>
      <div class="card-content">
        <div class="card-header-area">
          <div class="game-title">{display_name}</div>
          {genres_html}
        </div>
        <div class="card-progress-area">
          <div class="ach-stats-row">
            <span class="ach-ratio">{unlocked} / {total} <span class="trophy-icon"><svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" style="vertical-align:-2px;"><path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0 0 11 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 0 0 3.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z"/></svg></span></span>
          </div>
          <div class="progress-bar-track">
            <div class="progress-bar-fill" style="width: {pct}%;"></div>
          </div>
        </div>
      </div>
    </a>"""
                cards_list.append(card_str)

            cards_html = "\n" + "\n".join(cards_list) + "\n  "

        # Build clean complete HTML for index.html
        full_index_html = f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Hall of Fame — Game Index</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Press+Start+2P&family=Inter:wght@300;400;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet"/>
<style>
:root {{
  --night:      #0A0E1A;
  --card:       #111827;
  --teal:       #5ECFB1;
  --teal-dim:   #2A6B5A;
  --orange:     #F4A244;
  --gold:       #FFD166;
  --gold-dim:   #6B5520;
  --text:       #C8D8E8;
  --dim:        #8BAAB8;
  --muted:      #2A3644;
  --locked:     #161E2E;
  --accent-red: #FF5A5A;
  --font-pixel: 'Press Start 2P', monospace;
  --font-sans:  'Inter', sans-serif;
  --font-mono:  'JetBrains Mono', monospace;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ scroll-behavior: smooth; }}
body {{
  background: var(--night);
  color: var(--text);
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.6;
  min-height: 100vh;
  overflow-x: hidden;
}}
body::before {{
  content: '';
  position: fixed;
  inset: 0;
  background-image:
    linear-gradient(rgba(94,207,177,0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(94,207,177,0.03) 1px, transparent 1px);
  background-size: 20px 20px;
  pointer-events: none;
  z-index: 0;
}}
.wrap {{
  position: relative;
  z-index: 1;
  max-width: 1100px;
  margin: 0 auto;
  padding: 0 20px 80px;
}}
header {{
  padding: 44px 0 32px;
  text-align: center;
  border-bottom: 2px solid var(--muted);
  margin-bottom: 30px;
  position: relative;
}}
header::after {{
  content: '';
  position: absolute;
  bottom: -2px; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--teal), transparent);
}}
.header-tag {{
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.3em;
  text-transform: uppercase;
  color: var(--teal);
  margin-bottom: 12px;
  display: block;
}}
.header-title {{
  font-family: var(--font-pixel);
  font-size: clamp(20px, 4vw, 30px);
  color: var(--gold);
  letter-spacing: 0.05em;
  line-height: 1.4;
  margin-bottom: 8px;
  text-shadow: 0 0 20px rgba(255,209,102,0.35);
}}
.header-sub {{
  font-family: var(--font-sans);
  font-size: 15px;
  color: var(--dim);
}}

/* Search Bar */
.search-bar-wrap {{
  margin-bottom: 26px;
  position: relative;
}}
.search-input {{
  width: 100%;
  background: var(--card);
  border: 2px solid var(--muted);
  padding: 14px 20px;
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--text);
  outline: none;
  transition: border-color 0.2s, box-shadow 0.2s;
  clip-path: polygon(6px 0, calc(100% - 6px) 0, 100% 6px, 100% calc(100% - 6px), calc(100% - 6px) 100%, 6px 100%, 0 calc(100% - 6px), 0 6px);
}}
.search-input:focus {{
  border-color: var(--teal);
  box-shadow: 0 0 16px rgba(94,207,177,0.25);
}}
.search-input::placeholder {{
  color: var(--dim);
}}

/* Grid Layout */
.game-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(480px, 1fr));
  gap: 18px;
}}
@media (max-width: 640px) {{
  .game-grid {{
    grid-template-columns: 1fr;
  }}
}}

/* Horizontal Card Structure (Sketch Layout) */
.game-card {{
  background: var(--card);
  border: 2px solid var(--muted);
  padding: 14px 16px;
  display: flex;
  flex-direction: row;
  align-items: stretch;
  gap: 16px;
  text-decoration: none;
  color: inherit;
  position: relative;
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.2s, box-shadow 0.2s;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.game-card::before {{
  content: '';
  position: absolute;
  top: 0; left: 8px; right: 8px;
  height: 2px;
  background: var(--teal);
}}
.game-card:hover {{
  transform: translateY(-3px);
  border-color: var(--teal);
  box-shadow: 0 8px 24px rgba(94,207,177,0.18);
}}

/* Left: Game Image Box */
.card-thumb-wrap {{
  width: 140px;
  min-width: 140px;
  height: 100px;
  background: var(--locked);
  border: 1px solid var(--muted);
  border-radius: 4px;
  overflow: hidden;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  align-self: center;
}}
.card-thumb {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}}
.game-card:hover .card-thumb {{
  transform: scale(1.06);
}}
.card-fallback {{
  font-family: var(--font-pixel);
  font-size: 20px;
  color: var(--gold);
}}

/* Right: Content Area */
.card-content {{
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}}
.card-header-area {{
  display: flex;
  flex-direction: column;
  gap: 5px;
}}
.game-title {{
  font-family: var(--font-pixel);
  font-size: 12px;
  color: var(--text);
  line-height: 1.5;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: color 0.15s;
}}
.game-card:hover .game-title {{
  color: var(--gold);
}}

/* Game Genres (Red accent like sketch) */
.game-genres {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}}
.genre-tag {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 500;
  color: var(--accent-red);
  background: rgba(255, 90, 90, 0.12);
  border: 1px solid rgba(255, 90, 90, 0.3);
  padding: 1px 7px;
  border-radius: 3px;
  letter-spacing: 0.03em;
}}

/* Bottom Progress Area */
.card-progress-area {{
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}}
.ach-stats-row {{
  display: flex;
  justify-content: flex-end;
  align-items: center;
}}
.ach-ratio {{
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--gold);
  letter-spacing: 0.05em;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}}
.trophy-icon {{
  font-size: 14px;
  filter: drop-shadow(0 0 4px rgba(255, 209, 102, 0.5));
}}

/* Progress Bar */
.progress-bar-track {{
  width: 100%;
  height: 8px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--muted);
  border-radius: 4px;
  overflow: hidden;
  position: relative;
}}
.progress-bar-fill {{
  height: 100%;
  background: linear-gradient(90deg, var(--teal), var(--gold));
  border-radius: 4px;
  transition: width 0.4s ease;
}}

.empty {{
  text-align: center;
  padding: 80px 20px;
  grid-column: 1 / -1;
}}
footer {{
  text-align: center;
  margin-top: 64px;
  padding-top: 20px;
  border-top: 2px solid var(--muted);
  font-family: var(--font-pixel);
  font-size: 8px;
  color: var(--muted);
  letter-spacing: 0.2em;
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <span class="header-tag">[ HALL OF FAME DIRECTORY ]</span>
    <h1 class="header-title">GAMES INDEX</h1>
    <p class="header-sub">Select a game to view its full achievements log</p>
  </header>

  <div class="search-bar-wrap">
    <input type="text" id="game-search" class="search-input" placeholder="SEARCH GAMES BY TITLE OR GENRE..." oninput="filterGames()" autocomplete="off"/>
  </div>

  <main class="game-grid">
{cards_html}
  </main>

  <footer>ACHIEVEMENT CHRONICLE — INDEX EDITION</footer>
</div>

<script>
function filterGames() {{
  const query = (document.getElementById('game-search')?.value || '').toLowerCase().trim();
  const cards = document.querySelectorAll('.game-card');
  cards.forEach(card => {{
    const title = card.getAttribute('data-title') || '';
    const tags = card.getAttribute('data-tags') || '';
    if (!query || title.includes(query) || tags.includes(query)) {{
      card.style.display = 'flex';
    }} else {{
      card.style.display = 'none';
    }}
  }});
}}
</script>
</body>
</html>
"""
        existing_index_html = ""
        try:
            existing_index_html = index_file.read_text(encoding="utf-8")
        except Exception:
            existing_index_html = ""

        if existing_index_html == full_index_html:
            console.print(" [dim green][SKIP][/dim green] index.html unchanged; no write needed.")
        else:
            try:
                with open(index_file, "w", encoding="utf-8") as f:
                    f.write(full_index_html)
                console.print(" [bold green][OK][/bold green] index.html successfully published with Sketch Layout UI!")
            except Exception as e:
                console.print(f" [bold red][ERROR][/bold red] Failed to update index.html: {e}")
    else:
        console.print(" [yellow]WARNING: index.html not found! Skipping index update.[/yellow]")

    # -------------------------------------------------------------
    # Summary Report
    # -------------------------------------------------------------
    summary_table = Table(title="Build Process Summary", border_style="cyan")
    summary_table.add_column("Metric", style="bold")
    summary_table.add_column("Value", style="green")

    summary_table.add_row("Store Created (New)", str(stored_created))
    summary_table.add_row("Store Updated", str(stored_updated))
    summary_table.add_row("Synced Games (Total)", str(sync_stats["total_games"]))
    summary_table.add_row("New Pages Built", str(processed))
    summary_table.add_row("Pages Unchanged (Skipped)", str(unchanged), style="green")
    summary_table.add_row("Pages Skipped (Errors)", str(skipped), style="yellow" if skipped > 0 else "green")
    summary_table.add_row("Covers Downloaded (New)", str(downloaded_covers))
    summary_table.add_row("Covers Already Cached", str(already_cached))
    summary_table.add_row("Custom Sketch UI Published", "Yes" if index_file.exists() else "No")

    console.print()
    console.print(summary_table)

    console.print()
    console.print(
        Panel.fit(
            "[bold green]BUILD & PUBLISH COMPLETED SUCCESSFULLY[/bold green]",
            border_style="green",
        )
    )

    return {
        "eligible_games": len(managed_games),
        "managed_games": len(managed_games),
        "store_created": stored_created,
        "store_updated": stored_updated,
        "pages_written": processed,
        "pages_unchanged": unchanged,
        "pages_skipped": skipped,
        "covers_downloaded": downloaded_covers,
        "covers_cached": already_cached,
        "index_published": index_file.exists(),
        "synced_games": sync_stats["total_games"],
    }


if __name__ == "__main__":
    try:
        build_achievements()
    except Exception as exc:
        console.print()
        console.print(
            Panel.fit(
                f"[bold red]Unexpected Critical Error:[/bold red]\n{exc}",
                border_style="red",
            )
        )
    finally:
        console.print()
        if sys.stdin is not None and sys.stdin.isatty():
            console.input("[bold cyan]Press Enter to close this window...[/bold cyan]")
