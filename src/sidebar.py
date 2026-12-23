"""
XBrowser Modern Docked Left Sidebar & Web Panel Drawer
Provides:
- Collapsible vertical navigation bar
- Workspace switcher (Personal, Tor Privacy, Work)
- Flyout Web Panels (AI Assistant, WhatsApp Web, Quick Notes, History)
- Expandable & resizable drawer (drag border or toggle expand button)
- Responsive WhatsApp Web viewport with auto QR code fit-to-screen
- Dual-Tab Split View toggle, Extensions Manager trigger, RAM HUD, Settings
"""

import os
from typing import Union

from PyQt6.QtCore import Qt, pyqtSignal, QSize, QUrl, QTimer
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QStackedWidget,
    QTextEdit,
    QWidget,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QApplication,
)
from PyQt6.QtGui import QIcon
from PyQt6.QtWebEngineWidgets import QWebEngineView

from src.workspaces import WorkspaceManager
from src.settings import SettingsManager
from src.icons import get_icon


NOTES_FILE = os.path.join(os.path.expanduser("~"), ".xbrowser", "quick_notes.txt")


class SidebarButton(QPushButton):
    def __init__(self, icon_or_name: Union[str, QIcon], tooltip: str, parent=None):
        super().__init__(parent)
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setFixedSize(40, 40)
        self.setCheckable(True)
        self.setIconSize(QSize(20, 20))
        self.icon_name = icon_or_name if isinstance(icon_or_name, str) else None

        if isinstance(icon_or_name, QIcon):
            self.setIcon(icon_or_name)
        elif isinstance(icon_or_name, str):
            icon = get_icon(icon_or_name, color="#cbd5e1", size=20)
            if not icon.isNull():
                self.setIcon(icon)
            else:
                self.setText(icon_or_name)

        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 8px;
                color: #cbd5e1;
            }
            QPushButton:hover {
                background-color: #1e293b;
                color: #f8fafc;
            }
            QPushButton:checked {
                background-color: #7c3aed;
                color: white;
            }
        """)

    def update_icon_theme(self, is_dark: bool):
        if self.icon_name:
            col = "#cbd5e1" if is_dark else "#475569"
            icon = get_icon(self.icon_name, color=col, size=20)
            if not icon.isNull():
                self.setIcon(icon)


class QuickNotesWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        lbl = QLabel("Quick Notes & Scratchpad")
        lbl.setStyleSheet("font-weight: bold; color: #a78bfa; font-size: 13px;")
        layout.addWidget(lbl)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Tulis catatan cepat di sini (tersimpan otomatis)...")
        self.editor.setStyleSheet("""
            QTextEdit {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                line-height: 1.4;
            }
        """)
        self._load_notes()
        self.editor.textChanged.connect(self._save_notes)
        layout.addWidget(self.editor)

    def _load_notes(self):
        try:
            if os.path.exists(NOTES_FILE):
                with open(NOTES_FILE, "r", encoding="utf-8") as f:
                    self.editor.setPlainText(f.read())
        except Exception:
            pass

    def _save_notes(self):
        try:
            os.makedirs(os.path.dirname(NOTES_FILE), exist_ok=True)
            with open(NOTES_FILE, "w", encoding="utf-8") as f:
                f.write(self.editor.toPlainText())
        except Exception:
            pass

    def refresh_theme(self, is_dark: bool):
        bg = "#0f172a" if is_dark else "#f8fafc"
        color = "#f8fafc" if is_dark else "#0f172a"
        border = "#334155" if is_dark else "#cbd5e1"
        self.editor.setStyleSheet(f"""
            QTextEdit {{
                background-color: {bg};
                color: {color};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                line-height: 1.4;
            }}
        """)


class HistoryPanelWidget(QWidget):
    open_url_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        self.is_dark = True
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title_lbl = QLabel("Riwayat Penelusuran")
        title_lbl.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px;")
        layout.addWidget(title_lbl)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Cari di riwayat...")
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 6px;
                color: #f8fafc;
                padding: 6px 10px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
            }
        """)
        self.search_input.textChanged.connect(self._filter_history)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: #0f172a;
                border: 1px solid #1e293b;
                border-radius: 8px;
                color: #f8fafc;
                font-size: 12px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #1e293b;
            }
            QListWidget::item:hover {
                background-color: #1e293b;
            }
            QListWidget::item:selected {
                background-color: #7c3aed;
            }
        """)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.list_widget, 1)

        btn_row = QHBoxLayout()
        clear_btn = QPushButton("Bersihkan Semua")
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: white;
                font-size: 11px;
                font-weight: bold;
                border: none;
                border-radius: 4px;
                padding: 6px 10px;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
        """)
        clear_btn.clicked.connect(self._clear_history)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()

        refresh_btn = QPushButton("Segarkan")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: #e2e8f0;
                font-size: 11px;
                border: none;
                border-radius: 4px;
                padding: 6px 10px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        refresh_btn.clicked.connect(lambda: self.reload_history(self.search_input.text().strip()))
        btn_row.addWidget(refresh_btn)
        layout.addLayout(btn_row)
        self.reload_history()

    def reload_history(self, filter_text: str = ""):
        self.list_widget.clear()
        history = self.settings.get("history") or []
        for item in reversed(history):
            title = item.get("title", "Untitled") or "Untitled"
            url = item.get("url", "")
            ts = item.get("timestamp", "")
            if filter_text:
                ft = filter_text.lower()
                if ft not in title.lower() and ft not in url.lower():
                    continue
            display_text = f"{title}\n{url}"
            if ts:
                display_text += f" • {ts}"
            list_item = QListWidgetItem(display_text)
            list_item.setIcon(get_icon("globe", "#94a3b8", 16))
            list_item.setData(Qt.ItemDataRole.UserRole, url)
            self.list_widget.addItem(list_item)

    def _filter_history(self, text: str):
        self.reload_history(text.strip())

    def _on_item_double_clicked(self, item: QListWidgetItem):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.open_url_requested.emit(url)

    def _show_context_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        url = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 4px;
            }
            QMenu::item:selected {
                background-color: #7c3aed;
            }
        """)
        act_open = menu.addAction("Buka di Tab Baru")
        act_copy = menu.addAction("Salin Tautan URL")
        act_delete = menu.addAction("Hapus dari Riwayat")
        res = menu.exec(self.list_widget.mapToGlobal(pos))
        if res == act_open and url:
            self.open_url_requested.emit(url)
        elif res == act_copy and url:
            QApplication.clipboard().setText(url)
        elif res == act_delete and url:
            hist = self.settings.get("history") or []
            new_hist = [h for h in hist if h.get("url") != url]
            self.settings.set("history", new_hist)
            self.reload_history(self.search_input.text())

    def _clear_history(self):
        reply = QMessageBox.question(
            self,
            "Hapus Riwayat",
            "Apakah Anda yakin ingin menghapus seluruh riwayat penelusuran?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.settings.clear_history()
            self.reload_history()

    def refresh_theme(self, is_dark: bool):
        self.is_dark = is_dark
        bg = "#0f172a" if is_dark else "#f8fafc"
        card_bg = "#1e293b" if is_dark else "#ffffff"
        border = "#334155" if is_dark else "#cbd5e1"
        color = "#f8fafc" if is_dark else "#0f172a"
        item_hover = "#1e293b" if is_dark else "#f1f5f9"

        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {card_bg};
                border: 1px solid {border};
                border-radius: 6px;
                color: {color};
                padding: 6px 10px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border-color: #38bdf8;
            }}
        """)
        self.list_widget.setStyleSheet(f"""
            QListWidget {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
                color: {color};
                font-size: 12px;
            }}
            QListWidget::item {{
                padding: 8px;
                border-bottom: 1px solid {border};
            }}
            QListWidget::item:hover {{
                background-color: {item_hover};
            }}
            QListWidget::item:selected {{
                background-color: #7c3aed;
                color: white;
            }}
        """)


class WebPanelDrawer(QFrame):
    """
    Expandable WebPanelDrawer supporting:
    - Width expansion / shrinkage toggle button
    - Interactive edge resizing by dragging the right border
    - Responsive WhatsApp Web viewport with QR-code fit
    """

    closed = pyqtSignal()
    open_url_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.normal_width = 540
        self.expanded_width = 820
        self.is_expanded = False
        self._dragging_edge = False
        self._drag_start_x = 0
        self._drag_start_w = self.normal_width

        self.setFixedWidth(self.normal_width)
        self.setMinimumWidth(380)
        self.setMaximumWidth(1100)
        self.setMouseTracking(True)

        self.setStyleSheet("""
            WebPanelDrawer {
                background-color: #0f172a;
                border-right: 1px solid #334155;
            }
        """)
        self.active_panel_id = ""
        self._build_ui()
        self._enhance_header_ui()

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.hdr = QFrame()
        self.hdr.setFixedHeight(42)
        self.hdr.setStyleSheet(
            "background-color: #1e293b; border-bottom: 1px solid #334155; padding: 0 8px;"
        )
        h_layout = QHBoxLayout(self.hdr)
        h_layout.setContentsMargins(12, 0, 8, 0)

        self.title_lbl = QLabel("Web Panel")
        self.title_lbl.setStyleSheet("font-weight: bold; color: #f8fafc; font-size: 13px;")
        h_layout.addWidget(self.title_lbl)
        h_layout.addStretch()

        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setIcon(get_icon("close", "#94a3b8", 14))
        self.close_btn.setIconSize(QSize(14, 14))
        self.close_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #ef4444;
            }
        """)
        self.close_btn.clicked.connect(self.hide_panel)
        h_layout.addWidget(self.close_btn)
        self.main_layout.addWidget(self.hdr)

        self.stack = QStackedWidget()
        self.ai_container = QWidget()
        self.ai_layout = QVBoxLayout(self.ai_container)
        self.ai_layout.setContentsMargins(0, 0, 0, 0)
        self.ai_view = None
        self.stack.addWidget(self.ai_container)

        self.wa_container = QWidget()
        self.wa_layout = QVBoxLayout(self.wa_container)
        self.wa_layout.setContentsMargins(0, 0, 0, 0)
        self.wa_view = None
        self.stack.addWidget(self.wa_container)

        self.notes_widget = QuickNotesWidget()
        self.stack.addWidget(self.notes_widget)

        self.history_widget = HistoryPanelWidget()
        self.history_widget.open_url_requested.connect(self.open_url_requested.emit)
        self.stack.addWidget(self.history_widget)

        self.main_layout.addWidget(self.stack)

    def _enhance_header_ui(self):
        if hasattr(self, "hdr") and self.hdr.layout():
            h_layout = self.hdr.layout()
            self.expand_btn = QPushButton("⤢")
            self.expand_btn.setFixedSize(26, 26)
            self.expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.expand_btn.setToolTip("Perluas / Perkecil Jendela Panel (Toggle Width)")
            self.expand_btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: none;
                    color: #94a3b8;
                    font-size: 15px;
                    font-weight: bold;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #334155;
                    color: #f8fafc;
                }
            """)
            self.expand_btn.clicked.connect(self.toggle_expanded)
            idx = max(0, h_layout.count() - 1)
            h_layout.insertWidget(idx, self.expand_btn)

    def toggle_expanded(self):
        if self.is_expanded:
            self.setFixedWidth(self.normal_width)
            self.expand_btn.setText("⤢")
            self.expand_btn.setToolTip("Perluas Jendela Panel")
            self.is_expanded = False
        else:
            self.setFixedWidth(self.expanded_width)
            self.expand_btn.setText("⤡")
            self.expand_btn.setToolTip("Perkecil Jendela Panel")
            self.is_expanded = True

    def refresh_theme(self, is_dark: bool):
        bg = "#0f172a" if is_dark else "#ffffff"
        border = "#334155" if is_dark else "#cbd5e1"
        hdr_bg = "#1e293b" if is_dark else "#f1f5f9"
        hdr_fg = "#f8fafc" if is_dark else "#0f172a"
        close_icon_col = "#94a3b8" if is_dark else "#475569"

        self.setStyleSheet(f"""
            WebPanelDrawer {{
                background-color: {bg};
                border-right: 1px solid {border};
            }}
        """)
        if hasattr(self, "hdr"):
            self.hdr.setStyleSheet(
                f"background-color: {hdr_bg}; border-bottom: 1px solid {border}; padding: 0 8px;"
            )
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-weight: bold; color: {hdr_fg}; font-size: 13px;")
        if hasattr(self, "close_btn"):
            self.close_btn.setIcon(get_icon("close", close_icon_col, 14))
        if hasattr(self, "notes_widget") and hasattr(self.notes_widget, "refresh_theme"):
            self.notes_widget.refresh_theme(is_dark)
        if hasattr(self, "history_widget") and hasattr(self.history_widget, "refresh_theme"):
            self.history_widget.refresh_theme(is_dark)

    def _inject_wa_fit(self, ok: bool = True):
        if not self.wa_view:
            return
        fit_script = """
        (function() {
            const styleId = 'xb_wa_responsive_style';
            if (document.getElementById(styleId)) return;
            const style = document.createElement('style');
            style.id = styleId;
            style.textContent = `
                /* WhatsApp Web Landing QR Fit */
                div[data-testid="qrcode"], canvas[aria-label*="Scan"], canvas {
                    max-width: 100% !important;
                    height: auto !important;
                    display: block !important;
                    margin: 0 auto !important;
                }
                body {
                    overflow-x: hidden !important;
                }
                ._1jJ70, ._2A5aO, .landing-window, .landing-wrapper {
                    min-width: auto !important;
                    width: 100% !important;
                    padding: 12px !important;
                }
            `;
            (document.head || document.documentElement).appendChild(style);
        })();
        """
        self.wa_view.page().runJavaScript(fit_script)

    def show_panel(self, panel_id: str):
        if self.active_panel_id == panel_id and self.isVisible():
            self.hide_panel()
            return

        self.active_panel_id = panel_id
        if panel_id == "ai":
            self.title_lbl.setText("AI Assistant")
            if self.ai_view is None:
                self.ai_view = QWebEngineView()
                self.ai_layout.addWidget(self.ai_view)
            if not self.ai_view.url().isValid() or self.ai_view.url().isEmpty():
                self.ai_view.load(QUrl("https://duckduckgo.com/?q=DuckDuckGo+AI+Chat&ia=chat"))
            self.stack.setCurrentIndex(0)
        elif panel_id == "wa":
            self.title_lbl.setText("WhatsApp Web")
            if self.wa_view is None:
                self.wa_view = QWebEngineView()
                self.wa_view.loadFinished.connect(self._inject_wa_fit)
                self.wa_layout.addWidget(self.wa_view)
            if not self.wa_view.url().isValid() or self.wa_view.url().isEmpty():
                self.wa_view.load(QUrl("https://web.whatsapp.com"))
            self.stack.setCurrentIndex(1)
            if self.width() < 540:
                self.setFixedWidth(self.normal_width)
            if self.wa_view:
                self.wa_view.setZoomFactor(0.85)
                self._inject_wa_fit()
        elif panel_id == "notes":
            self.title_lbl.setText("Catatan Cepat")
            self.stack.setCurrentIndex(2)
        elif panel_id == "history":
            self.title_lbl.setText("Riwayat Penelusuran")
            self.history_widget.reload_history()
            self.stack.setCurrentIndex(3)

        self.show()

    def hide_panel(self):
        self.active_panel_id = ""
        self.hide()
        self.closed.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.pos().x() >= self.width() - 8:
            self._dragging_edge = True
            self._drag_start_x = event.globalPosition().x()
            self._drag_start_w = self.width()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging_edge:
            delta = event.globalPosition().x() - self._drag_start_x
            new_w = int(max(380, min(1050, self._drag_start_w + delta)))
            self.setFixedWidth(new_w)
            self.normal_width = new_w
            event.accept()
            return

        if event.pos().x() >= self.width() - 8:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging_edge:
            self._dragging_edge = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class SidebarWidget(QFrame):
    open_extensions_requested = pyqtSignal()
    open_settings_requested = pyqtSignal()
    toggle_split_requested = pyqtSignal()
    open_history_requested = pyqtSignal()
    summarize_page_requested = pyqtSignal()

    def __init__(self, workspace_manager: WorkspaceManager, drawer: WebPanelDrawer, parent=None):
        super().__init__(parent)
        self.ws_manager = workspace_manager
        self.drawer = drawer
        self.setFixedWidth(52)
        self.setStyleSheet("""
            SidebarWidget {
                background-color: #0b1120;
                border-right: 1px solid #1e293b;
            }
        """)
        self._build_ui()

    def refresh_theme(self, is_dark: bool):
        bg = "#0b1120" if is_dark else "#f1f5f9"
        border = "#1e293b" if is_dark else "#cbd5e1"
        self.setStyleSheet(f"""
            SidebarWidget {{
                background-color: {bg};
                border-right: 1px solid {border};
            }}
        """)

        icon_col = "#cbd5e1" if is_dark else "#475569"
        hover_bg = "#1e293b" if is_dark else "#e2e8f0"
        text_hover = "#f8fafc" if is_dark else "#0f172a"
        btn_style = f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 8px;
                color: {icon_col};
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                color: {text_hover};
            }}
            QPushButton:checked {{
                background-color: #7c3aed;
                color: white;
            }}
        """
        for b in self.findChildren(QPushButton):
            b.setStyleSheet(btn_style)
        for sb in self.findChildren(SidebarButton):
            sb.update_icon_theme(is_dark)
        if hasattr(self, "ram_hud"):
            hud_bg = "#1e293b" if is_dark else "#ffffff"
            hud_bd = "#334155" if is_dark else "#cbd5e1"
            self.ram_hud.setStyleSheet(f"""
                QFrame {{
                    background-color: {hud_bg};
                    border: 1px solid {hud_bd};
                    border-radius: 8px;
                }}
                QFrame:hover {{
                    border-color: #22c55e;
                }}
            """)
        if hasattr(self, "ram_icon_lbl"):
            icon_col_ram = "#facc15" if is_dark else "#ca8a04"
            self.ram_icon_lbl.setPixmap(get_icon("bolt", icon_col_ram, 13).pixmap(13, 13))
        if hasattr(self, "drawer") and hasattr(self.drawer, "refresh_theme"):
            self.drawer.refresh_theme(is_dark)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 12, 6, 12)
        layout.setSpacing(8)

        self.ws_btns = {}
        for ws in self.ws_manager.get_all_workspaces():
            btn = SidebarButton(ws.icon, f"Workspace: {ws.name}")
            btn.clicked.connect(lambda chk, n=ws.name: self._on_workspace_clicked(n))
            layout.addWidget(btn)
            self.ws_btns[ws.name] = btn

        self._update_active_workspace_btn()
        self.ws_manager.workspace_changed.connect(lambda o, n: self._update_active_workspace_btn())

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #334155; margin: 4px 2px;")
        layout.addWidget(sep)

        self.btn_ai = SidebarButton("ai", "AI Assistant / Chat")
        self.btn_ai.clicked.connect(lambda: self.drawer.show_panel("ai"))
        layout.addWidget(self.btn_ai)

        self.btn_summarize = SidebarButton("reader", "Ringkas Halaman Ini (Alt+A)")
        self.btn_summarize.setCheckable(False)
        self.btn_summarize.clicked.connect(self.summarize_page_requested.emit)
        layout.addWidget(self.btn_summarize)

        self.btn_wa = SidebarButton("chat", "WhatsApp Web")
        self.btn_wa.clicked.connect(lambda: self.drawer.show_panel("wa"))
        layout.addWidget(self.btn_wa)

        self.btn_notes = SidebarButton("notes", "Quick Notes & Scratchpad")
        self.btn_notes.clicked.connect(lambda: self.drawer.show_panel("notes"))
        layout.addWidget(self.btn_notes)

        self.btn_history = SidebarButton("history", "Riwayat Penelusuran & Tab Terakhir (Ctrl+H)")
        self.btn_history.clicked.connect(lambda: self.drawer.show_panel("history"))
        layout.addWidget(self.btn_history)

        self.btn_split = SidebarButton("split_view", "Mode Layar Belah (Split View Dua Tab)")
        self.btn_split.clicked.connect(self.toggle_split_requested.emit)
        layout.addWidget(self.btn_split)

        self.btn_ext = SidebarButton("puzzle", "Ekstensi Chrome & Opera")
        self.btn_ext.clicked.connect(self.open_extensions_requested.emit)
        layout.addWidget(self.btn_ext)

        layout.addStretch()

        self.ram_hud = QFrame()
        self.ram_hud.setFixedSize(40, 44)
        self.ram_hud.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ram_hud.setStyleSheet("""
            QFrame {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            QFrame:hover {
                border-color: #22c55e;
            }
        """)
        rh_layout = QVBoxLayout(self.ram_hud)
        rh_layout.setContentsMargins(2, 4, 2, 4)
        rh_layout.setSpacing(2)

        self.ram_icon_lbl = QLabel()
        self.ram_icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ram_icon_lbl.setPixmap(get_icon("bolt", "#facc15", 13).pixmap(13, 13))
        self.ram_icon_lbl.setStyleSheet("background: transparent; border: none;")
        rh_layout.addWidget(self.ram_icon_lbl)

        self.ram_val_lbl = QLabel("-- MB")
        self.ram_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ram_val_lbl.setStyleSheet(
            "font-size: 8px; font-weight: bold; color: #22c55e; background: transparent; border: none;"
        )
        rh_layout.addWidget(self.ram_val_lbl)

        self.ram_hud.mousePressEvent = self._on_ram_hud_clicked
        layout.addWidget(self.ram_hud)

        self.btn_settings = SidebarButton("settings", "Pengaturan XBrowser")
        self.btn_settings.clicked.connect(self.open_settings_requested.emit)
        layout.addWidget(self.btn_settings)

        self.drawer.closed.connect(self._on_drawer_closed)

        self._ram_timer = QTimer(self)
        self._ram_timer.timeout.connect(self._update_ram_hud)
        self._ram_timer.start(4000)
        QTimer.singleShot(500, self._update_ram_hud)

    def _update_ram_hud(self):
        from src.resource_limiter import ResourceLimiter
        limiter = ResourceLimiter.get_instance()
        mb = limiter.get_memory_usage_mb()
        col = "#22c55e" if mb < 250 else ("#eab308" if mb < 450 else "#ef4444")
        self.ram_val_lbl.setText(f"{int(mb)}M")
        self.ram_val_lbl.setStyleSheet(
            f"font-size: 8px; font-weight: bold; color: {col}; background: transparent; border: none;"
        )
        self.ram_hud.setToolTip(f"Pemakaian Memori: {int(mb)} MB (Klik untuk bersihkan RAM)")

    def _on_ram_hud_clicked(self, event):
        from src.resource_limiter import ResourceLimiter
        limiter = ResourceLimiter.get_instance()
        limiter.trim_memory()
        self.ram_val_lbl.setText("✓ OK")
        self.ram_val_lbl.setStyleSheet(
            "font-size: 8px; font-weight: bold; color: #38bdf8; background: transparent; border: none;"
        )
        QTimer.singleShot(1500, self._update_ram_hud)

    def _on_workspace_clicked(self, name: str):
        self.ws_manager.set_active_workspace(name)

    def _update_active_workspace_btn(self):
        active = self.ws_manager.active_workspace
        for n, btn in self.ws_btns.items():
            btn.setChecked(n == active)

    def _on_drawer_closed(self):
        self.btn_ai.setChecked(False)
        self.btn_wa.setChecked(False)
        self.btn_notes.setChecked(False)
        self.btn_history.setChecked(False)
