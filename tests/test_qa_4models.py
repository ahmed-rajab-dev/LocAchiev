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

EXPECTED_GAMES = [
    "Brotato",
    "Chill Pulse",
    "Cuphead",
    "Database Detective: Minor Crimes Division",
    "Dead Cells",
    "Eastward",
    "Kingdom Rush Vengeance - Tower Defense",
    "LIMBO",
    "Stardew Valley",
    "This War of Mine",
    "Vampire Survivors"
]

def log(msg, status="INFO"):
    print(f"[{status}] {msg}")

def test_file_exists():
    if not INDEX_NEW.exists():
        log(f"index_new.html not found at {INDEX_NEW}", "FAIL")
        return False
    size = INDEX_NEW.stat().st_size
    log(f"Found {INDEX_NEW.name} ({size} bytes)", "OK")
    return True

def test_compliance(html_text):
    errors = []
    arabic_matches = ARABIC_REGEX.findall(html_text)
    if arabic_matches:
        errors.append(f"Found {len(arabic_matches)} Arabic characters in index_new.html!")
    else:
        log("No Arabic characters found (for-ai.md compliance)", "OK")

    emoji_matches = EMOJI_REGEX.findall(html_text)
    if emoji_matches:
        errors.append(f"Found {len(emoji_matches)} emojis in index_new.html: {emoji_matches[:10]}")
    else:
        log("No emojis found (for-ai.md compliance)", "OK")

    return errors

def test_embedded_games(html_text):
    errors = []
    missing_games = []
    for game in EXPECTED_GAMES:
        if game.lower() not in html_text.lower():
            missing_games.append(game)
    
    if missing_games:
        errors.append(f"Missing expected games from index: {missing_games}")
    else:
        log(f"All 11 library games identified in index_new.html", "OK")
    
    return errors

def test_4_models(html_text):
    errors = []
    model_elements = [
        ("Model 1: Cyber Command Matrix", "model-command-matrix"),
        ("Model 2: Retro Arcade Holo-Deck", "model-arcade-holodeck"),
        ("Model 3: Neon Synthwave Horizon", "model-synthwave-horizon"),
        ("Model 4: Obsidian Runic Codex", "model-obsidian-codex")
    ]
    for model_name, elem_id in model_elements:
        if f'id="{elem_id}"' not in html_text:
            errors.append(f"Model container #{elem_id} missing in HTML")
        else:
            log(f"Model verified: {model_name} (#{elem_id})", "OK")

    switcher_buttons = [
        ("btn-model-matrix", "1: COMMAND MATRIX"),
        ("btn-model-holodeck", "2: ARCADE HOLO-DECK"),
        ("btn-model-synthwave", "3: SYNTHWAVE HORIZON"),
        ("btn-model-codex", "4: OBSIDIAN CODEX")
    ]
    for btn_id, btn_text in switcher_buttons:
        if f'id="{btn_id}"' not in html_text:
            errors.append(f"Switcher button #{btn_id} missing")
        elif btn_text.lower() not in html_text.lower():
            errors.append(f"Switcher button text '{btn_text}' missing")
        else:
            log(f"Switcher button verified: #{btn_id} -> {btn_text}", "OK")

    return errors

def test_js_syntax(html_text):
    errors = []
    script_matches = re.findall(r"<script[^>]*>(.*?)</script>", html_text, re.DOTALL | re.IGNORECASE)
    if not script_matches:
        return ["No <script> tags found in index_new.html!"]
    
    for idx, script in enumerate(script_matches):
        temp_js = BASE_DIR / "tests" / f"_temp_index4_test_{idx}.js"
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

def test_headless_render():
    if not os.path.exists(EDGE_PATH):
        log("Edge executable not found, skipping headless browser test", "WARN")
        return []
    
    file_url = INDEX_NEW.resolve().as_uri()
    cmd = [EDGE_PATH, "--headless=new", "--dump-dom", file_url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    
    dom = res.stdout
    errors = []

    if "<html" not in dom:
        errors.append("Headless Edge failed to render index_new.html")
    else:
        log(f"Headless Edge successfully rendered DOM ({len(dom)} chars)", "OK")

    return errors, dom

def run_all_tests():
    print("=" * 60)
    print("RUNNING QA VERIFICATION SUITE FOR LOCACHIEVS 4-MODEL INDEX")
    print("=" * 60)

    if not test_file_exists():
        return False

    with open(INDEX_NEW, "r", encoding="utf-8") as f:
        html_text = f.read()

    all_errors = []

    log("Verifying for-ai.md compliance (English only, No emojis)...")
    all_errors.extend(test_compliance(html_text))

    log("Verifying embedded 11 games...")
    all_errors.extend(test_embedded_games(html_text))

    log("Verifying 4 distinct gaming models and 4-way switcher...")
    all_errors.extend(test_4_models(html_text))

    log("Verifying JavaScript syntax...")
    all_errors.extend(test_js_syntax(html_text))

    log("Testing headless browser rendering...")
    render_errors, dom = test_headless_render()
    all_errors.extend(render_errors)

    print("=" * 60)
    if all_errors:
        log(f"QA VERIFICATION FAILED WITH {len(all_errors)} ISSUES:", "FAIL")
        for err in all_errors:
            print(f"  - {err}")
        return False
    else:
        log("ALL QA CHECKS PASSED FOR 4-MODEL INDEX_NEW.HTML!", "SUCCESS")
        return True

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
