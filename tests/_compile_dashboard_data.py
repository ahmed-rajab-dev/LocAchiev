import json, base64, re, os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
appdata = os.environ.get('APPDATA')
gse_base = Path(appdata) / 'GSE Saves' if appdata else Path.home() / 'AppData/Roaming/GSE Saves'

games = json.load(open(BASE_DIR / 'games.json', 'r', encoding='utf-8'))
hof_files = list((BASE_DIR / 'Hall of Fame').glob('*.html'))

compiled_games = []

for hf in sorted(hof_files, key=lambda p: p.name.lower()):
    name_key = hf.name.lower()
    matching_game = None
    for g in games.values():
        if (g.get('html_file') and g['html_file'].lower() == name_key) or (re.sub(r'[^a-zA-Z0-9]', '_', g.get('name', '')).lower() + '.html' == name_key):
            matching_game = g
            break
    
    appid = str(matching_game.get('appid')) if matching_game else '0'
    gname = matching_game.get('name') if matching_game else hf.stem.replace('_', ' ')
    tot_def = matching_game.get('total_achievements', 0) if matching_game else 0
    genres = matching_game.get('genres', ['Game']) if matching_game else ['Game']
    release_date = matching_game.get('release_date', '') if matching_game else ''
    
    # GSE save calculation
    gse_ach_file = gse_base / appid / 'achievements.json'
    unlocked = 0
    total = tot_def
    if gse_ach_file.exists():
        try:
            ach_data = json.load(open(gse_ach_file, 'r', encoding='utf-8'))
            if isinstance(ach_data, dict):
                total = len(ach_data) if len(ach_data) > 0 else tot_def
                unlocked = sum(1 for v in ach_data.values() if isinstance(v, dict) and (v.get('earned') is True or v.get('achieved') is True or v.get('earned') == 1))
            elif isinstance(ach_data, list):
                total = len(ach_data) if len(ach_data) > 0 else tot_def
                unlocked = sum(1 for v in ach_data if isinstance(v, dict) and (v.get('earned') is True or v.get('achieved') is True or v.get('earned') == 1))
        except Exception:
            pass
            
    pct = round((unlocked / total * 100)) if total > 0 else 0
    
    # Cover base64
    cover_rel = matching_game.get('cover_local') if matching_game else None
    cover_b64 = ''
    if cover_rel and (BASE_DIR / cover_rel).exists():
        with open(BASE_DIR / cover_rel, 'rb') as img_f:
            b64_str = base64.b64encode(img_f.read()).decode('utf-8')
            cover_b64 = f'data:image/jpeg;base64,{b64_str}'
    
    # GamerScore (standard 1000 G pool)
    xp_earned = round((unlocked / total) * 1000) if total > 0 else 0
    
    compiled_games.append({
        'appid': appid,
        'title': gname,
        'href': f'Hall of Fame/{hf.name}',
        'cover_b64': cover_b64,
        'cover_rel': cover_rel or '',
        'genres': genres,
        'release_date': release_date,
        'unlocked': unlocked,
        'total': total,
        'pct': pct,
        'xp': xp_earned,
        'xp_max': 1000
    })

out_json = BASE_DIR / 'tests' / 'compiled_games_data.json'
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump(compiled_games, f, indent=2)

print(f'Successfully compiled {len(compiled_games)} games to {out_json.name}')
for cg in compiled_games:
    print(f"{cg['title']}: {cg['unlocked']}/{cg['total']} ({cg['pct']} pct), {cg['xp']}/1000 XP, cover_len={len(cg['cover_b64'])}")
