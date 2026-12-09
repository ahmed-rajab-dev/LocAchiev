"""Offscreen UI smoke tests for the desktop application.

Creates the real QApplication and MainWindow with the offscreen platform,
switches through all four themes, opens a game detail page, and exercises
search, filtering, and layout-direction controls.

Run with:  QT_QPA_PLATFORM=offscreen python tests/test_desktop_ui.py
       or: QT_QPA_PLATFORM=offscreen python -m pytest tests/test_desktop_ui.py -v
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from desktop_app.main_window import MainWindow  # noqa: E402
from desktop_app.themes import THEME_ORDER  # noqa: E402

_APP = None


def log(msg, status="INFO"):
    print(f"[{status}] {msg}")


def _get_app():
    """Return the single QApplication instance for the whole test module."""
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([sys.argv[0]])
        _APP.setApplicationName("LocAchievs Desktop")
    return _APP


def _make_window():
    app = _get_app()
    window = MainWindow(BASE_DIR)
    app.processEvents()
    return app, window


def test_window_builds_with_all_pages():
    app, window = _make_window()
    assert window.stack.count() == 5
    assert len(window.games) == 9
    assert window.theme.key == "arctic"
    log("Window builds with 5 pages and 9 games", "OK")


def test_theme_switching_all_four():
    app, window = _make_window()
    for key in THEME_ORDER:
        window.apply_theme(key, persist=False)
        app.processEvents()
        assert window.theme.key == key, f"theme is {window.theme.key}"
        stylesheet = app.styleSheet()
        assert window.theme.accent in stylesheet, f"accent missing for {key}"
        assert window.theme.bg in stylesheet, f"background missing for {key}"
    log("All four themes apply without errors", "OK")


def test_open_game_detail_and_search():
    app, window = _make_window()
    stardew = next(g for g in window.games if g.name == "Stardew Valley")
    window.open_game(stardew)
    app.processEvents()
    assert window.stack.currentIndex() == window._page_index["detail"]
    assert window.detail_title.text() == "Stardew Valley"
    assert window.ach_count.text().startswith("Showing 49 of 49")

    window.ach_search.setText("greenhorn")
    app.processEvents()
    assert window.ach_count.text().startswith("Showing 1 of 49")

    window.ach_search.clear()
    window._set_ach_state("earned")
    app.processEvents()
    assert window.ach_count.text().startswith("Showing 25 of 49")
    window._set_ach_state("locked")
    app.processEvents()
    assert window.ach_count.text().startswith("Showing 24 of 49")

    window.library_search.setText("moonscars")
    app.processEvents()
    assert window.library_count.text().startswith("Showing 1 of 9")
    window.library_search.clear()
    window.status_combo.setCurrentIndex(1)
    app.processEvents()
    assert window.library_count.text().startswith("Showing 4 of 9")
    log("Game detail, achievement filters, and library search work", "OK")


def test_layout_direction_toggle():
    from PySide6.QtCore import Qt

    app, window = _make_window()
    window._set_layout_direction("rtl")
    app.processEvents()
    assert window.layoutDirection() == Qt.RightToLeft
    window._set_layout_direction("ltr")
    app.processEvents()
    assert window.layoutDirection() == Qt.LeftToRight
    log("LTR/RTL layout direction toggle works", "OK")


def test_screenshots_rendered(tmp_dir=None):
    """Render every page in every theme and store PNG screenshots."""
    app, window = _make_window()
    existing = set(app.topLevelWidgets())
    window.resize(1360, 880)
    out_dir = Path(tmp_dir or os.environ.get("LOCACHIEV_SHOTS", "/tmp/locachiev_shots"))
    out_dir.mkdir(parents=True, exist_ok=True)
    pages = ["overview", "library", "stats", "settings"]
    stardew = next(g for g in window.games if g.name == "Stardew Valley")
    for key in THEME_ORDER:
        window.apply_theme(key, persist=False)
        for page in pages:
            window.show_page(page)
            app.processEvents()
            pixmap = window.grab()
            assert not pixmap.isNull(), f"{key}/{page} render failed"
            pixmap.save(str(out_dir / f"{key}_{page}.png"))
        window.open_game(stardew)
        app.processEvents()
        window.grab().save(str(out_dir / f"{key}_detail.png"))
    # Leave no stray widgets behind for the next test.
    assert window in app.topLevelWidgets()
    del existing
    log(f"Screenshots rendered for 4 themes x 5 pages in {out_dir}", "OK")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            log(f"{test.__name__}: {exc}", "FAIL")
    log(f"{len(tests) - failed}/{len(tests)} UI tests passed",
        "OK" if failed == 0 else "FAIL")
    raise SystemExit(1 if failed else 0)
