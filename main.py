"""Launcher for the LocAchievs desktop application.

Usage:
    python main.py
"""

import sys
from pathlib import Path

from rich.console import Console

console = Console()


def main() -> int:
    base_dir = Path(__file__).resolve().parent
    console.print("[bold cyan][INFO][/bold cyan] Starting LocAchievs Desktop...")
    try:
        from desktop_app.app import run
    except ImportError as exc:
        console.print(
            f"[bold red][ERROR][/bold red] Missing dependency: {exc}. "
            "Run: pip install -r requirements.txt"
        )
        return 1
    return run(sys.argv, base_dir)


if __name__ == "__main__":
    raise SystemExit(main())
