"""Render preview screenshots of the desktop app without a real display.

Usage:
    QT_QPA_PLATFORM=offscreen python desktop_app/render_previews.py [out_dir]

The default output directory is ``desktop_app/screenshots`` (ignored by Git).
Every theme is rendered on the overview, library, detail, statistics, and
settings pages, plus one right-to-left variant.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from desktop_app.main_window import MainWindow  # noqa: E402
from desktop_app.themes import THEME_ORDER  # noqa: E402

SIZE = (1360, 880)
PAGES = ["overview", "library", "stats", "settings"]


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication([argv[0]])
    window = MainWindow(BASE_DIR)
    window.resize(*SIZE)
    stardew = next(
        (g for g in window.games if g.name == "Stardew Valley"), window.games[0]
    )

    written = 0
    for key in THEME_ORDER:
        window.apply_theme(key, persist=False)
        for page in PAGES:
            window.show_page(page)
            app.processEvents()
            target = out_dir / f"{key}_{page}.png"
            window.grab().save(str(target))
            written += 1
        window.open_game(stardew)
        app.processEvents()
        window.grab().save(str(out_dir / f"{key}_detail.png"))
        written += 1

    # One right-to-left pass to document the mirrored layout.
    window.apply_theme("arctic", persist=False)
    window._apply_layout_direction("rtl")
    window.show_page("library")
    app.processEvents()
    window.grab().save(str(out_dir / "arctic_library_rtl.png"))
    written += 1
    window._apply_layout_direction("ltr")

    print(f"[OK] Wrote {written} screenshots to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
