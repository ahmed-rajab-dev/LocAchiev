import os
import re
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
INDEX_NEW = BASE_DIR / "index_new.html"
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

ARABIC_REGEX = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
EMOJI_REGEX = re.compile(r"[\U00010000-\U0010FFFF]|[\u2600-\u27BF]|[\u2300-\u23FF]|[\u2B50-\u2B55]|[\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9-\u21AA\u2934\u2935\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE]")

def log(msg, status="INFO"):
    print(f"[{status}] {msg}")

def test_file_exists():
    if not INDEX_NEW.exists():
        log(f"index_new.html not found at {INDEX_NEW}", "FAIL")
        return False
    sz = INDEX_NEW.stat().st_size
    log(f"Found {INDEX_NEW.name} ({sz} bytes)", "OK")
    return True

def test_compliance():
    with open(INDEX_NEW, "r", encoding="utf-8") as f:
        text = f.read()

    errors = []
    arabic = ARABIC_REGEX.findall(text)
    if arabic:
        errors.append(f"Found {len(arabic)} Arabic characters in index_new.html")
    else:
        log("No Arabic characters found (for-ai.md compliance)", "OK")

    emojis = EMOJI_REGEX.findall(text)
    if emojis:
        errors.append(f"Found {len(emojis)} emojis in index_new.html: {emojis[:10]}")
    else:
        log("No emojis found (for-ai.md compliance)", "OK")

    return errors

def test_js_syntax():
    with open(INDEX_NEW, "r", encoding="utf-8") as f:
        text = f.read()

    errors = []
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", text, re.DOTALL | re.IGNORECASE)
    if not scripts:
        return ["No <script> tags found in index_new.html!"]

    for idx, script in enumerate(scripts):
        temp_js = BASE_DIR / "tests" / f"_temp_index_test_{idx}.js"
        temp_js.write_text(script, encoding="utf-8")
        try:
            res = subprocess.run(["node", "--check", str(temp_js)], capture_output=True, text=True)
            if res.returncode != 0:
                errors.append(f"Script #{idx} syntax error: {res.stderr.strip()}")
            else:
                log(f"Script #{idx} passed JavaScript syntax check (node --check)", "OK")
        finally:
            if temp_js.exists():
                temp_js.unlink()
    return errors

def test_game_targets():
    with open(INDEX_NEW, "r", encoding="utf-8") as f:
        text = f.read()

    errors = []
    links = re.findall(r'"href":\s*"(Hall of Fame/[^"]+\.html)"', text)
    unique_links = sorted(list(set(links)))
    log(f"Found {len(unique_links)} unique game target links in catalog", "OK")

    for lk in unique_links:
        target = BASE_DIR / lk
        if not target.exists():
            errors.append(f"Referenced target file does not exist: {lk}")
        else:
            log(f"Target verified: {lk} ({target.stat().st_size} bytes)", "OK")

    return errors

def test_browser_render():
    if not os.path.exists(EDGE_PATH):
        log("Edge executable not found, skipping headless render test", "WARN")
        return []

    file_url = INDEX_NEW.resolve().as_uri()
    cmd = [EDGE_PATH, "--headless=new", "--dump-dom", file_url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")

    rendered = res.stdout
    errors = []

    if "<html" not in rendered:
        errors.append("Headless Edge failed to render HTML")
    else:
        log(f"Headless Edge successfully rendered DOM ({len(rendered)} chars)", "OK")

    checks = [
        ("CYBER COMMAND MATRIX", "Model 1 Title"),
        ("RETRO ARCADE HOLO-DECK", "Model 2 Button/Structure"),
        ("SYNTHWAVE CASSETTE VAULT", "Model 3 Title"),
        ("OBSIDIAN RUNIC CODEX", "Model 4 Title"),
        ("btn-model-matrix", "Model 1 Switch Button"),
        ("btn-model-holodeck", "Model 2 Switch Button"),
        ("btn-model-synthwave", "Model 3 Switch Button"),
        ("btn-model-codex", "Model 4 Switch Button"),
        ("FLEET COMPLETION GAUGE", "Mastery Gauge"),
        ("matrix-card", "Tactical Game Cards"),
        ("cartridge-item", "Arcade Cartridges"),
        ("cassette-card", "Synthwave Cassette Cards"),
        ("stone-tablet-item", "Obsidian Codex Tablets"),
        ("Brotato", "Game Entry 1"),
        ("LIMBO", "Game Entry 2"),
        ("Cuphead", "Game Entry 3"),
    ]

    for needle, label in checks:
        if needle in rendered:
            log(f"DOM Verification: Found '{needle}' ({label})", "OK")
        else:
            errors.append(f"DOM Verification FAILED: Missing '{needle}' ({label})")

    return errors

def run_all():
    print("=" * 60)
    print("RUNNING QA VERIFICATION FOR 4-MODEL INDEX_NEW.HTML")
    print("=" * 60)

    if not test_file_exists():
        return False

    all_errors = []

    log("Verifying for-ai.md compliance...")
    all_errors.extend(test_compliance())

    log("Verifying JavaScript syntax...")
    all_errors.extend(test_js_syntax())

    log("Verifying Hall of Fame target links...")
    all_errors.extend(test_game_targets())

    log("Testing headless browser rendering on index_new.html...")
    all_errors.extend(test_browser_render())

    print("=" * 60)
    if all_errors:
        log(f"QA VERIFICATION FAILED WITH {len(all_errors)} ISSUES:", "FAIL")
        for err in all_errors:
            print(f"  - {err}")
        return False
    else:
        log("ALL QA CHECKS FOR 4-MODEL INDEX_NEW.HTML PASSED PERFECTLY!", "SUCCESS")
        return True

if __name__ == "__main__":
    success = run_all()
    sys.exit(0 if success else 1)
