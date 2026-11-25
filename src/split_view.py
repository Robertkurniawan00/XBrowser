"""
XBrowser Dual-Tab Split View (Layar Belah Multitasking)
Provides:
- Edge/Arc-style side-by-side browsing within a single tab
- Smooth resizable draggable divider (QSplitter)
- Independent navigation, URL entry, and controls for the second pane
- Quick Swap (Left <-> Right) and Close Split buttons
- Focus tracking for active omnibox synchronization
"""

from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QSplitter,
    QFrame,
)
from PyQt6.QtWebEngineCore import QWebEngineProfile

from src.icons import get_icon


class SplitViewWidget(QWidget):
    close_requested = pyqtSignal()
    active_view_changed = pyqtSignal(object)

    def __init__(self, primary_view, profile: QWebEngineProfile, tor_engine, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.tor_engine = tor_engine
        self.primary_view = primary_view
        self.secondary_view = None
        self.active_sub_view = primary_view
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self.splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #1e293b;
                width: 4px;
            }
            QSplitter::handle:hover {
                background-color: #7c3aed;
            }
        """)

        self.left_container = QWidget()
        left_layout = QVBoxLayout(self.left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self.primary_view)
        self.splitter.addWidget(self.left_container)

        self.right_container = QWidget()
        right_layout = QVBoxLayout(self.right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.right_toolbar = QFrame()
        self.right_toolbar.setFixedHeight(34)
        self.right_toolbar.setStyleSheet(
            "background-color: #0f172a; border-bottom: 1px solid #1e293b; padding: 0 4px;"
        )
        tb_layout = QHBoxLayout(self.right_toolbar)
        tb_layout.setContentsMargins(6, 2, 6, 2)
        tb_layout.setSpacing(6)

        split_badge = QLabel("SPLIT VIEW")
        split_badge.setStyleSheet(
            "font-size: 10px; font-weight: bold; color: #a78bfa; background-color: rgba(124, 58, 237, 0.2); border-radius: 4px; padding: 2px 6px;"
        )
        tb_layout.addWidget(split_badge)

        self.url_input2 = QLineEdit()
        self.url_input2.setPlaceholderText("Ketik URL atau cari untuk layar kedua...")
        self.url_input2.setStyleSheet("""
            QLineEdit {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 12px;
                color: #f8fafc;
                padding: 2px 10px;
                font-size: 11px;
            }
            QLineEdit:focus {
                border-color: #7c3aed;
            }
        """)
        self.url_input2.returnPressed.connect(self._navigate_secondary)
        tb_layout.addWidget(self.url_input2, 1)

        self.swap_btn = QPushButton()
        self.swap_btn.setFixedSize(26, 26)
        self.swap_btn.setIcon(get_icon("reload", "#94a3b8", 14))
        self.swap_btn.setToolTip("Tukar Posisi Layar Kiri & Kanan")
        self.swap_btn.setStyleSheet("background: transparent; border: none; border-radius: 4px;")
        self.swap_btn.clicked.connect(self._swap_views)
        tb_layout.addWidget(self.swap_btn)

        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setIcon(get_icon("close", "#ef4444", 14))
        self.close_btn.setToolTip("Tutup Mode Layar Belah")
        self.close_btn.setStyleSheet("background: transparent; border: none; border-radius: 4px;")
        self.close_btn.clicked.connect(self.close_requested.emit)
        tb_layout.addWidget(self.close_btn)

        right_layout.addWidget(self.right_toolbar)

        from src.web_view import BrowserWebView
        self.secondary_view = BrowserWebView(self.profile, self.tor_engine, self)
        tab_w = getattr(self.primary_view, "tab_widget", None)
        self.secondary_view.tab_widget = tab_w
        if tab_w:
            self.secondary_view.new_tab_requested.connect(tab_w.add_new_tab)
            self.secondary_view.internal_scheme_requested.connect(tab_w.internal_scheme_requested.emit)
            self.secondary_view.fullscreen_requested.connect(tab_w.fullscreen_requested.emit)

        self.secondary_view.setUrl(QUrl("https://duckduckgo.com"))
        self.secondary_view.urlChanged.connect(lambda u: self.url_input2.setText(u.toString()))
        right_layout.addWidget(self.secondary_view, 1)

        self.splitter.addWidget(self.right_container)
        self.splitter.setSizes([600, 600])
        layout.addWidget(self.splitter)

        app = QApplication.instance()
        if app:
            app.focusChanged.connect(self._on_app_focus_changed)

    def _on_app_focus_changed(self, old, new):
        if not new:
            return
        if self.primary_view and (new == self.primary_view or self.primary_view.isAncestorOf(new)):
            self.active_sub_view = self.primary_view
            self.active_view_changed.emit(self.primary_view)
        elif self.secondary_view and (new == self.secondary_view or self.secondary_view.isAncestorOf(new)):
            self.active_sub_view = self.secondary_view
            self.active_view_changed.emit(self.secondary_view)

    def cleanup(self):
        app = QApplication.instance()
        if app:
            try:
                app.focusChanged.disconnect(self._on_app_focus_changed)
            except Exception:
                pass

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)

    def _navigate_secondary(self):
        text = self.url_input2.text().strip()
        if not text:
            return
        if text.startswith("http://") or text.startswith("https://") or text.startswith("xbrowser://"):
            url = text
        elif "." in text and " " not in text:
            url = f"https://{text}"
        else:
            url = f"https://duckduckgo.com/?q={text}"
        self.secondary_view.setUrl(QUrl(url))

    def _swap_views(self):
        left_w = self.splitter.widget(0)
        right_w = self.splitter.widget(1)
        if left_w and right_w:
            sizes = self.splitter.sizes()
            self.splitter.insertWidget(0, right_w)
            self.splitter.setSizes(sizes)

    def get_current_view(self):
        return self.active_sub_view if self.active_sub_view else self.primary_view
