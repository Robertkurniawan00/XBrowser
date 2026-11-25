"""
XBrowser Modern Chrome/Brave-Style Extensions Dropdown Menu
Provides:
- Single-puzzle-button dropdown popup anchored under the toolbar puzzle icon
- Clean list of unique installed extensions with status, icons, and action triggers
- In-place enable/disable toggles with instant page script reaction
- Direct access to Extension Popup (e.g. Dark Mode mini options)
- Link to Extension Manager (Kelola Ekstensi)
- 100% theme-aware (Light Mode and Dark Mode support)
"""

import os

from PyQt6.QtCore import Qt, QPoint, QSize
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QGraphicsDropShadowEffect,
)
from PyQt6.QtGui import QColor, QIcon

from src.icons import get_icon
from src.extensions import ExtensionEngine, ExtensionMetadata, ExtensionPopupDialog
from src.extension_manager import ExtensionManagerDialog


class ExtensionItemRow(QFrame):
    """Row representing an individual installed extension inside the dropdown."""

    def __init__(
        self,
        ext: ExtensionMetadata,
        main_window,
        popup_parent,
        is_dark: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.ext = ext
        self.main_window = main_window
        self.popup_parent = popup_parent
        self.is_dark = is_dark
        self.setFixedHeight(46)

        hover_bg = "#222738" if is_dark else "#f8fafc"
        self.setStyleSheet(f"""
            ExtensionItemRow {{
                background-color: transparent;
                border-radius: 8px;
            }}
            ExtensionItemRow:hover {{
                background-color: {hover_bg};
            }}
            QLabel {{
                background: transparent;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(24, 24)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if ext.action_icon and os.path.exists(ext.action_icon):
            icon_lbl.setPixmap(QIcon(ext.action_icon).pixmap(22, 22))
        else:
            icon_lbl.setPixmap(get_icon("puzzle", "#a78bfa" if is_dark else "#7c3aed", 20).pixmap(20, 20))
        layout.addWidget(icon_lbl)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        name_color = "#f8fafc" if is_dark else "#0f172a"
        name_lbl = QLabel(ext.name)
        name_lbl.setStyleSheet(f"color: {name_color}; font-size: 12px; font-weight: 600; background: transparent;")
        name_lbl.setToolTip(ext.description or ext.name)
        text_col.addWidget(name_lbl)

        sub_color = "#94a3b8" if is_dark else "#64748b"
        status_text = f"v{ext.version} | {'Aktif' if ext.enabled else 'Nonaktif'}"
        self.status_lbl = QLabel(status_text)
        self.status_lbl.setStyleSheet(f"color: {sub_color}; font-size: 10px; background: transparent;")
        text_col.addWidget(self.status_lbl)
        layout.addLayout(text_col, 1)

        if ext.action_popup and os.path.exists(ext.action_popup):
            action_btn = QPushButton()
            action_btn.setFixedSize(26, 26)
            action_btn.setToolTip(f"Buka Menu {ext.name}")
            action_btn.setIcon(get_icon("open_in_new", "#38bdf8" if is_dark else "#0284c7", 14))
            action_btn.setIconSize(QSize(14, 14))
            action_btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: none;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: rgba(56, 189, 248, 0.15);
                }
            """)
            action_btn.clicked.connect(self._on_action_clicked)
            layout.addWidget(action_btn)

        self.toggle_btn = QPushButton("Aktif" if ext.enabled else "Mati")
        self.toggle_btn.setFixedSize(50, 24)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_toggle_style()
        self.toggle_btn.clicked.connect(self._on_toggle_clicked)
        layout.addWidget(self.toggle_btn)

    def _update_toggle_style(self):
        if self.ext.enabled:
            bg = "#16a34a"
            txt = "#ffffff"
        else:
            bg = "#334155" if self.is_dark else "#cbd5e1"
            txt = "#94a3b8" if self.is_dark else "#475569"
        self.toggle_btn.setText("Aktif" if self.ext.enabled else "Mati")
        self.toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {txt};
                font-size: 10px;
                font-weight: bold;
                border: none;
                border-radius: 12px;
            }}
        """)

    def _on_action_clicked(self):
        self.popup_parent.close()
        pt = self.mapToGlobal(QPoint(self.width() // 2, self.height()))
        popup = ExtensionPopupDialog(self.ext, pt, self.main_window)
        popup.exec()

    def _on_toggle_clicked(self):
        engine = ExtensionEngine.get_instance()
        new_state = not self.ext.enabled
        engine.toggle_extension(self.ext.id, new_state)
        self._update_toggle_style()
        sub_color = "#94a3b8" if self.is_dark else "#64748b"
        self.status_lbl.setText(f"v{self.ext.version} | {'Aktif' if new_state else 'Nonaktif'}")
        self.status_lbl.setStyleSheet(f"color: {sub_color}; font-size: 10px; background: transparent;")


class ExtensionsMenuPopup(QWidget):
    """
    Floating Chrome-style Extensions Dropdown Menu.
    Solid opaque card preventing underlying window bleed-through, with 390px comfortable width.
    """

    def __init__(self, main_window, anchor_btn: QPushButton, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.main_window = main_window
        self.anchor_btn = anchor_btn
        self.engine = ExtensionEngine.get_instance()
        self.is_dark = (
            self.main_window.theme_manager.is_dark
            if hasattr(self.main_window, "theme_manager")
            else True
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(390)
        self.setMaximumHeight(480)
        self._build_ui()
        self._position_under_anchor()

    def _position_under_anchor(self):
        if self.anchor_btn:
            pt = self.anchor_btn.mapToGlobal(
                QPoint(self.anchor_btn.width() - self.width(), self.anchor_btn.height() + 4)
            )
            self.move(pt)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        card_bg = "#161926" if self.is_dark else "#ffffff"
        card_border = "#2e3549" if self.is_dark else "#cbd5e1"
        card = QFrame()
        card.setObjectName("ExtensionsMenuCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setStyleSheet(f"""
            QFrame#ExtensionsMenuCard {{
                background-color: {card_bg};
                border: 1px solid {card_border};
                border-radius: 12px;
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150 if self.is_dark else 60))
        shadow.setOffset(0, 5)
        card.setGraphicsEffect(shadow)
        root.addWidget(card)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        puz_icon = QLabel()
        puz_icon.setPixmap(get_icon("puzzle", "#a78bfa" if self.is_dark else "#7c3aed", 18).pixmap(18, 18))
        header.addWidget(puz_icon)

        title_lbl = QLabel("Ekstensi")
        title_col = "#f8fafc" if self.is_dark else "#0f172a"
        title_lbl.setStyleSheet(f"color: {title_col}; font-size: 14px; font-weight: bold; background: transparent;")
        header.addWidget(title_lbl)

        extensions = self.engine.get_all_extensions()
        active_count = sum(1 for e in extensions if e.enabled)
        badge = QLabel(f"{active_count} aktif")
        badge_bg = "#1e293b" if self.is_dark else "#f1f5f9"
        badge_fg = "#38bdf8" if self.is_dark else "#0284c7"
        badge_border = "#334155" if self.is_dark else "#e2e8f0"
        badge.setStyleSheet(f"""
            background-color: {badge_bg};
            color: {badge_fg};
            font-size: 10px;
            font-weight: 600;
            padding: 2px 6px;
            border-radius: 8px;
            border: 1px solid {badge_border};
        """)
        header.addWidget(badge)
        header.addStretch()

        manage_icon_btn = QPushButton()
        manage_icon_btn.setFixedSize(26, 26)
        manage_icon_btn.setToolTip("Kelola Semua Ekstensi")
        manage_icon_btn.setIcon(get_icon("settings", "#94a3b8" if self.is_dark else "#64748b", 14))
        manage_icon_btn.setIconSize(QSize(14, 14))
        manage_icon_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: rgba(148, 163, 184, 0.15);
            }
        """)
        manage_icon_btn.clicked.connect(self._open_manager)
        header.addWidget(manage_icon_btn)
        card_layout.addLayout(header)
        card_layout.addWidget(self._create_divider())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        handle_col = "#334155" if self.is_dark else "#cbd5e1"
        handle_hover = "#475569" if self.is_dark else "#94a3b8"
        scroll.setStyleSheet(f"""
            QScrollArea {{
                background-color: {card_bg};
                border: none;
            }}
            QScrollArea > QWidget > QWidget {{
                background-color: {card_bg};
            }}
            QScrollBar:vertical {{
                border: none;
                background: {card_bg};
                width: 6px;
                margin: 4px 1px 4px 1px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {handle_col};
                border-radius: 3px;
                min-height: 24px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {handle_hover};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                border: none;
                background: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                border: none;
                background: none;
            }}
        """)
        scroll.viewport().setStyleSheet(f"background-color: {card_bg}; border: none;")

        list_container = QWidget()
        list_container.setStyleSheet(f"background-color: {card_bg};")
        list_layout = QVBoxLayout(list_container)
        list_layout.setContentsMargins(0, 0, 4, 0)
        list_layout.setSpacing(4)

        if not extensions:
            empty_lbl = QLabel("Belum ada ekstensi yang terpasang.")
            empty_col = "#94a3b8" if self.is_dark else "#64748b"
            empty_lbl.setStyleSheet(f"color: {empty_col}; font-size: 12px; padding: 16px 0; background: transparent;")
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            list_layout.addWidget(empty_lbl)
        else:
            for ext in extensions:
                row = ExtensionItemRow(ext, self.main_window, self, self.is_dark, self)
                list_layout.addWidget(row)

        scroll.setWidget(list_container)
        card_layout.addWidget(scroll, 1)
        card_layout.addWidget(self._create_divider())

        footer_btn = QPushButton("Kelola Ekstensi")
        footer_btn.setFixedHeight(32)
        footer_btn.setIcon(get_icon("settings", "#94a3b8" if self.is_dark else "#475569", 14))
        footer_btn.setIconSize(QSize(14, 14))
        footer_bg = "#222738" if self.is_dark else "#f1f5f9"
        footer_border = "#2e3549" if self.is_dark else "#cbd5e1"
        footer_hover = "#2e3549" if self.is_dark else "#e2e8f0"
        footer_txt = "#f8fafc" if self.is_dark else "#0f172a"
        footer_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {footer_bg};
                border: 1px solid {footer_border};
                border-radius: 6px;
                color: {footer_txt};
                font-size: 12px;
                font-weight: 500;
                text-align: center;
            }}
            QPushButton:hover {{
                background-color: {footer_hover};
            }}
        """)
        footer_btn.clicked.connect(self._open_manager)
        card_layout.addWidget(footer_btn)

    def _create_divider(self) -> QFrame:
        div = QFrame()
        div.setFixedHeight(1)
        div_col = "#252b3d" if self.is_dark else "#e2e8f0"
        div.setStyleSheet(f"background-color: {div_col}; border: none;")
        return div

    def _open_manager(self):
        self.close()
        dlg = ExtensionManagerDialog(self.main_window)
        dlg.exec()
        if hasattr(self.main_window, "_refresh_extension_action_icons"):
            self.main_window._refresh_extension_action_icons()
