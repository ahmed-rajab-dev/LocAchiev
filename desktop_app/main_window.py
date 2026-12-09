"""Main window for the LocAchievs desktop application.

Layout follows the Arctic UI guide structure: a top header with brand,
search, and theme switch; a left navigation rail; and stacked content
pages (Overview, Library, Game Detail, Statistics, Settings).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .data import (
    GameRecord,
    filter_achievements,
    filter_games,
    format_number,
    format_playtime,
    library_stats,
    load_achievements,
    load_library,
)
from .themes import (
    THEME_ORDER,
    build_palette,
    build_qss,
    default_settings_path,
    export_css_tokens,
    export_token_table,
    get_theme,
    load_settings,
    save_settings,
)
from .widgets import (
    AchievementRow,
    BarChart,
    BrandMark,
    DonutChart,
    EmptyState,
    GameCard,
    StatCard,
    StatusBadge,
    ThemeSwitch,
    ThemedComboBox,
    ToastStack,
    make_button,
    make_label,
    make_rule,
)

NAV_ITEMS = [
    ("overview", "Overview"),
    ("library", "Library"),
    ("stats", "Statistics"),
    ("settings", "Settings"),
]

STATUS_FILTERS = [
    ("all", "All statuses"),
    ("scanned", "Scanned"),
    ("active", "Active"),
    ("prepared", "Prepared"),
    ("done", "Done"),
]

SORT_OPTIONS = [
    ("name", "Name (A-Z)"),
    ("completion_desc", "Completion (high first)"),
    ("completion_asc", "Completion (low first)"),
    ("unlocked_desc", "Unlocked (high first)"),
    ("total_desc", "Total achievements"),
    ("status", "Status"),
]


class MainWindow(QMainWindow):
    """Application window with theme switching and library browsing."""

    def __init__(self, base_dir: Path, parent=None):
        super().__init__(parent)
        self.base_dir = Path(base_dir)
        self.settings_path = default_settings_path(self.base_dir)
        self.settings = load_settings(self.settings_path)
        self.theme = get_theme(self.settings.get("theme"))
        self.games: list[GameRecord] = load_library(self.base_dir)
        self.current_game: GameRecord | None = None
        self._theme_aware: list = []

        self.setWindowTitle("LocAchievs Desktop")
        self.resize(1280, 820)
        self.setMinimumSize(960, 620)

        self._build_chrome()
        self._build_pages()
        self._wire_shortcuts()
        self.apply_theme(self.theme.key, persist=False)
        self._refresh_all()
        self._apply_layout_direction(self.settings.get("layout_direction", "ltr"))
        self.show_page(self.settings.get("last_page", "overview"))

    # -- construction ------------------------------------------------------

    def _register_theme_aware(self, widget) -> None:
        self._theme_aware.append(widget)

    def _build_chrome(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header.
        header = QFrame()
        header.setProperty("panel", True)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 14, 10)
        header_layout.setSpacing(12)

        self.brand = BrandMark("L", 34)
        self._register_theme_aware(self.brand)
        header_layout.addWidget(self.brand)

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title_box.addWidget(make_label("LocAchievs", "h3"))
        title_box.addWidget(make_label("Local achievement library", "small"))
        header_layout.addLayout(title_box)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search games...  (Ctrl+K)")
        self.search_edit.setMaximumWidth(320)
        self.search_edit.textChanged.connect(self._on_header_search)
        header_layout.addWidget(self.search_edit)
        header_layout.addStretch(1)

        self.theme_switch = ThemeSwitch()
        self.theme_switch.theme_selected.connect(self.apply_theme)
        header_layout.addWidget(self.theme_switch)

        copy_button = make_button("Copy Tokens", "soft")
        copy_button.clicked.connect(self._copy_tokens)
        header_layout.addWidget(copy_button)
        root.addWidget(header)

        # Body: navigation rail + pages.
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        rail = QFrame()
        rail.setProperty("panel", True)
        rail.setFixedWidth(190)
        rail_layout = QVBoxLayout(rail)
        rail_layout.setContentsMargins(10, 12, 10, 12)
        rail_layout.setSpacing(4)
        rail_layout.addWidget(make_label("NAVIGATION", "mono-accent"))
        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label in NAV_ITEMS:
            button = make_button(label, "nav")
            button.setCheckable(True)
            button.clicked.connect(lambda _c, k=key: self.show_page(k))
            self.nav_buttons[key] = button
            rail_layout.addWidget(button)
        rail_layout.addStretch(1)
        rail_layout.addWidget(make_rule())
        self.rail_status = make_label("", "small")
        self.rail_status.setWordWrap(True)
        self.rail_status.setMaximumWidth(166)
        rail_layout.addWidget(self.rail_status)
        body.addWidget(rail)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        # Status bar.
        status = QStatusBar()
        self.setStatusBar(status)
        self.status_label = QLabel("Ready")
        status.addWidget(self.status_label, 1)
        self.theme_status = QLabel("")
        status.addPermanentWidget(self.theme_status)

        # Toast overlay (anchored bottom-right of the central widget).
        self.toasts = ToastStack(central)
        self._register_theme_aware(self.toasts)
        self.toasts.setGeometry(central.width() - 360, central.height() - 220, 340, 200)

    def _build_pages(self) -> None:
        self.overview_page = self._build_overview_page()
        self.library_page = self._build_library_page()
        self.detail_page = self._build_detail_page()
        self.stats_page = self._build_stats_page()
        self.settings_page = self._build_settings_page()
        self.stack.addWidget(self.overview_page)
        self.stack.addWidget(self.library_page)
        self.stack.addWidget(self.detail_page)
        self.stack.addWidget(self.stats_page)
        self.stack.addWidget(self.settings_page)
        self._page_index = {
            "overview": 0,
            "library": 1,
            "detail": 2,
            "stats": 3,
            "settings": 4,
        }

    # -- overview page -----------------------------------------------------

    def _build_overview_page(self) -> QWidget:
        page = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(16)

        layout.addWidget(make_label("Overview", "h1"))
        layout.addWidget(
            make_label(
                "Local Steam achievement tracking without a running Steam client. "
                "Data is read from games.json and LocAchiev_Data.",
                "muted",
            )
        )

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.stat_cards = {
            "games": StatCard("Games", "0", "Total in library"),
            "unlocked": StatCard("Unlocked", "0", "Achievements earned"),
            "completion": StatCard("Completion", "0%", "Overall progress"),
            "playtime": StatCard("Playtime", "0s", "Tracked locally"),
        }
        for card in self.stat_cards.values():
            cards.addWidget(card, 1)
        layout.addLayout(cards)

        middle = QHBoxLayout()
        middle.setSpacing(12)

        donut_card = QFrame()
        donut_card.setProperty("card", True)
        donut_layout = QVBoxLayout(donut_card)
        donut_layout.setContentsMargins(16, 14, 16, 14)
        donut_layout.addWidget(make_label("Overall completion", "title"))
        self.donut = DonutChart()
        self._register_theme_aware(self.donut)
        donut_layout.addStretch(1)
        donut_layout.addWidget(self.donut, 0, Qt.AlignCenter)
        donut_layout.addStretch(1)
        self.donut_caption = make_label("", "small")
        self.donut_caption.setAlignment(Qt.AlignCenter)
        donut_layout.addWidget(self.donut_caption)
        donut_card.setMinimumWidth(280)
        middle.addWidget(donut_card)

        recent_card = QFrame()
        recent_card.setProperty("card", True)
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(16, 14, 16, 14)
        recent_header = QHBoxLayout()
        recent_header.addWidget(make_label("Recent progress", "title"))
        recent_header.addStretch(1)
        open_library = make_button("Open library", "soft")
        open_library.clicked.connect(lambda: self.show_page("library"))
        recent_header.addWidget(open_library)
        recent_layout.addLayout(recent_header)
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(10)
        recent_layout.addLayout(self.recent_list, 1)
        middle.addWidget(recent_card, 1)
        layout.addLayout(middle, 1)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        rebuild = make_button("Rebuild web dashboard", "default")
        rebuild.clicked.connect(self._rebuild_dashboard)
        reset_button = make_button("Open Hall of Fame folder", "default")
        reset_button.clicked.connect(self._open_hall_of_fame)
        actions.addWidget(rebuild)
        actions.addWidget(reset_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        return page

    # -- library page ------------------------------------------------------

    def _build_library_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        layout.addWidget(make_label("Games library", "h1"))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText("Filter by name, AppID, or genre...")
        self.library_search.textChanged.connect(self._refresh_library)
        toolbar.addWidget(self.library_search, 1)

        self.status_combo = ThemedComboBox()
        self._register_theme_aware(self.status_combo)
        for key, label in STATUS_FILTERS:
            self.status_combo.addItem(label, key)
        self.status_combo.currentIndexChanged.connect(self._refresh_library)
        toolbar.addWidget(self.status_combo)

        self.sort_combo = ThemedComboBox()
        self._register_theme_aware(self.sort_combo)
        for key, label in SORT_OPTIONS:
            self.sort_combo.addItem(label, key)
        self.sort_combo.currentIndexChanged.connect(self._refresh_library)
        toolbar.addWidget(self.sort_combo)

        reload_button = make_button("Reload", "default")
        reload_button.clicked.connect(self.reload_data)
        toolbar.addWidget(reload_button)
        layout.addLayout(toolbar)

        self.library_count = make_label("", "small")
        layout.addWidget(self.library_count)

        self.library_scroll = QScrollArea()
        self.library_scroll.setWidgetResizable(True)
        self.library_scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(self.library_scroll, 1)
        self.library_container = QWidget()
        self.library_scroll.setWidget(self.library_container)
        self.library_grid = QVBoxLayout(self.library_container)
        self.library_grid.setContentsMargins(0, 0, 0, 0)
        self.library_grid.setSpacing(10)
        return page

    # -- detail page -------------------------------------------------------

    def _build_detail_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        top = QHBoxLayout()
        back = make_button("Back to library", "ghost")
        back.clicked.connect(lambda: self.show_page("library"))
        top.addWidget(back)
        top.addStretch(1)
        self.detail_badge = StatusBadge("scanned")
        self._register_theme_aware(self.detail_badge)
        top.addWidget(self.detail_badge)
        layout.addLayout(top)

        self.detail_title = make_label("Game", "h1")
        layout.addWidget(self.detail_title)
        self.detail_meta = make_label("", "muted")
        layout.addWidget(self.detail_meta)
        self.detail_genres = make_label("", "small")
        layout.addWidget(self.detail_genres)

        summary = QHBoxLayout()
        summary.setSpacing(12)
        self.detail_stats = {
            "unlocked": StatCard("Unlocked", "0", ""),
            "total": StatCard("Total", "0", ""),
            "completion": StatCard("Completion", "0%", ""),
            "playtime": StatCard("Playtime", "0s", ""),
        }
        for card in self.detail_stats.values():
            summary.addWidget(card, 1)
        layout.addLayout(summary)

        self.detail_progress = QProgressBar()
        self.detail_progress.setRange(0, 100)
        self.detail_progress.setTextVisible(False)
        self.detail_progress.setFixedHeight(10)
        layout.addWidget(self.detail_progress)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        self.ach_search = QLineEdit()
        self.ach_search.setPlaceholderText("Filter achievements...")
        self.ach_search.textChanged.connect(self._refresh_achievements)
        toolbar.addWidget(self.ach_search, 1)
        self.ach_state_buttons: dict[str, QPushButton] = {}
        for key, label in (("all", "All"), ("earned", "Unlocked"), ("locked", "Locked")):
            button = make_button(label, "pill")
            button.setCheckable(True)
            button.clicked.connect(lambda _c, k=key: self._set_ach_state(k))
            self.ach_state_buttons[key] = button
            toolbar.addWidget(button)
        self.ach_state_buttons["all"].setChecked(True)
        self._ach_state = "all"
        layout.addLayout(toolbar)

        self.ach_count = make_label("", "small")
        layout.addWidget(self.ach_count)

        self.ach_scroll = QScrollArea()
        self.ach_scroll.setWidgetResizable(True)
        self.ach_scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(self.ach_scroll, 1)
        self.ach_container = QWidget()
        self.ach_scroll.setWidget(self.ach_container)
        self.ach_list = QVBoxLayout(self.ach_container)
        self.ach_list.setContentsMargins(0, 0, 0, 0)
        self.ach_list.setSpacing(8)
        return page

    # -- stats page --------------------------------------------------------

    def _build_stats_page(self) -> QWidget:
        page = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        layout.addWidget(make_label("Statistics", "h1"))
        layout.addWidget(
            make_label("Per-game completion and library totals.", "muted")
        )

        chart_card = QFrame()
        chart_card.setProperty("card", True)
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(16, 14, 16, 14)
        chart_layout.addWidget(make_label("Completion by game", "title"))
        self.bar_chart = BarChart()
        self._register_theme_aware(self.bar_chart)
        chart_layout.addWidget(self.bar_chart)
        layout.addWidget(chart_card)

        table_card = QFrame()
        table_card.setProperty("card", True)
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(16, 14, 16, 14)
        table_layout.addWidget(make_label("Library table", "title"))
        self.stats_table = QTableWidget(0, 6)
        self.stats_table.setHorizontalHeaderLabels(
            ["Game", "AppID", "Status", "Unlocked", "Total", "Completion"]
        )
        header = self.stats_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stats_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.stats_table.setAlternatingRowColors(True)
        self.stats_table.verticalHeader().setVisible(False)
        self.stats_table.verticalHeader().setDefaultSectionSize(30)
        self.stats_table.cellDoubleClicked.connect(self._on_stats_row_open)
        table_layout.addWidget(self.stats_table)
        layout.addWidget(table_card, 1)
        return page

    # -- settings page -----------------------------------------------------

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(16)

        layout.addWidget(make_label("Settings", "h1"))
        layout.addWidget(
            make_label(
                "Choose one of four themes. Arctic is the base theme from the "
                "unified dark guide; Zaytoun, Sahara, and Nocturne come from "
                "the three-directions lab.",
                "muted",
            )
        )

        layout.addWidget(make_label("Theme", "h2"))
        theme_grid = QHBoxLayout()
        theme_grid.setSpacing(12)
        self.theme_cards: dict[str, QFrame] = {}
        for key in THEME_ORDER:
            theme = get_theme(key)
            card = QFrame()
            card.setObjectName("themeCard")
            card.setProperty("card", True)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(8)
            card_layout.addWidget(make_label(theme.name, "h3"))
            card_layout.addWidget(make_label(theme.latin, "mono-accent"))
            card_layout.addWidget(make_label(theme.mood, "small"))
            card_layout.addWidget(make_label(theme.description, "small"))
            swatches = QHBoxLayout()
            swatches.setSpacing(4)
            for token_value in (theme.bg, theme.surface, theme.accent, theme.ink):
                swatch = QLabel()
                swatch.setFixedSize(26, 26)
                swatch.setStyleSheet(
                    f"QLabel {{ background-color: {token_value};"
                    f" border: 1px solid {theme.border};"
                    f" border-radius: {max(2, theme.radius)}px; }}"
                )
                swatches.addWidget(swatch)
            card_layout.addLayout(swatches)
            apply_button = make_button("Apply theme", "primary")
            apply_button.clicked.connect(lambda _c, k=key: self.apply_theme(k))
            card_layout.addWidget(apply_button)
            self.theme_cards[key] = card
            theme_grid.addWidget(card, 1)
        layout.addLayout(theme_grid)

        layout.addWidget(make_label("Layout direction", "h2"))
        direction_row = QHBoxLayout()
        self.direction_buttons: dict[str, QPushButton] = {}
        for key, label in (("ltr", "Left to right (LTR)"), ("rtl", "Right to left (RTL)")):
            button = make_button(label, "pill")
            button.setCheckable(True)
            button.clicked.connect(lambda _c, k=key: self._set_layout_direction(k))
            self.direction_buttons[key] = button
            direction_row.addWidget(button)
        direction_row.addStretch(1)
        layout.addLayout(direction_row)
        layout.addWidget(
            make_label(
                "RTL mirrors the Arabic-first layout of the original guides. "
                "The theme choice and direction are saved automatically.",
                "small",
            )
        )

        layout.addWidget(make_label("Design tokens", "h2"))
        token_card = QFrame()
        token_card.setProperty("card", True)
        token_layout = QVBoxLayout(token_card)
        token_layout.setContentsMargins(16, 14, 16, 14)
        self.token_table = QTableWidget(0, 2)
        self.token_table.setHorizontalHeaderLabels(["Token", "Value"])
        self.token_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )
        self.token_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.token_table.setAlternatingRowColors(True)
        self.token_table.verticalHeader().setVisible(False)
        self.token_table.verticalHeader().setDefaultSectionSize(28)
        self.token_table.setMinimumHeight(320)
        token_layout.addWidget(self.token_table)
        token_buttons = QHBoxLayout()
        copy_button = make_button("Copy CSS tokens", "soft")
        copy_button.clicked.connect(self._copy_tokens)
        token_buttons.addWidget(copy_button)
        token_buttons.addStretch(1)
        token_layout.addLayout(token_buttons)
        layout.addWidget(token_card)

        layout.addWidget(make_label("Data locations", "h2"))
        paths_card = QFrame()
        paths_card.setProperty("card", True)
        paths_layout = QVBoxLayout(paths_card)
        paths_layout.setContentsMargins(16, 14, 16, 14)
        self.paths_label = make_label("", "mono")
        paths_layout.addWidget(self.paths_label)
        layout.addWidget(paths_card)
        layout.addStretch(1)
        return page

    # -- shortcuts ---------------------------------------------------------

    def _wire_shortcuts(self) -> None:
        focus_search = QShortcut(QKeySequence("Ctrl+K"), self)
        focus_search.activated.connect(self.search_edit.setFocus)
        for index, (key, _label) in enumerate(NAV_ITEMS, start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.activated.connect(lambda k=key: self.show_page(k))
        cycle_theme = QShortcut(QKeySequence("Ctrl+T"), self)
        cycle_theme.activated.connect(self.cycle_theme)

    # -- navigation --------------------------------------------------------

    def show_page(self, key: str) -> None:
        if key not in self._page_index:
            return
        self.stack.setCurrentIndex(self._page_index[key])
        for nav_key, button in self.nav_buttons.items():
            button.setChecked(nav_key == key)
        self.settings["last_page"] = key if key != "detail" else "library"
        save_settings(self.settings_path, self.settings)

    def _on_header_search(self, text: str) -> None:
        self.library_search.setText(text)
        if text.strip():
            self.show_page("library")

    # -- theme handling ----------------------------------------------------

    def apply_theme(self, key: str, persist: bool = True) -> None:
        """Apply a theme by key and propagate it to every widget."""
        self.theme = get_theme(key)
        app = self._app()
        if app is not None:
            app.setStyleSheet(build_qss(self.theme))
            app.setPalette(build_palette(self.theme))
        for widget in self._theme_aware:
            setter = getattr(widget, "set_theme", None)
            if callable(setter):
                setter(self.theme)
        self.theme_switch.set_current(self.theme.key)
        self.theme_status.setText(f"Theme: {self.theme.name} ({self.theme.latin})")
        self._refresh_token_table()
        self._refresh_theme_cards()
        self.centralWidget().updateGeometry()
        layout = self.centralWidget().layout()
        if layout is not None:
            layout.activate()
        if persist:
            self.settings["theme"] = self.theme.key
            save_settings(self.settings_path, self.settings)
            self.toasts.show_toast(
                f"Theme applied: {self.theme.name}",
                self.theme.mood,
                "success",
            )

    def cycle_theme(self) -> None:
        """Switch to the next theme in THEME_ORDER."""
        index = THEME_ORDER.index(self.theme.key)
        self.apply_theme(THEME_ORDER[(index + 1) % len(THEME_ORDER)])

    def _app(self):
        from PySide6.QtWidgets import QApplication

        return QApplication.instance()

    def _refresh_theme_cards(self) -> None:
        for key, card in self.theme_cards.items():
            is_current = key == self.theme.key
            card.setStyleSheet(
                f"QFrame#themeCard {{ border: 1px solid"
                f" {self.theme.accent if is_current else self.theme.border};"
                f" border-radius: {self.theme.radius_lg}px;"
                f" background-color: {self.theme.surface}; }}"
            )

    def _refresh_token_table(self) -> None:
        rows = export_token_table(self.theme)
        self.token_table.setRowCount(len(rows))
        self.token_table.setMinimumHeight(len(rows) * 28 + 46)
        for index, (name, value) in enumerate(rows):
            self.token_table.setItem(index, 0, QTableWidgetItem(name))
            self.token_table.setItem(index, 1, QTableWidgetItem(value))

    def _copy_tokens(self) -> None:
        clipboard = self._app().clipboard() if self._app() else None
        if clipboard is None:
            return
        clipboard.setText(export_css_tokens(self.theme))
        self.toasts.show_toast(
            "CSS tokens copied",
            f"{self.theme.name} tokens are on the clipboard.",
            "success",
        )

    def _set_layout_direction(self, direction: str) -> None:
        self.settings["layout_direction"] = direction
        save_settings(self.settings_path, self.settings)
        self._apply_layout_direction(direction)
        self.toasts.show_toast(
            "Layout direction updated",
            "RTL" if direction == "rtl" else "LTR",
            "info",
        )

    def _apply_layout_direction(self, direction: str) -> None:
        layout_direction = (
            Qt.RightToLeft if direction == "rtl" else Qt.LeftToRight
        )
        self.setLayoutDirection(layout_direction)
        for key, button in self.direction_buttons.items():
            button.setChecked(key == direction)

    # -- data refresh ------------------------------------------------------

    def reload_data(self) -> None:
        self.games = load_library(self.base_dir)
        self._refresh_all()
        self.toasts.show_toast(
            "Library reloaded", f"{len(self.games)} games found.", "success"
        )

    def _refresh_all(self) -> None:
        self._refresh_overview()
        self._refresh_library()
        self._refresh_stats()
        self._refresh_paths()
        stats = library_stats(self.games)
        self.rail_status.setText(
            f"{stats['total_games']} games | {stats['completion_percent']}% complete"
        )
        self.status_label.setText(
            f"{format_number(stats['unlocked'])} of "
            f"{format_number(stats['total_achievements'])} achievements unlocked"
        )

    def _refresh_overview(self) -> None:
        stats = library_stats(self.games)
        self.stat_cards["games"].set_values(
            "Games", format_number(stats["total_games"]),
            f"{stats['completed_games']} completed",
        )
        self.stat_cards["unlocked"].set_values(
            "Unlocked", format_number(stats["unlocked"]),
            f"{format_number(stats['locked'])} locked",
        )
        self.stat_cards["completion"].set_values(
            "Completion", f"{stats['completion_percent']}%",
            f"{format_number(stats['total_achievements'])} total",
        )
        playtime_seconds = stats["total_playtime_seconds"]
        self.stat_cards["playtime"].set_values(
            "Playtime",
            format_playtime(playtime_seconds) if playtime_seconds else "None",
            "Tracked locally" if playtime_seconds else "No playtime recorded",
        )
        self.donut.set_fraction(stats["completion"])
        self.donut_caption.setText(
            f"{format_number(stats['unlocked'])} / "
            f"{format_number(stats['total_achievements'])} achievements"
        )
        # Recent progress: games with the most unlocked achievements.
        recent = sorted(self.games, key=lambda g: -g.unlocked)[:4]
        while self.recent_list.count():
            item = self.recent_list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not recent:
            self.recent_list.addWidget(
                EmptyState("No games yet", "Run scan_games.py to discover games.")
            )
        for game in recent:
            container = QWidget()
            column = QVBoxLayout(container)
            column.setContentsMargins(0, 2, 0, 2)
            column.setSpacing(4)
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(make_label(game.name, "title"), 1)
            row.addWidget(make_label(f"{game.unlocked}/{game.total}", "mono"))
            row.addWidget(make_label(f"{game.completion_percent}%", "mono-accent"))
            column.addLayout(row)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(game.completion_percent)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            column.addWidget(bar)
            self.recent_list.addWidget(container)
        self.recent_list.addStretch(1)

    def _refresh_library(self) -> None:
        query = self.library_search.text()
        status = self.status_combo.currentData() or "all"
        sort = self.sort_combo.currentData() or "name"
        visible = filter_games(self.games, query, status, sort)
        while self.library_grid.count():
            item = self.library_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.library_count.setText(f"Showing {len(visible)} of {len(self.games)} games")
        if not visible:
            self.library_grid.addWidget(
                EmptyState(
                    "No games match",
                    "Try a different search term or status filter.",
                )
            )
            return
        # Two cards per row.
        row_layout = None
        for index, game in enumerate(visible):
            if index % 2 == 0:
                row_layout = QHBoxLayout()
                row_layout.setSpacing(10)
                self.library_grid.addLayout(row_layout)
            card = GameCard(game)
            card.set_theme(self.theme)
            card.clicked.connect(self.open_game)
            row_layout.addWidget(card, 1)
        self.library_grid.addStretch(1)

    def _refresh_stats(self) -> None:
        rows = sorted(self.games, key=lambda g: -g.completion)
        self.bar_chart.set_rows([(g.name, g.completion) for g in rows[:8]])
        self.stats_table.setRowCount(len(rows))
        for index, game in enumerate(rows):
            self._set_table_cell(index, 0, game.name)
            numeric = Qt.AlignRight | Qt.AlignVCenter
            self._set_table_cell(index, 1, game.appid_label, numeric)
            self._set_table_cell(index, 2, game.status_label)
            self._set_table_cell(index, 3, str(game.unlocked), numeric)
            self._set_table_cell(index, 4, str(game.total), numeric)
            self._set_table_cell(index, 5, f"{game.completion_percent}%", numeric)

    def _set_table_cell(
        self, row: int, column: int, text: str, alignment=None
    ) -> None:
        """Write one table cell, optionally with a text alignment."""
        item = QTableWidgetItem(text)
        if alignment is not None:
            item.setTextAlignment(alignment)
        self.stats_table.setItem(row, column, item)

    def _refresh_paths(self) -> None:
        self.paths_label.setText(
            f"games.json: {self.base_dir / 'games.json'}\n"
            f"store:      {self.base_dir / 'LocAchiev_Data' / 'Achievements'}\n"
            f"settings:   {self.settings_path}"
        )

    # -- game detail -------------------------------------------------------

    def open_game(self, game: GameRecord) -> None:
        self.current_game = game
        self.detail_title.setText(game.name)
        self.detail_badge.set_status(game.status)
        self.detail_meta.setText(
            f"AppID {game.appid_label}  |  Status {game.status_label}  |  "
            f"Released {game.release_date or 'unknown'}  |  "
            f"{'Unity' if game.is_unity else 'Non-Unity'}  |  "
            f"steam_api{game.steam_api or '?'}"
        )
        self.detail_genres.setText(
            "Genres: " + ", ".join(game.genres) if game.genres else "No genre metadata"
        )
        self.detail_stats["unlocked"].set_values("Unlocked", str(game.unlocked), "")
        self.detail_stats["total"].set_values("Total", str(game.total), "")
        self.detail_stats["completion"].set_values(
            "Completion", f"{game.completion_percent}%", ""
        )
        self.detail_stats["playtime"].set_values(
            "Playtime",
            format_playtime(game.playtime_seconds) if game.playtime_seconds else "None",
            "",
        )
        self.detail_progress.setValue(game.completion_percent)
        self.ach_search.clear()
        self._refresh_achievements()
        self.show_page("detail")

    def _set_ach_state(self, state: str) -> None:
        self._ach_state = state
        for key, button in self.ach_state_buttons.items():
            button.setChecked(key == state)
        self._refresh_achievements()

    def _refresh_achievements(self) -> None:
        while self.ach_list.count():
            item = self.ach_list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if self.current_game is None:
            self.ach_count.setText("No game selected")
            return
        all_achievements = load_achievements(self.current_game.store_dir)
        visible = filter_achievements(
            all_achievements, self.ach_search.text(), self._ach_state
        )
        self.ach_count.setText(
            f"Showing {len(visible)} of {len(all_achievements)} achievements"
        )
        if not all_achievements:
            self.ach_list.addWidget(
                EmptyState(
                    "No achievement data",
                    "This game has no local store data yet. Play it with the "
                    "emulator deployed, then run build.py.",
                )
            )
            return
        if not visible:
            self.ach_list.addWidget(
                EmptyState("No achievements match", "Try a different filter.")
            )
            return
        for record in visible:
            row = AchievementRow(record)
            row.set_theme(self.theme)
            self.ach_list.addWidget(row)
        self.ach_list.addStretch(1)

    def _on_stats_row_open(self, row: int, _column: int) -> None:
        rows = sorted(self.games, key=lambda g: -g.completion)
        if 0 <= row < len(rows):
            self.open_game(rows[row])

    # -- actions -----------------------------------------------------------

    def _rebuild_dashboard(self) -> None:
        confirm = QMessageBox.question(
            self,
            "Rebuild web dashboard",
            "Run build.py to regenerate the Hall of Fame pages and index.html?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        import subprocess
        import sys

        try:
            result = subprocess.run(
                [sys.executable, str(self.base_dir / "build.py")],
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=600,
            )
            if result.returncode == 0:
                self.reload_data()
                self.toasts.show_toast("Dashboard rebuilt", "build.py finished.", "success")
            else:
                self.toasts.show_toast(
                    "Build failed", (result.stderr or result.stdout)[-300:], "danger"
                )
        except (OSError, subprocess.SubprocessError) as exc:
            self.toasts.show_toast("Build failed", str(exc), "danger")

    def _open_hall_of_fame(self) -> None:
        folder = self.base_dir / "Hall of Fame"
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.settings["theme"] = self.theme.key
        save_settings(self.settings_path, self.settings)
        super().closeEvent(event)
