"""Application bootstrap for the LocAchievs desktop application."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from rich.console import Console

from .main_window import MainWindow
from .themes import get_theme

console = Console()


def create_app(argv: list[str] | None = None, base_dir: Path | None = None):
    """Create the QApplication and main window without entering the loop."""
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("LocAchievs Desktop")
    app.setOrganizationName("LocAchievs")
    icon_path = Path(__file__).resolve().parent / "assets" / "app_icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    resolved_base = Path(base_dir) if base_dir is not None else Path(__file__).resolve().parent.parent
    window = MainWindow(resolved_base)
    theme = get_theme(window.theme.key)
    console.print(
        f"[bold green][OK][/bold green] LocAchievs Desktop ready "
        f"(theme: {theme.name}, games: {len(window.games)})"
    )
    return app, window


def run(argv: list[str] | None = None, base_dir: Path | None = None) -> int:
    """Create the application and run the Qt event loop."""
    app, window = create_app(argv, base_dir)
    window.show()
    return app.exec()
