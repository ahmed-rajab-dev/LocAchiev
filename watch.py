"""
LocAchievs Background Watcher.

Runs the achievement build pipeline continuously so newly unlocked achievements
are picked up without any manual action.

Each cycle:
  1. Reads live progress from %APPDATA%\\GSE Saves\\<AppID>\\achievements.json.
  2. Reads the achievement schema and icons from each game's steam_settings/.
  3. Updates LocAchiev_Data/Achievements/<AppID>/ and syncs the AppData mirror.
  4. Rebuilds Hall of Fame/<Game>.html only when its inputs actually changed.
  5. Republished index.html only when its rendered content actually changed.

Usage:
    python watch.py                     # continuous, every 15 minutes
    python watch.py --interval 300      # continuous, every 5 minutes
    python watch.py --once              # single cycle (Task Scheduler / run_build.bat)
    python watch.py --force             # disable incremental skipping

Operational flags:
    .pause   present -> cycles are skipped, the process stays alive
    .stop    present -> the watcher exits cleanly (the flag is removed on exit)
"""

import argparse
import ctypes
import json
import os
import signal
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

import build

# Resolve working base directory (works for both .py script and frozen .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent.resolve()
else:
    BASE_DIR = Path(__file__).parent.resolve()

DATA_DIR = BASE_DIR / "LocAchiev_Data"
LOG_DIR = DATA_DIR / "logs"
DEFAULT_LOG_FILE = LOG_DIR / "watch.log"
PID_FILE = DATA_DIR / "watch.pid"
STATUS_FILE = DATA_DIR / "watch_status.json"
PAUSE_FILE = BASE_DIR / ".pause"
STOP_FILE = BASE_DIR / ".stop"

DEFAULT_INTERVAL_SECONDS = 15 * 60
MIN_INTERVAL_SECONDS = 30
MAX_LOG_BYTES = 5 * 1024 * 1024


def timestamp():
    """Returns a human readable local timestamp for log lines."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def rotate_log(log_file):
    """Keeps a single backup when the log exceeds MAX_LOG_BYTES."""
    try:
        if log_file.exists() and log_file.stat().st_size > MAX_LOG_BYTES:
            backup = log_file.with_suffix(log_file.suffix + ".1")
            if backup.exists():
                backup.unlink()
            log_file.rename(backup)
    except OSError:
        pass


class CycleLogger:
    """
    Writes timestamped cycle summaries to a persistent log file and mirrors
    build output to the terminal when one is attached.

    When launched through pythonw.exe (no stdout), all output goes to the log.
    """

    def __init__(self, log_file, quiet=False):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.quiet = quiet
        self._handle = None
        self.console = self._create_console()

    def _create_console(self):
        if not self.quiet and sys.stdout is not None:
            return Console()
        self._handle = open(self.log_file, "a", encoding="utf-8")
        return Console(file=self._handle, force_terminal=False, width=160)

    def log(self, message):
        """Appends one timestamped line to the log file."""
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp()}] {message}\n")
        except OSError:
            pass

    def close(self):
        if self._handle is not None:
            try:
                self._handle.close()
            except OSError:
                pass
            self._handle = None


def read_status():
    """Reads the last persisted watcher status dictionary."""
    try:
        data = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_status(updates):
    """Atomically merges and persists watcher status for external inspection."""
    data = read_status()
    data.update(updates)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_file = STATUS_FILE.with_suffix(".tmp")
    temp_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp_file, STATUS_FILE)


def is_pid_running(pid):
    """Returns True when a process with the given PID is alive."""
    if not pid or pid <= 0:
        return False

    if os.name == "nt":
        process_query_limited_information = 0x1000
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(process_query_limited_information, False, int(pid))
        if handle:
            kernel32.CloseHandle(handle)
            return True
        return False

    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def acquire_lock():
    """
    Ensures only one watcher instance (or one scheduled cycle) runs at a time.
    Returns (acquired, owning_pid).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if PID_FILE.exists():
        try:
            owner_pid = int(PID_FILE.read_text(encoding="ascii").strip())
        except Exception:
            owner_pid = 0
        if owner_pid and owner_pid != os.getpid() and is_pid_running(owner_pid):
            return False, owner_pid

    PID_FILE.write_text(str(os.getpid()), encoding="ascii")
    return True, os.getpid()


def release_lock():
    """Removes the PID file only when it still belongs to this process."""
    try:
        if PID_FILE.exists() and PID_FILE.read_text(encoding="ascii").strip() == str(os.getpid()):
            PID_FILE.unlink()
    except OSError:
        pass


def run_cycle(logger, incremental):
    """
    Executes one full build cycle and records its outcome.
    Returns True on success, False when the pipeline reported a critical failure.
    """
    started = time.time()
    logger.log("Cycle started.")

    try:
        stats = build.build_achievements(incremental=incremental, console_override=logger.console)
    except Exception:
        duration = round(time.time() - started, 2)
        logger.log(f"Cycle crashed after {duration}s:\n{traceback.format_exc()}")
        write_status(
            {
                "running": True,
                "pid": os.getpid(),
                "last_outcome": "crashed",
                "last_run_at": timestamp(),
                "last_duration_seconds": duration,
            }
        )
        return False

    duration = round(time.time() - started, 2)

    if stats is None:
        logger.log(f"Cycle finished with a critical error after {duration}s.")
        write_status(
            {
                "running": True,
                "pid": os.getpid(),
                "last_outcome": "critical-error",
                "last_run_at": timestamp(),
                "last_duration_seconds": duration,
            }
        )
        return False

    logger.log(
        "Cycle finished in {duration}s | eligible={eligible} | pages_written={written} | "
        "pages_unchanged={unchanged} | store_created={created} | store_updated={updated} | "
        "errors={errors}".format(
            duration=duration,
            eligible=stats.get("eligible_games", 0),
            written=stats.get("pages_written", 0),
            unchanged=stats.get("pages_unchanged", 0),
            created=stats.get("store_created", 0),
            updated=stats.get("store_updated", 0),
            errors=stats.get("pages_skipped", 0),
        )
    )
    write_status(
        {
            "running": True,
            "pid": os.getpid(),
            "last_outcome": "ok",
            "last_run_at": timestamp(),
            "last_duration_seconds": duration,
            "last_stats": stats,
        }
    )
    return True


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Run the LocAchievs achievement build pipeline in the background.",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL_SECONDS,
        help="Seconds between cycles (default: 900 = 15 minutes).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single cycle and exit (suitable for Task Scheduler).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild every page even when its inputs are unchanged.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Write build output to the log file only, even when a terminal is attached.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_FILE,
        help="Path to the watcher log file.",
    )
    return parser.parse_args()


def main():
    args = parse_arguments()

    if args.interval < MIN_INTERVAL_SECONDS:
        print(f"[ERROR] --interval must be at least {MIN_INTERVAL_SECONDS} seconds.")
        return 2

    log_file = args.log_file if args.log_file.is_absolute() else BASE_DIR / args.log_file
    rotate_log(log_file)
    logger = CycleLogger(log_file, quiet=args.quiet)

    acquired, owner_pid = acquire_lock()
    if not acquired:
        message = f"Another watcher/build cycle is already running (PID {owner_pid}). Exiting."
        logger.log(message)
        logger.console.print(f"[bold yellow][SKIP][/bold yellow] {message}")
        logger.close()
        return 1

    stop_requested = {"value": False}

    def handle_signal(signum, _frame):
        stop_requested["value"] = True
        logger.log(f"Received signal {signum}; stopping after the current cycle.")

    try:
        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
    except (ValueError, OSError):
        pass

    mode = "single cycle" if args.once else f"every {args.interval} seconds"
    logger.console.print(
        Panel.fit(
            "[bold cyan]LocAchievs Background Watcher[/bold cyan]\n"
            f"[dim]Base Directory: {BASE_DIR}[/dim]\n"
            f"[dim]Mode: {mode}[/dim]\n"
            f"[dim]Log File: {log_file}[/dim]",
            border_style="cyan",
        )
    )
    logger.log(f"Watcher started (PID {os.getpid()}, mode: {mode}).")

    exit_code = 0
    try:
        if args.once:
            if PAUSE_FILE.exists():
                logger.log("Cycle skipped because .pause is present.")
                write_status({"running": False, "pid": None, "paused": True, "last_outcome": "paused"})
                return exit_code
            if not run_cycle(logger, incremental=not args.force):
                exit_code = 1
            write_status({"running": False, "pid": None, "paused": False})
            return exit_code

        while not stop_requested["value"]:
            if STOP_FILE.exists():
                logger.log(".stop flag detected; exiting cleanly.")
                break

            if PAUSE_FILE.exists():
                logger.log("Cycle skipped because .pause is present.")
                write_status(
                    {
                        "running": True,
                        "paused": True,
                        "pid": os.getpid(),
                        "last_outcome": "paused",
                        "last_check_at": timestamp(),
                    }
                )
            else:
                write_status({"running": True, "paused": False, "pid": os.getpid()})
                run_cycle(logger, incremental=not args.force)

            write_status(
                {
                    "interval_seconds": args.interval,
                    "next_run_at": datetime.fromtimestamp(time.time() + args.interval).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                }
            )

            deadline = time.time() + args.interval
            while time.time() < deadline and not stop_requested["value"]:
                if STOP_FILE.exists():
                    stop_requested["value"] = True
                    break
                time.sleep(1)

        return 0
    finally:
        if STOP_FILE.exists():
            try:
                STOP_FILE.unlink()
            except OSError:
                pass
        release_lock()
        write_status(
            {
                "running": False,
                "pid": None,
                "paused": PAUSE_FILE.exists(),
                "stopped_at": timestamp(),
            }
        )
        logger.log("Watcher stopped.")
        logger.close()


if __name__ == "__main__":
    sys.exit(main())
