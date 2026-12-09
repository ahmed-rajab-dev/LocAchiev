"""Reusable widgets for the LocAchievs desktop application.

All widgets are styled through the theme QSS (see ``themes.build_qss``)
plus a small amount of custom painting for the brand mark and charts.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .data import GameRecord
from .themes import THEME_ORDER, Theme, get_theme

STATUS_COLOR_ROLES = {
    "scanned": "info",
    "active": "warning",
    "prepared": "accent",
    "done": "success",
}


def make_label(text: str, role: str = "body", parent=None) -> QLabel:
    """Create a QLabel styled by a QSS role selector."""
    label = QLabel(text, parent)
    label.setProperty("role", role)
    label.setWordWrap(True)
    return label


def make_button(text: str, variant: str = "default", parent=None) -> QPushButton:
    """Create a QPushButton with a QSS variant property."""
    button = QPushButton(text, parent)
    if variant != "default":
        button.setProperty("variant", variant)
    button.setCursor(Qt.PointingHandCursor)
    # Stylesheet padding is applied after construction and checked pills switch
    # to a bold weight, so reserve room using bold metrics to avoid clipping.
    bold = QFont(button.font())
    bold.setBold(True)
    text_width = QFontMetrics(bold).horizontalAdvance(text)
    button.setMinimumWidth(text_width + 34)
    button.setMinimumHeight(30)
    return button


def make_rule(parent=None) -> QFrame:
    rule = QFrame(parent)
    rule.setProperty("rule", True)
    rule.setFrameShape(QFrame.HLine)
    rule.setFixedHeight(1)
    return rule


# ---------------------------------------------------------------------------
# Brand mark
# ---------------------------------------------------------------------------

class BrandMark(QWidget):
    """Square brand tile whose corner shape follows the active theme.

    Mirrors the guides: sharp square for Zaytoun, arched top for Sahara,
    glowing circle for Nocturne, small radius for Arctic.
    """

    def __init__(self, letter: str = "L", size: int = 34, parent=None):
        super().__init__(parent)
        self._letter = letter
        self._theme: Theme = get_theme("arctic")
        self.setFixedSize(size, size)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        accent = QColor(self._theme.accent)
        ink = QColor(self._theme.accent_ink)
        painter.setPen(Qt.NoPen)
        painter.setBrush(accent)

        key = self._theme.key
        if key == "nocturne":
            painter.drawEllipse(rect)
        elif key == "sahara":
            # Arched top, square bottom (Moroccan arch motif).
            path = painter_path_arch(rect)
            painter.drawPath(path)
        elif key == "zaytoun":
            painter.drawRect(rect)
        else:
            radius = max(2, self._theme.radius)
            painter.drawRoundedRect(rect, radius, radius)

        font = QFont(self._theme.font_sans.split(",")[0].strip("'\" "), 14)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(ink)
        painter.drawText(rect, Qt.AlignCenter, self._letter)
        painter.end()


def painter_path_arch(rect):
    from PySide6.QtGui import QPainterPath

    path = QPainterPath()
    w, h = rect.width(), rect.height()
    path.moveTo(rect.left(), rect.bottom())
    path.lineTo(rect.left(), rect.top() + h * 0.45)
    path.quadTo(rect.left() + w * 0.5, rect.top() - h * 0.15, rect.right(), rect.top() + h * 0.45)
    path.lineTo(rect.right(), rect.bottom())
    path.closeSubpath()
    return path


# ---------------------------------------------------------------------------
# Stat card
# ---------------------------------------------------------------------------

class StatCard(QFrame):
    def __init__(self, title: str, value: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setProperty("card", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)
        self.title_label = make_label(title.upper(), "stat-label")
        self.value_label = make_label(value, "stat-value")
        self.subtitle_label = make_label(subtitle, "small")
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)

    def set_values(self, title: str, value: str, subtitle: str = "") -> None:
        self.title_label.setText(title.upper())
        self.value_label.setText(value)
        self.subtitle_label.setText(subtitle)


# ---------------------------------------------------------------------------
# Status badge
# ---------------------------------------------------------------------------

class StatusBadge(QLabel):
    """Pill badge showing a game lifecycle status."""

    def __init__(self, status: str, parent=None):
        super().__init__(parent)
        self._status = status
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumWidth(74)
        self.setMaximumWidth(110)
        self._theme: Theme = get_theme("arctic")
        self.refresh()

    def set_status(self, status: str) -> None:
        self._status = status
        self.refresh()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.refresh()

    def refresh(self) -> None:
        role = STATUS_COLOR_ROLES.get(self._status, "muted")
        color = getattr(self._theme, role, self._theme.muted)
        soft = getattr(self._theme, f"{role}_soft", self._theme.accent_soft)
        radius = max(2, self._theme.radius)
        self.setText(self._status.capitalize())
        self.setStyleSheet(
            f"QLabel {{ background-color: {soft}; color: {color};"
            f" border: 1px solid {color}; border-radius: {radius}px;"
            " padding: 2px 8px; font-size: 11px; font-weight: 600; }"
        )


# ---------------------------------------------------------------------------
# Game card
# ---------------------------------------------------------------------------

class GameCard(QFrame):
    clicked = Signal(object)

    def __init__(self, game: GameRecord, parent=None):
        super().__init__(parent)
        self.game = game
        self.setProperty("card", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self.cover = QLabel(game.name[:1].upper() if game.name else "?")
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setFixedSize(44, 44)
        self.cover.setProperty("role", "h2")
        top.addWidget(self.cover)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.name_label = make_label(game.name, "title")
        self.name_label.setWordWrap(False)
        self.name_label.setTextInteractionFlags(Qt.NoTextInteraction)
        self.meta_label = make_label(
            f"AppID {game.appid_label}  |  {game.release_date or 'No release date'}",
            "small",
        )
        title_box.addWidget(self.name_label)
        title_box.addWidget(self.meta_label)
        top.addLayout(title_box, 1)
        self.badge = StatusBadge(game.status)
        top.addWidget(self.badge)
        layout.addLayout(top)

        if game.genres:
            self.genres_label = make_label("  |  ".join(game.genres[:3]), "small")
        else:
            self.genres_label = make_label("No genre metadata", "small")
        layout.addWidget(self.genres_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(game.completion_percent)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(10)
        layout.addWidget(self.progress)

        bottom = QHBoxLayout()
        self.count_label = make_label(
            f"{game.unlocked} / {game.total} unlocked", "mono"
        )
        self.percent_label = make_label(f"{game.completion_percent}%", "mono-accent")
        bottom.addWidget(self.count_label)
        bottom.addStretch(1)
        bottom.addWidget(self.percent_label)
        layout.addLayout(bottom)

        self.setToolTip(f"Open {game.name} achievements")

    def set_theme(self, theme: Theme) -> None:
        self.badge.set_theme(theme)
        radius = max(2, theme.radius)
        # ``accent_soft`` is an rgba() string, so keep it verbatim: QColor()
        # cannot parse it and would silently produce an invalid brush.
        self.cover.setStyleSheet(
            f"QLabel {{ background-color: {theme.accent_soft};"
            f" color: {theme.accent};"
            f" border: 1px solid {theme.border_strong}; border-radius: {radius}px;"
            " font-size: 20px; font-weight: 700; }"
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.clicked.emit(self.game)
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit(self.game)
        super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# Charts (custom painting, theme aware)
# ---------------------------------------------------------------------------

class DonutChart(QWidget):
    """Donut chart showing overall completion."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fraction = 0.0
        self._theme: Theme = get_theme("arctic")
        self.setMinimumSize(170, 170)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_fraction(self, fraction: float) -> None:
        self._fraction = max(0.0, min(1.0, float(fraction)))
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(10, 10, -10, -10)
        track = QColor(self._theme.border)
        accent = QColor(self._theme.accent)
        track_pen = QPen(track, 14)
        track_pen.setCapStyle(Qt.FlatCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)
        if self._fraction > 0:
            accent_pen = QPen(accent, 14)
            accent_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(accent_pen)
            painter.drawArc(rect, 90 * 16, -int(self._fraction * 360 * 16))
        painter.setPen(QColor(self._theme.ink))
        font = QFont(self._theme.font_mono.split(",")[0].strip("'\" "), 22)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignCenter, f"{round(self._fraction * 100)}%")
        painter.setPen(QColor(self._theme.muted))
        small = QFont(self._theme.font_sans.split(",")[0].strip("'\" "), 10)
        painter.setFont(small)
        painter.drawText(rect.adjusted(0, 34, 0, 0), Qt.AlignCenter, "complete")
        painter.end()


class BarChart(QWidget):
    """Horizontal bars showing per-game completion."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[tuple[str, float]] = []
        self._theme: Theme = get_theme("arctic")
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_rows(self, rows: list[tuple[str, float]]) -> None:
        self._rows = list(rows)
        self.setMinimumHeight(max(120, 26 * max(1, len(self._rows)) + 16))
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self._rows:
            painter.setPen(QColor(self._theme.muted))
            painter.drawText(self.rect(), Qt.AlignCenter, "No data")
            painter.end()
            return
        label_width = 170
        row_height = 26
        accent = QColor(self._theme.accent)
        track = QColor(self._theme.border)
        ink = QColor(self._theme.ink)
        muted = QColor(self._theme.muted)
        name_font = QFont(self._theme.font_sans.split(",")[0].strip("'\" "), 10)
        painter.setFont(name_font)
        y = 8
        for name, fraction in self._rows:
            fraction = max(0.0, min(1.0, fraction))
            short = name if len(name) <= 24 else name[:23] + "..."
            painter.setPen(ink)
            painter.drawText(0, y + 13, short)
            bar_x = label_width
            bar_w = max(40, self.width() - label_width - 52)
            track_rect = QRect(bar_x, y + 4, bar_w, 10)
            painter.setPen(Qt.NoPen)
            painter.setBrush(track)
            painter.drawRoundedRect(track_rect, 5, 5)
            if fraction > 0:
                painter.setBrush(accent)
                fill = QRect(bar_x, y + 4, int(bar_w * fraction), 10)
                painter.drawRoundedRect(fill, 5, 5)
            painter.setPen(muted)
            painter.drawText(bar_x + bar_w + 8, y + 13, f"{round(fraction * 100)}%")
            y += row_height
        painter.end()


# ---------------------------------------------------------------------------
# Achievement row
# ---------------------------------------------------------------------------

class AchievementRow(QFrame):
    def __init__(self, record, parent=None):
        super().__init__(parent)
        self.record = record
        self.setProperty("panel", True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(44, 44)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setProperty("role", "h3")
        icon_path = record.icon_path if record.earned else record.icon_gray_path
        pixmap = None
        if icon_path and Path(icon_path).exists():
            pixmap = QPixmap(str(icon_path)).scaled(
                44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        if pixmap and not pixmap.isNull():
            self.icon_label.setPixmap(pixmap)
        else:
            self.icon_label.setText(record.display_name[:1].upper() if record.display_name else "?")
        layout.addWidget(self.icon_label)

        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        self.name_label = make_label(record.display_name, "title")
        self.desc_label = make_label(record.description or "No description", "small")
        text_box.addWidget(self.name_label)
        text_box.addWidget(self.desc_label)
        layout.addLayout(text_box, 1)

        state_text = "Unlocked" if record.earned else "Locked"
        if record.earned and record.earned_date:
            state_text = f"Unlocked {record.earned_date}"
        self.state_label = make_label(state_text, "small")
        self.state_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.state_label)

    def set_theme(self, theme: Theme) -> None:
        color = theme.success if self.record.earned else theme.muted
        self.state_label.setStyleSheet(f"QLabel {{ color: {color}; font-size: 11px; }}")
        self.icon_label.setStyleSheet(
            f"QLabel {{ background-color: {theme.code_bg};"
            f" border: 1px solid {theme.border}; border-radius: {theme.radius}px;"
            f" color: {theme.muted}; font-size: 16px; font-weight: 700; }}"
        )


class ThemedComboBox(QComboBox):
    """Combo box that paints its own chevron so no icon asset is required."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme: Theme = get_theme("arctic")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(32)

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(self._theme.muted), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        cx = self.width() - 16
        cy = self.height() / 2
        painter.drawLine(cx - 4, cy - 2, cx, cy + 2)
        painter.drawLine(cx, cy + 2, cx + 4, cy - 2)
        painter.end()


# ---------------------------------------------------------------------------
# Theme switch (segmented control with color dots)
# ---------------------------------------------------------------------------

class ThemeSwitch(QWidget):
    theme_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme: Theme = get_theme("arctic")
        self._buttons: dict[str, QPushButton] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(3)
        frame = QFrame(self)
        frame.setProperty("panel", True)
        frame_layout = QHBoxLayout(frame)
        frame_layout.setContentsMargins(3, 3, 3, 3)
        frame_layout.setSpacing(3)
        for key in THEME_ORDER:
            theme = get_theme(key)
            button = QPushButton(f"{theme.name}")
            button.setProperty("variant", "theme")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(f"{theme.name} theme ({theme.latin})")
            button.clicked.connect(lambda _checked, k=key: self.theme_selected.emit(k))
            self._buttons[key] = button
            frame_layout.addWidget(button)
        layout.addWidget(frame)
        self.set_current("arctic")

    def set_current(self, key: str) -> None:
        for button_key, button in self._buttons.items():
            button.setChecked(button_key == key)

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()


# ---------------------------------------------------------------------------
# Toast notifications
# ---------------------------------------------------------------------------

class ToastStack(QWidget):
    """Stack of transient notification cards anchored to the window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme: Theme = get_theme("arctic")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self._layout = layout
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme

    def show_toast(self, title: str, message: str = "", kind: str = "info") -> None:
        colors = {
            "info": self._theme.info,
            "success": self._theme.success,
            "warning": self._theme.warning,
            "danger": self._theme.danger,
        }
        accent = colors.get(kind, self._theme.accent)
        card = QFrame()
        card.setObjectName("toastCard")
        card.setProperty("card", True)
        card.setMinimumWidth(260)
        card.setMaximumWidth(340)
        card.setStyleSheet(
            f"QFrame#toastCard {{ border-left: 3px solid {accent};"
            f" background-color: {self._theme.surface};"
            f" border: 1px solid {self._theme.border};"
            f" border-radius: {self._theme.radius_lg}px; }}"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)
        title_label = make_label(title, "title")
        layout.addWidget(title_label)
        if message:
            layout.addWidget(make_label(message, "small"))
        close = make_button("Dismiss", "ghost")
        close.setMaximumWidth(90)
        close.clicked.connect(card.deleteLater)
        layout.addWidget(close)
        self._layout.addWidget(card)
        from PySide6.QtCore import QTimer

        QTimer.singleShot(4200, card.deleteLater)


# ---------------------------------------------------------------------------
# Empty state
# ---------------------------------------------------------------------------

class EmptyState(QWidget):
    def __init__(self, title: str, message: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(6)
        title_label = make_label(title, "h3")
        title_label.setAlignment(Qt.AlignCenter)
        message_label = make_label(message, "muted")
        message_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
        layout.addWidget(message_label)
