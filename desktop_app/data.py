"""Data layer for the LocAchievs desktop application.

Reads the central ``games.json`` database and the persistent achievement
store under ``LocAchiev_Data/Achievements/<AppID>/`` (see
``achievement_store.py``) and exposes plain dataclasses plus pure helper
functions. Nothing in this module depends on Qt, so it can be unit tested
without a display.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

STATUS_LABELS = {
    "scanned": "Scanned",
    "active": "Active",
    "prepared": "Prepared",
    "done": "Done",
}

STATUS_ORDER = {"scanned": 0, "active": 1, "prepared": 2, "done": 3}


@dataclass
class GameRecord:
    """One row of the games library, merged from games.json and the store."""

    key: str
    name: str
    folder_name: str = ""
    appid: int | None = None
    status: str = "scanned"
    raw_path: str = ""
    steam_api: str = ""
    is_unity: bool = False
    html_file: str = ""
    header_image: str | None = None
    genres: list[str] = field(default_factory=list)
    release_date: str = ""
    total_achievements_hint: int = 0

    # Merged achievement-store data (zero when the game has no store data).
    unlocked: int = 0
    total: int = 0
    playtime_seconds: int = 0
    store_dir: Path | None = None
    has_store_data: bool = False

    @property
    def completion(self) -> float:
        """Fraction of unlocked achievements in [0, 1]."""
        if self.total <= 0:
            return 0.0
        return max(0.0, min(1.0, self.unlocked / self.total))

    @property
    def completion_percent(self) -> int:
        return round(self.completion * 100)

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def appid_label(self) -> str:
        return str(self.appid) if self.appid is not None else "Pending"


@dataclass
class AchievementRecord:
    """One achievement with its earned state."""

    api_name: str
    display_name: str
    description: str = ""
    icon_path: Path | None = None
    icon_gray_path: Path | None = None
    earned: bool = False
    earned_time: int = 0
    hidden: bool = False

    @property
    def earned_date(self) -> str:
        return format_earned_time(self.earned_time)


# ---------------------------------------------------------------------------
# Low-level readers
# ---------------------------------------------------------------------------

def _read_json(path: Path, default):
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8-sig") as handle:
                return json.load(handle)
    except (OSError, ValueError):
        pass
    return default


def _pick_localized(value, fallback: str = "") -> str:
    """Pick the English string from a localized dict (or a plain string)."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for candidate in ("english", "en", "token"):
            text = value.get(candidate)
            if isinstance(text, str) and text.strip():
                return text
        for text in value.values():
            if isinstance(text, str) and text.strip():
                return text
    return fallback


def _is_earned(entry) -> bool:
    if not isinstance(entry, dict):
        return False
    return entry.get("earned") is True or (entry.get("earned_time") or 0) > 0


def _icon_path(icons_dir: Path, icon_ref: str | None) -> Path | None:
    if not icon_ref:
        return None
    candidate = icons_dir / Path(str(icon_ref)).name
    return candidate if candidate.exists() else None


# ---------------------------------------------------------------------------
# Library loading
# ---------------------------------------------------------------------------

def load_library(base_dir: Path) -> list[GameRecord]:
    """Load every game from ``games.json`` merged with the achievement store."""
    base_dir = Path(base_dir)
    raw_games = _read_json(base_dir / "games.json", {})
    if not isinstance(raw_games, dict):
        raw_games = {}

    store_root = base_dir / "LocAchiev_Data" / "Achievements"
    games: list[GameRecord] = []

    for key, entry in raw_games.items():
        if not isinstance(entry, dict):
            continue
        appid = entry.get("appid")
        try:
            appid = int(appid) if appid is not None else None
        except (TypeError, ValueError):
            appid = None

        game = GameRecord(
            key=str(key),
            name=str(entry.get("name") or entry.get("folder_name") or key),
            folder_name=str(entry.get("folder_name") or ""),
            appid=appid,
            status=str(entry.get("status") or "scanned"),
            raw_path=str(entry.get("raw_path") or ""),
            steam_api=str(entry.get("steam_api") or ""),
            is_unity=bool(entry.get("is_unity")),
            html_file=str(entry.get("html_file") or ""),
            header_image=entry.get("header_image"),
            genres=[str(g) for g in (entry.get("genres") or [])],
            release_date=str(entry.get("release_date") or ""),
            total_achievements_hint=int(entry.get("total_achievements") or 0),
        )

        if appid is not None:
            store_dir = store_root / str(appid)
            if store_dir.is_dir():
                game.store_dir = store_dir
                metadata = _read_json(store_dir / "metadata.json", {})
                if isinstance(metadata, dict):
                    game.unlocked = int(metadata.get("unlocked_count") or 0)
                    game.total = int(metadata.get("total_count") or 0)
                playtime_raw = ""
                try:
                    playtime_raw = (store_dir / "playtime.txt").read_text(
                        encoding="utf-8-sig"
                    ).strip()
                except OSError:
                    playtime_raw = ""
                try:
                    game.playtime_seconds = int(float(playtime_raw)) if playtime_raw else 0
                except ValueError:
                    game.playtime_seconds = 0
                game.has_store_data = game.total > 0 or game.unlocked > 0

        if game.total <= 0 and game.total_achievements_hint > 0:
            game.total = game.total_achievements_hint

        games.append(game)

    games.sort(key=lambda g: (g.name.lower(), g.key))
    return games


def load_achievements(store_dir: Path | None) -> list[AchievementRecord]:
    """Load the achievement list for one game store directory."""
    if store_dir is None:
        return []
    store_dir = Path(store_dir)
    schema = _read_json(store_dir / "schema.json", [])
    progress = _read_json(store_dir / "progress.json", {})
    if not isinstance(schema, list):
        schema = []
    if not isinstance(progress, dict):
        progress = {}

    icons_dir = store_dir / "icons"
    records: list[AchievementRecord] = []
    for entry in schema:
        if not isinstance(entry, dict):
            continue
        api_name = str(entry.get("name") or "")
        state = progress.get(api_name, {})
        earned = _is_earned(state)
        earned_time = 0
        if isinstance(state, dict):
            try:
                earned_time = int(state.get("earned_time") or 0)
            except (TypeError, ValueError):
                earned_time = 0
        records.append(
            AchievementRecord(
                api_name=api_name,
                display_name=_pick_localized(
                    entry.get("displayName"), api_name or "Achievement"
                ),
                description=_pick_localized(entry.get("description"), ""),
                icon_path=_icon_path(icons_dir, entry.get("icon")),
                icon_gray_path=_icon_path(icons_dir, entry.get("icon_gray")),
                earned=earned,
                earned_time=earned_time,
                hidden=bool(entry.get("hidden")),
            )
        )

    # Earned first, then alphabetical, so the list reads naturally.
    records.sort(key=lambda a: (not a.earned, a.display_name.lower(), a.api_name))
    return records


# ---------------------------------------------------------------------------
# Filtering, sorting, and statistics (pure functions)
# ---------------------------------------------------------------------------

def filter_games(
    games: list[GameRecord],
    query: str = "",
    status: str = "all",
    sort: str = "name",
) -> list[GameRecord]:
    """Filter and sort the library. ``status`` of "all" disables filtering."""
    result = list(games)
    term = (query or "").strip().lower()
    if term:
        def matches(game: GameRecord) -> bool:
            haystack = " ".join(
                [
                    game.name,
                    game.folder_name,
                    game.appid_label,
                    game.status_label,
                    " ".join(game.genres),
                ]
            ).lower()
            return term in haystack

        result = [g for g in result if matches(g)]

    if status and status != "all":
        result = [g for g in result if g.status == status]

    sort_keys = {
        "name": lambda g: (g.name.lower(), g.key),
        "completion_desc": lambda g: (-g.completion, g.name.lower()),
        "completion_asc": lambda g: (g.completion, g.name.lower()),
        "unlocked_desc": lambda g: (-g.unlocked, g.name.lower()),
        "total_desc": lambda g: (-g.total, g.name.lower()),
        "status": lambda g: (STATUS_ORDER.get(g.status, 99), g.name.lower()),
    }
    result.sort(key=sort_keys.get(sort, sort_keys["name"]))
    return result


def filter_achievements(
    achievements: list[AchievementRecord],
    query: str = "",
    state: str = "all",
) -> list[AchievementRecord]:
    """Filter achievements by text and earned state ("all"/"earned"/"locked")."""
    result = list(achievements)
    if state == "earned":
        result = [a for a in result if a.earned]
    elif state == "locked":
        result = [a for a in result if not a.earned]
    term = (query or "").strip().lower()
    if term:
        result = [
            a
            for a in result
            if term in f"{a.display_name} {a.description} {a.api_name}".lower()
        ]
    return result


def library_stats(games: list[GameRecord]) -> dict:
    """Aggregate library-wide statistics."""
    total_games = len(games)
    total_achievements = sum(g.total for g in games)
    unlocked = sum(g.unlocked for g in games)
    completion = (unlocked / total_achievements) if total_achievements else 0.0
    by_status: dict[str, int] = {}
    for game in games:
        by_status[game.status] = by_status.get(game.status, 0) + 1
    completed = sum(1 for g in games if g.total > 0 and g.completion >= 1.0)
    with_progress = sum(1 for g in games if g.unlocked > 0)
    return {
        "total_games": total_games,
        "total_achievements": total_achievements,
        "unlocked": unlocked,
        "locked": max(0, total_achievements - unlocked),
        "completion": completion,
        "completion_percent": round(completion * 100),
        "by_status": by_status,
        "completed_games": completed,
        "games_with_progress": with_progress,
        "total_playtime_seconds": sum(g.playtime_seconds for g in games),
    }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def format_playtime(seconds: int) -> str:
    """Format seconds as a compact duration, e.g. ``12h 30m``."""
    seconds = max(0, int(seconds or 0))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}h {minutes}m"
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def format_earned_time(timestamp: int) -> str:
    """Format a Unix timestamp as ``YYYY-MM-DD`` (empty when unknown)."""
    try:
        ts = int(timestamp or 0)
    except (TypeError, ValueError):
        return ""
    if ts <= 0:
        return ""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def format_number(value: int) -> str:
    """Format an integer with thousands separators."""
    return f"{int(value or 0):,}"
