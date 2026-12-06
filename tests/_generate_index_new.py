import json
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.resolve()
data_file = BASE_DIR / 'tests' / 'compiled_games_data.json'
with open(data_file, 'r', encoding='utf-8') as f:
    games_catalog = json.load(f)

games_json_str = json.dumps(games_catalog, ensure_ascii=False)

html_template = f'''<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>LocAchievs - 4-Model Gaming Archive &amp; Dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link href="https://fonts.googleapis.com/css2?family=Press+Start+2P&amp;family=Cinzel:wght@600;700;800&amp;family=Inter:wght@400;500;600;700&amp;family=JetBrains+Mono:wght@400;500;600;700&amp;display=swap" rel="stylesheet"/>
<style>
/* ==========================================================================
   GLOBAL SYSTEM TOKENS & PALETTES
   ========================================================================== */
:root {{
  /* Core Dark Terminal Palette */
  --bg-core:          #06080d;
  --panel-bg:         #111827;
  --card-bg:          #0d131f;
  --card-hover-bg:    #141c2c;
  --locked-bg:        #080c14;
  --border-dim:       #1d283a;
  --border-bright:    #2d3f5c;

  /* Neon Phosphor Matrix */
  --cyan:             #00f3ff;
  --cyan-glow:        rgba(0, 243, 255, 0.25);
  --cyan-dim:         #0b4f59;
  --amber:            #ffb400;
  --amber-glow:       rgba(255, 180, 0, 0.28);
  --amber-dim:        #5e4300;
  --green:            #05ffa1;
  --green-glow:       rgba(5, 255, 161, 0.25);
  --magenta:          #ff2a6d;

  /* Synthwave Outrun Palette */
  --sw-bg:            #080412;
  --sw-panel:         #120826;
  --sw-card:          #1b0c38;
  --sw-magenta:       #ff2a8d;
  --sw-magenta-glow:  rgba(255, 42, 141, 0.35);
  --sw-orange:        #ff9f1c;
  --sw-orange-glow:   rgba(255, 159, 28, 0.35);
  --sw-purple:        #b026ff;
  --sw-cyan:          #00f3ff;

  /* Obsidian Runic Codex Palette */
  --codex-bg:         #07080c;
  --codex-panel:      #0e1118;
  --codex-card:       #131822;
  --codex-border:     #252e3e;
  --codex-gold:       #f59e0b;
  --codex-gold-glow:  rgba(245, 158, 11, 0.3);
  --codex-spirit:     #38bdf8;
  --codex-spirit-glow:rgba(56, 189, 248, 0.25);
  --codex-crimson:    #ef4444;

  /* Typography */
  --text-main:        #e2e8f0;
  --text-dim:         #94a3b8;
  --text-muted:       #475569;
  --font-pixel:       'Press Start 2P', monospace;
  --font-mono:        'JetBrains Mono', monospace;
  --font-sans:        'Inter', sans-serif;
  --font-cinzel:      'Cinzel', serif;
}}

/* ==========================================================================
   RESET & FOUNDATIONS
   ========================================================================== */
* {{
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}}
html {{
  scroll-behavior: smooth;
  background-color: var(--bg-core);
}}
body {{
  background: var(--bg-core);
  color: var(--text-main);
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.5;
  min-height: 100vh;
  overflow-x: hidden;
  position: relative;
}}

/* Dynamic Ambient Canvas Layer */
body::before {{
  content: '';
  position: fixed;
  inset: 0;
  background-image:
    linear-gradient(rgba(0, 243, 255, 0.02) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0, 243, 255, 0.02) 1px, transparent 1px);
  background-size: 24px 24px;
  pointer-events: none;
  z-index: 0;
}}
body::after {{
  content: '';
  position: fixed;
  top: -240px;
  left: 50%;
  transform: translateX(-50%);
  width: 900px;
  height: 500px;
  background: radial-gradient(ellipse, rgba(0, 243, 255, 0.07) 0%, rgba(255, 180, 0, 0.03) 40%, transparent 70%);
  pointer-events: none;
  z-index: 0;
}}

/* ==========================================================================
   CRT SCANLINE & PHOSPHOR OVERLAY
   ========================================================================== */
#crt-overlay {{
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 9999;
  background:
    linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.28) 50%),
    linear-gradient(90deg, rgba(255, 0, 0, 0.02), rgba(0, 255, 0, 0.01), rgba(0, 0, 255, 0.02)),
    radial-gradient(ellipse at center, transparent 65%, rgba(0, 0, 0, 0.55) 100%);
  background-size: 100% 4px, 6px 100%, 100% 100%;
}}
#crt-overlay::after {{
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  background: linear-gradient(rgba(18, 16, 16, 0) 0%, rgba(0, 243, 255, 0.03) 50%, rgba(18, 16, 16, 0) 100%);
  opacity: 0.7;
  height: 25%;
  animation: scanbeamSweep 7s linear infinite;
}}
@keyframes scanbeamSweep {{
  0%   {{ transform: translateY(-100%); }}
  100% {{ transform: translateY(450%); }}
}}

/* ==========================================================================
   MAIN WRAPPER
   ========================================================================== */
.wrap {{
  position: relative;
  z-index: 1;
  max-width: 1260px;
  margin: 0 auto;
  padding: 24px 20px 80px;
}}

/* ==========================================================================
   COMMAND BAR & 4-WAY CONTROL PANEL
   ========================================================================== */
.hud-command-bar {{
  background: var(--panel-bg);
  border: 1px solid var(--border-dim);
  padding: 16px 20px;
  margin-bottom: 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.command-row-top, .command-row-bottom {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}}
.hud-btn {{
  background: var(--card-bg);
  border: 1px solid var(--border-dim);
  color: var(--text-dim);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  padding: 7px 13px;
  cursor: pointer;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.15s ease;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
  user-select: none;
}}
.hud-btn:hover {{
  border-color: var(--cyan);
  color: var(--cyan);
  background: rgba(0, 243, 255, 0.08);
  box-shadow: 0 0 12px var(--cyan-glow);
}}
.hud-btn.active {{
  background: rgba(0, 243, 255, 0.16);
  border-color: var(--cyan);
  color: var(--cyan);
  font-weight: 700;
  box-shadow: 0 0 14px var(--cyan-glow);
}}

/* 4-Way Model Switcher Cluster */
.model-switch-cluster {{
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}}
.model-switch-btn {{
  font-family: var(--font-pixel);
  font-size: 9px;
  padding: 9px 13px;
}}
.model-switch-btn.m1.active {{
  background: rgba(0, 243, 255, 0.16);
  border-color: var(--cyan);
  color: var(--cyan);
  box-shadow: 0 0 14px var(--cyan-glow);
}}
.model-switch-btn.m2.active {{
  background: rgba(255, 180, 0, 0.16);
  border-color: var(--amber);
  color: var(--amber);
  box-shadow: 0 0 14px var(--amber-glow);
}}
.model-switch-btn.m3.active {{
  background: rgba(255, 42, 141, 0.18);
  border-color: var(--sw-magenta);
  color: var(--sw-magenta);
  box-shadow: 0 0 14px var(--sw-magenta-glow);
}}
.model-switch-btn.m4.active {{
  background: rgba(245, 158, 11, 0.18);
  border-color: var(--codex-gold);
  color: var(--codex-gold);
  box-shadow: 0 0 14px var(--codex-gold-glow);
}}

.hud-beacon {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: rgba(5, 255, 161, 0.06);
  border: 1px solid rgba(5, 255, 161, 0.2);
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.beacon-dot {{
  width: 8px;
  height: 8px;
  background: var(--green);
  border-radius: 50%;
  box-shadow: 0 0 8px var(--green);
  animation: beaconPulse 1.8s infinite;
}}
@keyframes beaconPulse {{
  0%, 100% {{ opacity: 1; transform: scale(1); }}
  50%      {{ opacity: 0.4; transform: scale(0.85); }}
}}
.beacon-label {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--green);
}}

/* Filter & Search Bar */
.command-row-bottom {{
  border-top: 1px solid rgba(255, 255, 255, 0.05);
  padding-top: 12px;
}}
.search-box-wrap {{
  position: relative;
  flex: 1;
  min-width: 240px;
  max-width: 440px;
}}
.search-prefix {{
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--cyan);
  pointer-events: none;
}}
.hud-search-input {{
  width: 100%;
  background: var(--locked-bg);
  border: 1px solid var(--border-dim);
  color: var(--text-main);
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 8px 32px 8px 28px;
  outline: none;
  transition: all 0.15s ease;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.hud-search-input:focus {{
  border-color: var(--cyan);
  box-shadow: 0 0 12px var(--cyan-glow);
}}
.hud-search-input::placeholder {{
  color: var(--text-muted);
}}
.search-clear {{
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  background: transparent;
  border: none;
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: 14px;
  cursor: pointer;
  padding: 2px 6px;
}}
.search-clear:hover {{
  color: var(--cyan);
}}
.chips-group, .sort-group {{
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}}
.control-label {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--text-muted);
  margin-right: 4px;
  text-transform: uppercase;
}}

/* ==========================================================================
   MODEL 1: CYBER COMMAND MATRIX
   ========================================================================== */
#model-command-matrix {{
  display: block;
}}
.matrix-header {{
  text-align: center;
  padding: 10px 0 26px;
}}
.matrix-sub-tag {{
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.25em;
  color: var(--cyan);
  margin-bottom: 10px;
  text-transform: uppercase;
}}
.matrix-title {{
  font-family: var(--font-pixel);
  font-size: clamp(20px, 3.8vw, 32px);
  color: var(--amber);
  letter-spacing: 0.04em;
  line-height: 1.35;
  margin-bottom: 10px;
  text-shadow: 0 0 24px var(--amber-glow), 3px 3px 0 rgba(0, 0, 0, 0.8);
}}
.matrix-subtitle {{
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--text-dim);
  letter-spacing: 0.06em;
}}
.matrix-stats-grid {{
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 3px;
  background: var(--border-dim);
  border: 2px solid var(--border-dim);
  margin-bottom: 24px;
  clip-path: polygon(6px 0, calc(100% - 6px) 0, 100% 6px, 100% calc(100% - 6px), calc(100% - 6px) 100%, 6px 100%, 0 calc(100% - 6px), 0 6px);
}}
.stat-cell {{
  background: var(--panel-bg);
  padding: 16px 12px;
  text-align: center;
}}
.stat-val {{
  font-family: var(--font-pixel);
  font-size: clamp(15px, 2.2vw, 22px);
  display: block;
  margin-bottom: 6px;
}}
.text-amber {{ color: var(--amber); }}
.text-cyan  {{ color: var(--cyan); }}
.text-green {{ color: var(--green); }}
.stat-lbl {{
  font-family: var(--font-mono);
  font-size: 9px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--text-muted);
}}
.matrix-mastery-hud {{
  background: var(--panel-bg);
  border: 1px solid var(--border-dim);
  padding: 16px 22px;
  margin-bottom: 28px;
  clip-path: polygon(8px 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%, 0 8px);
}}
.mastery-meta {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}}
.mastery-label {{
  font-family: var(--font-pixel);
  font-size: 10px;
  color: var(--cyan);
  letter-spacing: 0.12em;
}}
.mastery-pct {{
  font-family: var(--font-pixel);
  font-size: 16px;
  color: var(--amber);
}}
.mastery-track {{
  height: 18px;
  background: var(--locked-bg);
  border: 1px solid var(--border-dim);
  position: relative;
  overflow: hidden;
}}
.mastery-fill {{
  height: 100%;
  background: repeating-linear-gradient(
    90deg,
    var(--cyan) 0px,
    var(--cyan) 16px,
    var(--cyan-dim) 16px,
    var(--cyan-dim) 20px
  );
  box-shadow: 0 0 16px var(--cyan-glow);
  transition: width 1s cubic-bezier(0.22, 1, 0.36, 1);
  width: 0%;
}}
.mastery-ticks {{
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
}}
.mastery-tick {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
}}
.matrix-game-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(460px, 1fr));
  gap: 18px;
}}
.matrix-card {{
  background: var(--card-bg);
  border: 1px solid var(--border-dim);
  padding: 16px;
  display: flex;
  gap: 16px;
  position: relative;
  text-decoration: none;
  color: inherit;
  transition: transform 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.matrix-card:hover {{
  transform: translateY(-3px);
  border-color: var(--cyan);
  box-shadow: 0 0 20px var(--cyan-glow);
  background: var(--card-hover-bg);
}}
.matrix-thumb-box {{
  width: 140px;
  height: 96px;
  background: #03060a;
  border: 1px solid var(--border-dim);
  flex-shrink: 0;
  overflow: hidden;
  position: relative;
  clip-path: polygon(4px 0, calc(100% - 4px) 0, 100% 4px, 100% calc(100% - 4px), calc(100% - 4px) 100%, 4px 100%, 0 calc(100% - 4px), 0 4px);
}}
.matrix-thumb-img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}}
.matrix-card:hover .matrix-thumb-img {{
  transform: scale(1.05);
}}
.matrix-content {{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
}}
.matrix-card-title {{
  font-family: var(--font-pixel);
  font-size: 11px;
  color: var(--amber);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.matrix-card:hover .matrix-card-title {{
  color: #ffffff;
  text-shadow: 0 0 10px var(--amber-glow);
}}
.matrix-genres {{
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}}
.genre-badge {{
  font-family: var(--font-mono);
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.1em;
  padding: 2px 5px;
  background: rgba(0, 243, 255, 0.08);
  border: 1px solid rgba(0, 243, 255, 0.25);
  color: var(--cyan);
  text-transform: uppercase;
  clip-path: polygon(2px 0, 100% 0, 100% calc(100% - 2px), calc(100% - 2px) 100%, 0 100%, 0 2px);
}}
.matrix-progress-area {{
  display: flex;
  flex-direction: column;
  gap: 4px;
}}
.matrix-stats-row {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 10px;
}}
.matrix-ratio {{
  color: var(--text-dim);
  font-weight: 600;
}}
.matrix-xp-badge {{
  color: var(--amber);
  font-weight: 700;
}}
.matrix-bar-track {{
  height: 8px;
  background: var(--locked-bg);
  border: 1px solid var(--border-dim);
  position: relative;
  overflow: hidden;
}}
.matrix-bar-fill {{
  height: 100%;
  background: var(--cyan);
  box-shadow: 0 0 8px var(--cyan-glow);
  transition: width 0.8s ease;
}}
.matrix-card-footer {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 4px;
  padding-top: 6px;
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}}
.matrix-appid {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
}}
.matrix-access-btn {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  color: var(--cyan);
  letter-spacing: 0.1em;
}}

/* ==========================================================================
   MODEL 2: RETRO ARCADE HOLO-DECK
   ========================================================================== */
#model-arcade-holodeck {{
  display: none;
}}
.holodeck-layout {{
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 24px;
  align-items: start;
}}
@media (max-width: 960px) {{
  .holodeck-layout {{
    grid-template-columns: 1fr;
  }}
}}
.holodeck-hero-stage {{
  background: var(--panel-bg);
  border: 1px solid var(--border-dim);
  padding: 24px;
  position: relative;
  overflow: hidden;
  clip-path: polygon(10px 0, calc(100% - 10px) 0, 100% 10px, 100% calc(100% - 10px), calc(100% - 10px) 100%, 10px 100%, 0 calc(100% - 10px), 0 10px);
}}
.hero-ambient-bg {{
  position: absolute;
  inset: -20px;
  background-size: cover;
  background-position: center;
  filter: blur(28px) brightness(0.25);
  pointer-events: none;
  z-index: 0;
  transition: background-image 0.4s ease;
}}
.hero-content-wrap {{
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 20px;
}}
.hero-top-beacon {{
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.hero-stage-tag {{
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.25em;
  color: var(--cyan);
  text-transform: uppercase;
}}
.hero-stage-badge {{
  font-family: var(--font-pixel);
  font-size: 9px;
  padding: 4px 8px;
  background: rgba(255, 180, 0, 0.12);
  border: 1px solid var(--amber);
  color: var(--amber);
}}
.hero-projector-row {{
  display: flex;
  gap: 20px;
  align-items: center;
  flex-wrap: wrap;
}}
.hero-cover-projector {{
  width: 220px;
  height: 140px;
  background: #020408;
  border: 2px solid var(--cyan);
  box-shadow: 0 0 24px var(--cyan-glow);
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
  clip-path: polygon(6px 0, calc(100% - 6px) 0, 100% 6px, 100% calc(100% - 6px), calc(100% - 6px) 100%, 6px 100%, 0 calc(100% - 6px), 0 6px);
}}
.hero-cover-projector img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
}}
.hero-gauge-wrap {{
  display: flex;
  align-items: center;
  gap: 16px;
}}
.gauge-svg-box {{
  width: 100px;
  height: 100px;
  position: relative;
}}
.gauge-svg {{
  transform: rotate(-90deg);
  width: 100px;
  height: 100px;
}}
.gauge-bg-circle {{
  fill: none;
  stroke: var(--border-dim);
  stroke-width: 8;
}}
.gauge-progress-circle {{
  fill: none;
  stroke: var(--amber);
  stroke-width: 8;
  stroke-linecap: round;
  stroke-dasharray: 283;
  stroke-dashoffset: 283;
  transition: stroke-dashoffset 0.8s ease;
  filter: drop-shadow(0 0 6px var(--amber));
}}
.gauge-center-text {{
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}}
.gauge-val {{
  font-family: var(--font-pixel);
  font-size: 13px;
  color: var(--amber);
}}
.gauge-sub {{
  font-family: var(--font-mono);
  font-size: 8px;
  color: var(--text-muted);
  letter-spacing: 0.1em;
}}
.hero-meta-area {{
  display: flex;
  flex-direction: column;
  gap: 8px;
}}
.hero-title {{
  font-family: var(--font-pixel);
  font-size: clamp(16px, 2.8vw, 24px);
  color: #ffffff;
  line-height: 1.35;
  text-shadow: 0 0 16px var(--cyan-glow);
}}
.hero-genres-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}}
.hero-telemetry-row {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  background: var(--locked-bg);
  border: 1px solid var(--border-dim);
  padding: 12px;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.tele-box {{
  display: flex;
  flex-direction: column;
  gap: 3px;
}}
.tele-lbl {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
  letter-spacing: 0.1em;
  text-transform: uppercase;
}}
.tele-val {{
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--cyan);
}}
.tele-val.amber {{ color: var(--amber); }}
.tele-val.green {{ color: var(--green); }}
.hero-launch-cta {{
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 243, 255, 0.12);
  border: 2px solid var(--cyan);
  color: #ffffff;
  text-decoration: none;
  font-family: var(--font-pixel);
  font-size: 11px;
  letter-spacing: 0.08em;
  padding: 16px 20px;
  transition: all 0.2s ease;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.hero-launch-cta:hover {{
  background: var(--cyan);
  color: #000000;
  box-shadow: 0 0 24px var(--cyan);
}}
.holodeck-vault {{
  background: var(--panel-bg);
  border: 1px solid var(--border-dim);
  padding: 20px;
  clip-path: polygon(10px 0, calc(100% - 10px) 0, 100% 10px, 100% calc(100% - 10px), calc(100% - 10px) 100%, 10px 100%, 0 calc(100% - 10px), 0 10px);
}}
.vault-header {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-dim);
  margin-bottom: 14px;
}}
.vault-title {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--cyan);
  text-transform: uppercase;
}}
.vault-hint {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
}}
.cartridge-list {{
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 580px;
  overflow-y: auto;
  padding-right: 4px;
}}
.cartridge-item {{
  background: var(--card-bg);
  border: 1px solid var(--border-dim);
  padding: 10px 12px;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.cartridge-item:hover {{
  border-color: var(--cyan);
  background: var(--card-hover-bg);
}}
.cartridge-item.active {{
  border-color: var(--amber);
  background: rgba(255, 180, 0, 0.08);
  box-shadow: 0 0 12px var(--amber-glow);
}}
.cartridge-thumb {{
  width: 48px;
  height: 32px;
  background: #000000;
  border: 1px solid var(--border-dim);
  object-fit: cover;
  flex-shrink: 0;
}}
.cartridge-info {{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}}
.cartridge-title {{
  font-family: var(--font-pixel);
  font-size: 9px;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.cartridge-item.active .cartridge-title {{
  color: var(--amber);
}}
.cartridge-genres {{
  font-family: var(--font-mono);
  font-size: 8px;
  color: var(--text-dim);
}}
.cartridge-meta {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}}
.cartridge-pct {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  color: var(--cyan);
}}
.cartridge-tag {{
  font-family: var(--font-mono);
  font-size: 8px;
  font-weight: 700;
  padding: 2px 5px;
  background: rgba(255, 180, 0, 0.15);
  border: 1px solid var(--amber);
  color: var(--amber);
}}

/* ==========================================================================
   MODEL 3: NEON SYNTHWAVE / OUTRUN 3D HORIZON
   ========================================================================= */
#model-synthwave-horizon {{
  display: none;
}}
.synthwave-vhs-bar {{
  background: #04010a;
  border: 1px solid rgba(255, 42, 141, 0.4);
  padding: 8px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--sw-cyan);
  text-shadow: 0 0 8px var(--sw-cyan);
  margin-bottom: 24px;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.vhs-left, .vhs-right {{
  display: flex;
  align-items: center;
  gap: 12px;
}}
.vhs-play-indicator {{
  color: var(--green);
  font-weight: 700;
  animation: vhsBlink 1.5s infinite;
}}
@keyframes vhsBlink {{
  0%, 100% {{ opacity: 1; }}
  50%      {{ opacity: 0.3; }}
}}
.vhs-badge {{
  background: rgba(255, 42, 141, 0.15);
  border: 1px solid var(--sw-magenta);
  color: var(--sw-magenta);
  font-size: 9px;
  padding: 2px 6px;
}}
.synthwave-horizon-hero {{
  position: relative;
  height: 200px;
  border: 1px solid rgba(255, 42, 141, 0.3);
  background: linear-gradient(180deg, #09021a 0%, #1a0533 60%, #ff2a8d 100%);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
  margin-bottom: 30px;
  clip-path: polygon(10px 0, calc(100% - 10px) 0, 100% 10px, 100% calc(100% - 10px), calc(100% - 10px) 100%, 10px 100%, 0 calc(100% - 10px), 0 10px);
}}
.synthwave-sun {{
  position: absolute;
  bottom: -40px;
  width: 180px;
  height: 180px;
  border-radius: 50%;
  background: linear-gradient(180deg, #ff9f1c 0%, #ff2a8d 70%, transparent 100%);
  box-shadow: 0 0 50px rgba(255, 42, 141, 0.7);
  opacity: 0.85;
}}
.synthwave-grid-floor {{
  position: absolute;
  bottom: 0;
  left: -50%;
  right: -50%;
  height: 100px;
  background-image:
    linear-gradient(rgba(0, 243, 255, 0.3) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0, 243, 255, 0.3) 1px, transparent 1px);
  background-size: 28px 28px;
  transform: perspective(160px) rotateX(65deg);
  transform-origin: bottom center;
  opacity: 0.6;
  animation: gridScroll 12s linear infinite;
}}
@keyframes gridScroll {{
  0%   {{ background-position: 0 0; }}
  100% {{ background-position: 0 500px; }}
}}
.synthwave-header-text {{
  position: relative;
  z-index: 2;
  padding: 0 20px;
}}
.synthwave-sub-tag {{
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.3em;
  color: var(--sw-cyan);
  text-shadow: 0 0 10px var(--sw-cyan);
  margin-bottom: 8px;
}}
.synthwave-title {{
  font-family: var(--font-pixel);
  font-size: clamp(20px, 3.8vw, 32px);
  color: #ffffff;
  letter-spacing: 0.06em;
  text-shadow: 0 0 20px var(--sw-magenta), 0 0 40px var(--sw-orange);
  margin-bottom: 8px;
}}
.synthwave-lead {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: #fed7aa;
  letter-spacing: 0.1em;
}}

/* Cassette Rack Grid */
.synthwave-rack {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 20px;
}}
.cassette-card {{
  background: var(--sw-panel);
  border: 2px solid rgba(255, 42, 141, 0.35);
  box-shadow: 0 0 16px rgba(255, 42, 141, 0.1);
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: relative;
  text-decoration: none;
  color: inherit;
  transition: all 0.2s ease;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.cassette-card:hover {{
  transform: translateY(-4px) scale(1.01);
  border-color: var(--sw-magenta);
  box-shadow: 0 0 28px var(--sw-magenta-glow);
  background: #190933;
}}
.cassette-top-band {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--sw-cyan);
  border-bottom: 1px dashed rgba(255, 42, 141, 0.3);
  padding-bottom: 8px;
}}
.cassette-body-row {{
  display: flex;
  gap: 14px;
}}
.cassette-cover-insert {{
  width: 100px;
  height: 80px;
  background: #000000;
  border: 1px solid var(--sw-orange);
  overflow: hidden;
  flex-shrink: 0;
}}
.cassette-cover-insert img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
}}
.cassette-info-col {{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
}}
.cassette-title {{
  font-family: var(--font-pixel);
  font-size: 11px;
  color: var(--sw-orange);
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.cassette-card:hover .cassette-title {{
  color: #ffffff;
  text-shadow: 0 0 10px var(--sw-magenta);
}}
.cassette-tape-spools {{
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 4px 0;
}}
.tape-spool {{
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #05010a;
  border: 2px dashed var(--sw-cyan);
  transition: transform 0.6s ease;
}}
.cassette-card:hover .tape-spool {{
  animation: spoolSpin 1.2s linear infinite;
}}
@keyframes spoolSpin {{
  0%   {{ transform: rotate(0deg); }}
  100% {{ transform: rotate(360deg); }}
}}
.tape-window-label {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-dim);
}}

/* 8-Bar LED Audio Spectrum */
.cassette-eq-bars {{
  display: flex;
  align-items: flex-end;
  gap: 3px;
  height: 20px;
}}
.eq-bar {{
  width: 6px;
  background: linear-gradient(180deg, var(--sw-magenta) 0%, var(--sw-orange) 100%);
  border-radius: 1px;
  transition: height 0.3s ease;
}}
.cassette-card:hover .eq-bar {{
  animation: eqBounce 0.8s ease-in-out infinite alternate;
}}
@keyframes eqBounce {{
  0%   {{ transform: scaleY(0.4); }}
  100% {{ transform: scaleY(1); }}
}}
.cassette-footer {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.05);
}}
.cassette-timecode {{
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--sw-cyan);
  font-weight: 600;
}}
.cassette-play-cta {{
  font-family: var(--font-mono);
  font-size: 9px;
  font-weight: 700;
  color: var(--sw-magenta);
  letter-spacing: 0.1em;
}}

/* ==========================================================================
   MODEL 4: OBSIDIAN RUNIC CODEX / RELIC FORGE
   ========================================================================== */
#model-obsidian-codex {{
  display: none;
}}
.codex-altar-header {{
  text-align: center;
  padding: 10px 0 24px;
}}
.codex-rune-symbol {{
  font-family: var(--font-cinzel);
  font-size: 18px;
  color: var(--codex-gold);
  letter-spacing: 0.4em;
  margin-bottom: 6px;
  text-shadow: 0 0 12px var(--codex-gold-glow);
}}
.codex-sub-tag {{
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.25em;
  color: var(--codex-spirit);
  text-transform: uppercase;
  margin-bottom: 8px;
}}
.codex-title {{
  font-family: var(--font-cinzel);
  font-weight: 800;
  font-size: clamp(22px, 4vw, 36px);
  color: var(--codex-gold);
  letter-spacing: 0.08em;
  text-shadow: 0 0 20px var(--codex-gold-glow), 2px 2px 0 #000000;
  margin-bottom: 8px;
}}
.codex-subtitle {{
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--text-dim);
  letter-spacing: 0.06em;
}}

/* Rising Ember Particles */
.codex-embers-container {{
  position: relative;
  height: 20px;
  overflow: hidden;
  margin-bottom: 16px;
}}
.ember {{
  position: absolute;
  bottom: 0;
  width: 4px;
  height: 4px;
  background: var(--codex-gold);
  border-radius: 50%;
  box-shadow: 0 0 6px var(--codex-gold);
  animation: emberRise 3s infinite linear;
}}
.ember.e1 {{ left: 15%; animation-delay: 0s; }}
.ember.e2 {{ left: 35%; animation-delay: 0.8s; }}
.ember.e3 {{ left: 55%; animation-delay: 1.6s; }}
.ember.e4 {{ left: 75%; animation-delay: 0.4s; }}
.ember.e5 {{ left: 90%; animation-delay: 1.2s; }}
@keyframes emberRise {{
  0%   {{ transform: translateY(0) scale(1); opacity: 0.8; }}
  100% {{ transform: translateY(-30px) scale(0.2); opacity: 0; }}
}}

/* Codex Two-Column Reliquary Layout */
.codex-two-column-layout {{
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 24px;
  align-items: start;
}}
@media (max-width: 960px) {{
  .codex-two-column-layout {{
    grid-template-columns: 1fr;
  }}
}}
.codex-grimoire-stage {{
  background: var(--codex-panel);
  border: 2px solid var(--codex-border);
  box-shadow: 0 0 30px rgba(0, 0, 0, 0.8);
  padding: 24px;
  position: relative;
  clip-path: polygon(12px 0, calc(100% - 12px) 0, 100% 12px, 100% calc(100% - 12px), calc(100% - 12px) 100%, 12px 100%, 0 calc(100% - 12px), 0 12px);
}}
.grimoire-frame {{
  display: flex;
  flex-direction: column;
  gap: 18px;
}}
.grimoire-seal-header {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--codex-border);
  padding-bottom: 10px;
}}
.grimoire-seal-tag {{
  font-family: var(--font-cinzel);
  font-size: 11px;
  letter-spacing: 0.2em;
  color: var(--codex-spirit);
}}
.grimoire-wax-seal {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  padding: 3px 8px;
  background: rgba(239, 68, 68, 0.15);
  border: 1px solid var(--codex-crimson);
  color: var(--codex-crimson);
}}
.grimoire-projector-row {{
  display: flex;
  gap: 20px;
  align-items: center;
  flex-wrap: wrap;
}}
.grimoire-relic-art {{
  width: 200px;
  height: 130px;
  background: #020305;
  border: 2px solid var(--codex-gold);
  box-shadow: 0 0 20px var(--codex-gold-glow);
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
}}
.grimoire-relic-art img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
}}
.astrolabe-gauge-box {{
  width: 110px;
  height: 110px;
  position: relative;
}}
.astrolabe-svg {{
  width: 110px;
  height: 110px;
  transform: rotate(-90deg);
}}
.astrolabe-ring-outer {{
  fill: none;
  stroke: var(--codex-border);
  stroke-width: 2;
  stroke-dasharray: 4 6;
}}
.astrolabe-ring-mid {{
  fill: none;
  stroke: rgba(245, 158, 11, 0.2);
  stroke-width: 1;
}}
.astrolabe-track {{
  fill: none;
  stroke: #101520;
  stroke-width: 8;
}}
.astrolabe-fill {{
  fill: none;
  stroke: var(--codex-gold);
  stroke-width: 8;
  stroke-linecap: round;
  stroke-dasharray: 251.3;
  stroke-dashoffset: 251.3;
  transition: stroke-dashoffset 0.8s ease;
  filter: drop-shadow(0 0 8px var(--codex-gold));
}}
.astrolabe-center-text {{
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}}
.astrolabe-val {{
  font-family: var(--font-cinzel);
  font-size: 15px;
  font-weight: 700;
  color: var(--codex-gold);
}}
.astrolabe-lbl {{
  font-family: var(--font-mono);
  font-size: 8px;
  color: var(--text-muted);
  letter-spacing: 0.1em;
}}
.grimoire-title {{
  font-family: var(--font-cinzel);
  font-size: clamp(18px, 2.8vw, 24px);
  color: #ffffff;
  letter-spacing: 0.05em;
  text-shadow: 0 0 14px var(--codex-gold-glow);
}}
.grimoire-telemetry-grid {{
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
  background: var(--codex-bg);
  border: 1px solid var(--codex-border);
  padding: 14px;
}}
.grimoire-tele-cell {{
  display: flex;
  flex-direction: column;
  gap: 3px;
}}
.gt-lbl {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
  letter-spacing: 0.12em;
}}
.gt-val {{
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--text-main);
}}
.gt-val.gold {{ color: var(--codex-gold); }}
.gt-val.spirit {{ color: var(--codex-spirit); }}

.grimoire-launch-cta {{
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(245, 158, 11, 0.15);
  border: 2px solid var(--codex-gold);
  color: #ffffff;
  text-decoration: none;
  font-family: var(--font-cinzel);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.12em;
  padding: 16px 20px;
  transition: all 0.2s ease;
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.grimoire-launch-cta:hover {{
  background: var(--codex-gold);
  color: #000000;
  box-shadow: 0 0 30px var(--codex-gold);
}}

/* Reliquary Tablets List */
.codex-reliquary-vault {{
  background: var(--codex-panel);
  border: 1px solid var(--codex-border);
  padding: 20px;
  clip-path: polygon(10px 0, calc(100% - 10px) 0, 100% 10px, 100% calc(100% - 10px), calc(100% - 10px) 100%, 10px 100%, 0 calc(100% - 10px), 0 10px);
}}
.reliquary-header {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--codex-border);
  margin-bottom: 14px;
}}
.reliquary-title {{
  font-family: var(--font-cinzel);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.15em;
  color: var(--codex-gold);
}}
.reliquary-hint {{
  font-family: var(--font-mono);
  font-size: 9px;
  color: var(--text-muted);
}}
.reliquary-list {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 580px;
  overflow-y: auto;
  padding-right: 4px;
}}
.stone-tablet-item {{
  background: var(--codex-card);
  border: 1px solid var(--codex-border);
  padding: 10px 14px;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
  clip-path: polygon(4px 0, 100% 0, 100% calc(100% - 4px), calc(100% - 4px) 100%, 0 100%, 0 4px);
}}
.stone-tablet-item:hover {{
  border-color: var(--codex-spirit);
  background: #171d2b;
}}
.stone-tablet-item.active {{
  border-color: var(--codex-gold);
  background: rgba(245, 158, 11, 0.12);
  box-shadow: 0 0 16px var(--codex-gold-glow);
}}
.tablet-thumb {{
  width: 48px;
  height: 32px;
  background: #000000;
  border: 1px solid var(--codex-border);
  object-fit: cover;
  flex-shrink: 0;
}}
.tablet-info {{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}}
.tablet-title {{
  font-family: var(--font-cinzel);
  font-size: 11px;
  font-weight: 700;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.stone-tablet-item.active .tablet-title {{
  color: var(--codex-gold);
}}
.tablet-trench-bar {{
  height: 4px;
  background: #090c12;
  border-radius: 2px;
  overflow: hidden;
}}
.tablet-trench-fill {{
  height: 100%;
  background: var(--codex-gold);
  transition: width 0.6s ease;
}}
.rune-seal-badge {{
  font-family: var(--font-mono);
  font-size: 8px;
  font-weight: 700;
  padding: 2px 6px;
  border: 1px solid;
}}
.rune-seal-badge.ascended {{
  background: rgba(245, 158, 11, 0.2);
  border-color: var(--codex-gold);
  color: var(--codex-gold);
}}
.rune-seal-badge.awakened {{
  background: rgba(56, 189, 248, 0.15);
  border-color: var(--codex-spirit);
  color: var(--codex-spirit);
}}
.rune-seal-badge.dormant {{
  background: transparent;
  border-color: var(--codex-border);
  color: var(--text-muted);
}}

/* ==========================================================================
   EMPTY STATE
   ========================================================================== */
.empty-state {{
  text-align: center;
  padding: 80px 20px;
  background: var(--card-bg);
  border: 1px solid var(--border-dim);
  clip-path: polygon(8px 0, calc(100% - 8px) 0, 100% 8px, 100% calc(100% - 8px), calc(100% - 8px) 100%, 8px 100%, 0 calc(100% - 8px), 0 8px);
}}
.empty-title {{
  font-family: var(--font-pixel);
  font-size: 14px;
  color: var(--amber);
  margin-bottom: 12px;
}}
.empty-sub {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}}

/* ==========================================================================
   FOOTER
   ========================================================================== */
.hud-footer {{
  margin-top: 64px;
  padding-top: 24px;
  border-top: 1px solid var(--border-dim);
  text-align: center;
}}
.footer-text {{
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.18em;
  color: var(--text-muted);
  line-height: 2;
  text-transform: uppercase;
}}
</style>
</head>
<body>

<div id="crt-overlay"></div>

<div class="wrap">

  <!-- Interactive Control Panel / Floating HUD Command Bar -->
  <header class="hud-command-bar">
    <div class="command-row-top">
      <div class="hud-beacon">
        <span class="beacon-dot"></span>
        <span class="beacon-label">CORE: ONLINE // 11 NODES ACTIVE</span>
      </div>

      <!-- 4-Way Model Switcher Cluster -->
      <div class="model-switch-cluster">
        <button id="btn-model-matrix" class="hud-btn model-switch-btn m1 active" onmouseenter="RetroAudio.play('hover')" onclick="switchModel('matrix')">
          [1: COMMAND MATRIX]
        </button>
        <button id="btn-model-holodeck" class="hud-btn model-switch-btn m2" onmouseenter="RetroAudio.play('hover')" onclick="switchModel('holodeck')">
          [2: ARCADE HOLO-DECK]
        </button>
        <button id="btn-model-synthwave" class="hud-btn model-switch-btn m3" onmouseenter="RetroAudio.play('hover')" onclick="switchModel('synthwave')">
          [3: SYNTHWAVE HORIZON]
        </button>
        <button id="btn-model-codex" class="hud-btn model-switch-btn m4" onmouseenter="RetroAudio.play('hover')" onclick="switchModel('codex')">
          [4: OBSIDIAN CODEX]
        </button>
      </div>

      <!-- System Toggles -->
      <div class="system-toggles-group">
        <button id="btn-sfx" class="hud-btn" onmouseenter="RetroAudio.play('hover')" onclick="toggleSfx()">
          [SFX: ON]
        </button>
        <button id="btn-crt" class="hud-btn" onmouseenter="RetroAudio.play('hover')" onclick="toggleCrt()">
          [CRT: ON]
        </button>
      </div>
    </div>

    <!-- Bottom Filter & Search Row -->
    <div class="command-row-bottom">
      <div class="search-box-wrap">
        <span class="search-prefix">&gt;</span>
        <input type="text" id="dashboard-search" class="hud-search-input" placeholder="SEARCH GAMES BY TITLE, GENRE, OR APPID..." oninput="onSearchInput()" autocomplete="off"/>
        <button id="search-clear-btn" class="search-clear" onclick="clearSearch()" style="display:none;">x</button>
      </div>

      <!-- Genre Filter Chips -->
      <div class="chips-group">
        <span class="control-label">GENRES:</span>
        <button class="hud-btn genre-chip active" data-genre="ALL" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('ALL', this)">ALL</button>
        <button class="hud-btn genre-chip" data-genre="Action" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('Action', this)">ACTION</button>
        <button class="hud-btn genre-chip" data-genre="Indie" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('Indie', this)">INDIE</button>
        <button class="hud-btn genre-chip" data-genre="RPG" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('RPG', this)">RPG</button>
        <button class="hud-btn genre-chip" data-genre="Strategy" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('Strategy', this)">STRATEGY</button>
        <button class="hud-btn genre-chip" data-genre="Simulation" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('Simulation', this)">SIMULATION</button>
        <button class="hud-btn genre-chip" data-genre="Casual" onmouseenter="RetroAudio.play('hover')" onclick="setGenreFilter('Casual', this)">CASUAL</button>
      </div>

      <!-- Sort Options -->
      <div class="sort-group">
        <span class="control-label">SORT:</span>
        <button class="hud-btn sort-btn active" data-sort="pct" onmouseenter="RetroAudio.play('hover')" onclick="setSortMode('pct', this)">COMPLETION %</button>
        <button class="hud-btn sort-btn" data-sort="unlocked" onmouseenter="RetroAudio.play('hover')" onclick="setSortMode('unlocked', this)">UNLOCKED</button>
        <button class="hud-btn sort-btn" data-sort="title" onmouseenter="RetroAudio.play('hover')" onclick="setSortMode('title', this)">NAME</button>
        <button class="hud-btn sort-btn" data-sort="total" onmouseenter="RetroAudio.play('hover')" onclick="setSortMode('total', this)">TOTAL</button>
      </div>
    </div>
  </header>

  <!-- ======================================================================
       MODEL 1: CYBER COMMAND MATRIX
       ====================================================================== -->
  <section id="model-command-matrix">
    <div class="matrix-header">
      <div class="matrix-sub-tag">[ SYSTEM ARCHIVE // LOCAL GAME ACHIEVEMENT TELEMETRY ]</div>
      <h1 class="matrix-title">CYBER COMMAND MATRIX</h1>
      <div class="matrix-subtitle" id="matrix-status-line">11 Tactical Game Modules Online // Local Achievement Protocol</div>
    </div>

    <!-- 5-Cell Library Telemetry Matrix -->
    <div class="matrix-stats-grid">
      <div class="stat-cell">
        <span class="stat-val text-cyan" id="m-games">11</span>
        <span class="stat-lbl">GAMES SECURED</span>
      </div>
      <div class="stat-cell">
        <span class="stat-val text-amber" id="m-unlocked">0</span>
        <span class="stat-lbl">HONORS UNLOCKED</span>
      </div>
      <div class="stat-cell">
        <span class="stat-val text-green" id="m-pct">0%</span>
        <span class="stat-lbl">OVERALL PROGRESS</span>
      </div>
      <div class="stat-cell">
        <span class="stat-val text-amber" id="m-xp">0 / 11,000 G</span>
        <span class="stat-lbl">GAMERSCORE POOL</span>
      </div>
      <div class="stat-cell">
        <span class="stat-val text-green">100% NOMINAL</span>
        <span class="stat-lbl">SYSTEM INTEGRITY</span>
      </div>
    </div>

    <!-- Fleet Mastery Gauge -->
    <div class="matrix-mastery-hud">
      <div class="mastery-meta">
        <span class="mastery-label">FLEET COMPLETION GAUGE</span>
        <span class="mastery-pct" id="matrix-fleet-pct">0%</span>
      </div>
      <div class="mastery-track">
        <div class="mastery-fill" id="matrix-fleet-fill" style="width: 0%;"></div>
      </div>
      <div class="mastery-ticks">
        <span class="mastery-tick">0%</span>
        <span class="mastery-tick">25%</span>
        <span class="mastery-tick">50%</span>
        <span class="mastery-tick">75%</span>
        <span class="mastery-tick">100%</span>
      </div>
    </div>

    <!-- Games Cards Grid -->
    <div id="matrix-cards-container" class="matrix-game-grid"></div>
  </section>

  <!-- ======================================================================
       MODEL 2: RETRO ARCADE HOLO-DECK
       ====================================================================== -->
  <section id="model-arcade-holodeck">
    <div class="holodeck-layout">

      <!-- Left Hero Stage -->
      <div class="holodeck-hero-stage">
        <div id="hero-ambient" class="hero-ambient-bg"></div>

        <div class="hero-content-wrap">
          <div class="hero-top-beacon">
            <span class="hero-stage-tag">[ HOLOGRAPHIC PROJECTOR // HERO STAGE ]</span>
            <span id="hero-badge" class="hero-stage-badge">MODULE ACTIVE</span>
          </div>

          <div class="hero-projector-row">
            <div class="hero-cover-projector">
              <img id="hero-cover-img" src="" alt="Active Game Cover"/>
            </div>

            <div class="hero-gauge-wrap">
              <div class="gauge-svg-box">
                <svg class="gauge-svg" viewBox="0 0 100 100">
                  <circle class="gauge-bg-circle" cx="50" cy="50" r="45"></circle>
                  <circle id="hero-gauge-circle" class="gauge-progress-circle" cx="50" cy="50" r="45"></circle>
                </svg>
                <div class="gauge-center-text">
                  <span id="hero-gauge-pct" class="gauge-val">0%</span>
                  <span class="gauge-sub">MASTERY</span>
                </div>
              </div>
            </div>
          </div>

          <div class="hero-meta-area">
            <h2 id="hero-title" class="hero-title">SELECT A GAME</h2>
            <div id="hero-genres" class="hero-genres-row"></div>
          </div>

          <!-- Telemetry Matrix -->
          <div class="hero-telemetry-row">
            <div class="tele-box">
              <span class="tele-lbl">HONORS UNLOCKED</span>
              <span id="hero-honors" class="tele-val amber">0 / 0</span>
            </div>
            <div class="tele-box">
              <span class="tele-lbl">GAMERSCORE</span>
              <span id="hero-xp" class="tele-val green">0 / 1000 G</span>
            </div>
            <div class="tele-box">
              <span class="tele-lbl">APPID // PROTOCOL</span>
              <span id="hero-appid" class="tele-val">STEAM APP</span>
            </div>
          </div>

          <!-- Launch CTA -->
          <a id="hero-launch-btn" href="#" class="hero-launch-cta" onmouseenter="RetroAudio.play('hover')" onclick="RetroAudio.play('click')">
            [ENTER HALL OF FAME TERMINAL &gt;]
          </a>
        </div>
      </div>

      <!-- Right Cartridge Vault -->
      <div class="holodeck-vault">
        <div class="vault-header">
          <span class="vault-title">[ CARTRIDGE VAULT // MODULES ]</span>
          <span class="vault-hint">USE UP/DOWN ARROWS OR CLICK</span>
        </div>
        <div id="vault-cartridges-container" class="cartridge-list"></div>
      </div>

    </div>
  </section>

  <!-- ======================================================================
       MODEL 3: NEON SYNTHWAVE / OUTRUN 3D HORIZON
       ====================================================================== -->
  <section id="model-synthwave-horizon">
    <!-- VHS OSD Header Bar -->
    <div class="synthwave-vhs-bar">
      <div class="vhs-left">
        <span class="vhs-play-indicator">PLAY &gt;</span>
        <span class="vhs-timecode">00:24:18</span>
        <span class="vhs-badge">SP</span>
        <span class="vhs-badge">HI-FI STEREO</span>
      </div>
      <div class="vhs-right">
        <span class="vhs-tracking-label">TRACKING</span>
        <span class="vhs-tracking-meter">[||||||||||||||||....]</span>
        <span id="synthwave-clock" class="vhs-timecode">23:59:00</span>
      </div>
    </div>

    <!-- Synthwave Horizon Stage -->
    <div class="synthwave-horizon-hero">
      <div class="synthwave-sun"></div>
      <div class="synthwave-grid-floor"></div>
      <div class="synthwave-header-text">
        <div class="synthwave-sub-tag">// RETROWAVE OUTRUN HORIZON // 1984 TERMINAL</div>
        <h1 class="synthwave-title">SYNTHWAVE CASSETTE VAULT</h1>
        <p class="synthwave-lead">NEON CHRONICLES OF 11 RETRO ANALOG MODULES</p>
      </div>
    </div>

    <!-- Cassette Rack Grid -->
    <div id="synthwave-rack-container" class="synthwave-rack"></div>
  </section>

  <!-- ======================================================================
       MODEL 4: OBSIDIAN RUNIC CODEX / RELIC FORGE
       ====================================================================== -->
  <section id="model-obsidian-codex">
    <div class="codex-altar-header">
      <div class="codex-rune-symbol">[+ + +]</div>
      <div class="codex-sub-tag">SANCTUM OF ETERNAL SCRIPTURES // FORGE OF RELICS</div>
      <h1 class="codex-title">OBSIDIAN RUNIC CODEX</h1>
      <p class="codex-subtitle">11 Consecrated Relics Inscribed in the Void</p>
    </div>

    <!-- Rising Mystic Embers Animation -->
    <div class="codex-embers-container">
      <span class="ember e1"></span>
      <span class="ember e2"></span>
      <span class="ember e3"></span>
      <span class="ember e4"></span>
      <span class="ember e5"></span>
    </div>

    <!-- Codex Two-Column Layout -->
    <div class="codex-two-column-layout">
      <!-- Left: Hero Grimoire Stage -->
      <div class="codex-grimoire-stage">
        <div class="grimoire-frame">
          <div class="grimoire-seal-header">
            <span class="grimoire-seal-tag">[ANCIENT INSCRIPTION]</span>
            <span id="grimoire-seal-badge" class="grimoire-wax-seal">[CONSECRATED SEAL]</span>
          </div>

          <div class="grimoire-projector-row">
            <div class="grimoire-relic-art">
              <img id="grimoire-cover-img" src="" alt="Relic Icon"/>
            </div>

            <!-- Astrolabe Circular SVG Runic Gauge -->
            <div class="astrolabe-gauge-box">
              <svg class="astrolabe-svg" viewBox="0 0 120 120">
                <circle class="astrolabe-ring-outer" cx="60" cy="60" r="54"></circle>
                <circle class="astrolabe-ring-mid" cx="60" cy="60" r="48"></circle>
                <circle class="astrolabe-track" cx="60" cy="60" r="40"></circle>
                <circle id="astrolabe-progress" class="astrolabe-fill" cx="60" cy="60" r="40"></circle>
              </svg>
              <div class="astrolabe-center-text">
                <span id="astrolabe-pct" class="astrolabe-val">0%</span>
                <span class="astrolabe-lbl">RUNIC HARMONY</span>
              </div>
            </div>
          </div>

          <div class="grimoire-meta-area">
            <h2 id="grimoire-title" class="grimoire-title">SELECT A RELIC</h2>
            <div id="grimoire-genres" class="hero-genres-row"></div>
          </div>

          <!-- Telemetry Grid -->
          <div class="grimoire-telemetry-grid">
            <div class="grimoire-tele-cell">
              <span class="gt-lbl">SEALS BROKEN</span>
              <span id="grimoire-seals" class="gt-val gold">0 / 0</span>
            </div>
            <div class="grimoire-tele-cell">
              <span class="gt-lbl">ARCANE ESSENCE</span>
              <span id="grimoire-xp" class="gt-val spirit">0 / 1000 G</span>
            </div>
            <div class="grimoire-tele-cell">
              <span class="gt-lbl">RELIC APPID</span>
              <span id="grimoire-appid" class="gt-val">STEAM APP</span>
            </div>
            <div class="grimoire-tele-cell">
              <span class="gt-lbl">CHRONICLE ERA</span>
              <span id="grimoire-era" class="gt-val">ANCIENT</span>
            </div>
          </div>

          <!-- Molten Gold CTA -->
          <a id="grimoire-launch-btn" href="#" class="grimoire-launch-cta" onmouseenter="RetroAudio.play('hover')" onclick="RetroAudio.play('relic_bell')">
            [COMMUNE WITH RELIC // ENTER SANCTUM &gt;]
          </a>
        </div>
      </div>

      <!-- Right: Reliquary Tablets List -->
      <div class="codex-reliquary-vault">
        <div class="reliquary-header">
          <span class="reliquary-title">[ RELIQUARY TABLETS // 11 CODICES ]</span>
          <span class="reliquary-hint">CHOOSE RELIC TO INSCRIBE</span>
        </div>
        <div id="codex-tablets-container" class="reliquary-list"></div>
      </div>
    </div>
  </section>

  <!-- Footer -->
  <footer class="hud-footer">
    <div class="footer-text">LOCACHIEVS // 4-MODEL CREATIVE GAMING ARCHIVE // OFFLINE ZERO-DEPENDENCY ENGINE</div>
  </footer>

</div>

<script>
/* ==========================================================================
   INLINED GAMES CATALOG (100% SELF-CONTAINED OFFLINE DATASET)
   ========================================================================== */
const GAMES_CATALOG = {games_json_str};

/* ==========================================================================
   GLOBAL DASHBOARD STATE
   ========================================================================== */
let activeModel         = localStorage.getItem('locachievs_dashboard_layout') || 'matrix';
let activeGenreFilter   = 'ALL';
let activeSortMode      = 'pct';
let crtEnabled          = localStorage.getItem('locachievs_crt_enabled') !== 'false';
let activeHeroGameIndex = 0;
let activeCodexGameIndex= 0;

/* ==========================================================================
   EXTENDED PROCEDURAL 8-BIT & RETRO SYNTHESIZER
   ========================================================================== */
const RetroAudio = (() => {{
  let ctx = null;
  let muted = localStorage.getItem('locachievs_sfx_enabled') === 'false';

  function getContext() {{
    if (!ctx) {{
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) ctx = new AudioCtx();
    }}
    if (ctx && ctx.state === 'suspended') {{
      ctx.resume().catch(() => {{}});
    }}
    return ctx;
  }}

  function isMuted() {{ return muted; }}

  function toggleMute() {{
    muted = !muted;
    localStorage.setItem('locachievs_sfx_enabled', muted ? 'false' : 'true');
    return !muted;
  }}

  function play(type) {{
    if (muted) return;
    try {{
      const ac = getContext();
      if (!ac) return;
      const now = ac.currentTime;

      if (type === 'hover') {{
        const osc = ac.createOscillator();
        const gain = ac.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(800, now);
        osc.frequency.exponentialRampToValueAtTime(1200, now + 0.02);
        gain.gain.setValueAtTime(0.035, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.02);
        osc.connect(gain);
        gain.connect(ac.destination);
        osc.start(now);
        osc.stop(now + 0.02);
      }} else if (type === 'click') {{
        const osc = ac.createOscillator();
        const gain = ac.createGain();
        osc.type = 'square';
        osc.frequency.setValueAtTime(340, now);
        osc.frequency.exponentialRampToValueAtTime(680, now + 0.045);
        gain.gain.setValueAtTime(0.045, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.045);
        osc.connect(gain);
        gain.connect(ac.destination);
        osc.start(now);
        osc.stop(now + 0.045);
      }} else if (type === 'toggle') {{
        const osc1 = ac.createOscillator();
        const osc2 = ac.createOscillator();
        const gain = ac.createGain();
        osc1.type = 'sine';
        osc2.type = 'sine';
        osc1.frequency.setValueAtTime(440, now);
        osc2.frequency.setValueAtTime(880, now + 0.035);
        gain.gain.setValueAtTime(0.045, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.07);
        osc1.connect(gain);
        osc2.connect(gain);
        gain.connect(ac.destination);
        osc1.start(now);
        osc2.start(now + 0.035);
        osc1.stop(now + 0.035);
        osc2.stop(now + 0.07);
      }} else if (type === 'switch_model') {{
        const osc = ac.createOscillator();
        const gain = ac.createGain();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(150, now);
        osc.frequency.exponentialRampToValueAtTime(950, now + 0.08);
        osc.frequency.exponentialRampToValueAtTime(420, now + 0.16);
        gain.gain.setValueAtTime(0.045, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
        osc.connect(gain);
        gain.connect(ac.destination);
        osc.start(now);
        osc.stop(now + 0.16);
      }} else if (type === 'select_cartridge') {{
        const notes = [587.33, 880.0];
        notes.forEach((freq, idx) => {{
          const osc = ac.createOscillator();
          const gain = ac.createGain();
          const start = now + idx * 0.04;
          osc.type = 'square';
          osc.frequency.setValueAtTime(freq, start);
          gain.gain.setValueAtTime(0.04, start);
          gain.gain.exponentialRampToValueAtTime(0.001, start + 0.06);
          osc.connect(gain);
          gain.connect(ac.destination);
          osc.start(start);
          osc.stop(start + 0.06);
        }});
      }} else if (type === 'synthwave_chord') {{
        // 80s detuned minor 7th pad chord: A3(220), C4(261.63), E4(329.63), G4(392)
        const notes = [220.0, 261.63, 329.63, 392.0];
        notes.forEach(freq => {{
          const osc = ac.createOscillator();
          const gain = ac.createGain();
          osc.type = 'sawtooth';
          osc.frequency.setValueAtTime(freq + (Math.random() - 0.5) * 2, now);
          gain.gain.setValueAtTime(0.001, now);
          gain.gain.linearRampToValueAtTime(0.025, now + 0.04);
          gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
          osc.connect(gain);
          gain.connect(ac.destination);
          osc.start(now);
          osc.stop(now + 0.35);
        }});
      }} else if (type === 'tape_click') {{
        // Cassette mechanical click
        [0, 0.025].forEach(delay => {{
          const osc = ac.createOscillator();
          const gain = ac.createGain();
          osc.type = 'triangle';
          osc.frequency.setValueAtTime(1400, now + delay);
          osc.frequency.exponentialRampToValueAtTime(200, now + delay + 0.015);
          gain.gain.setValueAtTime(0.05, now + delay);
          gain.gain.exponentialRampToValueAtTime(0.001, now + delay + 0.015);
          osc.connect(gain);
          gain.connect(ac.destination);
          osc.start(now + delay);
          osc.stop(now + delay + 0.015);
        }});
      }} else if (type === 'relic_bell') {{
        // Resonant ancient cathedral chime: 216Hz + overtones
        const harmonics = [216, 432, 864, 1296];
        harmonics.forEach((freq, idx) => {{
          const osc = ac.createOscillator();
          const gain = ac.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, now);
          const amp = 0.05 / (idx + 1);
          gain.gain.setValueAtTime(amp, now);
          gain.gain.exponentialRampToValueAtTime(0.001, now + 0.8);
          osc.connect(gain);
          gain.connect(ac.destination);
          osc.start(now);
          osc.stop(now + 0.8);
        }});
      }} else if (type === 'runic_chime') {{
        // Shimmering crystal pulse
        const osc = ac.createOscillator();
        const gain = ac.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, now);
        osc.frequency.exponentialRampToValueAtTime(1760, now + 0.12);
        gain.gain.setValueAtTime(0.04, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
        osc.connect(gain);
        gain.connect(ac.destination);
        osc.start(now);
        osc.stop(now + 0.12);
      }} else if (type === 'crt') {{
        const osc = ac.createOscillator();
        const gain = ac.createGain();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(220, now);
        osc.frequency.linearRampToValueAtTime(1400, now + 0.06);
        osc.frequency.linearRampToValueAtTime(110, now + 0.12);
        gain.gain.setValueAtTime(0.035, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
        osc.connect(gain);
        gain.connect(ac.destination);
        osc.start(now);
        osc.stop(now + 0.12);
      }}
    }} catch (e) {{}}
  }}

  return {{ play, toggleMute, isMuted }};
}})();

/* ==========================================================================
   INITIALIZATION
   ========================================================================== */
window.addEventListener('DOMContentLoaded', () => {{
  initPreferences();
  calculateAggregateStats();
  renderDashboard();
  initKeyboardNavigation();
  initClock();
}});

function initPreferences() {{
  updateCrtDisplay();
  updateSfxDisplay();
  applyModelVisibility();
}}

function initClock() {{
  function updateTime() {{
    const el = document.getElementById('synthwave-clock');
    if (!el) return;
    const now = new Date();
    const pad = n => String(n).padStart(2, '0');
    el.textContent = `${{pad(now.getHours())}}:${{pad(now.getMinutes())}}:${{pad(now.getSeconds())}}`;
  }}
  updateTime();
  setInterval(updateTime, 1000);
}}

function calculateAggregateStats() {{
  const totalGames = GAMES_CATALOG.length;
  const totalUnlocked = GAMES_CATALOG.reduce((sum, g) => sum + (g.unlocked || 0), 0);
  const totalAch = GAMES_CATALOG.reduce((sum, g) => sum + (g.total || 0), 0);
  const aggregatePct = totalAch > 0 ? Math.round((totalUnlocked / totalAch) * 100) : 0;
  const totalXP = GAMES_CATALOG.reduce((sum, g) => sum + (g.xp || 0), 0);
  const maxXP = totalGames * 1000;

  const mGames = document.getElementById('m-games');
  const mUnlocked = document.getElementById('m-unlocked');
  const mPct = document.getElementById('m-pct');
  const mXp = document.getElementById('m-xp');
  const fleetPct = document.getElementById('matrix-fleet-pct');
  const fleetFill = document.getElementById('matrix-fleet-fill');

  if (mGames) mGames.textContent = totalGames;
  if (mUnlocked) mUnlocked.textContent = totalUnlocked;
  if (mPct) mPct.textContent = aggregatePct + '%';
  if (mXp) mXp.textContent = totalXP.toLocaleString() + ' / ' + maxXP.toLocaleString() + ' G';
  if (fleetPct) fleetPct.textContent = aggregatePct + '%';

  setTimeout(() => {{
    if (fleetFill) fleetFill.style.width = aggregatePct + '%';
  }}, 150);
}}

function getFilteredAndSortedGames() {{
  const q = (document.getElementById('dashboard-search')?.value || '').toLowerCase().trim();

  let list = GAMES_CATALOG.filter(g => {{
    let passGenre = true;
    if (activeGenreFilter !== 'ALL') {{
      passGenre = g.genres && g.genres.some(gen => gen.toLowerCase() === activeGenreFilter.toLowerCase());
    }}

    let passSearch = true;
    if (q) {{
      const matchTitle = (g.title || '').toLowerCase().includes(q);
      const matchAppid = (g.appid || '').toLowerCase().includes(q);
      const matchGenres = (g.genres || []).some(gen => gen.toLowerCase().includes(q));
      passSearch = matchTitle || matchAppid || matchGenres;
    }}

    return passGenre && passSearch;
  }});

  if (activeSortMode === 'pct') {{
    list.sort((a, b) => (b.pct || 0) - (a.pct || 0));
  }} else if (activeSortMode === 'unlocked') {{
    list.sort((a, b) => (b.unlocked || 0) - (a.unlocked || 0));
  }} else if (activeSortMode === 'title') {{
    list.sort((a, b) => a.title.localeCompare(b.title));
  }} else if (activeSortMode === 'total') {{
    list.sort((a, b) => (b.total || 0) - (a.total || 0));
  }}

  return list;
}}

function renderDashboard() {{
  const games = getFilteredAndSortedGames();

  renderModel1(games);
  renderModel2(games);
  renderModel3(games);
  renderModel4(games);
}}

/* ==========================================================================
   MODEL 1: CYBER COMMAND MATRIX
   ========================================================================== */
function renderModel1(games) {{
  const container = document.getElementById('matrix-cards-container');
  if (!container) return;

  if (!games.length) {{
    container.innerHTML = `
      <div class="empty-state" style="grid-column: 1 / -1;">
        <div class="empty-title">NO GAME MODULES MATCH FILTER</div>
        <div class="empty-sub">Adjust query parameters or clear genre filter.</div>
      </div>`;
    return;
  }}

  container.innerHTML = games.map(g => {{
    const coverSrc = g.cover_b64 || g.cover_rel || '';
    const genresHtml = (g.genres || ['Game']).slice(0, 3).map(gen =>
      `<span class="genre-badge">${{escHtml(gen)}}</span>`
    ).join('');

    return `
      <a class="matrix-card" href="${{g.href}}" onmouseenter="RetroAudio.play('hover')" onclick="RetroAudio.play('click')">
        <div class="matrix-thumb-box">
          <img class="matrix-thumb-img" src="${{coverSrc}}" alt="${{escHtml(g.title)}}" loading="lazy" onerror="this.style.display='none';"/>
        </div>
        <div class="matrix-content">
          <div>
            <div class="matrix-card-title">${{escHtml(g.title)}}</div>
            <div class="matrix-genres" style="margin-top: 4px;">${{genresHtml}}</div>
          </div>
          <div class="matrix-progress-area">
            <div class="matrix-stats-row">
              <span class="matrix-ratio">${{g.unlocked}} / ${{g.total}} HONORS</span>
              <span class="matrix-xp-badge">+${{g.xp}} XP (${{g.pct}}%)</span>
            </div>
            <div class="matrix-bar-track">
              <div class="matrix-bar-fill" style="width: ${{g.pct}}%;"></div>
            </div>
          </div>
          <div class="matrix-card-footer">
            <span class="matrix-appid">APPID: ${{escHtml(g.appid)}}</span>
            <span class="matrix-access-btn">[ACCESS TERMINAL &gt;]</span>
          </div>
        </div>
      </a>`;
  }}).join('');
}}

/* ==========================================================================
   MODEL 2: RETRO ARCADE HOLO-DECK
   ========================================================================== */
let currentHolodeckGames = [];

function renderModel2(games) {{
  currentHolodeckGames = games;
  const vaultContainer = document.getElementById('vault-cartridges-container');
  if (!vaultContainer) return;

  if (!games.length) {{
    vaultContainer.innerHTML = `
      <div class="empty-state">
        <div class="empty-title">NO CARTRIDGES FOUND</div>
        <div class="empty-sub">No game cartridges match telemetry filters.</div>
      </div>`;
    updateHeroStage(null);
    return;
  }}

  if (activeHeroGameIndex >= games.length) {{
    activeHeroGameIndex = 0;
  }}

  vaultContainer.innerHTML = games.map((g, idx) => {{
    const isActive = idx === activeHeroGameIndex;
    const coverSrc = g.cover_b64 || g.cover_rel || '';
    const activeBadge = isActive ? '<span class="cartridge-tag">&gt;&gt; [ACTIVE]</span>' : '';

    return `
      <div class="cartridge-item ${{isActive ? 'active' : ''}}" data-index="${{idx}}" onmouseenter="RetroAudio.play('hover')" onclick="selectCartridge(${{idx}})">
        <img class="cartridge-thumb" src="${{coverSrc}}" alt="${{escHtml(g.title)}}" loading="lazy" onerror="this.style.display='none';"/>
        <div class="cartridge-info">
          <div class="cartridge-title">${{escHtml(g.title)}}</div>
          <div class="cartridge-genres">${{escHtml((g.genres || []).join(', '))}}</div>
        </div>
        <div class="cartridge-meta">
          <span class="cartridge-pct">${{g.pct}}%</span>
          ${{activeBadge}}
        </div>
      </div>`;
  }}).join('');

  updateHeroStage(games[activeHeroGameIndex]);
}}

function selectCartridge(index) {{
  if (!currentHolodeckGames || !currentHolodeckGames[index]) return;
  activeHeroGameIndex = index;
  RetroAudio.play('select_cartridge');

  const items = document.querySelectorAll('.cartridge-item');
  items.forEach((item, idx) => {{
    const isAct = idx === index;
    item.classList.toggle('active', isAct);
    const meta = item.querySelector('.cartridge-meta');
    if (meta) {{
      const existingTag = meta.querySelector('.cartridge-tag');
      if (isAct && !existingTag) {{
        meta.insertAdjacentHTML('beforeend', '<span class="cartridge-tag">&gt;&gt; [ACTIVE]</span>');
      }} else if (!isAct && existingTag) {{
        existingTag.remove();
      }}
    }}
  }});

  updateHeroStage(currentHolodeckGames[index]);
}}

function updateHeroStage(game) {{
  if (!game) return;

  const coverSrc = game.cover_b64 || game.cover_rel || '';
  const heroAmbient = document.getElementById('hero-ambient');
  const heroCover = document.getElementById('hero-cover-img');
  const heroTitle = document.getElementById('hero-title');
  const heroGenres = document.getElementById('hero-genres');
  const heroHonors = document.getElementById('hero-honors');
  const heroXp = document.getElementById('hero-xp');
  const heroAppid = document.getElementById('hero-appid');
  const heroLaunchBtn = document.getElementById('hero-launch-btn');
  const gaugePct = document.getElementById('hero-gauge-pct');
  const gaugeCircle = document.getElementById('hero-gauge-circle');

  if (heroAmbient) heroAmbient.style.backgroundImage = `url("${{coverSrc}}")`;
  if (heroCover) heroCover.src = coverSrc;
  if (heroTitle) heroTitle.textContent = game.title;
  if (heroHonors) heroHonors.textContent = `${{game.unlocked}} / ${{game.total}}`;
  if (heroXp) heroXp.textContent = `${{game.xp}} / 1000 G`;
  if (heroAppid) heroAppid.textContent = `APPID: ${{game.appid}}`;
  if (heroLaunchBtn) {{
    heroLaunchBtn.href = game.href;
    heroLaunchBtn.textContent = `[ENTER ${{game.title.toUpperCase()}} TERMINAL &gt;]`;
  }}

  if (heroGenres) {{
    heroGenres.innerHTML = (game.genres || ['Game']).map(gen =>
      `<span class="genre-badge">${{escHtml(gen)}}</span>`
    ).join('');
  }}

  const pct = game.pct || 0;
  if (gaugePct) gaugePct.textContent = `${{pct}}%`;
  if (gaugeCircle) {{
    const circumference = 2 * Math.PI * 45; // 282.74
    const offset = circumference - (circumference * pct / 100);
    gaugeCircle.style.strokeDasharray = `${{circumference}}`;
    gaugeCircle.style.strokeDashoffset = `${{offset}}`;
  }}
}}

/* ==========================================================================
   MODEL 3: NEON SYNTHWAVE / OUTRUN 3D HORIZON
   ========================================================================== */
function renderModel3(games) {{
  const container = document.getElementById('synthwave-rack-container');
  if (!container) return;

  if (!games.length) {{
    container.innerHTML = `
      <div class="empty-state" style="grid-column: 1 / -1;">
        <div class="empty-title">NO CASSETTE TAPES IN RACK</div>
        <div class="empty-sub">Adjust search filter to load vintage analog tapes.</div>
      </div>`;
    return;
  }}

  container.innerHTML = games.map((g, idx) => {{
    const coverSrc = g.cover_b64 || g.cover_rel || '';
    const trackNum = String(idx + 1).padStart(2, '0');

    // 8-bar LED Equalizer based on achievement completion
    const barsCount = 8;
    const filledBars = Math.max(1, Math.round((g.pct / 100) * barsCount));
    let eqBarsHtml = '';
    for (let b = 1; b <= barsCount; b++) {{
      const height = b <= filledBars ? (b / barsCount) * 18 + 2 : 2;
      const opacity = b <= filledBars ? 1 : 0.25;
      const delay = (b * 0.1).toFixed(2);
      eqBarsHtml += `<span class="eq-bar" style="height:${{height}}px; opacity:${{opacity}}; animation-delay:${{delay}}s;"></span>`;
    }}

    return `
      <a class="cassette-card" href="${{g.href}}" onmouseenter="RetroAudio.play('tape_click')" onclick="RetroAudio.play('synthwave_chord')">
        <div class="cassette-top-band">
          <span>TDK // TYPE II HIGH POSITION</span>
          <span>SIDE A // TRACK ${{trackNum}}</span>
        </div>
        <div class="cassette-body-row">
          <div class="cassette-cover-insert">
            <img src="${{coverSrc}}" alt="${{escHtml(g.title)}}" loading="lazy" onerror="this.style.display='none';"/>
          </div>
          <div class="cassette-info-col">
            <div class="cassette-title">${{escHtml(g.title)}}</div>
            <div class="cassette-tape-spools">
              <span class="tape-spool"></span>
              <span class="tape-window-label">${{g.unlocked}}/${{g.total}} HONORS</span>
              <span class="tape-spool"></span>
            </div>
            <div class="cassette-eq-bars">
              ${{eqBarsHtml}}
            </div>
          </div>
        </div>
        <div class="cassette-footer">
          <span class="cassette-timecode">${{g.pct}}% COMPLETE // +${{g.xp}} XP</span>
          <span class="cassette-play-cta">[INSERT CASSETTE &gt;]</span>
        </div>
      </a>`;
  }}).join('');
}}

/* ==========================================================================
   MODEL 4: OBSIDIAN RUNIC CODEX / RELIC FORGE
   ========================================================================== */
let currentCodexGames = [];

function renderModel4(games) {{
  currentCodexGames = games;
  const tabletsContainer = document.getElementById('codex-tablets-container');
  if (!tabletsContainer) return;

  if (!games.length) {{
    tabletsContainer.innerHTML = `
      <div class="empty-state">
        <div class="empty-title">NO CODICES DISCOVERED</div>
        <div class="empty-sub">No consecrated relics match rune filter.</div>
      </div>`;
    updateGrimoireStage(null);
    return;
  }}

  if (activeCodexGameIndex >= games.length) {{
    activeCodexGameIndex = 0;
  }}

  tabletsContainer.innerHTML = games.map((g, idx) => {{
    const isActive = idx === activeCodexGameIndex;
    const coverSrc = g.cover_b64 || g.cover_rel || '';

    let sealBadge = '';
    if (g.pct >= 100) {{
      sealBadge = '<span class="rune-seal-badge ascended">[SEAL: ASCENDED]</span>';
    }} else if (g.pct > 0) {{
      sealBadge = `<span class="rune-seal-badge awakened">[SEAL: AWAKENED ${{g.pct}}%]</span>`;
    }} else {{
      sealBadge = '<span class="rune-seal-badge dormant">[SEAL: DORMANT]</span>';
    }}

    return `
      <div class="stone-tablet-item ${{isActive ? 'active' : ''}}" data-index="${{idx}}" onmouseenter="RetroAudio.play('hover')" onclick="selectCodexTablet(${{idx}})">
        <img class="tablet-thumb" src="${{coverSrc}}" alt="${{escHtml(g.title)}}" loading="lazy" onerror="this.style.display='none';"/>
        <div class="tablet-info">
          <div class="tablet-title">${{escHtml(g.title)}}</div>
          <div class="tablet-trench-bar">
            <div class="tablet-trench-fill" style="width: ${{g.pct}}%;"></div>
          </div>
        </div>
        <div>${{sealBadge}}</div>
      </div>`;
  }}).join('');

  updateGrimoireStage(games[activeCodexGameIndex]);
}}

function selectCodexTablet(index) {{
  if (!currentCodexGames || !currentCodexGames[index]) return;
  activeCodexGameIndex = index;
  RetroAudio.play('runic_chime');

  const items = document.querySelectorAll('.stone-tablet-item');
  items.forEach((item, idx) => {{
    item.classList.toggle('active', idx === index);
  }});

  updateGrimoireStage(currentCodexGames[index]);
}}

function updateGrimoireStage(game) {{
  if (!game) return;

  const coverSrc = game.cover_b64 || game.cover_rel || '';
  const gCover = document.getElementById('grimoire-cover-img');
  const gTitle = document.getElementById('grimoire-title');
  const gGenres = document.getElementById('grimoire-genres');
  const gSeals = document.getElementById('grimoire-seals');
  const gXp = document.getElementById('grimoire-xp');
  const gAppid = document.getElementById('grimoire-appid');
  const gEra = document.getElementById('grimoire-era');
  const gLaunchBtn = document.getElementById('grimoire-launch-btn');
  const astrolabePct = document.getElementById('astrolabe-pct');
  const astrolabeProgress = document.getElementById('astrolabe-progress');

  if (gCover) gCover.src = coverSrc;
  if (gTitle) gTitle.textContent = game.title;
  if (gSeals) gSeals.textContent = `${{game.unlocked}} / ${{game.total}}`;
  if (gXp) gXp.textContent = `${{game.xp}} / 1000 G`;
  if (gAppid) gAppid.textContent = `APPID: ${{game.appid}}`;
  if (gEra) gEra.textContent = game.release_date || 'ANCIENT CODEX';

  if (gLaunchBtn) {{
    gLaunchBtn.href = game.href;
    gLaunchBtn.textContent = `[COMMUNE WITH ${{game.title.toUpperCase()}} &gt;]`;
  }}

  if (gGenres) {{
    gGenres.innerHTML = (game.genres || ['Relic']).map(gen =>
      `<span class="genre-badge" style="border-color:var(--codex-gold); color:var(--codex-gold); background:rgba(245,158,11,0.1);">${{escHtml(gen)}}</span>`
    ).join('');
  }}

  // Animate Astrolabe Circular SVG Gauge
  const pct = game.pct || 0;
  if (astrolabePct) astrolabePct.textContent = `${{pct}}%`;
  if (astrolabeProgress) {{
    const circumference = 2 * Math.PI * 40; // 251.32
    const offset = circumference - (circumference * pct / 100);
    astrolabeProgress.style.strokeDasharray = `${{circumference}}`;
    astrolabeProgress.style.strokeDashoffset = `${{offset}}`;
  }}
}}

/* ==========================================================================
   KEYBOARD NAVIGATION (MODELS 2 & 4)
   ========================================================================== */
function initKeyboardNavigation() {{
  window.addEventListener('keydown', (e) => {{
    if (['ArrowDown', 'ArrowUp'].includes(e.key)) {{
      if (activeModel === 'holodeck') {{
        e.preventDefault();
        if (!currentHolodeckGames || currentHolodeckGames.length === 0) return;
        if (e.key === 'ArrowDown') {{
          const next = (activeHeroGameIndex + 1) % currentHolodeckGames.length;
          selectCartridge(next);
        }} else if (e.key === 'ArrowUp') {{
          const prev = (activeHeroGameIndex - 1 + currentHolodeckGames.length) % currentHolodeckGames.length;
          selectCartridge(prev);
        }}
      }} else if (activeModel === 'codex') {{
        e.preventDefault();
        if (!currentCodexGames || currentCodexGames.length === 0) return;
        if (e.key === 'ArrowDown') {{
          const next = (activeCodexGameIndex + 1) % currentCodexGames.length;
          selectCodexTablet(next);
        }} else if (e.key === 'ArrowUp') {{
          const prev = (activeCodexGameIndex - 1 + currentCodexGames.length) % currentCodexGames.length;
          selectCodexTablet(prev);
        }}
      }}
    }}
  }});
}}

/* ==========================================================================
   4-WAY MODEL SWITCHER & UI CONTROLS
   ========================================================================== */
function switchModel(model) {{
  if (activeModel === model) return;
  activeModel = model;
  localStorage.setItem('locachievs_dashboard_layout', model);

  if (model === 'synthwave') {{
    RetroAudio.play('synthwave_chord');
  }} else if (model === 'codex') {{
    RetroAudio.play('relic_bell');
  }} else {{
    RetroAudio.play('switch_model');
  }}

  applyModelVisibility();
}}

function applyModelVisibility() {{
  const models = {{
    matrix: document.getElementById('model-command-matrix'),
    holodeck: document.getElementById('model-arcade-holodeck'),
    synthwave: document.getElementById('model-synthwave-horizon'),
    codex: document.getElementById('model-obsidian-codex')
  }};

  const buttons = {{
    matrix: document.getElementById('btn-model-matrix'),
    holodeck: document.getElementById('btn-model-holodeck'),
    synthwave: document.getElementById('btn-model-synthwave'),
    codex: document.getElementById('btn-model-codex')
  }};

  Object.keys(models).forEach(key => {{
    const el = models[key];
    const btn = buttons[key];
    const isTarget = key === activeModel;

    if (el) el.style.display = isTarget ? 'block' : 'none';
    if (btn) btn.classList.toggle('active', isTarget);
  }});

  // Align active game when switching to Holodeck or Codex
  if (activeModel === 'holodeck' && currentHolodeckGames.length > 0) {{
    updateHeroStage(currentHolodeckGames[activeHeroGameIndex]);
  }} else if (activeModel === 'codex' && currentCodexGames.length > 0) {{
    updateGrimoireStage(currentCodexGames[activeCodexGameIndex]);
  }}
}}

function setGenreFilter(genre, btn) {{
  activeGenreFilter = genre;
  document.querySelectorAll('.genre-chip').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  RetroAudio.play('click');
  renderDashboard();
}}

function setSortMode(mode, btn) {{
  activeSortMode = mode;
  document.querySelectorAll('.sort-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  RetroAudio.play('click');
  renderDashboard();
}}

function onSearchInput() {{
  const val = (document.getElementById('dashboard-search')?.value || '').trim();
  const clearBtn = document.getElementById('search-clear-btn');
  if (clearBtn) clearBtn.style.display = val ? 'block' : 'none';
  renderDashboard();
}}

function clearSearch() {{
  const input = document.getElementById('dashboard-search');
  if (input) input.value = '';
  const clearBtn = document.getElementById('search-clear-btn');
  if (clearBtn) clearBtn.style.display = 'none';
  RetroAudio.play('click');
  renderDashboard();
}}

function toggleSfx() {{
  const active = RetroAudio.toggleMute();
  updateSfxDisplay();
  if (active) RetroAudio.play('toggle');
}}

function updateSfxDisplay() {{
  const btn = document.getElementById('btn-sfx');
  const active = !RetroAudio.isMuted();
  if (btn) {{
    btn.textContent = active ? '[SFX: ON]' : '[SFX: OFF]';
    btn.classList.toggle('active', active);
  }}
}}

function toggleCrt() {{
  crtEnabled = !crtEnabled;
  localStorage.setItem('locachievs_crt_enabled', crtEnabled ? 'true' : 'false');
  updateCrtDisplay();
  RetroAudio.play('crt');
}}

function updateCrtDisplay() {{
  const overlay = document.getElementById('crt-overlay');
  const btn = document.getElementById('btn-crt');
  if (overlay) overlay.style.display = crtEnabled ? 'block' : 'none';
  if (btn) {{
    btn.textContent = crtEnabled ? '[CRT: ON]' : '[CRT: OFF]';
    btn.classList.toggle('active', crtEnabled);
  }}
}}

function escHtml(s) {{
  if (s === null || s === undefined) return '';
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}}
</script>
</body>
</html>'''

out_file = BASE_DIR / 'index_new.html'
with open(out_file, 'w', encoding='utf-8') as f:
    f.write(html_template)

print(f'Successfully generated 4-Model index_new.html ({out_file.stat().st_size} bytes)')
