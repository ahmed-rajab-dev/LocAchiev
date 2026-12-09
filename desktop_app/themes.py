"""Theme system for the LocAchievs desktop application.

Four themes are provided:

* ``arctic``   -- the base theme from the unified dark Arctic UI guide
  (``unified_ui_dark_arctic.html``). High-contrast dry matte editorial
  palette: slate surfaces with a warm peach accent.
* ``zaytoun``  -- dark technical blueprint from the three-directions lab
  (``ui_lab_three_directions.html``). Sharp corners, dotted grid, lime
  accent on deep green.
* ``sahara``   -- warm sand daylight with a Moroccan arch and deep cobalt.
* ``nocturne`` -- luminous glass night: apricot glow, calm mint, faint
  violet behind translucent surfaces.

Every theme exposes the same token set so a single Qt Style Sheet (QSS)
builder can render the whole application for any theme. All token values
below are copied verbatim from the two HTML guides; fields that a guide
does not define are derived from its closest equivalent token and marked
as such in comments.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields
from pathlib import Path

# ---------------------------------------------------------------------------
# Token model
# ---------------------------------------------------------------------------

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


@dataclass(frozen=True)
class Theme:
    """A complete, self-contained design-token set for one theme."""

    key: str
    name: str
    latin: str
    letter: str
    mood: str
    description: str
    dark: bool

    # Surfaces and lines.
    bg: str
    surface: str
    surface_subtle: str
    code_bg: str
    border: str
    border_strong: str
    input_bg: str
    head_bg: str

    # Text.
    ink: str
    muted: str

    # Accent.
    accent: str
    accent_hover: str
    accent_soft: str
    accent_ink: str
    accent2: str

    # Semantic status colors.
    success: str
    success_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str
    info: str
    info_soft: str

    # Shape and type.
    radius: int
    radius_lg: int
    font_sans: str
    font_display: str
    font_mono: str

    def validate(self) -> list[str]:
        """Return a list of problems (empty when the theme is valid)."""
        problems: list[str] = []
        hex_fields = [
            "bg", "surface", "surface_subtle", "code_bg", "border",
            "border_strong", "input_bg", "ink", "muted", "accent",
            "accent_hover", "accent_ink", "accent2", "success", "warning",
            "danger", "info",
        ]
        for name in hex_fields:
            value = getattr(self, name)
            if not _HEX_RE.match(value or ""):
                problems.append(f"{self.key}.{name} is not a #RRGGBB color: {value!r}")
        for name in ("accent_soft", "success_soft", "warning_soft",
                     "danger_soft", "info_soft"):
            value = getattr(self, name)
            if not value or "(" not in value:
                problems.append(f"{self.key}.{name} should be an rgba() color: {value!r}")
        head_bg = self.head_bg or ""
        if not (_HEX_RE.match(head_bg) or "(" in head_bg):
            problems.append(f"{self.key}.head_bg should be a color: {head_bg!r}")
        if self.radius < 0 or self.radius_lg < self.radius:
            problems.append(f"{self.key} has invalid radii: {self.radius}/{self.radius_lg}")
        return problems


# ---------------------------------------------------------------------------
# Theme definitions (values copied from the HTML guides)
# ---------------------------------------------------------------------------

ARCTIC = Theme(
    key="arctic",
    name="Arctic",
    latin="ARCTIC / 00",
    letter="A",
    mood="Editorial / Matte / High-contrast",
    description=(
        "Base theme from the unified dark Arctic guide: high-contrast dry "
        "matte editorial palette with calm slate surfaces and a warm peach accent."
    ),
    dark=True,
    # .ui-theme-arctic tokens (unified_ui_dark_arctic.html).
    bg="#131921",
    surface="#1B232E",
    surface_subtle="#161D26",
    code_bg="#10151C",
    border="#2D3A4A",
    border_strong="#3D4E63",
    input_bg="#131921",  # .u-input uses var(--bg).
    head_bg="#1B232E",   # derived: header uses the surface color.
    ink="#F0ECE4",
    muted="#B7C1CC",
    accent="#D48E6A",
    accent_hover="#DF9E7D",
    accent_soft="rgba(212, 142, 106, 0.14)",
    accent_ink="#11161D",
    accent2="#DF9E7D",   # derived: the guide defines no second accent.
    success="#79B48B",
    success_soft="rgba(121, 180, 139, 0.14)",
    warning="#D4AE6A",
    warning_soft="rgba(212, 174, 106, 0.14)",
    danger="#D97B7B",
    danger_soft="rgba(217, 123, 123, 0.14)",
    info="#7DA7CC",
    info_soft="rgba(125, 167, 204, 0.14)",
    radius=3,            # buttons and inputs in the guide use 3px.
    radius_lg=4,         # cards in the guide use 4px.
    font_sans="'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif",
    font_display="'Amiri', Georgia, serif",
    font_mono="'JetBrains Mono', ui-monospace, Menlo, monospace",
)

ZAYTOUN = Theme(
    key="zaytoun",
    name="Zaytoun",
    latin="ZAYTOUN / 01",
    letter="Z",
    mood="Geometric / Technical / Sharp",
    description=(
        "Dark technical blueprint: sharp corners, a dotted grid, and a lime "
        "accent cutting through deep green. For tools that want a calm, "
        "confident presence."
    ),
    dark=True,
    # body[data-theme="zaytoun"] tokens (ui_lab_three_directions.html).
    bg="#0E1410",
    surface="#151E17",
    surface_subtle="#101812",
    code_bg="#0B110D",   # derived: the guide uses --input-bg for code areas.
    border="#2A3A2F",
    border_strong="#425946",
    input_bg="#0B110D",
    head_bg="rgba(14, 20, 16, 0.9)",
    ink="#ECF1E7",
    muted="#A9B8A9",
    accent="#C8E06A",
    accent_hover="#C8E06A",  # derived: the guide defines no hover token.
    accent_soft="rgba(200, 224, 106, 0.12)",
    accent_ink="#10160B",
    accent2="#E39C6B",
    success="#7FCB9B",
    success_soft="rgba(127, 203, 155, 0.12)",
    warning="#E3C46B",
    warning_soft="rgba(227, 196, 107, 0.12)",
    danger="#E58A7C",
    danger_soft="rgba(229, 138, 124, 0.12)",
    info="#8FC3DE",
    info_soft="rgba(143, 195, 222, 0.12)",
    radius=0,
    radius_lg=0,
    font_sans="'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif",
    font_display="'Noto Kufi Arabic', 'IBM Plex Sans Arabic', sans-serif",
    font_mono="'JetBrains Mono', ui-monospace, Menlo, monospace",
)

SAHARA = Theme(
    key="sahara",
    name="Sahara",
    latin="SAHARA / 02",
    letter="S",
    mood="Editorial / Warm / Calm",
    description=(
        "Warm sand daylight with a Moroccan arch and deep cobalt: arched "
        "tops, faint eight-point stars, and a light gold touch. For content "
        "and cultural identity."
    ),
    dark=False,
    # body[data-theme="sahara"] tokens (ui_lab_three_directions.html).
    bg="#EDE4D2",
    surface="#F8F2E6",
    surface_subtle="#E6DAC6",
    code_bg="#FFFDF8",   # derived: the guide uses --input-bg for code areas.
    border="#D2C3A9",
    border_strong="#B9A785",
    input_bg="#FFFDF8",
    head_bg="rgba(237, 228, 210, 0.9)",
    ink="#1C1710",
    muted="#6B5C48",
    accent="#1F4E9C",
    accent_hover="#1F4E9C",  # derived: the guide defines no hover token.
    accent_soft="rgba(31, 78, 156, 0.09)",
    accent_ink="#FFFFFF",
    accent2="#B4552D",
    success="#3E7A4E",
    success_soft="rgba(62, 122, 78, 0.11)",
    warning="#9A6414",
    warning_soft="rgba(154, 100, 20, 0.12)",
    danger="#A33B31",
    danger_soft="rgba(163, 59, 49, 0.1)",
    info="#326B8A",
    info_soft="rgba(50, 107, 138, 0.1)",
    radius=10,
    radius_lg=18,
    font_sans="'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif",
    font_display="'Amiri', Georgia, serif",
    font_mono="'JetBrains Mono', ui-monospace, Menlo, monospace",
)

NOCTURNE = Theme(
    key="nocturne",
    name="Nocturne",
    latin="NOCTURNE / 03",
    letter="N",
    mood="Night / Glowing / Modern",
    description=(
        "Luminous glass night: apricot glow, calm mint, and faint violet "
        "behind translucent surfaces. For creative products and late-night "
        "sessions that want visual warmth."
    ),
    dark=True,
    # body[data-theme="nocturne"] tokens (ui_lab_three_directions.html).
    bg="#100D15",
    surface="#18131F",
    surface_subtle="#130F19",
    code_bg="#0C0911",   # derived: the guide uses --input-bg for code areas.
    border="#2C2438",
    border_strong="#4A3C5E",
    input_bg="#0C0911",
    head_bg="rgba(16, 13, 21, 0.78)",
    ink="#F3EEE9",
    muted="#B3A7B8",
    accent="#FFAA7A",
    accent_hover="#FFAA7A",  # derived: the guide defines no hover token.
    accent_soft="rgba(255, 170, 122, 0.13)",
    accent_ink="#1A120C",
    accent2="#8FE3C0",
    success="#8FE3C0",
    success_soft="rgba(143, 227, 192, 0.12)",
    warning="#FFCF80",
    warning_soft="rgba(255, 207, 128, 0.12)",
    danger="#FF8F9A",
    danger_soft="rgba(255, 143, 154, 0.12)",
    info="#9FB8FF",
    info_soft="rgba(159, 184, 255, 0.12)",
    radius=12,
    radius_lg=20,
    font_sans="'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif",
    font_display="'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif",
    font_mono="'JetBrains Mono', ui-monospace, Menlo, monospace",
)

THEMES: dict[str, Theme] = {
    theme.key: theme for theme in (ARCTIC, ZAYTOUN, SAHARA, NOCTURNE)
}
THEME_ORDER: list[str] = ["arctic", "zaytoun", "sahara", "nocturne"]
DEFAULT_THEME_KEY = "arctic"


def get_theme(key: str | None) -> Theme:
    """Return the theme for ``key``, falling back to the default theme."""
    if key and key in THEMES:
        return THEMES[key]
    return THEMES[DEFAULT_THEME_KEY]


# ---------------------------------------------------------------------------
# QSS generation
# ---------------------------------------------------------------------------

def build_qss(theme: Theme) -> str:
    """Build the complete Qt Style Sheet for ``theme``.

    Widget variants are selected with dynamic properties, for example
    ``QPushButton[variant="primary"]``. Role-based label styling uses
    ``QLabel[role="h1"]`` and similar selectors.
    """
    r = theme.radius
    rl = theme.radius_lg
    return f"""
/* LocAchievs desktop -- {theme.name} ({theme.latin}) */
QMainWindow, QDialog {{
    background-color: {theme.bg};
    color: {theme.ink};
    font-family: {theme.font_sans};
    font-size: 13px;
}}
QWidget {{
    color: {theme.ink};
    font-family: {theme.font_sans};
    font-size: 13px;
    selection-background-color: {theme.accent_soft};
    selection-color: {theme.ink};
    outline: none;
}}
QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget,
QScrollArea > QWidget, QWidget#pageSurface {{
    background-color: transparent;
}}
QSplitter, QSplitter > QWidget {{ background-color: transparent; }}
QFrame[card="true"] {{
    background-color: {theme.surface};
    border: 1px solid {theme.border};
    border-radius: {rl}px;
}}
QFrame[panel="true"] {{
    background-color: {theme.surface_subtle};
    border: 1px solid {theme.border};
    border-radius: {r}px;
}}
QFrame[code="true"] {{
    background-color: {theme.code_bg};
    border: 1px solid {theme.border};
    border-radius: {r}px;
}}
QFrame[rule="true"] {{
    background-color: {theme.border};
    max-height: 1px;
    border: none;
}}

/* ---- Labels by role ---- */
QLabel[role="h1"] {{
    font-family: {theme.font_display};
    font-size: 26px;
    font-weight: 700;
    color: {theme.ink};
}}
QLabel[role="h2"] {{
    font-family: {theme.font_display};
    font-size: 20px;
    font-weight: 700;
    color: {theme.ink};
}}
QLabel[role="h3"] {{
    font-family: {theme.font_display};
    font-size: 16px;
    font-weight: 700;
    color: {theme.ink};
}}
QLabel[role="title"] {{ font-size: 14px; font-weight: 600; color: {theme.ink}; }}
QLabel[role="body"] {{ font-size: 13px; color: {theme.ink}; }}
QLabel[role="muted"] {{ font-size: 12px; color: {theme.muted}; }}
QLabel[role="small"] {{ font-size: 11px; color: {theme.muted}; }}
QLabel[role="mono"] {{
    font-family: {theme.font_mono};
    font-size: 11px;
    color: {theme.muted};
}}
QLabel[role="mono-accent"] {{
    font-family: {theme.font_mono};
    font-size: 11px;
    color: {theme.accent};
}}
QLabel[role="accent"] {{ font-size: 12px; font-weight: 600; color: {theme.accent}; }}
QLabel[role="stat-value"] {{
    font-family: {theme.font_mono};
    font-size: 26px;
    font-weight: 600;
    color: {theme.ink};
}}
QLabel[role="stat-label"] {{ font-size: 11px; color: {theme.muted}; }}
QLabel[role="success"] {{ color: {theme.success}; font-size: 12px; }}
QLabel[role="warning"] {{ color: {theme.warning}; font-size: 12px; }}
QLabel[role="danger"] {{ color: {theme.danger}; font-size: 12px; }}
QLabel[role="info"] {{ color: {theme.info}; font-size: 12px; }}

/* ---- Buttons ---- */
QPushButton {{
    background-color: transparent;
    border: 1px solid {theme.border};
    border-radius: {r}px;
    color: {theme.ink};
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton:hover:!disabled {{
    border-color: {theme.border_strong};
    background-color: {theme.surface_subtle};
}}
QPushButton:pressed:!disabled {{ background-color: {theme.code_bg}; }}
QPushButton:disabled {{ color: {theme.muted}; border-color: {theme.border}; opacity: 0.5; }}
QPushButton[variant="primary"] {{
    background-color: {theme.accent};
    border-color: {theme.accent};
    color: {theme.accent_ink};
    font-weight: 600;
}}
QPushButton[variant="primary"]:hover:!disabled {{
    background-color: {theme.accent_hover};
    border-color: {theme.accent_hover};
}}
QPushButton[variant="soft"] {{
    background-color: {theme.accent_soft};
    border-color: transparent;
    color: {theme.accent};
    font-weight: 600;
}}
QPushButton[variant="soft"]:hover:!disabled {{ border-color: {theme.accent}; }}
QPushButton[variant="ghost"] {{
    border-color: transparent;
    color: {theme.muted};
}}
QPushButton[variant="ghost"]:hover:!disabled {{
    color: {theme.ink};
    background-color: {theme.surface_subtle};
    border-color: transparent;
}}
QPushButton[variant="danger"] {{
    background-color: {theme.danger_soft};
    border-color: {theme.danger};
    color: {theme.danger};
}}
QPushButton[variant="danger"]:hover:!disabled {{
    background-color: {theme.danger};
    color: {theme.accent_ink};
}}
QPushButton[variant="nav"] {{
    border: none;
    border-radius: {r}px;
    color: {theme.muted};
    text-align: left;
    padding: 8px 12px;
    font-size: 13px;
}}
QPushButton[variant="nav"]:hover:!disabled {{
    color: {theme.ink};
    background-color: {theme.surface_subtle};
}}
QPushButton[variant="nav"]:checked {{
    background-color: {theme.accent_soft};
    color: {theme.accent};
    font-weight: 600;
}}
QPushButton[variant="theme"] {{
    border: 1px solid {theme.border};
    border-radius: {r}px;
    color: {theme.muted};
    padding: 5px 10px;
    font-size: 12px;
}}
QPushButton[variant="theme"]:hover:!disabled {{ color: {theme.ink}; }}
QPushButton[variant="theme"]:checked {{
    background-color: {theme.surface};
    color: {theme.ink};
    border-color: {theme.border_strong};
    font-weight: 600;
}}
QPushButton[variant="pill"] {{
    border: 1px solid transparent;
    border-radius: {r}px;
    color: {theme.muted};
    padding: 5px 12px;
    font-size: 12px;
}}
QPushButton[variant="pill"]:hover:!disabled {{ color: {theme.ink}; }}
QPushButton[variant="pill"]:checked {{
    background-color: {theme.accent};
    border-color: {theme.accent};
    color: {theme.accent_ink};
    font-weight: 600;
}}

/* ---- Inputs ---- */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
    background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: {r}px;
    color: {theme.ink};
    padding: 7px 10px;
    font-size: 13px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
QComboBox:focus, QSpinBox:focus {{
    border-color: {theme.accent};
}}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled {{
    color: {theme.muted};
    background-color: {theme.surface_subtle};
}}
QLineEdit[error="true"] {{ border-color: {theme.danger}; }}
QLineEdit[success="true"] {{ border-color: {theme.success}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
    margin: 0;
}}
QComboBox QAbstractItemView::item {{
    min-height: 24px;
    padding: 4px 8px;
}}
QComboBox QAbstractItemView {{
    background-color: {theme.surface};
    border: 1px solid {theme.border};
    color: {theme.ink};
    selection-background-color: {theme.accent_soft};
    selection-color: {theme.ink};
    outline: none;
}}
QCheckBox, QRadioButton {{ spacing: 8px; color: {theme.ink}; font-size: 13px; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {theme.border_strong};
    border-radius: {r}px;
    background-color: {theme.input_bg};
}}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background-color: {theme.accent};
    border-color: {theme.accent};
}}
QRadioButton::indicator {{ border-radius: 8px; }}
QSlider::groove:horizontal {{
    height: 4px;
    background-color: {theme.border};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px; height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background-color: {theme.accent};
    border: 1px solid {theme.accent};
}}
QSlider::sub-page:horizontal {{ background-color: {theme.accent}; border-radius: 2px; }}

/* ---- Progress ---- */
QProgressBar {{
    background-color: {theme.code_bg};
    border: 1px solid {theme.border};
    border-radius: {r}px;
    text-align: center;
    color: {theme.ink};
    font-size: 11px;
    min-height: 10px;
    max-height: 10px;
}}
QProgressBar::chunk {{
    background-color: {theme.accent};
    border-radius: {r}px;
}}
QProgressBar[bar="success"]::chunk {{ background-color: {theme.success}; }}
QProgressBar[bar="warning"]::chunk {{ background-color: {theme.warning}; }}
QProgressBar[bar="danger"]::chunk {{ background-color: {theme.danger}; }}
QProgressBar[bar="info"]::chunk {{ background-color: {theme.info}; }}

/* ---- Tables ---- */
QTableWidget {{
    background-color: {theme.surface};
    border: 1px solid {theme.border};
    border-radius: {rl}px;
    gridline-color: {theme.border};
    color: {theme.ink};
    font-size: 12px;
}}
QTableWidget {{
    alternate-background-color: {theme.surface_subtle};
}}
QTableWidget::item {{ padding: 6px; border: none; }}
QTableWidget::item:selected {{ background-color: {theme.accent_soft}; color: {theme.ink}; }}
QHeaderView::section {{
    background-color: {theme.surface_subtle};
    color: {theme.muted};
    border: none;
    border-bottom: 1px solid {theme.border};
    padding: 8px;
    font-size: 11px;
    font-weight: 600;
}}
QTableCornerButton::section {{
    background-color: {theme.surface_subtle};
    border: none;
    border-bottom: 1px solid {theme.border};
}}

/* ---- Tabs ---- */
QTabWidget::pane {{
    background-color: {theme.surface};
    border: 1px solid {theme.border};
    border-radius: {rl}px;
    padding: 10px;
}}
QTabBar::tab {{
    background-color: transparent;
    color: {theme.muted};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 14px;
    font-size: 13px;
}}
QTabBar::tab:hover {{ color: {theme.ink}; }}
QTabBar::tab:selected {{
    color: {theme.accent};
    border-bottom: 2px solid {theme.accent};
    font-weight: 600;
}}

/* ---- Scroll bars ---- */
QScrollBar:vertical {{
    background-color: transparent;
    width: 10px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background-color: {theme.border_strong};
    border-radius: 5px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background-color: {theme.muted}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background-color: transparent;
    height: 10px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background-color: {theme.border_strong};
    border-radius: 5px;
    min-width: 28px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* ---- Menus, tooltips, status bar ---- */
QMenu {{
    background-color: {theme.surface};
    border: 1px solid {theme.border};
    border-radius: {r}px;
    padding: 4px;
}}
QMenu::item {{ padding: 6px 22px 6px 12px; border-radius: {r}px; color: {theme.ink}; }}
QMenu::item:selected {{ background-color: {theme.accent_soft}; }}
QMenu::separator {{ height: 1px; background-color: {theme.border}; margin: 4px 8px; }}
QToolTip {{
    background-color: {theme.code_bg};
    color: {theme.ink};
    border: 1px solid {theme.border_strong};
    border-radius: {r}px;
    padding: 5px 8px;
    font-size: 12px;
}}
QStatusBar {{
    background-color: {theme.surface_subtle};
    color: {theme.muted};
    border-top: 1px solid {theme.border};
    font-size: 11px;
}}
QStatusBar::item {{ border: none; }}
QGroupBox {{
    border: 1px solid {theme.border};
    border-radius: {rl}px;
    margin-top: 12px;
    padding-top: 14px;
    color: {theme.ink};
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: {theme.muted};
    font-size: 11px;
}}
QSplitter::handle {{ background-color: {theme.border}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QMessageBox {{ background-color: {theme.surface}; }}
"""


def build_palette(theme: Theme):
    """Build a QPalette that matches ``theme`` for native widget bits."""
    from PySide6.QtGui import QColor, QPalette

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(theme.bg))
    palette.setColor(QPalette.WindowText, QColor(theme.ink))
    palette.setColor(QPalette.Base, QColor(theme.input_bg))
    palette.setColor(QPalette.AlternateBase, QColor(theme.surface_subtle))
    palette.setColor(QPalette.Text, QColor(theme.ink))
    palette.setColor(QPalette.Button, QColor(theme.surface))
    palette.setColor(QPalette.ButtonText, QColor(theme.ink))
    palette.setColor(QPalette.Highlight, QColor(theme.accent))
    palette.setColor(QPalette.HighlightedText, QColor(theme.accent_ink))
    palette.setColor(QPalette.ToolTipBase, QColor(theme.code_bg))
    palette.setColor(QPalette.ToolTipText, QColor(theme.ink))
    palette.setColor(QPalette.PlaceholderText, QColor(theme.muted))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(theme.muted))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(theme.muted))
    return palette


# ---------------------------------------------------------------------------
# Token export (mirrors the "Copy CSS Tokens" action in the guides)
# ---------------------------------------------------------------------------

def export_css_tokens(theme: Theme) -> str:
    """Export the theme tokens as a CSS custom-properties block."""
    lines = [
        f"/* LocAchievs desktop -- {theme.name} ({theme.latin}) */",
        ":root {",
        f"  --bg: {theme.bg};",
        f"  --surface: {theme.surface};",
        f"  --surface-2: {theme.surface_subtle};",
        f"  --code-bg: {theme.code_bg};",
        f"  --border: {theme.border};",
        f"  --border-strong: {theme.border_strong};",
        f"  --ink: {theme.ink};",
        f"  --muted: {theme.muted};",
        f"  --accent: {theme.accent};",
        f"  --accent-2: {theme.accent2};",
        f"  --accent-ink: {theme.accent_ink};",
        f"  --accent-soft: {theme.accent_soft};",
        f"  --input-bg: {theme.input_bg};",
        f"  --success: {theme.success};",
        f"  --warning: {theme.warning};",
        f"  --danger: {theme.danger};",
        f"  --info: {theme.info};",
        f"  --radius: {theme.radius}px;",
        f"  --radius-lg: {theme.radius_lg}px;",
        f"  --font-display: {theme.font_display};",
        "}",
    ]
    return "\n".join(lines)


def export_token_table(theme: Theme) -> list[tuple[str, str]]:
    """Return (token name, value) pairs for display in a table."""
    return [
        ("Background", theme.bg),
        ("Surface", theme.surface),
        ("Surface Subtle", theme.surface_subtle),
        ("Code BG", theme.code_bg),
        ("Border", theme.border),
        ("Border Strong", theme.border_strong),
        ("Ink (Primary)", theme.ink),
        ("Muted Text", theme.muted),
        ("Accent", theme.accent),
        ("Accent 2", theme.accent2),
        ("Accent Ink", theme.accent_ink),
        ("Input BG", theme.input_bg),
        ("Success", theme.success),
        ("Warning", theme.warning),
        ("Danger", theme.danger),
        ("Info", theme.info),
    ]


# ---------------------------------------------------------------------------
# Settings persistence
# ---------------------------------------------------------------------------

SETTINGS_FILENAME = "ui_settings.json"


def default_settings_path(base_dir: Path) -> Path:
    """Return the default settings path inside ``LocAchiev_Data``."""
    return Path(base_dir) / "LocAchiev_Data" / SETTINGS_FILENAME


def load_settings(path: Path) -> dict:
    """Load UI settings from ``path``; return defaults when missing."""
    defaults = {
        "theme": DEFAULT_THEME_KEY,
        "layout_direction": "ltr",
        "last_page": "overview",
    }
    try:
        if path and Path(path).exists():
            data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                merged = dict(defaults)
                merged.update({k: v for k, v in data.items() if k in defaults})
                return merged
    except (OSError, ValueError):
        pass
    return defaults


def save_settings(path: Path, settings: dict) -> bool:
    """Persist ``settings`` to ``path``. Return True on success."""
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(settings, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def theme_field_names() -> list[str]:
    """Return all Theme dataclass field names (used by tests)."""
    return [f.name for f in fields(Theme)]
