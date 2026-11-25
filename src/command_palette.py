"""
XBrowser Modern Command Palette & Spotlight Quick Launcher (Ctrl+K / Ctrl+Shift+P)
Provides:
- Instant keyboard-driven command execution (Arc & VS Code style)
- Real-time tab switching search across all open tabs
- Fast access to Tor, Shields, PiP, RAM Limiter, Themes, DoH, and DevTools
- Fuzzy keyword searching
"""

from typing import List, Dict, Any

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QLabel,
    QGraphicsDropShadowEffect,
    QWidget,
)
from PyQt6.QtGui import QColor, QKeyEvent

from src.icons import get_icon


class CommandPaletteItemWidget(QWidget):
    """Custom row widget for command palette items."""

    def __init__(
        self,
        title: str,
        category: str,
        shortcut: str,
        icon_name: str,
        icon_color: str,
        is_dark: bool,
        parent=None,
    ):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(get_icon(icon_name, icon_color, 16).pixmap(16, 16))
        layout.addWidget(self.icon_lbl)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(1)

        title_col = "#f8fafc" if is_dark else "#0f172a"
        cat_col = "#94a3b8" if is_dark else "#64748b"
        badge_bg = "#334155" if is_dark else "#e2e8f0"
        badge_col = "#f8fafc" if is_dark else "#1e293b"
        badge_border = "#475569" if is_dark else "#cbd5e1"

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {title_col};")
        text_layout.addWidget(self.title_lbl)

        self.cat_lbl = QLabel(category)
        self.cat_lbl.setStyleSheet(f"font-size: 10px; color: {cat_col};")
        text_layout.addWidget(self.cat_lbl)
        layout.addLayout(text_layout, 1)

        if shortcut:
            self.sc_lbl = QLabel(shortcut)
            self.sc_lbl.setStyleSheet(f"""
                background-color: {badge_bg};
                color: {badge_col};
                font-size: 11px;
                font-family: 'Segoe UI', monospace;
                padding: 2px 6px;
                border-radius: 4px;
                border: 1px solid {badge_border};
            """)
            layout.addWidget(self.sc_lbl)


class CommandPaletteDialog(QDialog):
    def __init__(self, main_window, parent=None):
        super().__init__(parent or main_window, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.main_window = main_window
        self.setFixedSize(580, 440)
        self.commands: List[Dict[str, Any]] = []
        self.is_dark = True
        if self.main_window and hasattr(self.main_window, "theme_manager"):
            self.is_dark = getattr(self.main_window.theme_manager, "is_dark", True)
        self._setup_style()
        self._build_ui()
        self._populate_commands()
        self._filter_commands("")

    def _setup_style(self):
        bg = "#0b0f19" if self.is_dark else "#ffffff"
        border = "#7c3aed"
        input_bg = "#1e293b" if self.is_dark else "#f8fafc"
        input_color = "#f8fafc" if self.is_dark else "#0f172a"
        input_border = "#334155" if self.is_dark else "#cbd5e1"
        item_sel_bg = "#1e293b" if self.is_dark else "#f1f5f9"
        item_hover_bg = "rgba(30, 41, 59, 0.6)" if self.is_dark else "rgba(226, 232, 240, 0.7)"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 14px;
            }}
            QLineEdit {{
                background-color: {input_bg};
                color: {input_color};
                border: 1px solid {input_border};
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 14px;
                font-family: 'Segoe UI', sans-serif;
            }}
            QLineEdit:focus {{
                border-color: #7c3aed;
            }}
            QListWidget {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            QListWidget::item {{
                border-radius: 8px;
                margin: 2px 4px;
            }}
            QListWidget::item:selected {{
                background-color: {item_sel_bg};
                border: 1px solid {border};
            }}
            QListWidget::item:hover {{
                background-color: {item_hover_bg};
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(32)
        shadow.setColor(QColor(0, 0, 0, 230))
        shadow.setOffset(0, 8)
        self.setGraphicsEffect(shadow)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Ketik perintah, nama tab, atau aksi browser (Ctrl+K)...")
        self.search_input.textChanged.connect(self._filter_commands)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.itemActivated.connect(self._execute_selected)
        layout.addWidget(self.list_widget, 1)

        hint_lbl = QLabel("Gunakan ↑ / ↓ untuk navigasi, Enter untuk memilih, Esc untuk keluar")
        hint_lbl.setStyleSheet("color: #64748b; font-size: 11px; padding-left: 4px;")
        layout.addWidget(hint_lbl)

    def _populate_commands(self):
        self.commands = []
        mw = self.main_window

        def _toggle_reader():
            from src.reader_mode import toggle_reader_mode
            if hasattr(mw, "_active_view"):
                toggle_reader_mode(mw._active_view())
            elif hasattr(mw, "tab_widget"):
                toggle_reader_mode(mw.tab_widget.get_current_view())

        def _open_vault():
            from src.vault import PasswordVaultDialog
            host = ""
            if hasattr(mw, "_active_view") and mw._active_view() and mw._active_view().url().isValid():
                host = mw._active_view().url().host()
            PasswordVaultDialog(host, mw).exec()

        def _open_devtools():
            if hasattr(mw, "_toggle_devtools"):
                mw._toggle_devtools()
            elif hasattr(mw, "_active_view") and mw._active_view():
                from src.devtools import DevToolsManager
                DevToolsManager.get_instance().toggle_devtools(mw._active_view(), mw)

        self.commands.extend([
            {
                "title": "Tab Baru",
                "category": "Navigasi",
                "shortcut": "Ctrl+T",
                "icon": "plus",
                "color": "#38bdf8",
                "action": lambda: mw.tab_widget.add_new_tab(),
            },
            {
                "title": "Beralih Tab Vertikal / Horizontal",
                "category": "Tampilan & Antarmuka",
                "shortcut": "Ctrl+Shift+V",
                "icon": "split",
                "color": "#a78bfa",
                "action": lambda: mw.tab_widget.toggle_vertical_tabs() if hasattr(mw.tab_widget, "toggle_vertical_tabs") else None,
            },
            {
                "title": "Rute Ulang Sirkuit Tor (Identitas Baru)",
                "category": "Tor & Privasi",
                "shortcut": "Ctrl+Shift+N",
                "icon": "onion",
                "color": "#a855f7",
                "action": lambda: mw.tor_engine.request_new_identity(mw._active_view().page().profile()) if hasattr(mw, "_active_view") and mw._active_view() else None,
            },
            {
                "title": "Buka Native Media Player (Picture-in-Picture)",
                "category": "Media",
                "shortcut": "PiP",
                "icon": "pip",
                "color": "#ff5500",
                "action": lambda: mw.pip_window.show() if hasattr(mw, "pip_window") else None,
            },
            {
                "title": "Ringkas Halaman Ini (Ekstraksi Cepat)",
                "category": "Produktivitas",
                "shortcut": "Ringkas",
                "icon": "reader",
                "color": "#38bdf8",
                "action": lambda: mw._open_ai_summarizer() if hasattr(mw, "_open_ai_summarizer") else None,
            },
            {
                "title": "Konfigurasi DNS-over-HTTPS (DoH)",
                "category": "Jaringan & Privasi",
                "shortcut": "DoH",
                "icon": "globe",
                "color": "#06b6d4",
                "action": lambda: mw._handle_internal_scheme("xbrowser://open-doh"),
            },
            {
                "title": "Bersihkan Memori RAM (Trim Working Set)",
                "category": "Performa",
                "shortcut": "RAM",
                "icon": "bolt",
                "color": "#22c55e",
                "action": lambda: mw.limiter.trim_memory() if hasattr(mw, "limiter") else None,
            },
            {
                "title": "Tidurkan Semua Tab Latar Belakang (Sleep Inactive Tabs)",
                "category": "Performa",
                "shortcut": "Sleep",
                "icon": "snooze",
                "color": "#eab308",
                "action": lambda: __import__("src.memory_saver", fromlist=["MemorySaverManager"]).MemorySaverManager.get_instance(getattr(mw, "tab_widget", None)).snooze_all_background(),
            },
            {
                "title": "Mode Bebas Distraksi (Reader Mode)",
                "category": "Membaca",
                "shortcut": "Ctrl+Shift+R",
                "icon": "book",
                "color": "#10b981",
                "action": _toggle_reader,
            },
            {
                "title": "Beralih Tema (Gelap / Terang)",
                "category": "Tema & Estetika",
                "shortcut": "Theme",
                "icon": "sun",
                "color": "#f59e0b",
                "action": lambda: mw.theme_manager.toggle_theme() if hasattr(mw, "theme_manager") else __import__("src.theme", fromlist=["ThemeManager"]).ThemeManager.get_instance().toggle_theme(),
            },
            {
                "title": "Dual-Tab Split View (Layar Terpisah)",
                "category": "Multitasking",
                "shortcut": "Split",
                "icon": "split",
                "color": "#6366f1",
                "action": lambda: mw.tab_widget.toggle_split_view() if hasattr(mw, "tab_widget") else None,
            },
            {
                "title": "Brankas Sandi & Kredensial (Vault)",
                "category": "Keamanan",
                "shortcut": "Vault",
                "icon": "key",
                "color": "#ec4899",
                "action": _open_vault,
            },
            {
                "title": "Pengelola Unduhan (Downloads)",
                "category": "Alat",
                "shortcut": "Ctrl+J",
                "icon": "downloads",
                "color": "#14b8a6",
                "action": lambda: mw._open_downloads_dialog() if hasattr(mw, "_open_downloads_dialog") else None,
            },
            {
                "title": "Ambil Snapshot Halaman Penuh",
                "category": "Alat",
                "shortcut": "Snapshot",
                "icon": "camera",
                "color": "#8b5cf6",
                "action": lambda: __import__("src.snapshot", fromlist=["take_snapshot"]).take_snapshot(mw._active_view(), mw) if hasattr(mw, "_active_view") and mw._active_view() else None,
            },
            {
                "title": "Inspeksi Elemen / Chromium DevTools",
                "category": "Pengembang",
                "shortcut": "F12",
                "icon": "inspect",
                "color": "#0ea5e9",
                "action": _open_devtools,
            },
        ])

        if hasattr(mw, "tab_widget") and hasattr(mw.tab_widget, "tabs_data"):
            for idx, tab_info in enumerate(mw.tab_widget.tabs_data):
                raw_t = tab_info["btn"].raw_title if tab_info.get("btn") else "Tab"
                view = tab_info.get("view")
                url = view.url().toString() if view else ""
                self.commands.append({
                    "title": f"Beralih ke: {raw_t}",
                    "category": f"Tab Terbuka ({url[:45]})",
                    "shortcut": f"Tab {idx + 1}",
                    "icon": "globe",
                    "color": "#3b82f6",
                    "action": lambda i=idx: mw.tab_widget.switch_to_tab(i),
                })

    def _filter_commands(self, text: str):
        query = text.lower().strip()
        self.list_widget.clear()
        for cmd in self.commands:
            title = cmd["title"].lower()
            cat = cmd["category"].lower()
            sc = cmd.get("shortcut", "").lower()
            if query and query not in title and query not in cat and query not in sc:
                continue
            item = QListWidgetItem(self.list_widget)
            item.setSizeHint(QSize(540, 48))
            item_widget = CommandPaletteItemWidget(
                title=cmd["title"],
                category=cmd["category"],
                shortcut=cmd.get("shortcut", ""),
                icon_name=cmd.get("icon", "search"),
                icon_color=cmd.get("color", "#38bdf8"),
                is_dark=self.is_dark,
            )
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, item_widget)
            item.setData(Qt.ItemDataRole.UserRole, cmd)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _execute_selected(self, item: QListWidgetItem):
        cmd = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if cmd and "action" in cmd and callable(cmd["action"]):
            cmd["action"]()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Down:
            cur = self.list_widget.currentRow()
            if cur < self.list_widget.count() - 1:
                self.list_widget.setCurrentRow(cur + 1)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Up:
            cur = self.list_widget.currentRow()
            if cur > 0:
                self.list_widget.setCurrentRow(cur - 1)
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.list_widget.currentItem()
            if item:
                self._execute_selected(item)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
