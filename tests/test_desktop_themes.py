"""Tests for the desktop theme system (desktop_app/themes.py).

Run with:  python -m pytest tests/test_desktop_themes.py -v
       or: python tests/test_desktop_themes.py
"""

import re
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from desktop_app.themes import (  # noqa: E402
    DEFAULT_THEME_KEY,
    THEME_ORDER,
    THEMES,
    build_qss,
    export_css_tokens,
    export_token_table,
    get_theme,
    load_settings,
    save_settings,
)

ARABIC_REGEX = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
EMOJI_REGEX = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")


def log(msg, status="INFO"):
    print(f"[{status}] {msg}")


def test_four_themes_registered():
    assert THEME_ORDER == ["arctic", "zaytoun", "sahara", "nocturne"]
    assert set(THEMES) == set(THEME_ORDER)
    assert DEFAULT_THEME_KEY == "arctic"
    assert get_theme("nope").key == "arctic"
    log("Four themes registered: arctic, zaytoun, sahara, nocturne", "OK")


def test_theme_tokens_valid():
    for key in THEME_ORDER:
        problems = THEMES[key].validate()
        assert not problems, f"{key}: {problems}"
    log("All theme tokens are valid colors and radii", "OK")


def test_guide_token_values():
    arctic = THEMES["arctic"]
    assert (arctic.bg, arctic.surface, arctic.accent) == ("#131921", "#1B232E", "#D48E6A")
    assert (arctic.ink, arctic.muted) == ("#F0ECE4", "#B7C1CC")
    zaytoun = THEMES["zaytoun"]
    assert (zaytoun.bg, zaytoun.accent, zaytoun.radius) == ("#0E1410", "#C8E06A", 0)
    sahara = THEMES["sahara"]
    assert (sahara.bg, sahara.accent, sahara.radius) == ("#EDE4D2", "#1F4E9C", 10)
    assert sahara.dark is False
    nocturne = THEMES["nocturne"]
    assert (nocturne.bg, nocturne.accent, nocturne.radius) == ("#100D15", "#FFAA7A", 12)
    log("Token values match the HTML guides", "OK")


def test_qss_contains_core_selectors():
    required = [
        "QMainWindow",
        'QPushButton[variant="primary"]',
        'QPushButton[variant="soft"]',
        'QPushButton[variant="ghost"]',
        'QPushButton[variant="danger"]',
        'QPushButton[variant="nav"]',
        'QPushButton[variant="theme"]',
        'QPushButton[variant="pill"]',
        "QLineEdit",
        "QComboBox",
        "QTableWidget",
        "QTabWidget::pane",
        "QScrollBar:vertical",
        "QProgressBar",
        "QToolTip",
        "QMenu",
        "QStatusBar",
        'QLabel[role="h1"]',
        'QLabel[role="stat-value"]',
        'QFrame[card="true"]',
    ]
    for key in THEME_ORDER:
        qss = build_qss(THEMES[key])
        for selector in required:
            assert selector in qss, f"{key} QSS missing {selector}"
        assert THEMES[key].accent in qss, f"{key} QSS missing accent color"
    log("QSS covers all core selectors for every theme", "OK")


def test_token_export():
    css = export_css_tokens(THEMES["zaytoun"])
    for token in ("--bg: #0E1410", "--accent: #C8E06A", "--radius: 0px"):
        assert token in css, f"CSS export missing {token}"
    table = export_token_table(THEMES["arctic"])
    assert len(table) == 16
    assert table[0] == ("Background", "#131921")
    log("CSS token export and token table are correct", "OK")


def test_settings_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "ui_settings.json"
        assert load_settings(path)["theme"] == "arctic"
        assert save_settings(path, {"theme": "sahara", "layout_direction": "rtl",
                                    "last_page": "library"}) is True
        loaded = load_settings(path)
        assert loaded["theme"] == "sahara"
        assert loaded["layout_direction"] == "rtl"
        assert loaded["last_page"] == "library"
    log("Settings save/load roundtrip works", "OK")


def test_english_only_compliance():
    errors = []
    for path in sorted((BASE_DIR / "desktop_app").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if ARABIC_REGEX.search(text):
            errors.append(f"{path.name}: contains Arabic characters")
        if EMOJI_REGEX.search(text):
            errors.append(f"{path.name}: contains emoji")
    assert not errors, "; ".join(errors)
    log("desktop_app sources are English-only with no emojis", "OK")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            log(f"{test.__name__}: {exc}", "FAIL")
    log(f"{len(tests) - failed}/{len(tests)} theme tests passed",
        "OK" if failed == 0 else "FAIL")
    raise SystemExit(1 if failed else 0)
