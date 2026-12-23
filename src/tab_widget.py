"""
XBrowser Tab Management & Tab Bar
Matches Screenshot 3 Chrome Integrated Titlebar Design:
- Tab Search (⌄) button
- Clean rounded tabs with favicon, title, hover effects, and close (×) button
- Add New Tab (+) button
- Dynamic favicon and title updates
- Multi-workspace isolation
- Audio playing indicator with instant mute toggle
"""

import time
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QUrl, QSize, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QStackedWidget, QFrame, QSplitter, QScrollArea
)
from PyQt6.QtGui import QIcon
from PyQt6.QtWebEngineCore import QWebEngineProfile

from src.web_view import BrowserWebView
from src.tor_engine import TorEngine
from src.workspaces import WorkspaceManager
from src.icons import get_icon
from src.devtools import DevToolsManager
from src.memory_saver import MemorySaverManager


_SHARED_GLASS_ENGINE = None


def _get_shared_glass_engine():
    global _SHARED_GLASS_ENGINE
    if _SHARED_GLASS_ENGINE is None:
        from src.fluent_glass import FluentGlassEngine
        _SHARED_GLASS_ENGINE = FluentGlassEngine()
    return _SHARED_GLASS_ENGINE


class TabButton(QFrame):
    clicked = pyqtSignal()
    close_requested = pyqtSignal()
    mute_toggled = pyqtSignal()

    def __init__(self, title: str = "New tab", is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.is_active = False
        self.is_audible = False
        self.is_sleeping = False
        self.is_dark = is_dark
        self.raw_title = title

        self.setFixedHeight(34)
        self.setMinimumWidth(120)
        self.setMaximumWidth(220)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._build_ui(title)
        self._setup_style()

    def _setup_style(self) -> None:
        glass = _get_shared_glass_engine()
        style = glass.get_tab_style(self.is_active, self.is_dark)
        bg = style["bg"]
        border = style["border"]
        color = style["color"]

        active_radius = (
            "border-top-left-radius: 10px; border-top-right-radius: 10px; "
            "border-bottom-left-radius: 0px; border-bottom-right-radius: 0px;"
        )
        inactive_radius = "border-radius: 8px;"
        radius = active_radius if self.is_active else inactive_radius
        hover_bg = "rgba(255, 255, 255, 0.18)" if self.is_dark else "rgba(0, 0, 0, 0.08)"

        self.setStyleSheet(f"""
            TabButton {{
                background-color: {bg};
                border: {border};
                {radius}
                color: {color};
            }}
            TabButton:hover {{
                background-color: {bg if self.is_active else hover_bg};
            }}
        """)

        if hasattr(self, "title_lbl"):
            if self.is_sleeping:
                sleep_col = "#94a3b8" if self.is_dark else "#64748b"
                self.title_lbl.setStyleSheet(
                    f"font-size: 12px; font-weight: 400; font-style: italic; color: {sleep_col}; background: transparent;"
                )
            else:
                weight = "600" if self.is_active else "500"
                self.title_lbl.setStyleSheet(
                    f"font-size: 12px; font-weight: {weight}; color: {color}; background: transparent;"
                )

        if hasattr(self, "close_btn"):
            close_col = "#94a3b8" if self.is_dark else "#64748b"
            self.close_btn.setIcon(get_icon("close", close_col, 12))

    def _build_ui(self, title: str) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 6, 0)
        layout.setSpacing(6)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setPixmap(get_icon("globe", "#94a3b8", 16).pixmap(16, 16))
        layout.addWidget(self.icon_lbl)

        self.snooze_lbl = QLabel()
        self.snooze_lbl.setFixedSize(14, 14)
        self.snooze_lbl.setPixmap(get_icon("moon", "#94a3b8", 12).pixmap(12, 12))
        self.snooze_lbl.setStyleSheet("background: transparent;")
        self.snooze_lbl.setToolTip("Tab ini tertidur untuk menghemat RAM (Klik untuk membangunkan)")
        self.snooze_lbl.setAccessibleName("Tab tertidur")
        self.snooze_lbl.hide()
        layout.addWidget(self.snooze_lbl)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 500;")
        layout.addWidget(self.title_lbl, 1)

        self.audio_btn = QPushButton()
        self.audio_btn.setFixedSize(18, 18)
        self.audio_btn.setIcon(get_icon("speaker", "#22c55e", 14))
        self.audio_btn.setIconSize(QSize(14, 14))
        self.audio_btn.setStyleSheet("background: transparent; border: none;")
        self.audio_btn.setToolTip("Bisukan / Nyalakan Suara Tab")
        self.audio_btn.setAccessibleName("Kontrol suara tab")
        self.audio_btn.hide()
        self.audio_btn.clicked.connect(self.mute_toggled.emit)
        layout.addWidget(self.audio_btn)

        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(20, 20)
        self.close_btn.setIcon(get_icon("close", "#94a3b8", 12))
        self.close_btn.setIconSize(QSize(12, 12))
        self.close_btn.setToolTip("Tutup Tab (Ctrl+W)")
        self.close_btn.setAccessibleName("Tutup tab")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 10px;
            }
            QPushButton:hover {
                background-color: #ef4444;
            }
        """)
        self.close_btn.clicked.connect(self.close_requested.emit)
        layout.addWidget(self.close_btn)

    def set_title(self, title: str) -> None:
        self.raw_title = title
        short = title if len(title) <= 20 else title[:18] + "..."
        self.title_lbl.setText(short)
        if self.is_sleeping:
            self.setToolTip(f"{title} (Tertidur - Klik untuk membangunkan)")
        else:
            self.setToolTip(title)
        self.setAccessibleName(title)

    def set_icon(self, icon: QIcon) -> None:
        if not icon.isNull():
            self.icon_lbl.setPixmap(icon.pixmap(16, 16))
        else:
            self.icon_lbl.setPixmap(get_icon("globe", "#94a3b8", 16).pixmap(16, 16))

    def set_active(self, active: bool) -> None:
        self.is_active = active
        self._setup_style()

    def set_sleeping(self, sleeping: bool) -> None:
        self.is_sleeping = sleeping
        if hasattr(self, "snooze_lbl"):
            if sleeping:
                self.snooze_lbl.show()
            else:
                self.snooze_lbl.hide()
        self._setup_style()
        if sleeping:
            self.setToolTip(f"{self.raw_title} (Tertidur - Klik untuk membangunkan)")
        else:
            self.setToolTip(self.raw_title)

    def set_audible(self, audible: bool) -> None:
        self.is_audible = audible
        if audible:
            self.audio_btn.show()
        else:
            self.audio_btn.hide()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.close_requested.emit()
        super().mousePressEvent(event)


class BrowserTabWidget(QWidget):
    """
    Coordinates browser tabs and active web views.
    Exposes `tab_bar_frame` to be embedded directly into MainWindow's frameless titlebar.

    Workspace Session Isolation:
    Each workspace (Personal, Tor Privacy, Work & Tools) uses a dedicated
    QWebEngineProfile passed in via `profiles_map`. Cookie stores, localStorage,
    and HTTP caches are fully separated between workspaces.
    """

    current_changed = pyqtSignal(int)
    tab_count_changed = pyqtSignal(int)
    tab_search_requested = pyqtSignal()
    internal_scheme_requested = pyqtSignal(str)
    fullscreen_requested = pyqtSignal(bool)

    def __init__(
        self,
        profile: QWebEngineProfile,
        tor_engine: TorEngine,
        ws_manager: WorkspaceManager,
        parent=None,
        profiles_map: Optional[dict] = None,
    ):
        super().__init__(parent)
        self.profile = profile
        self.profiles_map = profiles_map if profiles_map else {}
        self.tor_engine = tor_engine
        self.ws_manager = ws_manager
        self.tabs_data = []
        self.recently_closed_tabs = []
        self.is_dark = True

        self.memory_saver = MemorySaverManager.get_instance(self)
        self.ws_manager.workspace_changed.connect(self._on_workspace_changed)
        self._build_ui()

    def set_dark_mode(self, is_dark: bool) -> None:
        self.is_dark = is_dark
        btn_col = "#f8fafc" if is_dark else "#1e293b"
        search_bg = "#1e293b" if is_dark else "#ffffff"
        search_border = "#334155" if is_dark else "#cbd5e1"
        search_hover = "#334155" if is_dark else "#e2e8f0"

        self.tab_search_btn.setIcon(get_icon("chevron_down", btn_col, 14))
        self.tab_search_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {search_bg};
                border: 1px solid {search_border};
                border-radius: 8px;
            }}
            QPushButton:hover {{
                background-color: {search_hover};
            }}
        """)

        new_hover = "#334155" if is_dark else "#e2e8f0"
        self.new_tab_btn.setIcon(get_icon("plus", btn_col, 14))
        self.new_tab_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 14px;
            }}
            QPushButton:hover {{
                background-color: {new_hover};
            }}
        """)

        for item in self.tabs_data:
            if "btn" in item and item["btn"]:
                item["btn"].is_dark = is_dark
                item["btn"]._setup_style()

    def _build_ui(self) -> None:
        self.tab_bar_frame = QFrame()
        self.tab_bar_frame.setFixedHeight(40)
        self.tab_bar_frame.setStyleSheet("background: transparent; border: none;")

        tb_layout = QHBoxLayout(self.tab_bar_frame)
        tb_layout.setContentsMargins(6, 4, 4, 0)
        tb_layout.setSpacing(4)

        self.tab_search_btn = QPushButton()
        self.tab_search_btn.setFixedSize(28, 28)
        self.tab_search_btn.setIcon(get_icon("chevron_down", "#94a3b8", 14))
        self.tab_search_btn.setIconSize(QSize(14, 14))
        self.tab_search_btn.setToolTip("Cari Tab (Tab Search)")
        self.tab_search_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #334155;
            }
        """)
        self.tab_search_btn.clicked.connect(self.tab_search_requested.emit)
        tb_layout.addWidget(self.tab_search_btn)

        self.vertical_toggle_btn = QPushButton()
        self.vertical_toggle_btn.setFixedSize(28, 28)
        self.vertical_toggle_btn.setIcon(get_icon("split", "#94a3b8", 14))
        self.vertical_toggle_btn.setIconSize(QSize(14, 14))
        self.vertical_toggle_btn.setToolTip("Alihkan Mode Tab Vertikal (Ctrl+Shift+V)")
        self.vertical_toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #334155;
            }
        """)
        self.vertical_toggle_btn.clicked.connect(self.toggle_vertical_tabs)
        tb_layout.addWidget(self.vertical_toggle_btn)

        self.tabs_container = QWidget()
        self.tabs_layout = QHBoxLayout(self.tabs_container)
        self.tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs_layout.setSpacing(2)
        tb_layout.addWidget(self.tabs_container)

        self.new_tab_btn = QPushButton()
        self.new_tab_btn.setFixedSize(28, 28)
        self.new_tab_btn.setIcon(get_icon("plus", "#cbd5e1", 14))
        self.new_tab_btn.setIconSize(QSize(14, 14))
        self.new_tab_btn.setToolTip("Tab Baru (Ctrl+T)")
        self.new_tab_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 14px;
            }
            QPushButton:hover {
                background-color: #334155;
            }
        """)
        self.new_tab_btn.clicked.connect(lambda: self.add_new_tab())
        tb_layout.addWidget(self.new_tab_btn)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.is_vertical_mode = False
        self.vertical_panel = QFrame()
        self.vertical_panel.setFixedWidth(210)
        self.vertical_panel.setStyleSheet("background-color: #0b0f19; border-right: 1px solid #1e293b;")
        vp_layout = QVBoxLayout(self.vertical_panel)
        vp_layout.setContentsMargins(6, 6, 6, 6)
        vp_layout.setSpacing(6)

        vp_hdr = QHBoxLayout()
        vp_hdr.setContentsMargins(4, 2, 4, 2)
        vp_lbl = QLabel("Tab Vertikal")
        vp_lbl.setStyleSheet(
            "font-size: 11px; font-weight: bold; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px;"
        )
        vp_hdr.addWidget(vp_lbl)
        vp_hdr.addStretch()

        self.vp_new_tab_btn = QPushButton()
        self.vp_new_tab_btn.setFixedSize(24, 24)
        self.vp_new_tab_btn.setIcon(get_icon("plus", "#cbd5e1", 12))
        self.vp_new_tab_btn.setToolTip("Tab Baru (Ctrl+T)")
        self.vp_new_tab_btn.setStyleSheet("background: #1e293b; border: 1px solid #334155; border-radius: 6px;")
        self.vp_new_tab_btn.clicked.connect(lambda: self.add_new_tab())
        vp_hdr.addWidget(self.vp_new_tab_btn)

        self.vp_close_mode_btn = QPushButton()
        self.vp_close_mode_btn.setFixedSize(24, 24)
        self.vp_close_mode_btn.setIcon(get_icon("chevron_left", "#94a3b8", 12))
        self.vp_close_mode_btn.setToolTip("Kembali ke Tab Horizontal (Ctrl+Shift+V)")
        self.vp_close_mode_btn.setStyleSheet("background: #1e293b; border: 1px solid #334155; border-radius: 6px;")
        self.vp_close_mode_btn.clicked.connect(self.toggle_vertical_tabs)
        vp_hdr.addWidget(self.vp_close_mode_btn)
        vp_layout.addLayout(vp_hdr)

        self.vert_scroll = QScrollArea()
        self.vert_scroll.setWidgetResizable(True)
        self.vert_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.vert_tabs_container = QWidget()
        self.vert_tabs_container.setStyleSheet("background: transparent;")
        self.vert_tabs_layout = QVBoxLayout(self.vert_tabs_container)
        self.vert_tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.vert_tabs_layout.setSpacing(4)
        self.vert_tabs_layout.addStretch()
        self.vert_scroll.setWidget(self.vert_tabs_container)
        vp_layout.addWidget(self.vert_scroll, 1)

        self.vertical_panel.hide()
        main_layout.addWidget(self.vertical_panel)

        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack, 1)

        self.add_new_tab()

    def add_new_tab(
        self,
        url: Optional[QUrl] = None,
        workspace: str = "",
        load_start: bool = True,
    ) -> BrowserWebView:
        ws = workspace if workspace else self.ws_manager.active_workspace
        profile = self.profiles_map.get(ws, self.profile)

        view = BrowserWebView(profile, self.tor_engine, self)
        view.tab_widget = self
        btn = TabButton("New tab", is_dark=self.is_dark)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(3)
        splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #2e3549;
            }
            QSplitter::handle:hover {
                background-color: #38bdf8;
            }
        """)
        splitter.addWidget(view)
        DevToolsManager.get_instance().register_splitter(view, splitter)

        tab_idx = len(self.tabs_data)
        initial_url = url.toString() if (url and url.isValid()) else ""
        tab_info = {
            "view": view,
            "btn": btn,
            "ws": ws,
            "container": splitter,
            "last_url": initial_url,
            "last_active_time": time.time(),
            "is_sleeping": False,
        }
        self.tabs_data.append(tab_info)

        if self.is_vertical_mode:
            self.vert_tabs_layout.insertWidget(tab_idx, btn)
            btn.setMinimumWidth(190)
            btn.setMaximumWidth(200)
        else:
            self.tabs_layout.addWidget(btn)

        self.stack.addWidget(splitter)

        btn.clicked.connect(lambda idx=tab_idx: self.switch_to_tab(idx))
        btn.close_requested.connect(lambda idx=tab_idx: self.close_tab(idx))
        btn.mute_toggled.connect(lambda v=view: v.page().setAudioMuted(not v.page().isAudioMuted()))

        view.urlChanged.connect(lambda u, t=tab_info: self._on_tab_url_changed(u, t))
        view.titleChanged.connect(lambda title, b=btn: b.set_title(title))
        view.iconChanged.connect(lambda icon, b=btn: b.set_icon(icon))
        view.audio_state_changed.connect(lambda aud, b=btn: b.set_audible(aud))
        view.new_tab_requested.connect(lambda u: self.add_new_tab(u))
        view.internal_scheme_requested.connect(lambda s, v=view: self._handle_tab_internal_scheme(s, v))
        view.fullscreen_requested.connect(self.fullscreen_requested.emit)

        if url and url.isValid():
            view.load(url)
        elif load_start:
            view.load_start_page()

        self.switch_to_tab(tab_idx)
        self.tab_count_changed.emit(len(self.tabs_data))
        return view

    def switch_to_tab(self, index: int) -> None:
        if not (0 <= index < len(self.tabs_data)):
            return
        info = self.tabs_data[index]
        info["last_active_time"] = time.time()
        if info.get("is_sleeping", False):
            self.memory_saver.wake_tab(index)

        self.stack.setCurrentWidget(info["container"])
        for idx, item in enumerate(self.tabs_data):
            item["btn"].set_active(idx == index)
        self.current_changed.emit(index)

    def close_tab(self, index: int) -> None:
        if len(self.tabs_data) <= 1:
            info = self.tabs_data[0]
            if info.get("split_view"):
                self.close_split_view(0)
            info["view"].load_start_page()
            return

        if not (0 <= index < len(self.tabs_data)):
            return

        info = self.tabs_data.pop(index)
        url_str = info["view"].url().toString()
        if not url_str or url_str == "about:blank":
            url_str = info.get("last_url", "")
        title_str = info["view"].title() or info["btn"].raw_title
        if url_str and url_str != "about:blank" and not url_str.startswith("xbrowser://speeddial"):
            self.recently_closed_tabs.append({"url": url_str, "title": title_str})
            if len(self.recently_closed_tabs) > 30:
                self.recently_closed_tabs.pop(0)

        if info.get("split_view"):
            try:
                info["split_view"].cleanup()
                info["split_view"].deleteLater()
            except Exception:
                pass

        DevToolsManager.get_instance().handle_view_destroyed(info["view"])

        if self.is_vertical_mode:
            self.vert_tabs_layout.removeWidget(info["btn"])
        else:
            self.tabs_layout.removeWidget(info["btn"])
        info["btn"].deleteLater()
        self.stack.removeWidget(info["container"])
        info["container"].deleteLater()
        info["view"].deleteLater()

        try:
            QTimer.singleShot(
                150,
                lambda: self.memory_saver.limiter.trim_memory() if hasattr(self, "memory_saver") else None,
            )
        except Exception:
            pass

        try:
            from src.privacy_engine import TabCookieCleaner
            TabCookieCleaner.clean_cookies_for_url(info["view"].page().profile(), url_str)
        except Exception:
            pass

        for new_idx, item in enumerate(self.tabs_data):
            try:
                item["btn"].clicked.disconnect()
                item["btn"].close_requested.disconnect()
            except Exception:
                pass
            item["btn"].clicked.connect(lambda i=new_idx: self.switch_to_tab(i))
            item["btn"].close_requested.connect(lambda i=new_idx: self.close_tab(i))

        next_idx = max(0, index - 1)
        self.switch_to_tab(next_idx)
        self.tab_count_changed.emit(len(self.tabs_data))

    def toggle_vertical_tabs(self) -> None:
        """Toggles between horizontal integrated titlebar tabs and vertical tabs."""
        self.is_vertical_mode = not self.is_vertical_mode
        if self.is_vertical_mode:
            self.tabs_container.hide()
            self.new_tab_btn.hide()
            self.vertical_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: #7c3aed;
                    border: 1px solid #a78bfa;
                    border-radius: 8px;
                }
            """)
            self.vertical_panel.show()
            for idx, item in enumerate(self.tabs_data):
                btn = item["btn"]
                self.tabs_layout.removeWidget(btn)
                self.vert_tabs_layout.insertWidget(idx, btn)
                btn.setMinimumWidth(190)
                btn.setMaximumWidth(200)
        else:
            self.vertical_panel.hide()
            self.vertical_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: #1e293b;
                    border: 1px solid #334155;
                    border-radius: 8px;
                }
                QPushButton:hover {
                    background-color: #334155;
                }
            """)
            self.tabs_container.show()
            self.new_tab_btn.show()
            for item in self.tabs_data:
                btn = item["btn"]
                self.vert_tabs_layout.removeWidget(btn)
                self.tabs_layout.addWidget(btn)
                btn.setMinimumWidth(120)
                btn.setMaximumWidth(220)

    def reopen_closed_tab(self) -> Optional[BrowserWebView]:
        """Reopens the most recently closed tab (Ctrl+Shift+T)."""
        if not self.recently_closed_tabs:
            return None
        last_tab = self.recently_closed_tabs.pop()
        url_str = last_tab.get("url", "")
        if url_str:
            return self.add_new_tab(QUrl(url_str))
        return None

    def toggle_split_view(self, index: Optional[int] = None) -> None:
        """Toggles Edge-style Dual-Tab Split View for the specified tab (or active tab)."""
        if index is None:
            index = self.stack.currentIndex()
        if not (0 <= index < len(self.tabs_data)):
            return

        info = self.tabs_data[index]
        if info.get("split_view"):
            self.close_split_view(index)
            return

        from src.split_view import SplitViewWidget
        ws_profile = self.profiles_map.get(info.get("ws"), self.profile) if hasattr(self, "profiles_map") else self.profile
        split = SplitViewWidget(info["view"], ws_profile, self.tor_engine, self)
        info["split_view"] = split
        info["container"].insertWidget(0, split)
        split.close_requested.connect(
            lambda _info=info: self.close_split_view(self.tabs_data.index(_info))
            if _info in self.tabs_data
            else None
        )

    def close_split_view(self, index: int) -> None:
        """Restores single-view state on the specified tab."""
        if not (0 <= index < len(self.tabs_data)):
            return
        info = self.tabs_data[index]
        split = info.get("split_view")
        if not split:
            return

        split.cleanup()
        try:
            split.left_container.layout().removeWidget(info["view"])
        except Exception:
            pass
        info["container"].insertWidget(0, info["view"])
        info["view"].show()
        info["split_view"] = None
        split.deleteLater()

    def get_current_view(self) -> Optional[BrowserWebView]:
        idx = self.stack.currentIndex()
        if 0 <= idx < len(self.tabs_data):
            info = self.tabs_data[idx]
            if info.get("split_view"):
                return info["split_view"].get_current_view()
            return info["view"]
        return None

    def _on_workspace_changed(self, old_ws: str, new_ws: str) -> None:
        has_visible = False
        first_visible_idx = -1
        for idx, item in enumerate(self.tabs_data):
            if item["ws"] == new_ws:
                item["btn"].show()
                has_visible = True
                if first_visible_idx == -1:
                    first_visible_idx = idx
            else:
                item["btn"].hide()

        if not has_visible:
            self.add_new_tab(workspace=new_ws)
        elif first_visible_idx >= 0:
            self.switch_to_tab(first_visible_idx)

    def refresh_tab_styles(self) -> None:
        for item in self.tabs_data:
            if "btn" in item and item["btn"]:
                item["btn"]._setup_style()

    def _on_tab_url_changed(self, url: QUrl, tab_info: dict) -> None:
        u_str = url.toString()
        if not u_str.startswith("xbrowser://sleeping-tab"):
            tab_info["last_url"] = u_str
        if tab_info.get("btn") and getattr(tab_info["btn"], "is_active", False):
            tab_info["last_active_time"] = time.time()

    def _handle_tab_internal_scheme(self, scheme_str: str, view_or_index=None) -> None:
        if scheme_str.startswith("xbrowser://wake-tab"):
            if isinstance(view_or_index, int):
                idx = view_or_index
            else:
                idx = next((i for i, t in enumerate(self.tabs_data) if t.get("view") == view_or_index), -1)
            if idx >= 0:
                self.wake_tab(idx)
            return
        self.internal_scheme_requested.emit(scheme_str)

    def snooze_tab(self, index: int) -> bool:
        return self.memory_saver.snooze_tab(index)

    def wake_tab(self, index: int) -> bool:
        return self.memory_saver.wake_tab(index)

    def snooze_background_tabs(self) -> int:
        return self.memory_saver.snooze_all_background()

    def wake_all_tabs(self) -> int:
        return self.memory_saver.wake_all()

    def get_sleeping_tab_count(self) -> int:
        return self.memory_saver.get_sleeping_count()
