import os
import re
import sys
import json
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
TEMPLATE_NEW = BASE_DIR / "template_new.html"
LIMBO_FILE = BASE_DIR / "Hall of Fame" / "LIMBO.html"
BROTATO_FILE = BASE_DIR / "Hall of Fame" / "Brotato.html"

EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

ARABIC_REGEX = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
EMOJI_REGEX = re.compile(r"[\U00010000-\U0010FFFF]|[\u2600-\u27BF]|[\u2300-\u23FF]|[\u2B50-\u2B55]|[\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9-\u21AA\u2934\u2935\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE]")

def log(msg, status="INFO"):
    print(f"[{status}] {msg}")

def test_template_exists():
    if not TEMPLATE_NEW.exists():
        log(f"template_new.html not found at {TEMPLATE_NEW}", "FAIL")
        return False
    log(f"Found {TEMPLATE_NEW} ({TEMPLATE_NEW.stat().st_size} bytes)", "OK")
    return True

def test_placeholders(html_text):
    errors = []
    placeholders = [
        "/*JSON_DATA_PLACEHOLDER*/{}",
        "/*RAW_DATA_PLACEHOLDER*/[]",
        "/*ICON_MAP_PLACEHOLDER*/{}"
    ]
    for ph in placeholders:
        count = html_text.count(ph)
        if count == 0:
            errors.append(f"Missing placeholder: '{ph}'")
        elif count > 1:
            errors.append(f"Duplicate placeholder ('{ph}' found {count} times)")
        else:
            log(f"Placeholder verified: '{ph}'", "OK")
    return errors

def test_for_ai_compliance(html_text):
    errors = []
    arabic_matches = ARABIC_REGEX.findall(html_text)
    if arabic_matches:
        errors.append(f"Found {len(arabic_matches)} Arabic characters in template!")
    else:
        log("No Arabic characters found (for-ai.md compliance)", "OK")

    emoji_matches = EMOJI_REGEX.findall(html_text)
    if emoji_matches:
        errors.append(f"Found {len(emoji_matches)} emojis in template: {emoji_matches[:10]}")
    else:
        log("No emojis found (for-ai.md compliance)", "OK")

    return errors

def extract_data_from_hof(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    json_match = re.search(r"const jsonData\s*=\s*(\{.*?\});\s*const rawData", content, re.DOTALL)
    raw_match = re.search(r"const rawData\s*=\s*(\[.*?\]);\s*const iconMap", content, re.DOTALL)
    icon_match = re.search(r"const iconMap\s*=\s*(\{.*?\});\s*(?:let achievements|window\.addEventListener)", content, re.DOTALL)

    if not json_match or not raw_match or not icon_match:
        raise ValueError(f"Could not extract placeholders from {file_path}")

    return json_match.group(1), raw_match.group(1), icon_match.group(1)

def test_generation(template_text, game_name, data_source_file, out_file):
    json_data, raw_data, icon_data = extract_data_from_hof(data_source_file)
    
    substituted = template_text
    substituted = substituted.replace("/*JSON_DATA_PLACEHOLDER*/{}", json_data)
    substituted = substituted.replace("/*RAW_DATA_PLACEHOLDER*/[]", raw_data)
    substituted = substituted.replace("/*ICON_MAP_PLACEHOLDER*/{}", icon_data)

    errors = []
    for ph in ["/*JSON_DATA_PLACEHOLDER*/{}", "/*RAW_DATA_PLACEHOLDER*/[]", "/*ICON_MAP_PLACEHOLDER*/{}"]:
        if ph in substituted:
            errors.append(f"Placeholder '{ph}' remained in output for {game_name}")

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(substituted)
    
    log(f"Generated test file: {out_file.name} ({out_file.stat().st_size} bytes)", "OK")
    return substituted, errors

def test_js_syntax(html_text):
    errors = []
    script_matches = re.findall(r"<script[^>]*>(.*?)</script>", html_text, re.DOTALL | re.IGNORECASE)
    if not script_matches:
        return ["No <script> tags found in template!"]
    
    for idx, script in enumerate(script_matches):
        temp_js = BASE_DIR / "tests" / f"_temp_test_{idx}.js"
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

def test_browser_render(file_path):
    if not os.path.exists(EDGE_PATH):
        log("Edge executable not found, skipping headless browser test", "WARN")
        return []
    
    file_url = file_path.resolve().as_uri()
    cmd = [EDGE_PATH, "--headless=new", "--dump-dom", file_url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    
    rendered_dom = res.stdout
    errors = []

    if "<html" not in rendered_dom:
        errors.append("Headless Edge failed to render HTML")
    else:
        log(f"Headless Edge successfully rendered DOM ({len(rendered_dom)} chars)", "OK")

    return errors, rendered_dom

def run_all_tests():
    print("=" * 60)
    print("RUNNING QA VERIFICATION SUITE FOR LOCACHIEVS TEMPLATE")
    print("=" * 60)

    if not test_template_exists():
        return False

    with open(TEMPLATE_NEW, "r", encoding="utf-8") as f:
        template_text = f.read()

    all_errors = []

    log("Verifying placeholders...")
    ph_errors = test_placeholders(template_text)
    all_errors.extend(ph_errors)

    log("Verifying for-ai.md compliance (English only, No emojis)...")
    comp_errors = test_for_ai_compliance(template_text)
    all_errors.extend(comp_errors)

    log("Testing generation with LIMBO.html...")
    limbo_out = BASE_DIR / "tests" / "test_output_limbo.html"
    limbo_html, gen_errors = test_generation(template_text, "LIMBO", LIMBO_FILE, limbo_out)
    all_errors.extend(gen_errors)

    log("Testing JavaScript syntax on generated LIMBO page...")
    js_errors = test_js_syntax(limbo_html)
    all_errors.extend(js_errors)

    log("Testing headless browser rendering on generated LIMBO page...")
    render_errors, dom = test_browser_render(limbo_out)
    all_errors.extend(render_errors)

    log("Testing generation with Brotato.html...")
    brotato_out = BASE_DIR / "tests" / "test_output_brotato.html"
    brotato_html, gen_errors_bro = test_generation(template_text, "Brotato", BROTATO_FILE, brotato_out)
    all_errors.extend(gen_errors_bro)

    log("Testing JavaScript syntax on generated Brotato page...")
    js_errors_bro = test_js_syntax(brotato_html)
    all_errors.extend(js_errors_bro)

    print("=" * 60)
    if all_errors:
        log(f"QA VERIFICATION FAILED WITH {len(all_errors)} ISSUES:", "FAIL")
        for err in all_errors:
            print(f"  - {err}")
        return False
    else:
        log("ALL QA CHECKS PASSED PERFECTLY!", "SUCCESS")
        return True

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
