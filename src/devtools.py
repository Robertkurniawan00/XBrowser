"""
XBrowser Native Chromium Developer Tools Engine
Provides:
- Full Chromium DevTools integration (Elements, Console, Sources, Network, Performance, Application)
- Docked panel mode (Bottom / Right splitter inside active browser tab)
- Standalone floating window mode (Undock / Redock)
- Context menu 'Inspect Element' (Inspeksi Elemen) trigger
- View Page Source (view-source:URL) integration
- F12 & Ctrl+Shift+I shortcut toggles
"""

from typing import Optional, Dict

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QSplitter,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage

from src.icons import get_icon


class DevToolsDockWidget(QFrame):
    """
    Docked panel containing the Chromium DevTools view.
    """

    close_requested = pyqtSignal()
    undock_requested = pyqtSignal()
    toggle_orientation_requested = pyqtSignal()

    def __init__(
        self,
        target_view: QWebEngineView,
        orientation: Qt.Orientation = Qt.Orientation.Vertical,
        parent=None,
    ):
        super().__init__(parent)
        self.target_view = target_view
        self.orientation = orientation
        self.setObjectName("DevToolsDockFrame")
        self.setStyleSheet("""
            QFrame#DevToolsDockFrame {
                background-color: #111420;
                border-top: 2px solid #2e3549;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setFixedHeight(30)
        header.setStyleSheet("""
            QFrame {
                background-color: #161926;
                border-bottom: 1px solid #2e3549;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 3px;
            }
            QPushButton:hover {
                background-color: #2e3549;
            }
        """)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(8, 0, 6, 0)
        h_layout.setSpacing(6)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("code", "#38bdf8", 14).pixmap(14, 14))
        h_layout.addWidget(icon_lbl)

        page_title = target_view.title() or "XBrowser"
        self.title_lbl = QLabel(f"Developer Tools - {page_title}")
        self.title_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 600;")
        h_layout.addWidget(self.title_lbl, 1)

        self.btn_orient = QPushButton()
        self.btn_orient.setFixedSize(24, 24)
        self.btn_orient.setIcon(get_icon("dock", "#94a3b8", 13))
        self.btn_orient.setToolTip("Ubah Posisi Dock (Bawah / Kanan)")
        self.btn_orient.clicked.connect(self.toggle_orientation_requested.emit)
        h_layout.addWidget(self.btn_orient)

        self.btn_undock = QPushButton()
        self.btn_undock.setFixedSize(24, 24)
        self.btn_undock.setIcon(get_icon("undock", "#94a3b8", 13))
        self.btn_undock.setToolTip("Buka di Jendela Terpisah (Undock)")
        self.btn_undock.clicked.connect(self.undock_requested.emit)
        h_layout.addWidget(self.btn_undock)

        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setIcon(get_icon("close", "#cbd5e1", 13))
        self.btn_close.setToolTip("Tutup Developer Tools (F12)")
        self.btn_close.clicked.connect(self.close_requested.emit)
        h_layout.addWidget(self.btn_close)

        layout.addWidget(header)

        self.dev_tools_view = QWebEngineView(self)
        self.dev_tools_view.setStyleSheet("background-color: #181a1f;")
        layout.addWidget(self.dev_tools_view, 1)

        self.target_view.page().setDevToolsPage(self.dev_tools_view.page())

    def update_title(self, title: str):
        self.title_lbl.setText(f"Developer Tools - {title or 'XBrowser'}")

    def attach(self):
        try:
            if self.target_view and self.target_view.page() and self.dev_tools_view and self.dev_tools_view.page():
                self.target_view.page().setDevToolsPage(self.dev_tools_view.page())
        except Exception:
            pass

    def detach(self):
        try:
            if self.target_view and self.target_view.page():
                self.target_view.page().setDevToolsPage(None)
        except Exception:
            pass


class DevToolsWindow(QWidget):
    """
    Standalone floating window containing the Chromium DevTools view.
    """

    dock_requested = pyqtSignal()
    closed = pyqtSignal()

    def __init__(self, target_view: QWebEngineView, parent=None):
        super().__init__(parent)
        self.target_view = target_view
        page_title = target_view.title() or "XBrowser"
        self.setWindowTitle(f"Developer Tools - {page_title}")
        self.setWindowIcon(get_icon("code", "#38bdf8", 16))
        self.resize(960, 680)
        self.setMinimumSize(640, 480)
        self.setStyleSheet("""
            QWidget {
                background-color: #111420;
                color: #f8fafc;
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QFrame()
        bar.setFixedHeight(34)
        bar.setStyleSheet("""
            QFrame {
                background-color: #161926;
                border-bottom: 1px solid #2e3549;
            }
            QPushButton {
                background-color: #222738;
                border: 1px solid #2e3549;
                border-radius: 5px;
                color: #cbd5e1;
                font-size: 11px;
                padding: 3px 10px;
            }
            QPushButton:hover {
                background-color: #2e3549;
                color: #ffffff;
            }
        """)
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(10, 0, 8, 0)
        b_layout.setSpacing(8)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("code", "#38bdf8", 16).pixmap(16, 16))
        b_layout.addWidget(icon_lbl)

        self.title_lbl = QLabel(f"Developer Tools (Chromium Engine) - {page_title}")
        self.title_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: bold;")
        b_layout.addWidget(self.title_lbl, 1)

        btn_dock = QPushButton("Sematkan ke Browser (Dock)")
        btn_dock.setIcon(get_icon("dock", "#38bdf8", 12))
        btn_dock.clicked.connect(self.dock_requested.emit)
        b_layout.addWidget(btn_dock)

        layout.addWidget(bar)

        self.dev_tools_view = QWebEngineView(self)
        self.dev_tools_view.setStyleSheet("background-color: #181a1f;")
        layout.addWidget(self.dev_tools_view, 1)

        self.target_view.page().setDevToolsPage(self.dev_tools_view.page())

    def update_title(self, title: str):
        self.setWindowTitle(f"Developer Tools - {title or 'XBrowser'}")
        self.title_lbl.setText(f"Developer Tools (Chromium Engine) - {title or 'XBrowser'}")

    def closeEvent(self, event):
        try:
            if self.target_view and self.target_view.page():
                self.target_view.page().setDevToolsPage(None)
        except Exception:
            pass
        self.closed.emit()
        super().closeEvent(event)


class DevToolsManager:
    """
    Singleton coordinator for Developer Tools across all tabs.
    """

    _instance: Optional["DevToolsManager"] = None

    @classmethod
    def get_instance(cls) -> "DevToolsManager":
        if cls._instance is None:
            cls._instance = DevToolsManager()
        return cls._instance

    def __init__(self):
        self._states: Dict[int, dict] = {}

    def is_open(self, view: QWebEngineView) -> bool:
        vid = id(view)
        state = self._states.get(vid)
        if not state:
            return False
        return bool(state.get("is_open", False))

    def toggle_devtools(self, view: QWebEngineView, main_window=None):
        if self.is_open(view):
            self.close_devtools(view)
        else:
            self.open_devtools(view, main_window, docked=True)

    def open_devtools(self, view: QWebEngineView, main_window=None, docked: bool = True):
        vid = id(view)
        state = self._states.get(vid, {})

        if docked:
            if state.get("window"):
                state["window"].close()
                state["window"] = None

            dock = state.get("dock")
            if not dock:
                splitter = state.get("splitter")
                orient = state.get("orientation", Qt.Orientation.Vertical)
                dock = DevToolsDockWidget(view, orientation=orient)
                dock.close_requested.connect(lambda _=False, v=view: self.close_devtools(v))
                dock.undock_requested.connect(lambda _=False, v=view, mw=main_window: self.undock_devtools(v, mw))
                dock.toggle_orientation_requested.connect(lambda _=False, v=view, mw=main_window: self.toggle_orientation(v, mw))
                view.titleChanged.connect(dock.update_title)

                if splitter:
                    splitter.addWidget(dock)
                    total = splitter.height() if orient == Qt.Orientation.Vertical else splitter.width()
                    if total > 100:
                        splitter.setSizes([int(total * 0.6), int(total * 0.4)])

                state["dock"] = dock
                state["view"] = view
            else:
                dock.attach()

            dock.show()
            state["is_open"] = True
            self._states[vid] = state
        else:
            self.undock_devtools(view, main_window)

    def undock_devtools(self, view: QWebEngineView, main_window=None):
        vid = id(view)
        state = self._states.get(vid, {})

        if state.get("dock"):
            state["dock"].detach()
            state["dock"].hide()

        win = state.get("window")
        if not win:
            win = DevToolsWindow(view)
            win.dock_requested.connect(lambda _=False, v=view, mw=main_window: self.open_devtools(v, mw, docked=True))
            win.closed.connect(lambda v=view: self._on_window_closed(v))
            view.titleChanged.connect(win.update_title)
            state["window"] = win

        win.show()
        win.raise_()
        win.activateWindow()
        state["is_open"] = True
        self._states[vid] = state

    def toggle_orientation(self, view: QWebEngineView, main_window=None):
        vid = id(view)
        state = self._states.get(vid)
        if not state or not state.get("splitter"):
            return
        splitter = state["splitter"]
        cur_orient = splitter.orientation()
        new_orient = Qt.Orientation.Horizontal if cur_orient == Qt.Orientation.Vertical else Qt.Orientation.Vertical
        splitter.setOrientation(new_orient)
        state["orientation"] = new_orient

    def inspect_element(self, view: QWebEngineView, main_window=None):
        if not self.is_open(view):
            self.open_devtools(view, main_window, docked=True)
        view.page().triggerAction(QWebEnginePage.WebAction.InspectElement)

    def close_devtools(self, view: QWebEngineView):
        vid = id(view)
        state = self._states.get(vid)
        if not state:
            return
        state["is_open"] = False
        if state.get("dock"):
            state["dock"].detach()
            state["dock"].hide()
        if state.get("window"):
            state["window"].close()
            state["window"] = None
        try:
            view.page().setDevToolsPage(None)
        except Exception:
            pass

    def register_splitter(self, view: QWebEngineView, splitter: QSplitter):
        vid = id(view)
        state = self._states.get(vid, {})
        state["splitter"] = splitter
        state["view"] = view
        self._states[vid] = state

    def handle_view_destroyed(self, view: QWebEngineView):
        vid = id(view)
        try:
            if vid in self._states:
                state = self._states.pop(vid)
                if state.get("window"):
                    state["window"].close()
        except Exception:
            pass

    def _on_window_closed(self, view: QWebEngineView):
        vid = id(view)
        state = self._states.get(vid)
        if state:
            state["window"] = None
            state["is_open"] = False
