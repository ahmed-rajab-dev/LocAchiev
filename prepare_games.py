import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from game_path_utils import (
    detect_engine_and_exe_dir,
    is_excluded_dir,
    resolve_execution_root,
)

# Resolve working base directory (works for both .py script and frozen .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent.resolve()
else:
    BASE_DIR = Path(__file__).parent.resolve()

console = Console()


def _is_trusted_engine_dll_dir(dll_dir: Path, game_root: Path, engine_type: str) -> bool:
    """Checks whether a DLL directory matches standard engine layout patterns."""
    try:
        rel_parts = [p.lower() for p in dll_dir.relative_to(game_root).parts]
    except ValueError:
        rel_parts = []
    rel_str = "/".join(rel_parts)

    if engine_type == "unity":
        return "plugins" in rel_parts
    if engine_type == "unreal":
        return "binaries" in rel_parts
    return rel_str in {"bin/x64", "bin/win64", "x64", "win64", "bin"} or "bin" in rel_parts


def discover_dll_targets(
    game_root: Path,
    engine_type: str,
    exe_dir: Path,
    exe_bitness: str | None,
) -> tuple[list[tuple[Path, str]], str]:
    """
    Discovers and scores target deployment directories for steam_api(64).dll or legacy steam.dll.
    Defaults to 64-bit when both 64-bit and 32-bit binaries exist, notifying the user.
    Always includes exe_dir in the returned deployment targets.
    Returns: ([(target_dir, mode)], chosen_bitness) where mode is '64', '86', or 'steam_old'.
    """
    api_candidates: list[tuple[Path, str]] = []
    legacy_steam_dlls: list[Path] = []

    for root, dirs, files in os.walk(game_root):
        curr = Path(root)
        dirs[:] = [d for d in dirs if not is_excluded_dir(curr / d)]
        for f in files:
            low = f.lower()
            if low == "steam_api64.dll":
                api_candidates.append((curr / f, "64"))
            elif low == "steam_api.dll":
                api_candidates.append((curr / f, "86"))
            elif low == "steam.dll":
                legacy_steam_dlls.append(curr / f)

    if not api_candidates and legacy_steam_dlls:
        target_dirs: list[tuple[Path, str]] = []
        seen = set()
        for dll_p in legacy_steam_dlls:
            if dll_p.parent not in seen:
                target_dirs.append((dll_p.parent, "steam_old"))
                seen.add(dll_p.parent)
        if exe_dir not in seen:
            target_dirs.append((exe_dir, "steam_old"))
        return target_dirs, "86"

    has_64 = any(bit == "64" for _, bit in api_candidates)
    has_86 = any(bit == "86" for _, bit in api_candidates)

    if has_64 and has_86:
        console.print(
            "  [bold yellow][NOTICE][/bold yellow] Multi-architecture game detected (64-bit & 32-bit). "
            "Defaulting to [bold cyan]64-bit (steam_api64.dll)[/bold cyan]."
        )
        chosen_bitness = "64"
    elif has_64:
        chosen_bitness = "64"
    elif has_86:
        chosen_bitness = "86"
    else:
        chosen_bitness = exe_bitness if exe_bitness in {"64", "86"} else "64"

    filtered_candidates = [(p, b) for p, b in api_candidates if b == chosen_bitness]
    if not filtered_candidates:
        filtered_candidates = api_candidates

    scored: list[tuple[int, Path, str]] = []
    for dll_path, bit in filtered_candidates:
        parent = dll_path.parent
        score = 0
        if parent == exe_dir:
            score += 50
        if _is_trusted_engine_dll_dir(parent, game_root, engine_type):
            score += 40
        if exe_bitness and bit == exe_bitness:
            score += 35
        if bit == "64":
            score += 25
        try:
            sibling_names = {item.name.lower() for item in parent.iterdir() if item.is_file()}
        except Exception:
            sibling_names = set()
        if any(name in sibling_names for name in ("steam_appid.txt", "steam_emu.ini")) or any(
            name.endswith((".rne", ".cdx")) for name in sibling_names
        ):
            score += 20
        try:
            depth = len(parent.relative_to(game_root).parts)
        except ValueError:
            depth = 99
        if depth <= 1:
            score += 10
        scored.append((score, parent, bit))

    target_dirs = []
    seen_dirs = set()

    if scored:
        scored.sort(key=lambda item: (-item[0], len(item[1].parts)))
        top_score = scored[0][0]
        # Keep top-scoring candidate(s) and trusted engine plugin/binary locations
        for score, parent, bit in scored:
            is_engine_loc = _is_trusted_engine_dll_dir(parent, game_root, engine_type)
            if (score >= top_score - 10 or is_engine_loc) and parent not in seen_dirs:
                target_dirs.append((parent, bit))
                seen_dirs.add(parent)

    # Always include the main executable directory in deployment targets
    if exe_dir not in seen_dirs:
        target_dirs.append((exe_dir, chosen_bitness))
        seen_dirs.add(exe_dir)

    return target_dirs, chosen_bitness


def find_authentic_dll_for_interfaces(
    target_dirs: list[tuple[Path, str]],
    dll_file_name: str,
    known_emu_sizes: set[int],
) -> Path | None:
    """
    Finds the best authentic original steam_api(64).dll for generating steam_interfaces.txt.
    Checks api_old/, crack backup extensions (.rne, .cdx, .bak, .org, _orig, _legit),
    and finally the current DLL if its size does not match known emulator binaries.
    """
    stem = Path(dll_file_name).stem  # steam_api64 or steam_api
    backup_candidates = [
        f"{stem}.rne",
        f"{stem}.cdx",
        f"{dll_file_name}.bak",
        f"{stem}.bak",
        f"{dll_file_name}.org",
        f"{stem}.org",
        f"{stem}_orig.dll",
        f"{stem}_legit.dll",
    ]

    for t_dir, _ in target_dirs:
        api_old_cand = t_dir / "api_old" / dll_file_name
        if api_old_cand.exists() and api_old_cand.is_file():
            return api_old_cand

    for t_dir, _ in target_dirs:
        for cand_name in backup_candidates:
            cand = t_dir / cand_name
            if cand.exists() and cand.is_file():
                return cand

    for t_dir, _ in target_dirs:
        curr_dll = t_dir / dll_file_name
        if curr_dll.exists() and curr_dll.is_file():
            try:
                if curr_dll.stat().st_size not in known_emu_sizes:
                    return curr_dll
            except Exception:
                return curr_dll

    return None


def generate_steam_interfaces_file(
    gen_iface_dir: Path,
    steam_settings_dir: Path,
    original_dll: Path | None,
    bitness: str,
) -> None:
    """Generates steam_interfaces.txt inside steam_settings/ using LocAchievs/generate_interface."""
    interfaces_file = steam_settings_dir / "steam_interfaces.txt"
    if interfaces_file.exists() and interfaces_file.stat().st_size > 0:
        console.print("    [bold green][SKIP][/bold green] 'steam_interfaces.txt' already exists in steam_settings.")
        return

    if not original_dll or not original_dll.exists():
        console.print("    [dim yellow][SKIP][/dim yellow] No authentic original DLL found for 'steam_interfaces.txt' generation.")
        return

    exe_name = "generate_interfaces64.exe" if bitness == "64" else "generate_interfaces.exe"
    gen_exe = gen_iface_dir / exe_name
    if not gen_exe.exists():
        alt_exe = gen_iface_dir / ("generate_interfaces.exe" if bitness == "64" else "generate_interfaces64.exe")
        if alt_exe.exists():
            gen_exe = alt_exe
        else:
            console.print(f"    [dim yellow][SKIP][/dim yellow] Interface generator not found in '{gen_iface_dir.name}'.")
            return

    try:
        subprocess.run(
            [str(gen_exe), str(original_dll)],
            cwd=str(steam_settings_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        if interfaces_file.exists() and interfaces_file.stat().st_size > 0:
            console.print(f"    [bold green][SUCCESS][/bold green] Generated 'steam_interfaces.txt' from '{original_dll.name}'.")
        else:
            console.print("    [dim yellow][WARN][/dim yellow] Interface generator ran but 'steam_interfaces.txt' was not created.")
    except Exception as e:
        console.print(f"    [yellow][WARN][/yellow] Failed generating 'steam_interfaces.txt': {e}")


def deploy_binary_with_backup(
    src_bin_path: Path,
    target_dir: Path,
    target_filename: str,
    known_emu_sizes: set[int],
    backup_only_if_exists: bool = True,
) -> None:
    """
    Atomically backs up an existing binary to api_old/, deploys the replacement binary,
    and records a tracking copy in api_new/ for clean rollback via reset.py.
    """
    dest_path = target_dir / target_filename
    api_old_dir = target_dir / "api_old"
    api_old_file = api_old_dir / target_filename
    api_new_dir = target_dir / "api_new"
    api_new_file = api_new_dir / target_filename
    legacy_old_file = target_dir / "old_api" / target_filename

    # 1. Backup Original Binary (api_old)
    if api_old_file.exists():
        console.print(f"      [bold green][SKIP][/bold green] Backup already exists in 'api_old/{target_filename}'.")
    elif legacy_old_file.exists():
        console.print(f"      [cyan][MIGRATE][/cyan] Migrating legacy 'old_api/{target_filename}' to 'api_old/'...")
        try:
            api_old_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(legacy_old_file, api_old_file)
            if not any((target_dir / "old_api").iterdir()):
                shutil.rmtree(target_dir / "old_api")
            console.print(f"      [bold green][SUCCESS][/bold green] Migrated to: {api_old_file}")
        except Exception as e:
            console.print(f"      [bold red][ERROR][/bold red] Migration failed for '{target_filename}': {e}")
    elif dest_path.exists():
        try:
            dest_size = dest_path.stat().st_size
            src_size = src_bin_path.stat().st_size
            is_already_emu = (dest_size == src_size) or (dest_size in known_emu_sizes)
        except Exception:
            is_already_emu = False

        if is_already_emu:
            console.print(f"      [dim yellow][SKIP][/dim yellow] Existing '{target_filename}' matches emulator binary. Skipping backup.")
        else:
            try:
                api_old_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest_path, api_old_file)
                console.print(f"      [bold green][SUCCESS][/bold green] Backed up original '{target_filename}' to 'api_old/'.")
            except Exception as e:
                console.print(f"      [bold red][ERROR][/bold red] Failed backing up '{target_filename}': {e}")
    elif backup_only_if_exists:
        console.print(f"      [dim yellow][SKIP][/dim yellow] No existing '{target_filename}' found to back up.")

    # 2. Deploy Replacement Binary
    if not src_bin_path.exists():
        console.print(f"      [bold red][ERROR][/bold red] Source '{src_bin_path.name}' not found.")
        return

    if dest_path.exists() and dest_path.stat().st_size == src_bin_path.stat().st_size:
        console.print(f"      [bold green][SKIP][/bold green] '{target_filename}' is already deployed at target.")
    else:
        try:
            shutil.copy2(src_bin_path, dest_path)
            console.print(f"      [bold green][SUCCESS][/bold green] '{target_filename}' deployed successfully!")
        except Exception as e:
            console.print(f"      [bold red][ERROR][/bold red] Failed deploying '{target_filename}': {e}")

    # 3. Track Copy in api_new
    if api_new_file.exists() and api_new_file.stat().st_size == src_bin_path.stat().st_size:
        console.print(f"      [bold green][SKIP][/bold green] Copy already exists in 'api_new/{target_filename}'.")
    else:
        try:
            api_new_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_bin_path, api_new_file)
            console.print(f"      [bold green][SUCCESS][/bold green] Saved tracking copy in 'api_new/{target_filename}'.")
        except Exception as e:
            console.print(f"      [bold red][ERROR][/bold red] Failed saving copy in 'api_new/{target_filename}': {e}")


def collect_known_emu_sizes(default_dll_dir: Path, companions_dir: Path, archive_dir: Path) -> set[int]:
    """Collects file sizes of known emulator binaries to prevent backing up emulator DLLs into api_old."""
    sizes: set[int] = set()
    for d in (default_dll_dir, companions_dir, archive_dir):
        if d.exists() and d.is_dir():
            for item in d.rglob("*.dll"):
                try:
                    sizes.add(item.stat().st_size)
                except Exception:
                    pass
    return sizes


def prepare_and_deploy_games():
    console.print(
        Panel.fit(
            "[bold cyan]Game Preparation & Deployment Tool (Hybrid Option 4)[/bold cyan]\n"
            f"[dim]Base Directory: {BASE_DIR}[/dim]",
            border_style="cyan",
        )
    )

    games_json_file = BASE_DIR / "games.json"
    gbe_dir = BASE_DIR / "gbe_settings_generator"
    output_dir = gbe_dir / "_OUTPUT"
    output_done_dir = gbe_dir / "_OUTPUT_DONE"
    default_dll_dir = gbe_dir / "_DEFAULT" / "0"
    companions_dir = BASE_DIR / "emu_companions"
    gen_iface_dir = BASE_DIR / "generate_interface"
    archive_dlls_dir = BASE_DIR / "archive" / "older dlls"

    # -------------------------------------------------------------
    # Step 1: Check Required Files and Workspace
    # -------------------------------------------------------------
    console.print("\n[bold cyan][1/4] Verifying workspace setup and files...[/bold cyan]")
    missing_items = []
    if not games_json_file.exists():
        missing_items.append(f"Missing database: {games_json_file.name}")
    if not gbe_dir.exists() or not gbe_dir.is_dir():
        missing_items.append(f"Missing directory: {gbe_dir.name}")

    if missing_items:
        console.print(
            Panel.fit(
                "[bold red]Critical Error: Missing required components:[/bold red]\n"
                + "\n".join(f" - {item}" for item in missing_items),
                border_style="red",
            )
        )
        return False

    console.print(f" [bold green][OK][/bold green] Verified: {games_json_file.name}")
    console.print(f" [bold green][OK][/bold green] Verified: {gbe_dir.name}")
    if companions_dir.exists():
        console.print(f" [bold green][OK][/bold green] Verified: {companions_dir.name}")
    if gen_iface_dir.exists():
        console.print(f" [bold green][OK][/bold green] Verified: {gen_iface_dir.name}")

    known_emu_sizes = collect_known_emu_sizes(default_dll_dir, companions_dir, archive_dlls_dir)

    # -------------------------------------------------------------
    # Step 2: Load games.json
    # -------------------------------------------------------------
    try:
        with open(games_json_file, "r", encoding="utf-8-sig") as f:
            games = json.load(f)
        console.print(f" [bold green][OK][/bold green] Loaded database with {len(games)} game entry(ies).")
    except Exception as e:
        console.print(f" [bold red][ERROR][/bold red] Failed reading '{games_json_file.name}': {e}")
        return False

    # Anything with an AppID that has no deployment record yet is a candidate. The
    # status field is advisory, so it is not used to hide games from this list.
    active_games = [
        g for g in games.values()
        if g.get("appid") and not isinstance(g.get("deployment"), dict)
    ]

    # -------------------------------------------------------------
    # Step 3: Unity Game Filter & Interactive Selection
    # -------------------------------------------------------------
    console.print("\n[bold cyan][2/4] Game Selection & Filtering...[/bold cyan]")
    unity_input = console.input(
        "[bold yellow]Do you want to process Unity games as well? (y/N) [Default: n]: [/bold yellow]"
    ).strip().lower()

    include_unity = (unity_input == "y")
    if include_unity:
        console.print(" [magenta][MODE] ALL games (Unity & Non-Unity) will be available.[/magenta]")
        filtered_active_games = active_games[:]
    else:
        console.print(" [cyan][MODE] Unity games are EXCLUDED from selection.[/cyan]")
        filtered_active_games = [g for g in active_games if not g.get("is_unity", False)]

    to_generate = []
    if filtered_active_games:
        table_title = "AVAILABLE UN-PREPARED GAMES (ALL)" if include_unity else "AVAILABLE UN-PREPARED NON-UNITY GAMES"
        games_table = Table(title=table_title, border_style="cyan")
        games_table.add_column("#", style="bold cyan", width=4)
        games_table.add_column("Game Name", style="white")
        games_table.add_column("AppID", style="green")

        for idx, g in enumerate(filtered_active_games, 1):
            games_table.add_row(str(idx), g["name"], str(g["appid"]))

        console.print()
        console.print(games_table)
    else:
        console.print("\n[yellow][INFO] No games with an AppID are awaiting selection for this filter.[/yellow]")

    console.print()
    user_input = console.input(
        "[bold yellow]Select games (Enter = Skip New Gen | 'all' = All | Numbers e.g. 1 3 | Exclude e.g. -1 -2 -6): [/bold yellow]"
    ).strip()

    if not user_input:
        console.print("[yellow][INFO] Selection SKIPPED by user. Proceeding directly to mandatory audit...[/yellow]")
    else:
        tokens = user_input.split()
        has_negatives = any(t.startswith("-") and t[1:].isdigit() for t in tokens)
        has_positives = any(t.isdigit() for t in tokens)
        has_all = any(t.lower() == "all" for t in tokens)

        if has_all or (has_negatives and not has_positives):
            selected_set = set(range(len(filtered_active_games)))
        else:
            selected_set = set()

        for token in tokens:
            if token.lower() == "all":
                selected_set = set(range(len(filtered_active_games)))
            elif token.isdigit():
                idx = int(token) - 1
                if 0 <= idx < len(filtered_active_games):
                    selected_set.add(idx)
                else:
                    console.print(f"[yellow][WARN] Out of bounds selection index ignored: {token}[/yellow]")
            elif token.startswith("-") and token[1:].isdigit():
                idx = int(token[1:]) - 1
                if 0 <= idx < len(filtered_active_games):
                    selected_set.discard(idx)
                else:
                    console.print(f"[yellow][WARN] Out of bounds exclusion index ignored: {token}[/yellow]")

        to_generate = [filtered_active_games[i] for i in range(len(filtered_active_games)) if i in selected_set]
        console.print(f"[cyan][INFO] User selected {len(to_generate)} game(s) for processing.[/cyan]")

    # Filter out games where output folder already exists in _OUTPUT or _OUTPUT_DONE
    filtered_to_generate = []
    for game in to_generate:
        app_id_str = str(game["appid"])
        target_folder = output_dir / app_id_str
        safe_game_name = re.sub(r'[\\/:*?"<>|]', "_", game.get("name", ""))
        done_folder = output_done_dir / safe_game_name

        if target_folder.exists():
            console.print(f"[yellow][SKIP] Skipped GBE generation for '{game['name']}': Output folder already exists in _OUTPUT.[/yellow]")
        elif done_folder.exists():
            console.print(f"[yellow][SKIP] Skipped GBE generation for '{game['name']}': Emulator config already exists in _OUTPUT_DONE.[/yellow]")
        else:
            filtered_to_generate.append(game)

    # -------------------------------------------------------------
    # Step 4: Run GBE Generator Command
    # -------------------------------------------------------------
    if filtered_to_generate:
        app_id_list = [str(g["appid"]) for g in filtered_to_generate]
        console.print(f"\n[bold cyan][EXEC] Invoking GBE Generator for AppIDs: {' '.join(app_id_list)}[/bold cyan]")

        gen_cmd = "generate_emu_config"
        if (gbe_dir / "generate_emu_config.bat").exists():
            gen_cmd = str(gbe_dir / "generate_emu_config.bat")
        elif (gbe_dir / "generate_emu_config.exe").exists():
            gen_cmd = str(gbe_dir / "generate_emu_config.exe")
        elif (gbe_dir / "generate_emu_config.cmd").exists():
            gen_cmd = str(gbe_dir / "generate_emu_config.cmd")

        try:
            cmd_args = [gen_cmd] + app_id_list
            subprocess.run(cmd_args, cwd=str(gbe_dir), shell=True, check=True)
            console.print("[bold green][SUCCESS] GBE Generator execution finished.[/bold green]")
        except Exception as e:
            console.print(f"[bold red][ERROR] Failed to execute GBE generator script: {e}[/bold red]")

    # -------------------------------------------------------------
    # Step 5: Sequential Audit & Hybrid Option 4 Deployment Phase
    # -------------------------------------------------------------
    console.print()
    console.print(
        Panel.fit(
            "[bold cyan][3/4] SEQUENTIAL AUDIT & HYBRID DEPLOYMENT PIPELINE[/bold cyan]\n"
            "[dim]Dynamic root discovery, engine fingerprinting, PE scoring, and safe multi-target deployment[/dim]",
            border_style="cyan",
        )
    )

    output_done_dir.mkdir(parents=True, exist_ok=True)

    audit_candidates = []
    if output_dir.exists():
        for folder in output_dir.iterdir():
            if folder.is_dir():
                audit_candidates.append((folder, False))

    for game in to_generate:
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", game.get("name", ""))
        done_path = output_done_dir / safe_name
        app_id_str = str(game.get("appid"))
        if done_path.exists() and not (output_dir / app_id_str).exists():
            if not any(cand[0] == done_path for cand in audit_candidates):
                audit_candidates.append((done_path, True))

    if not audit_candidates:
        console.print("[yellow][INFO] No pending output folders found to audit or deploy.[/yellow]")
    else:
        for folder, is_from_done_dir in audit_candidates:
            console.print("\n[dim]------------------------------------------------------------[/dim]")

            game = None
            if not is_from_done_dir:
                app_id_str = folder.name
                game = games.get(app_id_str)
                if not game:
                    game = next((g for g in games.values() if str(g.get("appid")) == app_id_str), None)
            else:
                game = next((g for g in games.values() if re.sub(r'[\\/:*?"<>|]', "_", g.get("name", "")) == folder.name), None)

            if not game:
                console.print(f"[yellow][WARN] Could not match folder '{folder.name}' to any game in database. Skipping...[/yellow]")
                continue

            game_name = game.get("name", "Unknown Game")
            app_id_str = str(game.get("appid", ""))
            raw_path_str = game.get("raw_path", "")
            target_game_dir = Path(raw_path_str) if raw_path_str else None

            console.print(f"[bold cyan][AUDIT][/bold cyan] [bold white]{game_name}[/bold white] (AppID: {app_id_str})")
            console.print(f"  [dim]Source Config: {folder}[/dim]")

            if not target_game_dir or not target_game_dir.exists() or not target_game_dir.is_dir():
                console.print(f"  [bold red][ERROR] Game target installation folder not found: {target_game_dir}[/bold red]")
                continue

            # -------------------------------------------------------------
            # Hybrid Option 4: Root, Engine, Executable & DLL Target Discovery
            # -------------------------------------------------------------
            game_root = resolve_execution_root(target_game_dir)
            engine_type, exe_dir, main_exe, exe_bitness = detect_engine_and_exe_dir(game_root, game_name)
            target_dirs, chosen_bitness = discover_dll_targets(game_root, engine_type, exe_dir, exe_bitness)

            console.print(f"  [cyan][DISCOVERY][/cyan] Execution Root: {game_root}")
            console.print(
                f"  [cyan][DISCOVERY][/cyan] Engine: {engine_type.upper()} | "
                f"Main EXE: {main_exe.name if main_exe else 'N/A'} ({exe_bitness or '?'} -bit)"
            )
            console.print(f"  [cyan][DISCOVERY][/cyan] Executable Dir (steam_settings): {exe_dir}")
            for t_dir, t_mode in target_dirs:
                console.print(f"  [cyan][DISCOVERY][/cyan] DLL Target ({t_mode}): {t_dir}")

            # What this run actually puts on disk, recorded as paths. reset.py reverts
            # these files directly, so a rollback no longer depends on a status value
            # in games.json or on walking a tree looking for api_new folders.
            deployment = {
                "deployed_at": datetime.now(timezone.utc).isoformat(),
                "config_source": str(folder),
                "game_root": str(game_root),
                "exe_dir": str(exe_dir),
                "engine": engine_type,
                "steam_settings": "",
                "created_files": [],
                "binaries": [],
            }

            # -------------------------------------------------------------
            # STEP 1: Deploy steam_settings (at exe_dir only) & steam_interfaces.txt
            # -------------------------------------------------------------
            dest_steam_settings = exe_dir / "steam_settings"
            src_steam_settings = folder / "steam_settings"
            console.print(f"  [bold cyan][STEP 1/4: STEAM_SETTINGS][/bold cyan] Target: {dest_steam_settings}")

            if dest_steam_settings.exists() and dest_steam_settings.is_dir() and any(dest_steam_settings.iterdir()):
                console.print("    [bold green][SKIP][/bold green] 'steam_settings' already exists at target. Skipping copy.")
            else:
                if src_steam_settings.exists() and src_steam_settings.is_dir():
                    console.print("    [yellow][DEPLOY][/yellow] Copying 'steam_settings' folder...")
                    try:
                        if dest_steam_settings.exists():
                            shutil.rmtree(dest_steam_settings)
                        shutil.copytree(src_steam_settings, dest_steam_settings)
                        console.print("    [bold green][SUCCESS][/bold green] 'steam_settings' deployed successfully!")
                    except Exception as e:
                        console.print(f"    [bold red][ERROR][/bold red] Failed to copy 'steam_settings': {e}")
                else:
                    console.print("    [dim yellow][SKIP][/dim yellow] 'steam_settings' not found in generator output.")

            if dest_steam_settings.is_dir():
                deployment["steam_settings"] = str(dest_steam_settings)

            # Ensure dual steam_appid.txt (inside steam_settings/ and beside main executable)
            if app_id_str:
                for appid_file in (dest_steam_settings / "steam_appid.txt", exe_dir / "steam_appid.txt"):
                    if not appid_file.exists():
                        try:
                            appid_file.parent.mkdir(parents=True, exist_ok=True)
                            appid_file.write_text(app_id_str, encoding="utf-8")
                            deployment["created_files"].append(str(appid_file))
                            console.print(f"    [bold green][SUCCESS][/bold green] Created '{appid_file.name}' at: {appid_file.parent}")
                        except Exception as e:
                            console.print(f"    [yellow][WARN][/yellow] Failed creating '{appid_file}': {e}")

            # Generate steam_interfaces.txt from authentic original DLL before replacing
            dll_file_name = "steam_api64.dll" if chosen_bitness == "64" else "steam_api.dll"
            if dest_steam_settings.exists() and any(m != "steam_old" for _, m in target_dirs):
                authentic_dll = find_authentic_dll_for_interfaces(target_dirs, dll_file_name, known_emu_sizes)
                generate_steam_interfaces_file(gen_iface_dir, dest_steam_settings, authentic_dll, chosen_bitness)

            # -------------------------------------------------------------
            # STEPS 2-4: Binary Deployment across all resolved target_dirs
            # -------------------------------------------------------------
            for dll_target_dir, target_mode in target_dirs:
                console.print(f"  [bold cyan][API DEPLOYMENT ({target_mode})][/bold cyan] Path: {dll_target_dir}")

                if target_mode == "steam_old":
                    src_legacy = companions_dir / "Steam.dll"
                    if src_legacy.exists():
                        deploy_binary_with_backup(src_legacy, dll_target_dir, "Steam.dll", known_emu_sizes)
                        deployment["binaries"].append({"path": str(dll_target_dir / "Steam.dll"), "mode": target_mode})
                    else:
                        console.print("    [bold red][ERROR][/bold red] Missing 'emu_companions/Steam.dll' for legacy game.")
                    continue

                t_dll_name = "steam_api64.dll" if target_mode == "64" else "steam_api.dll"
                src_dll_path = folder / t_dll_name
                if not src_dll_path.exists():
                    src_dll_path = default_dll_dir / t_dll_name

                deploy_binary_with_backup(src_dll_path, dll_target_dir, t_dll_name, known_emu_sizes)
                deployment["binaries"].append({"path": str(dll_target_dir / t_dll_name), "mode": target_mode})

                # Conditional companion DLLs: only deploy if steamclient(64).dll already exists
                sc_name = "steamclient64.dll" if target_mode == "64" else "steamclient.dll"
                gor_name = "GameOverlayRenderer64.dll" if target_mode == "64" else "GameOverlayRenderer.dll"
                if (dll_target_dir / sc_name).exists():
                    console.print(f"    [cyan][COMPANION][/cyan] Detected '{sc_name}' at target. Deploying companion binaries...")
                    src_sc = companions_dir / sc_name
                    if src_sc.exists():
                        deploy_binary_with_backup(src_sc, dll_target_dir, sc_name, known_emu_sizes)
                        deployment["binaries"].append({"path": str(dll_target_dir / sc_name), "mode": target_mode})
                    src_gor = companions_dir / gor_name
                    if src_gor.exists():
                        deploy_binary_with_backup(src_gor, dll_target_dir, gor_name, known_emu_sizes)
                        deployment["binaries"].append({"path": str(dll_target_dir / gor_name), "mode": target_mode})

            # --- Archive & Update Database ---
            safe_game_name = re.sub(r'[\\/:*?"<>|]', "_", game_name)
            done_destination = output_done_dir / safe_game_name

            if not is_from_done_dir:
                console.print(f"  [yellow][ARCHIVE][/yellow] Archiving output folder to _OUTPUT_DONE as '{safe_game_name}'...")
                try:
                    if done_destination.exists():
                        shutil.rmtree(done_destination)
                    shutil.move(str(folder), str(done_destination))
                    console.print(f"  [bold green][SUCCESS][/bold green] Archived to: {done_destination}")
                except Exception as e:
                    console.print(f"  [bold red][ERROR][/bold red] Failed archiving output folder: {e}")

            # Keep only paths that really exist now, so the record describes the
            # deployment rather than the attempt. The status field stays for
            # compatibility and is advisory: nothing gates on it any more.
            deployment["binaries"] = [b for b in deployment["binaries"] if Path(b["path"]).exists()]
            deployment["created_files"] = [f for f in deployment["created_files"] if Path(f).exists()]
            game["deployment"] = deployment
            game["status"] = "prepared"

    # -------------------------------------------------------------
    # Step 6: Save updated database
    # -------------------------------------------------------------
    console.print(f"\n[bold cyan][4/4] Saving deployment records to {games_json_file.name}...[/bold cyan]")
    try:
        with open(games_json_file, "w", encoding="utf-8") as f:
            json.dump(games, f, indent=2, ensure_ascii=False)
        console.print(f" [bold green][SUCCESS] '{games_json_file.name}' successfully updated![/bold green]")
    except Exception as e:
        console.print(f" [bold red][ERROR] Failed to write database: {e}[/bold red]")
        return False

    # -------------------------------------------------------------
    # Summary Report
    # -------------------------------------------------------------
    processed_count = 0
    if output_done_dir.exists():
        processed_count = len([d for d in output_done_dir.iterdir() if d.is_dir()])

    prepared_count = sum(1 for g in games.values() if isinstance(g.get("deployment"), dict))

    summary_table = Table(title="Preparation & Deployment Summary", border_style="cyan")
    summary_table.add_column("Metric", style="bold")
    summary_table.add_column("Value", style="green")

    summary_table.add_row("Status", "SUCCESS")
    summary_table.add_row("Games With a Deployment Record", str(prepared_count))
    summary_table.add_row("Archived Games in _OUTPUT_DONE", str(processed_count))
    summary_table.add_row("Database Updated", "Yes")

    console.print()
    console.print(summary_table)

    console.print()
    console.print(
        Panel.fit(
            "[bold green]PREPARATION & DEPLOYMENT FLOW COMPLETED SUCCESSFULLY[/bold green]",
            border_style="green",
        )
    )
    return True


if __name__ == "__main__":
    try:
        prepare_and_deploy_games()
    except Exception as exc:
        console.print()
        console.print(
            Panel.fit(
                f"[bold red]Unexpected Critical Error:[/bold red]\n{exc}",
                border_style="red",
            )
        )
    finally:
        try:
            console.print()
            console.input("[bold cyan]Press Enter to close this window...[/bold cyan]")
        except (EOFError, KeyboardInterrupt):
            pass
