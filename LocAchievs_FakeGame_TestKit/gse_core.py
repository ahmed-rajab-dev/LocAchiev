"""Shared zero-dependency core utilities for the LocAchievs Fake Game Test Kit.

Matches the exact file schemas, sanitization rules, and runtime paths documented
in LocAchievs (README.md, 01-architecture.md, 02-data-model.md).
Python 3.10+ standard library only.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

KIT_DIR = Path(__file__).parent.resolve()
CONFIG_PATH = KIT_DIR / "test_config.json"
DEFAULT_TXT_PATH = KIT_DIR / "achievements_toggle.txt"

DEFAULT_APPID = 9990001
DEFAULT_GAME_NAME = "Chronos Sandbox"
DEFAULT_FOLDER_NAME = "Chronos_Sandbox"
DEFAULT_HTML_FILE = "Chronos_Sandbox.html"
DEFAULT_PLAYTIME = 42
STARTER_UNLOCKED = ("ACH_FIRST_BOOT", "ACH_FIRST_SPARK")

_LOCACHIEVS_MARKERS = ("build.py", "achievement_store.py", "template.html", "games.json")


def enable_ansi_colors() -> bool:
    """Enable ANSI escape processing on Windows consoles when available."""
    if os.environ.get("NO_COLOR"):
        return False
    if not sys.stdout.isatty():
        return False
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                return True
        except Exception:
            return False
    return True


def sanitize_html_name(game_name: str) -> str:
    """Strict alphanumeric + underscore name matching scan_games.py / build.py."""
    return re.sub(r"[^a-zA-Z0-9]", "_", game_name)


def sanitize_dir_name(game_name: str) -> str:
    """Strip Windows-illegal directory characters matching prepare_games.py / build.py."""
    return re.sub(r'[\\/:*?"<>|]', "_", game_name)


def get_appdata_dir() -> Path:
    """Resolve Windows %APPDATA% with test override and fallback matching LocAchievs."""
    override = os.environ.get("LOCACHIEVS_TEST_APPDATA", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    env = os.environ.get("APPDATA", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / "AppData" / "Roaming"


def looks_like_locachievs_root(path: Path) -> bool:
    if not path or not path.is_dir():
        return False
    hits = sum(1 for name in _LOCACHIEVS_MARKERS if (path / name).exists())
    return hits >= 2


def auto_detect_locachievs_root(configured: str = "") -> Path | None:
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured).expanduser())
    candidates.extend(
        [
            KIT_DIR.parent,
            KIT_DIR.parent.parent,
            KIT_DIR.parent / "LocAchievs",
            Path.cwd(),
            Path.cwd().parent,
        ]
    )
    seen: set[str] = set()
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        key = str(resolved).lower()
        if key in seen:
            continue
        seen.add(key)
        if looks_like_locachievs_root(resolved):
            return resolved
    return Path(configured).expanduser().resolve() if configured and Path(configured).expanduser().is_dir() else None


def load_config(config_path: Path = CONFIG_PATH) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "appid": DEFAULT_APPID,
        "game_name": DEFAULT_GAME_NAME,
        "folder_name": DEFAULT_FOLDER_NAME,
        "html_file": DEFAULT_HTML_FILE,
        "locachievs_root": "",
        "game_dir": DEFAULT_FOLDER_NAME,
        "custom_gse_root": "",
        "custom_locachievs_appdata": "",
    }
    data = read_json(config_path, default={})
    if isinstance(data, dict):
        defaults.update(data)
    defaults["appid"] = int(defaults["appid"])
    return defaults


def save_config(cfg: dict[str, Any], config_path: Path = CONFIG_PATH) -> None:
    write_json_atomic(config_path, cfg)


@dataclass(frozen=True)
class TestPaths:
    appid: int
    game_name: str
    folder_name: str
    html_file: str
    kit_dir: Path
    game_dir: Path
    steam_settings_dir: Path
    schema_path: Path
    img_dir: Path
    cover_src_path: Path
    txt_path: Path
    backup_dir: Path
    gse_root: Path
    gse_game_dir: Path
    gse_achievements_path: Path
    gse_playtime_path: Path
    locachievs_root: Path | None
    games_json_path: Path | None
    local_store_dir: Path | None
    appdata_store_dir: Path
    hof_html_path: Path | None
    done_folder: Path | None
    build_state_path: Path | None
    watch_pid_path: Path | None
    watch_status_path: Path | None
    watch_log_path: Path | None
    pause_flag_path: Path | None
    stop_flag_path: Path | None


def resolve_paths(
    cfg: dict[str, Any] | None = None,
    *,
    locachievs_root: str | Path | None = None,
    gse_root: str | Path | None = None,
    appid: int | None = None,
    txt_path: str | Path | None = None,
) -> TestPaths:
    cfg = load_config() if cfg is None else cfg
    resolved_appid = int(appid if appid is not None else cfg.get("appid", DEFAULT_APPID))
    game_name = str(cfg.get("game_name", DEFAULT_GAME_NAME))
    folder_name = str(cfg.get("folder_name", DEFAULT_FOLDER_NAME))
    html_file = str(cfg.get("html_file") or f"{sanitize_html_name(game_name)}.html")

    raw_game_dir = str(cfg.get("game_dir", folder_name)).strip() or folder_name
    game_dir = Path(raw_game_dir).expanduser()
    if not game_dir.is_absolute():
        game_dir = (KIT_DIR / game_dir).resolve()
    else:
        game_dir = game_dir.resolve()

    appdata = get_appdata_dir()
    if gse_root:
        resolved_gse_root = Path(gse_root).expanduser().resolve()
    elif str(cfg.get("custom_gse_root", "")).strip():
        resolved_gse_root = Path(str(cfg["custom_gse_root"])).expanduser().resolve()
    else:
        resolved_gse_root = appdata / "GSE Saves"

    if str(cfg.get("custom_locachievs_appdata", "")).strip():
        la_appdata_root = Path(str(cfg["custom_locachievs_appdata"])).expanduser().resolve()
    else:
        la_appdata_root = appdata / "LocAchievs" / "UserData" / "Achievements"

    if locachievs_root:
        la_root: Path | None = Path(locachievs_root).expanduser().resolve()
    else:
        la_root = auto_detect_locachievs_root(str(cfg.get("locachievs_root", "")))

    steam_settings_dir = game_dir / "steam_settings"
    safe_dir = sanitize_dir_name(game_name)
    resolved_txt = Path(txt_path).expanduser().resolve() if txt_path else DEFAULT_TXT_PATH

    return TestPaths(
        appid=resolved_appid,
        game_name=game_name,
        folder_name=folder_name,
        html_file=html_file,
        kit_dir=KIT_DIR,
        game_dir=game_dir,
        steam_settings_dir=steam_settings_dir,
        schema_path=steam_settings_dir / "achievements.json",
        img_dir=steam_settings_dir / "img",
        cover_src_path=game_dir / "cover" / "cover.jpg",
        txt_path=resolved_txt,
        backup_dir=game_dir / ".test_backups",
        gse_root=resolved_gse_root,
        gse_game_dir=resolved_gse_root / str(resolved_appid),
        gse_achievements_path=resolved_gse_root / str(resolved_appid) / "achievements.json",
        gse_playtime_path=resolved_gse_root / str(resolved_appid) / "playtime.txt",
        locachievs_root=la_root,
        games_json_path=(la_root / "games.json") if la_root else None,
        local_store_dir=(la_root / "LocAchiev_Data" / "Achievements" / str(resolved_appid)) if la_root else None,
        appdata_store_dir=la_appdata_root / str(resolved_appid),
        hof_html_path=(la_root / "Hall of Fame" / html_file) if la_root else None,
        done_folder=(la_root / "gbe_settings_generator" / "_OUTPUT_DONE" / safe_dir) if la_root else None,
        build_state_path=(la_root / "LocAchiev_Data" / "build_state.json") if la_root else None,
        watch_pid_path=(la_root / "LocAchiev_Data" / "watch.pid") if la_root else None,
        watch_status_path=(la_root / "LocAchiev_Data" / "watch_status.json") if la_root else None,
        watch_log_path=(la_root / "LocAchiev_Data" / "logs" / "watch.log") if la_root else None,
        pause_flag_path=(la_root / ".pause") if la_root else None,
        stop_flag_path=(la_root / ".stop") if la_root else None,
    )


def read_json(path: Path, default: Any = None) -> Any:
    """Read UTF-8 JSON tolerating BOMs (utf-8-sig), matching LocAchievs."""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return default


def write_text_atomic(
    path: Path,
    content: str,
    *,
    encoding: str = "utf-8",
    retries: int = 6,
    non_atomic: bool = False,
) -> None:
    """Atomically write a text file with Windows file-lock retry backoff."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if non_atomic:
        path.write_text(content, encoding=encoding)
        return

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
            fh.write(content)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        last_err: OSError | None = None
        for attempt in range(retries):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError as exc:
                last_err = exc
                time.sleep(0.05 * (attempt + 1))
        if last_err:
            raise last_err
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def write_json_atomic(path: Path, data: Any, *, non_atomic: bool = False) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    write_text_atomic(path, text, encoding="utf-8", non_atomic=non_atomic)


def localized_text(value: Any, lang: str = "english") -> str:
    if isinstance(value, dict):
        if lang in value and value[lang]:
            return str(value[lang])
        for v in value.values():
            if v:
                return str(v)
        return ""
    return "" if value is None else str(value)


def is_hidden(item: dict[str, Any]) -> bool:
    val = item.get("hidden", 0)
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    return str(val).strip().lower() in {"1", "true", "yes"}


def is_achievement_earned(entry: Any) -> bool:
    """Match LocAchievs' exact unlock predicate (02-data-model.md)."""
    if not isinstance(entry, dict):
        return False
    if entry.get("earned") is True:
        return True
    try:
        return float(entry.get("earned_time", 0) or 0) > 0
    except (TypeError, ValueError):
        return False


def entry_mode(entry: Any) -> str:
    if not isinstance(entry, dict):
        return "locked"
    earned_flag = entry.get("earned") is True
    try:
        ts = int(entry.get("earned_time", 0) or 0)
    except (TypeError, ValueError):
        ts = 0
    if earned_flag and ts > 0:
        return "normal"
    if not earned_flag and ts > 0:
        return "time-only"
    if earned_flag and ts <= 0:
        return "earned-only"
    return "locked"


def load_schema(paths: TestPaths) -> list[dict[str, Any]]:
    data = read_json(paths.schema_path, default=[])
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {paths.schema_path}")
    return data


def build_initial_progress(
    schema: list[dict[str, Any]],
    *,
    unlock_keys: tuple[str, ...] | set[str] | list[str] = STARTER_UNLOCKED,
    base_ts: int | None = None,
) -> dict[str, dict[str, Any]]:
    now = int(time.time()) if base_ts is None else int(base_ts)
    unlock_set = set(unlock_keys)
    progress: dict[str, dict[str, Any]] = {}
    offset = 0
    for item in schema:
        key = str(item["name"])
        if key in unlock_set:
            progress[key] = {
                "earned": True,
                "earned_time": now - (300 * max(0, len(unlock_set) - 1 - offset)),
            }
            offset += 1
        else:
            progress[key] = {"earned": False, "earned_time": 0}
    return progress


def load_progress(
    paths: TestPaths,
    schema: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    schema = load_schema(paths) if schema is None else schema
    raw = read_json(paths.gse_achievements_path, default={})
    if not isinstance(raw, dict):
        raw = {}
    ordered: dict[str, dict[str, Any]] = {}
    for item in schema:
        key = str(item["name"])
        existing = raw.get(key)
        if isinstance(existing, dict):
            earned = bool(existing.get("earned", False))
            try:
                ts = int(existing.get("earned_time", 0) or 0)
            except (TypeError, ValueError):
                ts = 0
            ordered[key] = {"earned": earned, "earned_time": ts}
        else:
            ordered[key] = {"earned": False, "earned_time": 0}
    # Preserve any custom extra keys the user manually inserted into achievements.json
    for k, v in raw.items():
        if k not in ordered and isinstance(v, dict):
            ordered[k] = v
    return ordered


def save_progress(
    paths: TestPaths,
    progress: dict[str, dict[str, Any]],
    *,
    non_atomic: bool = False,
    sync_txt: bool = True,
    schema: list[dict[str, Any]] | None = None,
) -> None:
    write_json_atomic(paths.gse_achievements_path, progress, non_atomic=non_atomic)
    if sync_txt:
        export_toggle_txt(paths, progress=progress, schema=schema)


def count_earned(
    progress: dict[str, Any],
    schema: list[dict[str, Any]] | None = None,
) -> tuple[int, int]:
    if schema is not None:
        keys = [str(item["name"]) for item in schema]
        unlocked = sum(1 for k in keys if is_achievement_earned(progress.get(k)))
        return unlocked, len(keys)
    unlocked = sum(1 for v in progress.values() if is_achievement_earned(v))
    return unlocked, len(progress)


def load_playtime(paths: TestPaths) -> int:
    if not paths.gse_playtime_path.exists():
        return 0
    try:
        raw = paths.gse_playtime_path.read_text(encoding="utf-8-sig").strip()
        return max(0, int(float(raw)))
    except (OSError, ValueError):
        return 0


def save_playtime(paths: TestPaths, value: int, *, sync_txt: bool = True) -> int:
    clean = max(0, int(value))
    write_text_atomic(paths.gse_playtime_path, f"{clean}\n")
    if sync_txt:
        export_toggle_txt(paths, playtime=clean)
    return clean


def format_ts(ts: int) -> str:
    if ts <= 0:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def parse_ts_token(token: str) -> int:
    t = token.strip()
    if t.lower() == "now":
        return int(time.time())
    if re.fullmatch(r"\d+", t):
        return int(t)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(t, fmt).timestamp())
        except ValueError:
            continue
    raise ValueError(f"Unrecognized timestamp '{token}' (use unix epoch, 'now', or 'YYYY-MM-DD HH:MM:SS').")


def export_toggle_txt(
    paths: TestPaths,
    *,
    progress: dict[str, dict[str, Any]] | None = None,
    schema: list[dict[str, Any]] | None = None,
    playtime: int | None = None,
) -> str:
    schema = load_schema(paths) if schema is None else schema
    progress = load_progress(paths, schema) if progress is None else progress
    pt = load_playtime(paths) if playtime is None else int(playtime)

    lines = [
        f"# {paths.game_name} (AppID: {paths.appid}) — Editable Achievement Checklist",
        "# ---------------------------------------------------------------------------",
        "# How to use:",
        "#   1. Change [ ] to [x] to UNLOCK an achievement, or [x] to [ ] to LOCK it.",
        "#   2. Save this file.",
        "#   3. Run:  python ach_modifier.py apply-txt",
        "#      (Or leave  Watch_Txt_File.bat / `python ach_modifier.py watch-txt`  running",
        "#       so every Ctrl+S instantly updates %APPDATA%\\GSE Saves\\"
        f"{paths.appid}\\achievements.json!)",
        "#",
        "# Optional edge-case tags at end of any [x] line:",
        "#   @now                  -> refresh earned_time to current Unix timestamp",
        "#   @1796637600           -> set an explicit Unix timestamp",
        "#   [time-only]           -> writes earned=false, earned_time=<ts>  (tests earned_time > 0 rule)",
        "#   [earned-only]         -> writes earned=true,  earned_time=0     (tests earned == true rule)",
        "#",
        "# Raw numeric value written directly to playtime.txt (seconds or minutes per your parser):",
        f"PLAYTIME = {pt}",
        "",
    ]

    key_width = max((len(str(item["name"])) for item in schema), default=22) + 1
    for item in schema:
        key = str(item["name"])
        title = localized_text(item.get("displayName", key))
        hidden_tag = "[HIDDEN] " if is_hidden(item) else ""
        entry = progress.get(key, {"earned": False, "earned_time": 0})
        mode = entry_mode(entry)
        mark = "x" if mode != "locked" else " "
        ts = int(entry.get("earned_time", 0) or 0)

        label = f"{hidden_tag}{title}"
        suffix_parts: list[str] = []
        if mode == "normal":
            suffix_parts.append(f"@{ts}  # {format_ts(ts)}")
        elif mode == "time-only":
            suffix_parts.append(f"@{ts} [time-only]  # {format_ts(ts)}")
        elif mode == "earned-only":
            suffix_parts.append("[earned-only]")

        if suffix_parts:
            lines.append(f"[{mark}] {key:<{key_width}} | {label:<32} {' '.join(suffix_parts)}")
        else:
            lines.append(f"[{mark}] {key:<{key_width}} | {label}")

    text = "\n".join(lines) + "\n"
    write_text_atomic(paths.txt_path, text)
    return text


_TXT_LINE_RE = re.compile(r"^\s*\[(?P<mark>[^\]])\]\s+(?P<key>[A-Za-z0-9_.\-]+)(?P<rest>.*)$")
_PLAYTIME_RE = re.compile(r"^\s*PLAYTIME(?:_MINUTES|_SECONDS)?\s*=\s*(?P<val>\d+(?:\.\d+)?)\s*(?:#.*)?$", re.IGNORECASE)
_AT_TOKEN_RE = re.compile(r"@(?P<ts>now|\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2})?|\d+)", re.IGNORECASE)


def parse_toggle_txt(
    text: str,
    schema: list[dict[str, Any]],
    existing_progress: dict[str, dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], int | None, list[str]]:
    known_keys = {str(item["name"]) for item in schema}
    now = int(time.time())
    updated: dict[str, dict[str, Any]] = {
        k: {"earned": bool(v.get("earned", False)), "earned_time": int(v.get("earned_time", 0) or 0)}
        for k, v in existing_progress.items()
    }
    playtime: int | None = None
    warnings: list[str] = []

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        pt_match = _PLAYTIME_RE.match(raw_line)
        if pt_match:
            playtime = max(0, int(float(pt_match.group("val"))))
            continue

        # Strip inline comment AFTER checking checkbox pattern
        line_no_comment = raw_line.split("#", 1)[0]
        m = _TXT_LINE_RE.match(line_no_comment)
        if not m:
            warnings.append(f"Line {lineno}: ignored unrecognized line: {stripped!r}")
            continue

        mark = m.group("mark").strip().lower()
        key = m.group("key").strip()
        rest = m.group("rest")

        if key not in known_keys:
            warnings.append(f"Line {lineno}: unknown achievement key '{key}' (kept in JSON anyway).")

        if mark in {"x", "1", "✓", "v", "y"}:
            want_unlocked = True
        elif mark in {"", "0", "-", "n"}:
            want_unlocked = False
        else:
            warnings.append(f"Line {lineno}: unknown checkbox '[{m.group('mark')}]' for {key}; skipped.")
            continue

        prev = existing_progress.get(key, {"earned": False, "earned_time": 0})
        prev_ts = int(prev.get("earned_time", 0) or 0)

        if not want_unlocked:
            updated[key] = {"earned": False, "earned_time": 0}
            continue

        rest_lower = rest.lower()
        time_only = "[time-only]" in rest_lower
        earned_only = "[earned-only]" in rest_lower

        ts_match = _AT_TOKEN_RE.search(rest)
        if ts_match:
            try:
                ts = parse_ts_token(ts_match.group("ts"))
            except ValueError as exc:
                warnings.append(f"Line {lineno}: {exc}; using current time.")
                ts = now
        elif earned_only:
            ts = 0
        elif prev_ts > 0:
            ts = prev_ts
        else:
            ts = now

        if time_only:
            updated[key] = {"earned": False, "earned_time": ts if ts > 0 else now}
        elif earned_only:
            updated[key] = {"earned": True, "earned_time": 0}
        else:
            updated[key] = {"earned": True, "earned_time": ts if ts > 0 else now}

    return updated, playtime, warnings


def apply_toggle_txt(paths: TestPaths, *, rewrite_txt: bool = True) -> dict[str, Any]:
    if not paths.txt_path.exists():
        raise FileNotFoundError(f"Checklist file not found: {paths.txt_path}")
    schema = load_schema(paths)
    before = load_progress(paths, schema)
    raw_txt = paths.txt_path.read_text(encoding="utf-8-sig")
    after, playtime, warnings = parse_toggle_txt(raw_txt, schema, before)

    newly_unlocked: list[str] = []
    newly_locked: list[str] = []
    modified_meta: list[str] = []

    for k in after:
        b = before.get(k, {"earned": False, "earned_time": 0})
        a = after[k]
        b_earned = is_achievement_earned(b)
        a_earned = is_achievement_earned(a)
        if not b_earned and a_earned:
            newly_unlocked.append(k)
        elif b_earned and not a_earned:
            newly_locked.append(k)
        elif b != a:
            modified_meta.append(k)

    changed_json = (after != before) or (not paths.gse_achievements_path.exists())
    if changed_json:
        write_json_atomic(paths.gse_achievements_path, after)

    prev_pt = load_playtime(paths)
    changed_pt = False
    if playtime is not None and (playtime != prev_pt or not paths.gse_playtime_path.exists()):
        write_text_atomic(paths.gse_playtime_path, f"{playtime}\n")
        changed_pt = True

    if rewrite_txt and (changed_json or changed_pt):
        export_toggle_txt(
            paths,
            progress=after,
            schema=schema,
            playtime=playtime if playtime is not None else prev_pt,
        )

    return {
        "changed_json": changed_json,
        "changed_playtime": changed_pt,
        "playtime": playtime if playtime is not None else prev_pt,
        "newly_unlocked": newly_unlocked,
        "newly_locked": newly_locked,
        "modified_meta": modified_meta,
        "warnings": warnings,
        "unlocked_count": count_earned(after, schema)[0],
        "total_count": len(schema),
    }


def resolve_targets(tokens: list[str], schema: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Resolve CLI selection tokens (supports LocAchievs-style `-1 -2`, `all`, ranges `1-4`, keys, substrings)."""
    all_keys = [str(item["name"]) for item in schema]
    if not tokens:
        return [], []

    includes: list[str] = []
    excludes: set[str] = set()
    errors: list[str] = []
    has_positive = False
    has_negative = False

    def match_single(tok: str) -> list[str]:
        t = tok.strip()
        if not t:
            return []
        if t.lower() == "all":
            return list(all_keys)
        range_m = re.fullmatch(r"(\d+)-(\d+)", t)
        if range_m:
            a, b = int(range_m.group(1)), int(range_m.group(2))
            if a > b:
                a, b = b, a
            out = []
            for idx in range(a, b + 1):
                if 1 <= idx <= len(all_keys):
                    out.append(all_keys[idx - 1])
            return out
        if t.isdigit():
            idx = int(t)
            if 1 <= idx <= len(all_keys):
                return [all_keys[idx - 1]]
            return []
        low = t.lower()
        for k in all_keys:
            if k.lower() == low:
                return [k]
        partial = [
            str(item["name"])
            for item in schema
            if low in str(item["name"]).lower() or low in localized_text(item.get("displayName")).lower()
        ]
        if len(partial) == 1:
            return partial
        return []

    for raw in tokens:
        for tok in raw.replace(",", " ").split():
            if tok.startswith("-") and len(tok) > 1:
                has_negative = True
                hits = match_single(tok[1:])
                if not hits:
                    errors.append(f"No unique match for exclusion '{tok}'")
                excludes.update(hits)
            else:
                has_positive = True
                hits = match_single(tok)
                if not hits:
                    errors.append(f"No unique match for '{tok}'")
                for h in hits:
                    if h not in includes:
                        includes.append(h)

    if has_negative and not has_positive:
        selected = [k for k in all_keys if k not in excludes]
    else:
        selected = [k for k in includes if k not in excludes]
    return selected, errors


# --- Schema & icon mutation / backup helpers (for incremental fingerprint testing) ---

def ensure_backups(paths: TestPaths) -> None:
    paths.backup_dir.mkdir(parents=True, exist_ok=True)
    schema_bak = paths.backup_dir / "achievements.json.orig"
    if not schema_bak.exists() and paths.schema_path.exists():
        shutil.copy2(paths.schema_path, schema_bak)
    icon_src = paths.img_dir / "ach_01_first_boot.png"
    icon_bak = paths.backup_dir / "ach_01_first_boot.png.orig"
    if not icon_bak.exists() and icon_src.exists():
        shutil.copy2(icon_src, icon_bak)


def mutate_schema_touch(paths: TestPaths) -> str:
    """Append/update a revision tag on ACH_FIRST_BOOT description to test schema fingerprinting."""
    ensure_backups(paths)
    schema = load_schema(paths)
    stamp = datetime.now().strftime("%H:%M:%S")
    item = schema[0]
    desc = item.get("description", "")
    tag = f" [schema-rev {stamp}]"
    if isinstance(desc, dict):
        base = re.sub(r"\s*\[schema-rev [0-9:]+\]$", "", str(desc.get("english", "")))
        desc["english"] = base + tag
        item["description"] = desc
    else:
        base = re.sub(r"\s*\[schema-rev [0-9:]+\]$", "", str(desc))
        item["description"] = base + tag
    write_json_atomic(paths.schema_path, schema)
    # Also update archived copy in _OUTPUT_DONE if present
    if paths.done_folder and (paths.done_folder / "steam_settings" / "achievements.json").exists():
        write_json_atomic(paths.done_folder / "steam_settings" / "achievements.json", schema)
    return f"Updated {item['name']} description with{tag}"


def toggle_schema_localized(paths: TestPaths) -> str:
    """Switch steam_settings/achievements.json between plain string and localized dict style."""
    ensure_backups(paths)
    schema = load_schema(paths)
    currently_localized = bool(schema) and isinstance(schema[0].get("displayName"), dict)
    for item in schema:
        if currently_localized:
            item["displayName"] = localized_text(item.get("displayName"))
            item["description"] = localized_text(item.get("description"))
        else:
            item["displayName"] = {"english": localized_text(item.get("displayName"))}
            item["description"] = {"english": localized_text(item.get("description"))}
    write_json_atomic(paths.schema_path, schema)
    if paths.done_folder and (paths.done_folder / "steam_settings" / "achievements.json").exists():
        write_json_atomic(paths.done_folder / "steam_settings" / "achievements.json", schema)
    mode = "plain strings" if currently_localized else "localized dicts ({'english': ...})"
    return f"Switched schema displayName/description format to {mode}."


def mutate_icon_swap(paths: TestPaths) -> str:
    """Swap ach_01_first_boot.png bytes with ach_12_platinum.png (or alternate) to test icon fingerprinting."""
    ensure_backups(paths)
    target = paths.img_dir / "ach_01_first_boot.png"
    alt = paths.img_dir / "ach_12_platinum.png"
    orig = paths.backup_dir / "ach_01_first_boot.png.orig"
    if not target.exists() or not alt.exists():
        raise FileNotFoundError("Icon files not found in steam_settings/img/")

    h_cur = hashlib.sha256(target.read_bytes()).hexdigest()[:10]
    h_alt = hashlib.sha256(alt.read_bytes()).hexdigest()[:10]
    if h_cur == h_alt and orig.exists():
        shutil.copy2(orig, target)
        msg = "Swapped ach_01_first_boot.png back to original icon bytes."
    else:
        shutil.copy2(alt, target)
        msg = "Swapped ach_01_first_boot.png with ach_12_platinum.png bytes (icon hash changed)."
    if paths.done_folder and (paths.done_folder / "steam_settings" / "img").is_dir():
        shutil.copy2(target, paths.done_folder / "steam_settings" / "img" / "ach_01_first_boot.png")
    return msg


def restore_backups(paths: TestPaths) -> list[str]:
    restored: list[str] = []
    schema_bak = paths.backup_dir / "achievements.json.orig"
    if schema_bak.exists():
        shutil.copy2(schema_bak, paths.schema_path)
        if paths.done_folder and (paths.done_folder / "steam_settings").is_dir():
            shutil.copy2(schema_bak, paths.done_folder / "steam_settings" / "achievements.json")
        restored.append("steam_settings/achievements.json")

    icon_bak = paths.backup_dir / "ach_01_first_boot.png.orig"
    if icon_bak.exists():
        shutil.copy2(icon_bak, paths.img_dir / "ach_01_first_boot.png")
        if paths.done_folder and (paths.done_folder / "steam_settings" / "img").is_dir():
            shutil.copy2(icon_bak, paths.done_folder / "steam_settings" / "img" / "ach_01_first_boot.png")
        restored.append("steam_settings/img/ach_01_first_boot.png")
    return restored


# --- Watcher runtime inspection & verification ---

def is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == STILL_ACTIVE
                return True
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def read_watcher_summary(paths: TestPaths) -> dict[str, Any]:
    if not paths.locachievs_root:
        return {"linked": False}

    pid: int | None = None
    pid_alive = False
    stale_pid = False
    if paths.watch_pid_path and paths.watch_pid_path.exists():
        raw_pid = paths.watch_pid_path.read_text(encoding="utf-8-sig").strip()
        if raw_pid.isdigit():
            pid = int(raw_pid)
            pid_alive = is_pid_alive(pid)
            stale_pid = not pid_alive

    status_json = read_json(paths.watch_status_path, default={}) if paths.watch_status_path else {}
    if not isinstance(status_json, dict):
        status_json = {}

    build_state = read_json(paths.build_state_path, default={}) if paths.build_state_path else {}
    app_fp = build_state.get(str(paths.appid)) if isinstance(build_state, dict) else None

    return {
        "linked": True,
        "locachievs_root": str(paths.locachievs_root),
        "pid": pid,
        "pid_alive": pid_alive,
        "stale_pid": stale_pid,
        "pause_flag": bool(paths.pause_flag_path and paths.pause_flag_path.exists()),
        "stop_flag": bool(paths.stop_flag_path and paths.stop_flag_path.exists()),
        "status": status_json,
        "fingerprint": app_fp,
    }


def tail_watch_log(paths: TestPaths, lines: int = 20) -> list[str]:
    if not paths.watch_log_path or not paths.watch_log_path.exists():
        return []
    try:
        content = paths.watch_log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        return content[-max(1, lines):]
    except OSError:
        return []


def verify_pipeline(paths: TestPaths) -> list[tuple[str, str, str]]:
    """Run an end-to-end contract verification across GSE Saves, stores, HTML, and watcher files."""
    results: list[tuple[str, str, str]] = []
    schema = load_schema(paths)
    total = len(schema)

    # 1. Fake game static schema & icons
    missing_icons = []
    for item in schema:
        for field in ("icon", "icongray"):
            rel = str(item.get(field, ""))
            if rel and not (paths.steam_settings_dir / rel).exists():
                missing_icons.append(rel)
    if missing_icons:
        results.append(("FAIL", "Game Icons", f"Missing {len(missing_icons)} icon(s): {missing_icons[:3]}"))
    else:
        results.append(("PASS", "Game Schema & Icons", f"{total} achievements, {total * 2} PNG icons present"))

    # 2. GSE Saves runtime file
    gse_progress: dict[str, Any] = {}
    if paths.gse_achievements_path.exists():
        raw_gse = read_json(paths.gse_achievements_path, default=None)
        if isinstance(raw_gse, dict):
            gse_progress = raw_gse
            u, t = count_earned(gse_progress, schema)
            pt = load_playtime(paths)
            results.append(("PASS", "GSE Saves", f"{u}/{t} unlocked, playtime={pt} ({paths.gse_achievements_path})"))
        else:
            results.append(("FAIL", "GSE Saves", f"Invalid JSON at {paths.gse_achievements_path}"))
    else:
        results.append(("WARN", "GSE Saves", f"Not created yet ({paths.gse_achievements_path}) — run setup_fake_game.py"))

    if not paths.locachievs_root:
        results.append(("WARN", "LocAchievs Link", "locachievs_root is not configured — run setup_fake_game.py or pass --locachievs"))
        return results

    # 3. games.json registration
    if paths.games_json_path and paths.games_json_path.exists():
        games = read_json(paths.games_json_path, default={})
        rec = games.get(str(paths.appid)) if isinstance(games, dict) else None
        if isinstance(rec, dict):
            results.append(
                (
                    "PASS",
                    "games.json",
                    f"Registered key '{paths.appid}' status={rec.get('status')!r}, html_file={rec.get('html_file')!r}",
                )
            )
        else:
            results.append(("WARN", "games.json", f"Key '{paths.appid}' missing — run setup_fake_game.py"))
    else:
        results.append(("WARN", "games.json", f"Not found at {paths.games_json_path}"))

    # 4. Local persistent store (LocAchiev_Data/Achievements/<AppID>/)
    local_prog: dict[str, Any] | None = None
    if paths.local_store_dir and paths.local_store_dir.is_dir():
        lp = read_json(paths.local_store_dir / "progress.json", default=None)
        if isinstance(lp, dict):
            local_prog = lp
            lu, lt = count_earned(lp, schema)
            icon_count = len(list((paths.local_store_dir / "icons").glob("*"))) if (paths.local_store_dir / "icons").is_dir() else 0
            gse_earned_keys = {k for k, v in gse_progress.items() if is_achievement_earned(v)}
            local_earned_keys = {k for k, v in lp.items() if is_achievement_earned(v)}
            missing_from_local = gse_earned_keys - local_earned_keys
            if missing_from_local:
                results.append(
                    (
                        "WARN",
                        "Local Store",
                        f"{lu}/{lt} unlocked, {icon_count} icons — waiting on watcher to ingest: {sorted(missing_from_local)}",
                    )
                )
            else:
                extra = local_earned_keys - gse_earned_keys
                extra_note = f" (+{len(extra)} preserved via union merge)" if extra else ""
                results.append(("PASS", "Local Store", f"{lu}/{lt} unlocked{extra_note}, {icon_count} cached icons"))
        else:
            results.append(("WARN", "Local Store", f"Folder exists, but progress.json missing/invalid in {paths.local_store_dir}"))
    else:
        results.append(("INFO", "Local Store", f"Not populated yet (waiting for first watcher/build.py cycle)"))

    # 5. AppData persistent store (%APPDATA%\LocAchievs\UserData\Achievements\<AppID>\)
    if paths.appdata_store_dir.is_dir():
        ap = read_json(paths.appdata_store_dir / "progress.json", default=None)
        icons_in_appdata = (paths.appdata_store_dir / "icons").exists()
        if icons_in_appdata:
            results.append(("FAIL", "AppData Store Icons Rule", "icons/ found in AppData store! Spec says icons/ must NEVER sync to AppData."))
        else:
            results.append(("PASS", "AppData Store Icons Rule", "No icons/ directory in AppData store (matches spec)"))
        if isinstance(ap, dict):
            au, at = count_earned(ap, schema)
            if local_prog is not None:
                l_set = {k for k, v in local_prog.items() if is_achievement_earned(v)}
                a_set = {k for k, v in ap.items() if is_achievement_earned(v)}
                if l_set == a_set:
                    results.append(("PASS", "AppData Sync", f"{au}/{at} unlocked — matches Local Store exactly"))
                else:
                    results.append(("WARN", "AppData Sync", f"{au}/{at} unlocked — differs from Local Store ({len(l_set)} unlocked)"))
            else:
                results.append(("INFO", "AppData Sync", f"{au}/{at} unlocked"))
        else:
            results.append(("WARN", "AppData Sync", "progress.json missing/invalid in AppData store"))
    else:
        results.append(("INFO", "AppData Sync", "Not synced yet (waiting for first watcher/build.py cycle)"))

    # 6. Hall of Fame HTML page
    if paths.hof_html_path and paths.hof_html_path.exists():
        html = paths.hof_html_path.read_text(encoding="utf-8", errors="replace")
        leftover = [
            ph
            for ph in ("/*JSON_DATA_PLACEHOLDER*/", "/*RAW_DATA_PLACEHOLDER*/", "/*ICON_MAP_PLACEHOLDER*/")
            if ph in html
        ]
        mtime = format_ts(int(paths.hof_html_path.stat().st_mtime))
        size_kb = paths.hof_html_path.stat().st_size / 1024.0
        if leftover:
            results.append(("FAIL", "Hall of Fame HTML", f"Unreplaced placeholder(s): {leftover}"))
        else:
            results.append(("PASS", "Hall of Fame HTML", f"{paths.html_file} ({size_kb:.1f} KB, built {mtime})"))
    else:
        results.append(("INFO", "Hall of Fame HTML", f"{paths.html_file} not built yet"))

    # 7. Incremental build_state.json fingerprint
    if paths.build_state_path and paths.build_state_path.exists():
        bs = read_json(paths.build_state_path, default={})
        fp = bs.get(str(paths.appid)) if isinstance(bs, dict) else None
        if fp is not None:
            keys = ", ".join(fp.keys()) if isinstance(fp, dict) else str(fp)[:60]
            results.append(("PASS", "build_state.json", f"Fingerprint recorded for {paths.appid} ({keys})"))
        else:
            results.append(("INFO", "build_state.json", f"Exists, but no entry yet for {paths.appid}"))
    else:
        results.append(("INFO", "build_state.json", "Not created yet"))

    # 8. Watcher liveness & flags
    ws = read_watcher_summary(paths)
    if ws.get("stale_pid"):
        results.append(("WARN", "Watcher PID", f"watch.pid={ws['pid']} appears STALE (process not alive)"))
    elif ws.get("pid_alive"):
        state_str = "PAUSED (.pause present)" if ws.get("pause_flag") else "RUNNING"
        results.append(("PASS", "Watcher PID", f"{state_str} (PID {ws['pid']})"))
    else:
        results.append(("INFO", "Watcher PID", "No watch.pid found (watcher not currently running)"))

    st = ws.get("status") or {}
    if st:
        results.append(
            (
                "INFO",
                "watch_status.json",
                f"last_outcome={st.get('last_outcome')!r}, last_run_at={st.get('last_run_at')!r}, "
                f"duration={st.get('last_duration_seconds')}s",
            )
        )

    return results
