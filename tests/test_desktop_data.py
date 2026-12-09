"""Tests for the desktop data layer (desktop_app/data.py).

Run with:  python -m pytest tests/test_desktop_data.py -v
       or: python tests/test_desktop_data.py
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from desktop_app.data import (  # noqa: E402
    filter_achievements,
    filter_games,
    format_earned_time,
    format_number,
    format_playtime,
    library_stats,
    load_achievements,
    load_library,
)


def log(msg, status="INFO"):
    print(f"[{status}] {msg}")


def test_load_library_from_repo():
    games = load_library(BASE_DIR)
    assert len(games) == 9, f"expected 9 games, got {len(games)}"
    names = [g.name for g in games]
    assert "Stardew Valley" in names
    stardew = next(g for g in games if g.name == "Stardew Valley")
    assert stardew.appid == 413150
    assert stardew.unlocked == 25, f"Stardew unlocked={stardew.unlocked}"
    assert stardew.total == 49, f"Stardew total={stardew.total}"
    assert stardew.has_store_data is True
    pending = [g for g in games if g.appid is None]
    assert pending, "expected pending (no AppID) games"
    assert all(g.status == "scanned" for g in pending)
    log(f"Loaded {len(games)} games from games.json", "OK")


def test_library_stats_consistency():
    games = load_library(BASE_DIR)
    stats = library_stats(games)
    assert stats["total_games"] == len(games)
    assert stats["unlocked"] == sum(g.unlocked for g in games)
    assert stats["total_achievements"] == sum(g.total for g in games)
    assert stats["locked"] == stats["total_achievements"] - stats["unlocked"]
    assert 0.0 <= stats["completion"] <= 1.0
    assert stats["completion_percent"] == round(stats["completion"] * 100)
    assert sum(stats["by_status"].values()) == len(games)
    log(f"Stats consistent: {stats['unlocked']}/{stats['total_achievements']} "
        f"({stats['completion_percent']}%)", "OK")


def test_filter_games():
    games = load_library(BASE_DIR)
    by_name = filter_games(games, query="stardew")
    assert [g.name for g in by_name] == ["Stardew Valley"]
    by_appid = filter_games(games, query="413150")
    assert [g.name for g in by_appid] == ["Stardew Valley"]
    active = filter_games(games, status="active")
    assert active and all(g.status == "active" for g in active)
    scanned = filter_games(games, status="scanned")
    assert scanned and all(g.status == "scanned" for g in scanned)
    by_completion = filter_games(games, sort="completion_desc")
    assert by_completion[0].completion >= by_completion[-1].completion
    assert len(filter_games(games, status="all")) == len(games)
    log("Game filtering and sorting work", "OK")


def test_load_achievements_stardew():
    games = load_library(BASE_DIR)
    stardew = next(g for g in games if g.name == "Stardew Valley")
    achievements = load_achievements(stardew.store_dir)
    assert len(achievements) == 49, f"expected 49, got {len(achievements)}"
    earned = [a for a in achievements if a.earned]
    assert len(earned) == 25, f"expected 25 earned, got {len(earned)}"
    assert all(a.display_name for a in achievements)
    assert any(a.icon_path is not None for a in achievements)
    # Earned entries sort first.
    assert achievements[0].earned is True
    locked = filter_achievements(achievements, state="locked")
    assert len(locked) == 24
    searched = filter_achievements(achievements, query="greenhorn")
    assert len(searched) == 1 and searched[0].display_name == "Greenhorn"
    log("Stardew achievements load with icons and earned states", "OK")


def test_load_achievements_missing_store():
    assert load_achievements(None) == []
    assert load_achievements(Path("/nonexistent/store")) == []
    log("Missing store directories return empty lists", "OK")


def test_format_helpers():
    assert format_playtime(0) == "0s"
    assert format_playtime(90) == "1m 30s"
    assert format_playtime(4500) == "1h 15m"
    assert format_earned_time(0) == ""
    assert format_earned_time(1795521649) == "2026-11-24"
    assert format_number(128490) == "128,490"
    log("Formatting helpers produce expected output", "OK")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            log(f"{test.__name__}: {exc}", "FAIL")
    log(f"{len(tests) - failed}/{len(tests)} data tests passed",
        "OK" if failed == 0 else "FAIL")
    raise SystemExit(1 if failed else 0)
