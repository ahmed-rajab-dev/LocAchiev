# LocAchievs Desktop (PySide6)

A native desktop front end for the LocAchievs local achievement store. It reads
`games.json` and `LocAchiev_Data/Achievements/<AppID>/` directly, so it works
without a running Steam client.

## Running

```bash
pip install -r requirements.txt
python main.py
```

On Windows you can double-click `run_desktop.bat`; on Linux/macOS use
`./run_desktop.sh`.

## Pages

| Page | Contents |
| --- | --- |
| Overview | Library counters, overall completion donut, recent progress bars, quick actions |
| Library | Two-column game cards with search, status filter, and six sort orders |
| Game detail | Per-game counters, completion bar, filterable achievement list with icons |
| Statistics | Completion bar chart and a sortable library table |
| Settings | Theme picker, layout direction, live design-token table, data paths |

## Themes

Four themes are bundled. Arctic is the base theme taken from the unified dark
Arctic UI guide (`unified_ui_dark_arctic.html`); the other three come from the
three-directions lab (`ui_lab_three_directions.html`).

| Key | Name | Mood | Background | Accent | Radius |
| --- | --- | --- | --- | --- | --- |
| `arctic` | Arctic | Editorial / matte / high contrast | `#131921` | `#D48E6A` | 3 px |
| `zaytoun` | Zaytoun | Geometric / technical / sharp | `#0E1410` | `#C8E06A` | 0 px |
| `sahara` | Sahara | Editorial / warm / daylight | `#EDE4D2` | `#1F4E9C` | 10 px |
| `nocturne` | Nocturne | Night / glowing / soft | `#100D15` | `#FFAA7A` | 12 px |

Switch themes from the header segmented control, from the cards on the Settings
page, or with `Ctrl+T` to cycle through them in order. The choice is stored in
`LocAchiev_Data/ui_settings.json` together with the layout direction and the
last visited page.

### Token model

Every theme is one frozen `Theme` dataclass (`desktop_app/themes.py`) holding the
same token names: backgrounds, surfaces, borders, ink/muted text, accent pairs,
semantic colors (success/warning/danger/info) with soft variants, input and code
backgrounds, radii, display/sans/mono font stacks, and a `mood`/`description`
pair shown in the theme picker. `build_qss()` turns a theme into one Qt Style
Sheet, and widgets opt into looks through dynamic properties:

- buttons: `variant="primary" | "soft" | "ghost" | "danger" | "nav" | "theme" | "pill"`
- labels: `role="h1" | "h2" | "h3" | "title" | "body" | "muted" | "small" | "mono" | ...`
- containers: `card="true"`, `panel="true"`, `code="true"`, `rule="true"`

Tokens that a guide does not define (for example hover colors for the lab
themes) are derived from the nearest equivalent and marked as derived in the
source comments. `export_css_tokens()` and `export_token_table()` expose the
active theme for reuse outside the app; the header button copies the CSS custom
properties to the clipboard.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+K` | Focus the header search |
| `Ctrl+1..4` | Jump to Overview / Library / Statistics / Settings |
| `Ctrl+T` | Cycle to the next theme |

## Data reading rules

- `games.json` provides names, AppIDs, statuses, genres, and release dates.
- `LocAchiev_Data/Achievements/<AppID>/metadata.json` provides unlocked/total counts.
- `progress.json` decides which achievements are unlocked; `icons/` supplies art.
- `playtime.txt` is read as a duration in seconds and shows `None` when empty.

The store is only read; the desktop app never writes achievement data. The
rebuild action runs the existing `build.py` after a confirmation prompt.

## Tests

The suite is display-free and safe to run in CI:

```bash
python tests/test_desktop_themes.py   # theme tokens, QSS coverage, settings I/O
python tests/test_desktop_data.py     # library and achievement loading
QT_QPA_PLATFORM=offscreen python tests/test_desktop_ui.py   # real widgets, 4 themes
```

`tests/test_desktop_ui.py` also renders `4 themes x 5 pages` screenshots into
`/tmp/locachiev_shots` (override with `LOCACHIEV_SHOTS=<dir>`).
