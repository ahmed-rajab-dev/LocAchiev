import os
import re
import struct
from pathlib import Path

# Directories excluded from DLL and executable discovery
EXCLUDED_DIR_NAMES = {
    "api_old",
    "api_new",
    "old_api",
    "steam_settings",
    "_redist",
    "_commonredist",
    "redist",
    "directx",
    "dotnet",
    "vcredist",
    "prerequisites",
    "support",
    "__installer",
    "installer",
    "installers",
    "md5",
    "fix repair",
    "modtools",
    "sdk",
    "bonus content",
    "_bonus content",
    "dedicatedserver",
    "server",
    "streamingassets",
    "content",
    "res",
    "assets",
    "managed",
    "monobleedingedge",
    "resources",
}

EXCLUDED_DIR_PREFIXES = ("smapi ",)

EXCLUDED_EXE_PATTERNS = (
    r"^unins\d*\.exe$",
    r"^unwise\.exe$",
    r"^unitycrashhandler(32|64)?\.exe$",
    r"^createdump\.exe$",
    r"^quicksfv\.exe$",
    r"^dxwebsetup\.exe$",
    r"^dotnet.*\.exe$",
    r"^vcredist.*\.exe$",
    r"^vc_redist.*\.exe$",
    r"^setup.*\.exe$",
    r"^regsetup\.exe$",
    r"^setupreg\.exe$",
    r"^modtools\.exe$",
    r"^storyteller\.exe$",
    r"^terrariaserver\.exe$",
    r"^x360ce.*\.exe$",
)


def is_excluded_dir(dir_path: Path) -> bool:
    """Checks whether a directory name or subpath should be skipped during traversal."""
    name_lower = dir_path.name.lower()
    if name_lower in EXCLUDED_DIR_NAMES:
        return True
    if any(name_lower.startswith(prefix) for prefix in EXCLUDED_DIR_PREFIXES):
        return True
    parts_lower = [p.lower() for p in dir_path.parts]
    for i in range(len(parts_lower) - 1):
        if parts_lower[i] == "internal" and parts_lower[i + 1] in {"linux", "macos"}:
            return True
    return False


def is_excluded_exe(exe_name: str) -> bool:
    """Checks whether an executable is an installer, crash handler, or utility."""
    name_lower = exe_name.lower()
    return any(re.match(pat, name_lower) for pat in EXCLUDED_EXE_PATTERNS)


def read_pe_bitness(file_path: Path) -> str | None:
    """Reads PE COFF header to determine whether a Windows binary is 64-bit ('64') or 32-bit ('86')."""
    try:
        with open(file_path, "rb") as f:
            dos_header = f.read(64)
            if len(dos_header) < 64 or dos_header[:2] != b"MZ":
                return None
            pe_offset = struct.unpack("<I", dos_header[60:64])[0]
            f.seek(pe_offset)
            pe_sig_and_machine = f.read(6)
            if len(pe_sig_and_machine) < 6 or pe_sig_and_machine[:4] != b"PE\x00\x00":
                return None
            machine = struct.unpack("<H", pe_sig_and_machine[4:6])[0]
            if machine == 0x8664:
                return "64"
            if machine == 0x014C:
                return "86"
    except Exception:
        return None
    return None


def _has_direct_game_markers(directory: Path) -> bool:
    """Checks if a directory directly contains game executables or engine markers."""
    try:
        for item in directory.iterdir():
            if item.is_file():
                low = item.name.lower()
                if low == "unityplayer.dll" or low in {"steam_api.dll", "steam_api64.dll", "steam.dll"}:
                    return True
                if low.endswith(".exe") and not is_excluded_exe(item.name):
                    return True
            elif item.is_dir():
                low = item.name.lower()
                if item.name.endswith("_Data") or low in {"engine", "binaries"}:
                    return True
    except Exception:
        pass
    return False


def _looks_like_game_folder(directory: Path) -> bool:
    """Checks at shallow depth (up to 1 subfolder) if a directory represents a game installation."""
    if is_excluded_dir(directory):
        return False
    if _has_direct_game_markers(directory):
        return True
    try:
        for sub in directory.iterdir():
            if sub.is_dir() and not is_excluded_dir(sub) and _has_direct_game_markers(sub):
                return True
    except Exception:
        pass
    return False


def resolve_execution_root(raw_path: Path) -> Path:
    """
    Dynamically resolves the game's top-level installation directory from raw_path
    without relying on hardcoded category folder names.
    Distinguishes library/category folders (containing sibling games) from single-game wrappers.
    """
    arch_or_sub_dirs = {
        "win32", "win64", "x64", "x86", "bin", "binaries", "engine",
        "plugins", "thirdparty", "steamworks",
    }
    curr = raw_path
    while curr.parent != curr:
        parent = curr.parent
        curr_low = curr.name.lower()
        if (
            curr_low in arch_or_sub_dirs
            or curr.name.endswith("_Data")
            or curr_low.startswith("steamv")
        ):
            curr = parent
            continue

        sibling_games = 0
        try:
            for sib in parent.iterdir():
                if (
                    sib.is_dir()
                    and sib != curr
                    and sib.name.lower() not in arch_or_sub_dirs
                    and not is_excluded_dir(sib)
                ):
                    if _looks_like_game_folder(sib):
                        sibling_games += 1
                        break
        except Exception:
            pass

        if sibling_games >= 1:
            break

        curr = parent

    # Unwrap single-game wrapper folders (e.g., WrapperFolder/ActualGame/)
    for _ in range(2):
        if _has_direct_game_markers(curr):
            break
        try:
            subdirs = [d for d in curr.iterdir() if d.is_dir() and not is_excluded_dir(d)]
            game_subdirs = [d for d in subdirs if _looks_like_game_markers(d)]
            if len(game_subdirs) == 1:
                curr = game_subdirs[0]
            elif len(subdirs) == 1:
                curr = subdirs[0]
            else:
                break
        except Exception:
            break

    return curr


def detect_engine_and_exe_dir(game_root: Path, game_name: str) -> tuple[str, Path, Path | None, str | None]:
    """
    Detects the game engine (unity / unreal / standard), main executable, and its directory.
    Returns: (engine_type, exe_dir, main_exe, exe_bitness)
    """
    valid_exes: list[Path] = []
    unity_roots: list[Path] = []
    unreal_shipping_exes: list[Path] = []
    has_unreal_engine_dir = False

    for root, dirs, files in os.walk(game_root):
        curr = Path(root)
        dirs[:] = [d for d in dirs if not is_excluded_dir(curr / d)]

        for d in dirs:
            if d.endswith("_Data") and curr not in unity_roots:
                unity_roots.append(curr)
            if d.lower() == "engine" and curr == game_root:
                has_unreal_engine_dir = True

        for f in files:
            low = f.lower()
            fpath = curr / f
            if low == "unityplayer.dll" and curr not in unity_roots:
                unity_roots.append(curr)
            elif low.endswith(".exe") and not is_excluded_exe(f):
                valid_exes.append(fpath)
                if re.search(r"-win(64|32)-shipping\.exe$", low):
                    unreal_shipping_exes.append(fpath)

    if unity_roots:
        engine_type = "unity"
        unity_roots.sort(key=lambda p: len(p.parts))
        preferred_exe_dir = unity_roots[0]
    elif unreal_shipping_exes or has_unreal_engine_dir:
        engine_type = "unreal"
        if unreal_shipping_exes:
            unreal_shipping_exes.sort(key=lambda p: (len(p.parts), -p.stat().st_size))
            preferred_exe_dir = unreal_shipping_exes[0].parent
        else:
            preferred_exe_dir = None
    else:
        engine_type = "standard"
        preferred_exe_dir = None

    clean_tokens = set(re.findall(r"[a-z0-9]+", game_name.lower())) | set(
        re.findall(r"[a-z0-9]+", game_root.name.lower())
    )

    def _exe_rank(exe_path: Path) -> tuple:
        in_preferred = 1 if (preferred_exe_dir and exe_path.parent == preferred_exe_dir) else 0
        is_shipping = 1 if re.search(r"-win(64|32)-shipping\.exe$", exe_path.name.lower()) else 0
        exe_tokens = set(re.findall(r"[a-z0-9]+", exe_path.stem.lower()))
        name_overlap = len(clean_tokens & exe_tokens)
        depth = len(exe_path.relative_to(game_root).parts)
        try:
            size = exe_path.stat().st_size
        except Exception:
            size = 0
        return (in_preferred, is_shipping, name_overlap, -depth, size)

    main_exe = max(valid_exes, key=_exe_rank) if valid_exes else None
    if preferred_exe_dir:
        exe_dir = preferred_exe_dir
    elif main_exe:
        exe_dir = main_exe.parent
    else:
        exe_dir = game_root

    exe_bitness = read_pe_bitness(main_exe) if main_exe else None
    return engine_type, exe_dir, main_exe, exe_bitness
