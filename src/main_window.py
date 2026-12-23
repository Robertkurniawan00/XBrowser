"""
XBrowser Main Application Window
Integrates Tor Browser, Brave, and Opera into one cohesive interface with:
- Chrome Screenshot 3 Frameless Integrated Titlebar (Tab search ⌄, Tabs, +, Drag area, —, ▢, ✕)
- Chrome Screenshot 2 Modern 3-Dot Overflow Menu
- X-Defender Real-Time Antivirus Scanner & Security Center
- Process Lasso ProBalance Thread Priority & RAM Working Set Optimizer
- Custom Proxy & VPN Manager (SOCKS5, HTTP, HTTPS, Country Presets)
- Interactive Speed Dial Add/Delete Tiles & Wallpaper Customizer
- High-DPI Normalized Web Engine Zoom
- Advanced Features (DoH, Tab Groups, Bookmark Bar, Clear Data, History, Media Sniffer, Command Palette, etc.)
"""

import os
import sys
import urllib.parse
from typing import Optional

from PyQt6.QtCore import Qt, QUrl, QPoint, pyqtSignal, QSize, QEvent, QTimer
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLineEdit,
    QPushButton, QLabel, QProgressBar, QFrame, QMessageBox,
    QInputDialog, QFileDialog, QSizePolicy
)
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut, QGuiApplication
from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEngineDownloadRequest, QWebEngineSettings

from src.settings import SettingsManager, SEARCH_ENGINES
from src.theme import ThemeManager
from src.tor_engine import TorEngine, TorCircuitDialog
from src.shields import BraveShieldsInterceptor, ShieldsPopover, get_brave_adblock_script
from src.youtube_adblock import get_youtube_adblock_script
from src.media_player import get_media_compatibility_script
from src.privacy_engine import (
    get_webrtc_guard_script,
    get_letterboxing_script,
    get_farbling_script,
    TabCookieCleaner,
)
from src.workspaces import WorkspaceManager
from src.sidebar import SidebarWidget, WebPanelDrawer
from src.tab_widget import BrowserTabWidget
from src.extensions import ExtensionEngine, ExtensionPopupDialog
from src.extension_manager import ExtensionManagerDialog
from src.extensions_menu import ExtensionsMenuPopup
from src.icons import get_icon
from src.chrome_menu import ChromeMenuPopup
from src.devtools import DevToolsManager
from src.process_lasso import ProcessLassoProBalance, ProcessLassoDialog
from src.fluent_glass import FluentGlassEngine
from src.appearance_studio import AppearanceStudioDialog
from src.features_hub import BookmarkBar, TabSearchDialog
from src.pip_window import FloatingPiPWindow, trigger_web_pip
from src.snapshot import take_snapshot
from src.reader_mode import toggle_reader_mode
from src.web3_resolver import Web3Resolver
from src.resource_limiter import ResourceLimiter
from src.downloads import DownloadManagerDialog
from src.download_accelerator import DownloadAcceleratorManager
from src.youtube_downloader import is_youtube_watch_url, YouTubeDownloadDialog


class OmniboxLineEdit(QLineEdit):
    focus_in = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._need_select_all = False

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._need_select_all = True
        self.focus_in.emit()

    def mousePressEvent(self, event) -> None:
        was_focused = self.hasFocus()
        super().mousePressEvent(event)
        if self._need_select_all or not was_focused:
            self._need_select_all = False
            self.selectAll()


class TitleBarDragArea(QFrame):
    """Draggable area in the frameless titlebar allowing window moving and maximize on double-click."""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.drag_pos: Optional[QPoint] = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background: transparent; border: none;")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.main_window.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if (
            event.buttons() == Qt.MouseButton.LeftButton
            and self.drag_pos is not None
            and not self.main_window.isMaximized()
        ):
            new_pos = event.globalPosition().toPoint() - self.drag_pos
            screen = self.main_window.screen() or QGuiApplication.primaryScreen()
            if screen:
                avail = screen.availableGeometry()
                new_pos.setY(max(avail.top(), min(avail.bottom() - 60, new_pos.y())))
            self.main_window.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self.drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.main_window._toggle_maximize()
            event.accept()


class MainWindow(QMainWindow):
    BORDER_WIDTH = 6

    def __init__(self, start_url: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("XBrowser")

        screen = QGuiApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            target_w = min(1200, max(800, int(avail.width() * 0.88)))
            target_h = min(700, max(480, int(avail.height() * 0.85)))
            target_w = min(target_w, avail.width() - 24)
            target_h = min(target_h, avail.height() - 24)
            self.setMinimumSize(min(750, avail.width() - 40), min(450, avail.height() - 40))
            self.resize(target_w, target_h)
            cx = avail.x() + (avail.width() - target_w) // 2
            cy = avail.y() + (avail.height() - target_h) // 2
            self.move(cx, cy)
        else:
            self.resize(1024, 600)
            self.setMinimumSize(750, 450)

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setMouseTracking(True)
        self._resize_edge: Optional[str] = None
        self._resize_start_geom = None
        self._resize_start_pos: Optional[QPoint] = None

        self.settings = SettingsManager()
        self.theme_manager = ThemeManager()
        self.tor_engine = TorEngine()
        self.ws_manager = WorkspaceManager()
        self.ext_engine = ExtensionEngine()
        self.lasso_optimizer = ProcessLassoProBalance(self)
        self.glass_engine = FluentGlassEngine(self)
        self.glass_engine.glass_changed.connect(self._apply_glass_styling)
        self.pip_window = FloatingPiPWindow(self)
        self.limiter = ResourceLimiter.get_instance(self)

        self.downloads = []
        self.accel_manager = DownloadAcceleratorManager.get_instance()
        self._download_dialog = None
        self._is_loading = False

        clean_ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/128.0.0.0 Safari/537.36"
        )

        def _configure_profile(profile: QWebEngineProfile, cache_mb: int = 256, no_disk: bool = False) -> None:
            """Apply common settings to a profile."""
            profile.setHttpUserAgent(clean_ua)
            is_low_ram = self.settings.get("performance", "low_ram_mode", True)

            if no_disk:
                profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
                profile.setPersistentCookiesPolicy(
                    QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
                )
            else:
                profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
                profile.setHttpCacheMaximumSize(cache_mb * 1024 * 1024)
                profile.setPersistentCookiesPolicy(
                    QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
                )

            ws = profile.settings()
            ws.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
            ws.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadIconsForPage, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, not is_low_ram)
            ws.setAttribute(QWebEngineSettings.WebAttribute.ErrorPageEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.FocusOnNavigationEnabled, True)
            ws.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, False)
            ws.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
            ws.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
            ws.setAttribute(QWebEngineSettings.WebAttribute.ForceDarkMode, False)

            if is_low_ram:
                ws.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, False)
                ws.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, False)
                ws.setAttribute(QWebEngineSettings.WebAttribute.HyperlinkAuditingEnabled, False)

            ws.setFontFamily(QWebEngineSettings.FontFamily.StandardFont, "Segoe UI")
            ws.setFontFamily(QWebEngineSettings.FontFamily.SansSerifFont, "Segoe UI")
            ws.setFontFamily(QWebEngineSettings.FontFamily.SerifFont, "Georgia")
            ws.setFontFamily(QWebEngineSettings.FontFamily.FixedFont, "Consolas")
            ws.setFontSize(QWebEngineSettings.FontSize.DefaultFontSize, 16)
            ws.setFontSize(QWebEngineSettings.FontSize.DefaultFixedFontSize, 13)
            ws.setFontSize(QWebEngineSettings.FontSize.MinimumFontSize, 10)

        self.profile_personal = QWebEngineProfile("xbrowser_personal", self)
        _configure_profile(self.profile_personal, cache_mb=256, no_disk=False)

        # Unnamed QWebEngineProfile is strictly off-the-record (in-memory only)
        self.profile_tor = QWebEngineProfile(self)
        _configure_profile(self.profile_tor, no_disk=True)

        self.profile_work = QWebEngineProfile("xbrowser_work", self)
        _configure_profile(self.profile_work, cache_mb=128, no_disk=False)

        self.profile = self.profile_personal
        self.profiles_map = {
            "Personal": self.profile_personal,
            "Tor Privacy": self.profile_tor,
            "Work & Tools": self.profile_work,
        }

        self.shields_interceptor = BraveShieldsInterceptor(self)
        for p in self.profiles_map.values():
            p.setUrlRequestInterceptor(self.shields_interceptor)
            p.scripts().insert(get_brave_adblock_script())
            p.scripts().insert(get_youtube_adblock_script())
            p.scripts().insert(get_media_compatibility_script())
            if self.settings.get("shields", "block_webrtc_leak", True):
                p.scripts().insert(get_webrtc_guard_script())
            if self.settings.get("shields", "block_fingerprinting", True):
                p.scripts().insert(get_farbling_script())
            p.scripts().insert(get_letterboxing_script())
            p.downloadRequested.connect(self._on_download_requested)

        self.ext_engine.start_all_background_runners(self.profile)
        if self.settings.get("tor", "anti_fingerprinting", False):
            self.profile_tor.scripts().insert(self.tor_engine.get_anti_fingerprint_script())

        self._apply_theme()
        self._build_ui()
        self._setup_shortcuts()
        self._connect_signals()
        self._apply_glass_styling()
        self._on_theme_changed(self.theme_manager.is_dark)

        if start_url:
            v = self.tab_widget.get_current_view()
            if v:
                v.load(QUrl(start_url))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._apply_glass_styling()
        self._setup_win32_taskbar_styles()

    def _apply_theme(self) -> None:
        self.setStyleSheet(self.theme_manager.get_stylesheet())

    def _apply_glass_styling(self) -> None:
        self.glass_engine.apply_to_window(self)
        if hasattr(self, "title_bar"):
            self.title_bar.setStyleSheet(self.glass_engine.get_titlebar_qss(self.theme_manager.is_dark))
        if hasattr(self, "nav_bar"):
            self.nav_bar.setStyleSheet(self.glass_engine.get_navbar_qss(self.theme_manager.is_dark))
        if hasattr(self, "tab_widget"):
            self.tab_widget.refresh_tab_styles()

    def _on_theme_changed(self, is_dark: bool) -> None:
        self._apply_theme()
        self._apply_glass_styling()

        icon_col = "#f8fafc" if is_dark else "#1e293b"
        btn_hover_bg = "#1e293b" if is_dark else "#e2e8f0"
        btn_style = f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 6px;
                color: {icon_col};
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
                color: {icon_col};
            }}
        """

        if hasattr(self, "back_btn"):
            self.back_btn.setStyleSheet(btn_style)
            self.back_btn.setIcon(get_icon("back", icon_col, 16))
        if hasattr(self, "fwd_btn"):
            self.fwd_btn.setStyleSheet(btn_style)
            self.fwd_btn.setIcon(get_icon("forward", icon_col, 16))
        if hasattr(self, "reload_btn"):
            self.reload_btn.setStyleSheet(btn_style)
            if self._is_loading:
                self.reload_btn.setIcon(get_icon("close", "#ef4444", 16))
            else:
                self.reload_btn.setIcon(get_icon("reload", icon_col, 16))
        if hasattr(self, "home_btn"):
            self.home_btn.setStyleSheet(btn_style)
            self.home_btn.setIcon(get_icon("home", icon_col, 16))
        if hasattr(self, "reader_btn"):
            self.reader_btn.setStyleSheet(btn_style)
            self.reader_btn.setIcon(get_icon("reader", icon_col, 16))
        if hasattr(self, "pip_btn"):
            self.pip_btn.setStyleSheet(btn_style)
            self.pip_btn.setIcon(get_icon("pip", icon_col, 16))
        if hasattr(self, "snap_btn"):
            self.snap_btn.setStyleSheet(btn_style)
            self.snap_btn.setIcon(get_icon("camera", icon_col, 16))
        if hasattr(self, "theme_btn"):
            self.theme_btn.setStyleSheet(btn_style)
            self.theme_btn.setIcon(
                get_icon("sun" if is_dark else "moon", "#f59e0b" if is_dark else icon_col, 16)
            )
            self.theme_btn.setToolTip(
                f"Ganti Tema: {'Beralih ke Mode Terang' if is_dark else 'Beralih ke Mode Gelap'}"
            )
        if hasattr(self, "appearance_btn"):
            self.appearance_btn.setStyleSheet(btn_style)
            self.appearance_btn.setIcon(
                get_icon("palette", "#38bdf8" if is_dark else "#0284c7", 16)
            )
        if hasattr(self, "dots_menu_btn"):
            self.dots_menu_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    border-radius: 16px;
                }}
                QPushButton:hover {{
                    background-color: {btn_hover_bg};
                }}
            """)
            self.dots_menu_btn.setIcon(get_icon("dots_vertical", icon_col, 16))
        if hasattr(self, "extensions_btn"):
            self.extensions_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    border-radius: 16px;
                }}
                QPushButton:hover {{
                    background-color: {btn_hover_bg};
                }}
            """)
            self.extensions_btn.setIcon(
                get_icon("puzzle", "#a78bfa" if is_dark else "#7c3aed", 16)
            )

        caption_color = "#cbd5e1" if is_dark else "#475569"
        caption_style = f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {caption_color};
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
                color: {icon_col};
            }}
        """
        if hasattr(self, "min_btn"):
            self.min_btn.setStyleSheet(caption_style)
            self.min_btn.setIcon(get_icon("minimize", caption_color, 14))
        if hasattr(self, "max_btn"):
            self.max_btn.setStyleSheet(caption_style)
            self.max_btn.setIcon(
                get_icon("restore" if self.isMaximized() else "maximize", caption_color, 14)
            )
        if hasattr(self, "close_btn"):
            self.close_btn.setIcon(get_icon("close", caption_color, 14))

        if hasattr(self, "omnibox_frame"):
            omni_bg = "#1e293b" if is_dark else "#ffffff"
            omni_border = "#334155" if is_dark else "#cbd5e1"
            omni_focus = "#7c3aed" if is_dark else "#0284c7"
            self.omnibox_frame.setStyleSheet(f"""
                QFrame {{
                    background-color: {omni_bg};
                    border: 1px solid {omni_border};
                    border-radius: 17px;
                    padding: 0 4px;
                }}
                QFrame:focus-within {{
                    border-color: {omni_focus};
                }}
            """)
        if hasattr(self, "url_input"):
            input_text_color = "#f8fafc" if is_dark else "#0f172a"
            self.url_input.setStyleSheet(
                f"background: transparent; border: none; color: {input_text_color}; font-size: 13px;"
            )
        if hasattr(self, "nav_bar"):
            nav_bg = "#0f172a" if is_dark else "#f8fafc"
            nav_border = "#1e293b" if is_dark else "#e2e8f0"
            self.nav_bar.setStyleSheet(
                f"background-color: {nav_bg}; border-bottom: 1px solid {nav_border}; padding: 0 8px;"
            )
        if hasattr(self, "status_bar_frame"):
            sb_bg = "#0b1120" if is_dark else "#f8fafc"
            sb_border = "#1e293b" if is_dark else "#e2e8f0"
            self.status_bar_frame.setStyleSheet(
                f"background-color: {sb_bg}; border-top: 1px solid {sb_border}; padding: 0 8px;"
            )

        if hasattr(self, "tab_widget") and hasattr(self.tab_widget, "set_dark_mode"):
            self.tab_widget.set_dark_mode(is_dark)
        if hasattr(self, "bookmark_bar") and hasattr(self.bookmark_bar, "refresh_theme"):
            self.bookmark_bar.refresh_theme(is_dark)
        if hasattr(self, "sidebar") and hasattr(self.sidebar, "refresh_theme"):
            self.sidebar.refresh_theme(is_dark)
        if hasattr(self, "find_bar"):
            self._apply_find_bar_theme(is_dark)
        if hasattr(self, "toast_banner"):
            t_bg = "#1e293b" if is_dark else "#0f172a"
            self.toast_banner.setStyleSheet(
                f"background-color: {t_bg}; color: #f8fafc; border: 1px solid #38bdf8; "
                "border-radius: 10px; padding: 8px 16px; font-size: 12px; font-weight: 600;"
            )

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setMouseTracking(True)
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.tab_widget = BrowserTabWidget(
            self.profile, self.tor_engine, self.ws_manager, self, profiles_map=self.profiles_map
        )
        self.tab_widget.tab_search_requested.connect(self._open_tab_search)

        self.title_bar = self._create_title_bar()
        root_layout.addWidget(self.title_bar)

        self.nav_bar = self._create_nav_bar()
        root_layout.addWidget(self.nav_bar)

        self.bookmark_bar = BookmarkBar(self)
        self.bookmark_bar.open_url.connect(
            lambda u: self._active_view().load(QUrl(u)) if self._active_view() else None
        )
        root_layout.addWidget(self.bookmark_bar)

        # In-page Find Bar (Ctrl+F)
        self.find_bar = self._create_find_bar()
        self.find_bar.hide()
        root_layout.addWidget(self.find_bar)

        # Non-blocking Toast Banner
        self.toast_banner = QLabel(self)
        self.toast_banner.setObjectName("XBrowserToastBanner")
        self.toast_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast_banner.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast_banner.hide)

        body_widget = QWidget()
        body_layout = QHBoxLayout(body_widget)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        self.drawer = WebPanelDrawer(self)
        self.drawer.hide()
        self.sidebar = SidebarWidget(self.ws_manager, self.drawer, self)

        body_layout.addWidget(self.sidebar)
        body_layout.addWidget(self.drawer)
        body_layout.addWidget(self.tab_widget, 1)
        root_layout.addWidget(body_widget, 1)

        self.status_bar_frame = self._create_status_bar()
        root_layout.addWidget(self.status_bar_frame)

    def _create_title_bar(self) -> QFrame:
        """
        Creates the integrated Chrome titlebar matching Screenshot 3:
        [⌄] [Tabs...] [+]  [-------- DRAG AREA --------]  | [—] [▢] [✕]
        """
        tb = QFrame()
        tb.setFixedHeight(42)
        tb.setObjectName("IntegratedTitleBar")
        tb.setStyleSheet("""
            QFrame#IntegratedTitleBar {
                background-color: #0b1120;
                border-bottom: 1px solid #1e293b;
            }
        """)

        tb_layout = QHBoxLayout(tb)
        tb_layout.setContentsMargins(4, 0, 0, 0)
        tb_layout.setSpacing(4)

        tb_layout.addWidget(self.tab_widget.tab_bar_frame)

        self.drag_spacer = TitleBarDragArea(self)
        tb_layout.addWidget(self.drag_spacer, 1)

        btn_caption_style = """
            QPushButton {
                background: transparent;
                border: none;
                color: #cbd5e1;
            }
            QPushButton:hover {
                background-color: #1e293b;
                color: #f8fafc;
            }
        """

        self.min_btn = QPushButton()
        self.min_btn.setFixedSize(44, 40)
        self.min_btn.setIcon(get_icon("minimize", "#cbd5e1", 14))
        self.min_btn.setIconSize(QSize(14, 14))
        self.min_btn.setStyleSheet(btn_caption_style)
        self.min_btn.setToolTip("Perkecil Jendela")
        self.min_btn.setAccessibleName("Perkecil Jendela")
        self.min_btn.clicked.connect(self.showMinimized)
        tb_layout.addWidget(self.min_btn)

        self.max_btn = QPushButton()
        self.max_btn.setFixedSize(44, 40)
        self.max_btn.setIcon(get_icon("restore" if self.isMaximized() else "maximize", "#cbd5e1", 14))
        self.max_btn.setIconSize(QSize(14, 14))
        self.max_btn.setStyleSheet(btn_caption_style)
        self.max_btn.setToolTip("Maksimalkan / Pulihkan")
        self.max_btn.setAccessibleName("Maksimalkan atau Pulihkan Jendela")
        self.max_btn.clicked.connect(self._toggle_maximize)
        tb_layout.addWidget(self.max_btn)

        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(44, 40)
        self.close_btn.setIcon(get_icon("close", "#cbd5e1", 14))
        self.close_btn.setIconSize(QSize(14, 14))
        self.close_btn.setToolTip("Tutup XBrowser")
        self.close_btn.setAccessibleName("Tutup XBrowser")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #cbd5e1;
            }
            QPushButton:hover {
                background-color: #e11d48;
                color: #ffffff;
            }
        """)
        self.close_btn.clicked.connect(self.close)
        tb_layout.addWidget(self.close_btn)

        return tb

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        icon_col = "#cbd5e1"
        if hasattr(self, "theme_manager") and not self.theme_manager.is_dark:
            icon_col = "#475569"
        self.max_btn.setIcon(get_icon("restore" if self.isMaximized() else "maximize", icon_col, 14))

    def _create_nav_bar(self) -> QFrame:
        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedHeight(46)
        is_dark = self.theme_manager.is_dark
        nav_bg = "#0f172a" if is_dark else "#f8fafc"
        nav_border = "#1e293b" if is_dark else "#e2e8f0"
        nav.setStyleSheet(
            f"background-color: {nav_bg}; border-bottom: 1px solid {nav_border}; padding: 0 8px;"
        )

        layout = QHBoxLayout(nav)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(6)

        icon_col = "#f8fafc" if is_dark else "#1e293b"
        btn_hover_bg = "#1e293b" if is_dark else "#e2e8f0"
        btn_style = f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 6px;
                color: {icon_col};
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
                color: {icon_col};
            }}
        """

        self.back_btn = QPushButton()
        self.back_btn.setFixedSize(30, 30)
        self.back_btn.setIcon(get_icon("back", icon_col, 16))
        self.back_btn.setIconSize(QSize(16, 16))
        self.back_btn.setStyleSheet(btn_style)
        self.back_btn.setToolTip("Kembali (Alt+Left)")
        self.back_btn.setAccessibleName("Kembali")
        self.back_btn.clicked.connect(
            lambda: self._active_view().back() if self._active_view() else None
        )

        self.fwd_btn = QPushButton()
        self.fwd_btn.setFixedSize(30, 30)
        self.fwd_btn.setIcon(get_icon("forward", icon_col, 16))
        self.fwd_btn.setIconSize(QSize(16, 16))
        self.fwd_btn.setStyleSheet(btn_style)
        self.fwd_btn.setToolTip("Maju (Alt+Right)")
        self.fwd_btn.setAccessibleName("Maju")
        self.fwd_btn.clicked.connect(
            lambda: self._active_view().forward() if self._active_view() else None
        )

        self.reload_btn = QPushButton()
        self.reload_btn.setFixedSize(30, 30)
        self.reload_btn.setIcon(get_icon("reload", icon_col, 16))
        self.reload_btn.setIconSize(QSize(16, 16))
        self.reload_btn.setStyleSheet(btn_style)
        self.reload_btn.setToolTip("Muat Ulang (Ctrl+R / F5)")
        self.reload_btn.setAccessibleName("Muat Ulang")
        self.reload_btn.clicked.connect(self._toggle_reload)

        self.home_btn = QPushButton()
        self.home_btn.setFixedSize(30, 30)
        self.home_btn.setIcon(get_icon("home", icon_col, 16))
        self.home_btn.setIconSize(QSize(16, 16))
        self.home_btn.setStyleSheet(btn_style)
        self.home_btn.setToolTip("Halaman Awal (Speed Dial)")
        self.home_btn.setAccessibleName("Halaman Awal")
        self.home_btn.clicked.connect(
            lambda: self._active_view().load_start_page() if self._active_view() else None
        )

        layout.addWidget(self.back_btn)
        layout.addWidget(self.fwd_btn)
        layout.addWidget(self.reload_btn)
        layout.addWidget(self.home_btn)

        # Omnibox Container
        self.omnibox_frame = QFrame()
        self.omnibox_frame.setObjectName("OmniboxFrame")
        self.omnibox_frame.setFixedHeight(34)
        omni_bg = "#1e293b" if is_dark else "#ffffff"
        omni_border = "#334155" if is_dark else "#cbd5e1"
        omni_focus = "#7c3aed" if is_dark else "#0284c7"
        self.omnibox_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {omni_bg};
                border: 1px solid {omni_border};
                border-radius: 17px;
                padding: 0 4px;
            }}
            QFrame:focus-within {{
                border-color: {omni_focus};
            }}
        """)

        omni_layout = QHBoxLayout(self.omnibox_frame)
        omni_layout.setContentsMargins(8, 0, 8, 0)
        omni_layout.setSpacing(6)

        self.ssl_lbl = QLabel()
        self.ssl_lbl.setPixmap(get_icon("lock", "#22c55e", 14).pixmap(14, 14))
        omni_layout.addWidget(self.ssl_lbl)

        self.url_input = OmniboxLineEdit()
        self.omnibox = self.url_input
        self.url_input.setPlaceholderText("Ketik URL, cari di Google/Brave, atau alamat Web3/IPFS...")
        input_text_color = "#f8fafc" if is_dark else "#0f172a"
        self.url_input.setStyleSheet(
            f"background: transparent; border: none; color: {input_text_color}; font-size: 13px;"
        )
        self.url_input.returnPressed.connect(self._navigate_url)
        omni_layout.addWidget(self.url_input, 1)

        self.yt_download_btn = QPushButton(" Unduh Media")
        self.yt_download_btn.setIcon(get_icon("downloads", "#ffffff", 12))
        self.yt_download_btn.setIconSize(QSize(12, 12))
        self.yt_download_btn.setFixedHeight(24)
        self.yt_download_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: #ffffff;
                font-weight: bold;
                border-radius: 12px;
                padding: 0 10px;
                font-size: 11px;
                border: none;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
        """)
        self.yt_download_btn.setToolTip("Unduh Video atau Audio YouTube (MP4 1080p, 720p, MP3)")
        self.yt_download_btn.setAccessibleName("Unduh Media YouTube")
        self.yt_download_btn.clicked.connect(lambda: self._open_youtube_downloader())
        self.yt_download_btn.setVisible(False)
        omni_layout.addWidget(self.yt_download_btn)

        self.shields_btn = QPushButton(" 0")
        self.shields_btn.setIcon(get_icon("shield", "#ffffff", 13))
        self.shields_btn.setIconSize(QSize(13, 13))
        self.shields_btn.setFixedHeight(24)
        self.shields_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff5500;
                color: white;
                font-weight: bold;
                border-radius: 12px;
                padding: 0 8px;
                font-size: 11px;
                border: none;
            }
            QPushButton:hover {
                background-color: #ea580c;
            }
        """)
        self.shields_btn.setToolTip("Perlindungan Iklan & Pelacak (X-Shields)")
        self.shields_btn.setAccessibleName("X-Shields")
        self.shields_btn.clicked.connect(self._open_shields_popover)
        omni_layout.addWidget(self.shields_btn)

        self.tor_btn = QPushButton(" Tor")
        self.tor_btn.setIcon(get_icon("onion", "#a78bfa", 14))
        self.tor_btn.setIconSize(QSize(14, 14))
        self.tor_btn.setFixedHeight(24)
        self.tor_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(124, 58, 237, 0.15);
                color: #c084fc;
                font-weight: bold;
                border-radius: 12px;
                padding: 0 8px;
                font-size: 11px;
                border: 1px solid rgba(167, 139, 250, 0.3);
            }
            QPushButton:hover {
                background-color: rgba(124, 58, 237, 0.35);
            }
        """)
        self.tor_btn.setToolTip("Pusat Koneksi Tor Asli (Kontrol & Verifikasi IP)")
        self.tor_btn.setAccessibleName("Koneksi Tor")
        self.tor_btn.clicked.connect(self._open_tor_circuit)
        omni_layout.addWidget(self.tor_btn)

        layout.addWidget(self.omnibox_frame, 1)

        self.reader_btn = QPushButton()
        self.reader_btn.setFixedSize(30, 30)
        self.reader_btn.setIcon(get_icon("reader", icon_col, 16))
        self.reader_btn.setIconSize(QSize(16, 16))
        self.reader_btn.setStyleSheet(btn_style)
        self.reader_btn.setToolTip("Mode Baca Bersih (Reader Mode)")
        self.reader_btn.setAccessibleName("Mode Baca")
        self.reader_btn.clicked.connect(
            lambda: toggle_reader_mode(self._active_view()) if self._active_view() else None
        )
        layout.addWidget(self.reader_btn)

        self.pip_btn = QPushButton()
        self.pip_btn.setFixedSize(30, 30)
        self.pip_btn.setIcon(get_icon("pip", icon_col, 16))
        self.pip_btn.setIconSize(QSize(16, 16))
        self.pip_btn.setStyleSheet(btn_style)
        self.pip_btn.setToolTip("Pemutar Video Mengambang (PiP)")
        self.pip_btn.setAccessibleName("Picture in Picture")
        self.pip_btn.clicked.connect(
            lambda: trigger_web_pip(self._active_view(), self.pip_window) if self._active_view() else None
        )
        layout.addWidget(self.pip_btn)

        self.snap_btn = QPushButton()
        self.snap_btn.setFixedSize(30, 30)
        self.snap_btn.setIcon(get_icon("camera", icon_col, 16))
        self.snap_btn.setIconSize(QSize(16, 16))
        self.snap_btn.setStyleSheet(btn_style)
        self.snap_btn.setToolTip("Tangkapan Layar Halaman")
        self.snap_btn.setAccessibleName("Tangkapan Layar")
        self.snap_btn.clicked.connect(
            lambda: take_snapshot(self._active_view(), self) if self._active_view() else None
        )
        layout.addWidget(self.snap_btn)

        self.theme_btn = QPushButton()
        self.theme_btn.setFixedSize(30, 30)
        self.theme_btn.setIcon(
            get_icon("sun" if is_dark else "moon", "#f59e0b" if is_dark else icon_col, 16)
        )
        self.theme_btn.setIconSize(QSize(16, 16))
        self.theme_btn.setStyleSheet(btn_style)
        self.theme_btn.setToolTip(
            f"Ganti Tema: {'Beralih ke Mode Terang' if is_dark else 'Beralih ke Mode Gelap'}"
        )
        self.theme_btn.setAccessibleName("Ganti Tema")
        self.theme_btn.clicked.connect(self.theme_manager.toggle_theme)
        layout.addWidget(self.theme_btn)

        self.appearance_btn = QPushButton()
        self.appearance_btn.setFixedSize(30, 30)
        self.appearance_btn.setIcon(get_icon("palette", "#38bdf8" if is_dark else "#0284c7", 16))
        self.appearance_btn.setIconSize(QSize(16, 16))
        self.appearance_btn.setStyleSheet(btn_style)
        self.appearance_btn.setToolTip("Pengaturan Tampilan & Efek Visual")
        self.appearance_btn.setAccessibleName("Pengaturan Tampilan")
        self.appearance_btn.clicked.connect(self._open_appearance_dialog)
        layout.addWidget(self.appearance_btn)
        self.winaero_btn = self.appearance_btn

        self.extensions_btn = QPushButton()
        self.extensions_btn.setFixedSize(32, 32)
        self.extensions_btn.setIcon(get_icon("puzzle", "#a78bfa" if is_dark else "#7c3aed", 16))
        self.extensions_btn.setIconSize(QSize(16, 16))
        self.extensions_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 16px;
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
            }}
        """)
        self.extensions_btn.setToolTip("Ekstensi Terpasang")
        self.extensions_btn.setAccessibleName("Ekstensi")
        self.extensions_btn.clicked.connect(self._show_extensions_dropdown)
        layout.addWidget(self.extensions_btn)

        self.ext_bar = QWidget()
        self.ext_bar_layout = QHBoxLayout(self.ext_bar)
        self.ext_bar_layout.setContentsMargins(0, 0, 0, 0)
        self._refresh_extension_action_icons()

        self.dots_menu_btn = QPushButton()
        self.dots_menu_btn.setFixedSize(32, 32)
        self.dots_menu_btn.setIcon(get_icon("dots_vertical", icon_col, 16))
        self.dots_menu_btn.setIconSize(QSize(16, 16))
        self.dots_menu_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 16px;
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
            }}
        """)
        self.dots_menu_btn.setToolTip("Menu & Kontrol XBrowser")
        self.dots_menu_btn.setAccessibleName("Menu Utama")
        self.dots_menu_btn.clicked.connect(self._show_chrome_3dots_menu)
        layout.addWidget(self.dots_menu_btn)

        if self.settings.get("appearance", "minimalist_toolbar", True):
            self.reader_btn.setVisible(False)
            self.pip_btn.setVisible(False)
            self.snap_btn.setVisible(False)
            self.appearance_btn.setVisible(False)

        return nav

    def _create_status_bar(self) -> QFrame:
        sb = QFrame()
        sb.setObjectName("StatusBar")
        sb.setFixedHeight(24)
        is_dark = self.theme_manager.is_dark
        sb_bg = "#0b1120" if is_dark else "#f8fafc"
        sb_border = "#1e293b" if is_dark else "#e2e8f0"
        sb.setStyleSheet(
            f"background-color: {sb_bg}; border-top: 1px solid {sb_border}; padding: 0 8px;"
        )

        layout = QHBoxLayout(sb)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(12)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(3)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background: transparent;
                border: none;
            }
            QProgressBar::chunk {
                background-color: #7c3aed;
            }
        """)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar, 1)

        self.status_msg_lbl = QLabel("Siap")
        self.status_msg_lbl.setStyleSheet("color: #64748b; font-size: 11px;")
        layout.addWidget(self.status_msg_lbl)
        layout.addStretch()

        return sb

    def _create_find_bar(self) -> QFrame:
        bar = QFrame(self)
        bar.setObjectName("XBrowserFindBar")
        bar.setFixedHeight(38)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 4, 12, 4)
        lay.setSpacing(6)

        lbl = QLabel("Cari di halaman:")
        lbl.setStyleSheet("font-size: 12px; font-weight: 600; background: transparent;")
        lay.addWidget(lbl)

        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Ketik kata kunci... (Enter = Berikutnya, Esc = Tutup)")
        self.find_input.setMinimumWidth(220)
        self.find_input.setMaximumWidth(360)
        self.find_input.setAccessibleName("Cari teks di halaman")
        self.find_input.textChanged.connect(lambda txt: self._run_find(txt, backward=False))
        self.find_input.returnPressed.connect(lambda: self._run_find(self.find_input.text(), backward=False))
        lay.addWidget(self.find_input)

        self.find_prev_btn = QPushButton("Sebelumnya")
        self.find_prev_btn.setAccessibleName("Hasil pencarian sebelumnya")
        self.find_prev_btn.clicked.connect(lambda: self._run_find(self.find_input.text(), backward=True))
        lay.addWidget(self.find_prev_btn)

        self.find_next_btn = QPushButton("Berikutnya")
        self.find_next_btn.setAccessibleName("Hasil pencarian berikutnya")
        self.find_next_btn.clicked.connect(lambda: self._run_find(self.find_input.text(), backward=False))
        lay.addWidget(self.find_next_btn)

        self.find_status_lbl = QLabel("")
        self.find_status_lbl.setStyleSheet("font-size: 11px; background: transparent;")
        lay.addWidget(self.find_status_lbl)
        lay.addStretch()

        self.find_close_btn = QPushButton()
        self.find_close_btn.setFixedSize(26, 26)
        self.find_close_btn.setIcon(get_icon("close", "#94a3b8", 13))
        self.find_close_btn.setToolTip("Tutup Pencarian (Esc)")
        self.find_close_btn.setAccessibleName("Tutup Pencarian")
        self.find_close_btn.clicked.connect(self._close_find_bar)
        lay.addWidget(self.find_close_btn)

        self._apply_find_bar_theme(self.theme_manager.is_dark, bar=bar)
        return bar

    def _apply_find_bar_theme(self, is_dark: bool, bar: Optional[QFrame] = None) -> None:
        target = bar or getattr(self, "find_bar", None)
        if not target:
            return
        bg = "#0f172a" if is_dark else "#f1f5f9"
        border = "#334155" if is_dark else "#cbd5e1"
        txt = "#f8fafc" if is_dark else "#0f172a"
        inp_bg = "#1e293b" if is_dark else "#ffffff"
        btn_bg = "#1e293b" if is_dark else "#ffffff"
        target.setStyleSheet(f"""
            QFrame#XBrowserFindBar {{
                background-color: {bg};
                border-bottom: 1px solid {border};
            }}
            QLabel {{
                color: {txt};
                background: transparent;
            }}
            QLineEdit {{
                background-color: {inp_bg};
                color: {txt};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 3px 8px;
                font-size: 12px;
            }}
            QPushButton {{
                background-color: {btn_bg};
                color: {txt};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 11px;
            }}
            QPushButton:hover {{
                border-color: #38bdf8;
            }}
        """)

    def _open_find_bar(self) -> None:
        if hasattr(self, "find_bar"):
            self.find_bar.show()
            self.find_input.setFocus()
            self.find_input.selectAll()

    def _close_find_bar(self) -> None:
        if hasattr(self, "find_bar"):
            self.find_bar.hide()
        v = self._active_view()
        if v:
            v.findText("")
            v.setFocus()
        if hasattr(self, "find_status_lbl"):
            self.find_status_lbl.setText("")

    def _run_find(self, text: str, backward: bool = False) -> None:
        v = self._active_view()
        if not v:
            return
        if not text:
            v.findText("")
            self.find_status_lbl.setText("")
            return
        from PyQt6.QtWebEngineCore import QWebEnginePage
        flags = QWebEnginePage.FindFlag.FindBackward if backward else QWebEnginePage.FindFlag(0)

        def _on_found(result):
            if hasattr(result, "activeMatch") and hasattr(result, "numberOfMatches"):
                total = result.numberOfMatches()
                active = result.activeMatch()
                self.find_status_lbl.setText(f"{active}/{total}" if total > 0 else "Tidak ditemukan")
            elif isinstance(result, bool):
                self.find_status_lbl.setText("" if result else "Tidak ditemukan")

        v.findText(text, flags, _on_found)

    def show_toast(self, message: str, duration_ms: int = 2400) -> None:
        if not hasattr(self, "toast_banner"):
            return
        self.toast_banner.setText(message)
        self.toast_banner.adjustSize()
        tw = max(220, min(self.width() - 40, self.toast_banner.sizeHint().width() + 28))
        th = max(34, self.toast_banner.sizeHint().height() + 8)
        self.toast_banner.setGeometry(
            (self.width() - tw) // 2,
            max(12, self.height() - th - 36),
            tw,
            th,
        )
        self.toast_banner.show()
        self.toast_banner.raise_()
        self._toast_timer.start(duration_ms)

    def _focus_omnibox(self) -> None:
        if hasattr(self, "url_input"):
            self.url_input.setFocus()
            self.url_input.selectAll()

    def _cycle_tab(self, delta: int = 1) -> None:
        count = len(self.tab_widget.tabs_data)
        if count <= 1:
            return
        cur = self.tab_widget.stack.currentIndex()
        self.tab_widget.switch_to_tab((cur + delta) % count)

    def _jump_to_tab(self, idx: int) -> None:
        count = len(self.tab_widget.tabs_data)
        if count == 0:
            return
        target = count - 1 if idx == -1 else idx
        if 0 <= target < count:
            self.tab_widget.switch_to_tab(target)

    def _bookmark_current_page(self) -> None:
        v = self._active_view()
        if not v:
            return
        url_str = v.url().toString()
        if not url_str or url_str.startswith("xbrowser://"):
            self.show_toast("Halaman internal tidak perlu di-bookmark.")
            return
        title = (v.title() or url_str).strip()
        self.settings.add_bookmark(title, url_str)
        if hasattr(self, "bookmark_bar"):
            self.bookmark_bar.refresh_bookmarks()
        self.show_toast(f"Bookmark disimpan: {title[:36]}")

    def _hard_reload_active(self) -> None:
        v = self._active_view()
        if v and hasattr(v, "page"):
            from PyQt6.QtWebEngineCore import QWebEnginePage
            v.page().triggerAction(QWebEnginePage.WebAction.ReloadAndBypassCache)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Keep URL bar spacious on narrow windows while preserving buttons on desktop
        minimalist = self.settings.get("appearance", "minimalist_toolbar", True)
        is_narrow = self.width() < 980
        for btn_name in ("reader_btn", "pip_btn", "snap_btn", "appearance_btn"):
            btn = getattr(self, btn_name, None)
            if btn:
                btn.setVisible(not minimalist and not is_narrow)
        if hasattr(self, "toast_banner") and self.toast_banner.isVisible():
            tw = self.toast_banner.width()
            th = self.toast_banner.height()
            self.toast_banner.move((self.width() - tw) // 2, max(12, self.height() - th - 36))

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+="), self, lambda: self._active_view().zoom_in() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl++"), self, lambda: self._active_view().zoom_in() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: self._active_view().zoom_out() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl+0"), self, lambda: self._active_view().reset_zoom() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl+T"), self, lambda: self.tab_widget.add_new_tab())
        QShortcut(QKeySequence("Ctrl+W"), self, lambda: self.tab_widget.close_tab(self.tab_widget.stack.currentIndex()))
        QShortcut(QKeySequence("Ctrl+L"), self, self._focus_omnibox)
        QShortcut(QKeySequence("Alt+D"), self, self._focus_omnibox)
        QShortcut(QKeySequence("Ctrl+R"), self, lambda: self._active_view().reload() if self._active_view() else None)
        QShortcut(QKeySequence("F5"), self, lambda: self._active_view().reload() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl+Shift+R"), self, self._hard_reload_active)
        QShortcut(QKeySequence("Alt+Left"), self, lambda: self._active_view().back() if self._active_view() else None)
        QShortcut(QKeySequence("Alt+Right"), self, lambda: self._active_view().forward() if self._active_view() else None)
        QShortcut(QKeySequence("Ctrl+Tab"), self, lambda: self._cycle_tab(1))
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, lambda: self._cycle_tab(-1))
        for n in range(1, 9):
            QShortcut(QKeySequence(f"Ctrl+{n}"), self, lambda i=n - 1: self._jump_to_tab(i))
        QShortcut(QKeySequence("Ctrl+9"), self, lambda: self._jump_to_tab(-1))
        QShortcut(QKeySequence("Ctrl+F"), self, self._open_find_bar)
        QShortcut(QKeySequence("Escape"), self, self._close_find_bar)
        QShortcut(QKeySequence("Ctrl+J"), self, self._open_downloads_dialog)
        QShortcut(QKeySequence("Ctrl+D"), self, self._bookmark_current_page)
        QShortcut(QKeySequence("F12"), self, self._toggle_devtools)
        QShortcut(QKeySequence("Ctrl+Shift+I"), self, self._toggle_devtools)
        QShortcut(QKeySequence("Ctrl+U"), self, self._view_active_source)
        QShortcut(QKeySequence("F11"), self, self._toggle_f11_fullscreen)
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, self.tab_widget.reopen_closed_tab)
        QShortcut(QKeySequence("Alt+S"), self, self.tab_widget.toggle_split_view)
        QShortcut(QKeySequence("Ctrl+H"), self, lambda: self.sidebar.drawer.show_panel("history"))
        QShortcut(QKeySequence("Ctrl+K"), self, self._open_command_palette)
        QShortcut(QKeySequence("Ctrl+Shift+P"), self, self._open_command_palette)
        QShortcut(QKeySequence("Ctrl+Shift+V"), self, self.tab_widget.toggle_vertical_tabs)
        QShortcut(QKeySequence("Alt+A"), self, self._open_ai_summarizer)

    def _toggle_devtools(self) -> None:
        v = self._active_view()
        if v:
            DevToolsManager.get_instance().toggle_devtools(v, self)

    def _view_active_source(self) -> None:
        v = self._active_view()
        if v:
            cur = v.url().toString()
            if cur and not cur.startswith("view-source:"):
                self.tab_widget.add_new_tab(QUrl(f"view-source:{cur}"))

    def _connect_signals(self) -> None:
        self.shields_interceptor.element_blocked.connect(self._on_element_blocked)
        self.tor_engine.status_changed.connect(self._on_tor_status_changed)
        self.theme_manager.theme_changed.connect(self._on_theme_changed)

        self.sidebar.open_extensions_requested.connect(self._open_extensions_manager)
        self.sidebar.open_settings_requested.connect(self._open_settings_dialog)
        self.sidebar.toggle_split_requested.connect(self.tab_widget.toggle_split_view)
        self.sidebar.open_history_requested.connect(lambda: self.sidebar.drawer.show_panel("history"))
        if hasattr(self.sidebar, "summarize_page_requested"):
            self.sidebar.summarize_page_requested.connect(self._open_ai_summarizer)
        self.sidebar.drawer.open_url_requested.connect(lambda u: self.tab_widget.add_new_tab(QUrl(u)))

        self.tab_widget.current_changed.connect(self._on_tab_switched)
        self.tab_widget.internal_scheme_requested.connect(self._handle_internal_scheme)
        self.tab_widget.fullscreen_requested.connect(self._handle_fullscreen_requested)

        self._on_tab_switched(0)

    def _handle_fullscreen_requested(self, enable: bool) -> None:
        if enable:
            self._was_maximized_before_fs = self.isMaximized()
            if hasattr(self, "title_bar"):
                self.title_bar.hide()
            if hasattr(self, "nav_bar"):
                self.nav_bar.hide()
            if hasattr(self, "bookmark_bar"):
                self.bookmark_bar.hide()
            if hasattr(self, "sidebar"):
                self.sidebar.hide()
            if hasattr(self, "privacy_strip"):
                self.privacy_strip.hide()
            self.showFullScreen()
        else:
            if hasattr(self, "title_bar"):
                self.title_bar.show()
            if hasattr(self, "nav_bar"):
                self.nav_bar.show()
            if hasattr(self, "bookmark_bar") and self.settings.get("bookmarks", "bar_visible", True):
                self.bookmark_bar.show()
            if hasattr(self, "sidebar"):
                self.sidebar.show()
            if hasattr(self, "privacy_strip"):
                self.privacy_strip.show()
            if getattr(self, "_was_maximized_before_fs", True):
                self.showMaximized()
            else:
                self.showNormal()

    def _toggle_f11_fullscreen(self) -> None:
        self._handle_fullscreen_requested(not self.isFullScreen())

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self._handle_fullscreen_requested(False)
            event.accept()
            return
        super().keyPressEvent(event)

    def _active_view(self):
        return self.tab_widget.get_current_view()

    def _open_gemini_tab(self) -> None:
        self.tab_widget.add_new_tab(QUrl("https://gemini.google.com"))

    def _open_tab_search(self) -> None:
        dlg = TabSearchDialog(self.tab_widget.tabs_data, self)
        dlg.tab_selected.connect(lambda idx: self.tab_widget.switch_to_tab(idx))
        pt = self.tab_widget.tab_search_btn.mapToGlobal(
            QPoint(0, self.tab_widget.tab_search_btn.height() + 4)
        )
        dlg.move(pt)
        dlg.exec()

    def _open_appearance_dialog(self) -> None:
        dlg = AppearanceStudioDialog(self.glass_engine, self, self)
        dlg.exec()

    def _open_winaero_dialog(self) -> None:
        self._open_appearance_dialog()

    def _open_memory_saver(self) -> None:
        from src.memory_saver import MemorySaverManager, MemorySaverDialog
        mgr = MemorySaverManager.get_instance(self.tab_widget)
        is_dark = self.theme_manager.is_dark if hasattr(self, "theme_manager") else True
        dlg = MemorySaverDialog(mgr, is_dark=is_dark, parent=self)
        dlg.exec()

    def toggle_split_view(self) -> None:
        self.tab_widget.toggle_split_view()

    def reopen_closed_tab(self) -> None:
        self.tab_widget.reopen_closed_tab()

    def _show_chrome_3dots_menu(self) -> None:
        menu = ChromeMenuPopup(self, self)
        pt = self.dots_menu_btn.mapToGlobal(
            QPoint(self.dots_menu_btn.width() - menu.width(), self.dots_menu_btn.height() + 4)
        )
        menu.move(pt)
        menu.show()

    def _navigate_url(self) -> str:
        text = self.url_input.text().strip()
        if not text:
            return ""
        if text.startswith("xbrowser://"):
            self._handle_internal_scheme(text)
            return text
        if Web3Resolver.is_web3_or_ipfs(text):
            resolved = Web3Resolver.resolve_to_gateway(text)
            v = self._active_view()
            if v:
                v.load(QUrl(resolved))
            return resolved
        if text.startswith("http://") or text.startswith("https://") or text.startswith("file://"):
            target = text
        elif "." in text and " " not in text:
            target = "https://" + text
        else:
            engine = self.settings.get("general", "search_engine", "Google")
            pattern = SEARCH_ENGINES.get(engine, "https://www.google.com/search?q={query}")
            q_encoded = urllib.parse.quote_plus(text)
            if "{query}" in pattern:
                target = pattern.replace("{query}", q_encoded)
            elif "%s" in pattern:
                target = pattern.replace("%s", q_encoded)
            else:
                target = f"https://www.google.com/search?q={q_encoded}"

        v = self._active_view()
        if v:
            v.load(QUrl(target))
            v.setFocus()
        return target

    def _on_tab_switched(self, index: int) -> None:
        view = self._active_view()
        if not view:
            return
        if hasattr(self, "_current_connected_view") and self._current_connected_view:
            try:
                self._current_connected_view.urlChanged.disconnect(self._on_view_url_changed)
                self._current_connected_view.loadProgress.disconnect(self._on_load_progress)
            except Exception:
                pass
        self._current_connected_view = view
        view.urlChanged.connect(self._on_view_url_changed)
        view.loadProgress.connect(self._on_load_progress)
        self._on_view_url_changed(view.url())
        QTimer.singleShot(1200, self.limiter.trim_memory)

    def _on_view_url_changed(self, qurl: QUrl) -> None:
        url_str = qurl.toString()
        self._handle_internal_scheme(url_str)

        if hasattr(self, "yt_download_btn"):
            self.yt_download_btn.setVisible(is_youtube_watch_url(url_str))

        if url_str == "xbrowser://speeddial":
            self.url_input.setText("")
            self.url_input.setPlaceholderText("Cari di Google/Brave, buka alamat Web3/IPFS, atau ketik URL...")
            self.ssl_lbl.setPixmap(get_icon("shield", "#38bdf8", 14).pixmap(14, 14))
        elif url_str == "xbrowser://readermode":
            self.url_input.setText("xbrowser://readermode")
            self.ssl_lbl.setPixmap(get_icon("reader", "#a78bfa", 14).pixmap(14, 14))
        elif url_str == "xbrowser://threat-blocked":
            self.url_input.setText("xbrowser://threat-blocked")
            self.ssl_lbl.setPixmap(get_icon("shield_off", "#ef4444", 14).pixmap(14, 14))
            self.status_msg_lbl.setText("Shields: Ancaman Phishing / Berbahaya Diblokir!")
        else:
            if self.url_input.text() != url_str:
                self.url_input.setText(url_str)
            if url_str.startswith("https://"):
                self.ssl_lbl.setPixmap(get_icon("lock", "#22c55e", 14).pixmap(14, 14))
            else:
                self.ssl_lbl.setPixmap(get_icon("unlock", "#f59e0b", 14).pixmap(14, 14))
            view = self._active_view()
            if view:
                self.settings.add_history(view.title(), url_str)

        domain = urllib.parse.urlparse(url_str).netloc.lower()
        cnt = self.shields_interceptor.get_site_blocked_count(domain)
        self.shields_btn.setText(f" {cnt}")

    def _handle_internal_scheme(self, url_str: str) -> bool:
        """Handles interactive Speed Dial commands: add/delete bookmarks, wallpaper switching."""
        if not url_str.startswith("xbrowser://"):
            return False

        if url_str == "xbrowser://speeddial" or url_str == "xbrowser://readermode":
            return False

        if url_str.startswith("xbrowser://add-bookmark"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            if "title" in params and "url" in params:
                title = params["title"][0].strip()
                url = params["url"][0].strip()
                cat = params.get("category", ["favorites"])[0].strip()
                if title and url:
                    self.settings.add_bookmark(title, url, cat)
                    self.bookmark_bar.refresh_bookmarks()
                    self.status_msg_lbl.setText(f"Shortcut '{title}' berhasil ditambahkan ke Speed Dial.")
                    QTimer.singleShot(
                        40,
                        lambda: self._active_view().load_start_page() if self._active_view() else None,
                    )
                    return True

            title, ok1 = QInputDialog.getText(
                self, "Tambah Shortcut Speed Dial", "Nama Shortcut Situs:"
            )
            if ok1 and title.strip():
                url, ok2 = QInputDialog.getText(
                    self, "Tambah Shortcut Speed Dial", "Alamat URL Situs:", text="https://"
                )
                if ok2 and url.strip():
                    self.settings.add_bookmark(title.strip(), url.strip())
                    self.bookmark_bar.refresh_bookmarks()
                    self.status_msg_lbl.setText(
                        f"Shortcut '{title}' berhasil ditambahkan ke Speed Dial."
                    )
                    QTimer.singleShot(
                        40,
                        lambda: self._active_view().load_start_page() if self._active_view() else None,
                    )
            return True

        if url_str.startswith("xbrowser://delete-bookmark"):
            try:
                parsed = urllib.parse.urlparse(url_str)
                params = urllib.parse.parse_qs(parsed.query)
                if "index" in params:
                    idx = int(params["index"][0])
                    self.settings.delete_bookmark(idx)
                    self.bookmark_bar.refresh_bookmarks()
                    self.status_msg_lbl.setText(f"Shortcut ke-{idx + 1} berhasil dihapus.")
                    QTimer.singleShot(
                        40,
                        lambda: self._active_view().load_start_page() if self._active_view() else None,
                    )
            except Exception as e:
                print(f"Error deleting bookmark: {e}")
            return True

        if url_str.startswith("xbrowser://cycle-wallpaper"):
            presets = [
                "cyberpunk", "nord", "space", "sunset", "ocean",
                "dynamic_stars", "dynamic_matrix", "dynamic_aurora",
            ]
            cur = self.settings.get("appearance", "wallpaper", "cyberpunk")
            idx = presets.index(cur) if cur in presets else 0
            nxt = presets[(idx + 1) % len(presets)]
            self.settings.set("appearance", "wallpaper", nxt)
            self.settings.set("appearance", "custom_wallpaper_path", "")
            self.status_msg_lbl.setText(
                f"Latar Belakang Speed Dial: {nxt.replace('_', ' ').capitalize()}"
            )
            QTimer.singleShot(
                40,
                lambda: self._active_view().load_start_page() if self._active_view() else None,
            )
            return True

        if url_str.startswith("xbrowser://set-wallpaper"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            mode = params.get("mode", ["cyberpunk"])[0]
            self.settings.set("appearance", "wallpaper", mode)
            self.settings.set("appearance", "custom_wallpaper_path", "")
            self.status_msg_lbl.setText(
                f"Wallpaper diubah: {mode.replace('_', ' ').capitalize()}"
            )
            QTimer.singleShot(
                40,
                lambda: self._active_view().load_start_page() if self._active_view() else None,
            )
            return True

        if url_str.startswith("xbrowser://choose-wallpaper"):
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Pilih Wallpaper Gambar atau Video",
                "",
                "Semua Media Latar (*.png *.jpg *.jpeg *.webp *.mp4 *.webm);;Gambar (*.png *.jpg *.jpeg *.webp);;Video (*.mp4 *.webm)",
            )
            if file_path:
                self.settings.set("appearance", "wallpaper", file_path)
                self.settings.set("appearance", "custom_wallpaper_path", file_path)
                self.status_msg_lbl.setText("Wallpaper custom berhasil dipasang!")
                QTimer.singleShot(
                    40,
                    lambda: self._active_view().load_start_page() if self._active_view() else None,
                )
            return True

        if url_str.startswith("xbrowser://set-speeddial-category"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            cat = params.get("cat", ["all"])[0]
            self.settings.set("appearance", "selected_category", cat)
            return True

        if url_str.startswith("xbrowser://download-youtube"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            yt_url = params.get("url", [None])[0]
            QTimer.singleShot(20, lambda: self._open_youtube_downloader(yt_url))
            return True

        if url_str.startswith("xbrowser://play-media"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            media_url = params.get("url", [""])[0].strip()
            title = params.get("title", ["Media Stream"])[0]
            if media_url:
                m_scheme = urllib.parse.urlparse(media_url).scheme.lower()
                if m_scheme not in ("http", "https"):
                    print(f"[SECURITY ALERT] Disallowed non-HTTP(S) scheme via xbrowser://play-media: {media_url}")
                    return True
                QTimer.singleShot(20, lambda u=media_url, t=title: self.pip_window.play_media(u, t))
            return True

        if url_str.startswith("xbrowser://downloads"):
            QTimer.singleShot(20, self._open_downloads_dialog)
            return True

        if url_str.startswith("xbrowser://open-tor"):
            QTimer.singleShot(20, self._open_tor_circuit)
            return True

        if url_str.startswith("xbrowser://open-doh"):
            from src.privacy_engine import DoHSettingsDialog
            QTimer.singleShot(20, lambda: DoHSettingsDialog(self).exec())
            return True

        if url_str.startswith("xbrowser://open-lasso"):
            QTimer.singleShot(20, lambda: ProcessLassoDialog(self.lasso_optimizer, self).exec())
            return True

        if url_str.startswith("xbrowser://open-appearance") or url_str.startswith("xbrowser://open-winaero"):
            QTimer.singleShot(20, self._open_appearance_dialog)
            return True

        if url_str.startswith("xbrowser://open-split-view"):
            QTimer.singleShot(20, self.tab_widget.toggle_split_view)
            return True

        if url_str.startswith("xbrowser://open-history"):
            QTimer.singleShot(20, lambda: self.sidebar.drawer.show_panel("history"))
            return True

        if url_str.startswith("xbrowser://wake-tab"):
            idx = self.tab_widget.stack.currentIndex()
            self.tab_widget.wake_tab(idx)
            return True

        if url_str.startswith("xbrowser://open-memory-saver") or url_str.startswith("xbrowser://memory-saver"):
            QTimer.singleShot(20, self._open_memory_saver)
            return True

        if url_str.startswith("xbrowser://proceed-dangerous"):
            parsed = urllib.parse.urlparse(url_str)
            params = urllib.parse.parse_qs(parsed.query)
            target = params.get("url", [""])[0].strip()
            if target:
                t_parsed = urllib.parse.urlparse(target)
                if t_parsed.scheme.lower() not in ("http", "https") or not t_parsed.hostname:
                    return True
                domain = t_parsed.hostname
                from src.phishing_detector import get_phishing_detector
                get_phishing_detector().bypass_domain(domain)
                v = self._active_view()
                if v:
                    QTimer.singleShot(20, lambda t=target: v.load(QUrl(t)))
            return True

        if url_str.startswith("xbrowser://open-ai-summary") or url_str.startswith("xbrowser://summarize"):
            QTimer.singleShot(20, self._open_ai_summarizer)
            return True

        if url_str.startswith("xbrowser://open-command-palette"):
            QTimer.singleShot(20, self._open_command_palette)
            return True

        if url_str.startswith("xbrowser://toggle-vertical-tabs"):
            QTimer.singleShot(20, self.tab_widget.toggle_vertical_tabs)
            return True

        return False

    def _on_load_progress(self, p: int) -> None:
        if p < 100:
            self._is_loading = True
            self.progress_bar.show()
            self.progress_bar.setValue(p)
            self.reload_btn.setIcon(get_icon("stop", "#ef4444", 16))
        else:
            self._is_loading = False
            self.progress_bar.hide()
            reload_col = "#f8fafc" if self.theme_manager.is_dark else "#1e293b"
            self.reload_btn.setIcon(get_icon("reload", reload_col, 16))

    def _toggle_reload(self) -> None:
        view = self._active_view()
        if not view:
            return
        if self._is_loading:
            view.stop()
        else:
            view.reload()

    def _on_element_blocked(self, domain: str, url: str) -> None:
        view = self._active_view()
        if view:
            cur_domain = urllib.parse.urlparse(view.url().toString()).netloc.lower()
            if domain == cur_domain:
                cnt = self.shields_interceptor.get_site_blocked_count(domain)
                self.shields_btn.setText(f" {cnt}")

    def _open_shields_popover(self) -> None:
        view = self._active_view()
        domain = "this site"
        if view:
            domain = urllib.parse.urlparse(view.url().toString()).netloc.lower() or "this site"
        popover = ShieldsPopover(self.shields_interceptor, domain, self)
        popover.toggled.connect(
            lambda active: self._active_view().reload() if self._active_view() else None
        )
        pt = self.shields_btn.mapToGlobal(QPoint(0, self.shields_btn.height() + 4))
        popover.move(pt)
        popover.show()

    def _open_tor_circuit(self) -> None:
        dlg = TorCircuitDialog(self.tor_engine, self, is_dark=self.theme_manager.is_dark)
        dlg.exec()

    def _on_tor_status_changed(self, connected: bool, msg: str) -> None:
        if connected:
            self.tor_btn.setStyleSheet("""
                QPushButton {
                    background-color: #7c3aed;
                    color: white;
                    font-weight: bold;
                    border-radius: 12px;
                    padding: 0 8px;
                    font-size: 11px;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #6d28d9;
                }
            """)
            self.tor_btn.setIcon(get_icon("onion", "#ffffff", 14))
            self.tor_btn.setText(" Tor: Active")
            self.tor_btn.setToolTip(
                f"Tor Network: Active (Port {self.tor_engine.proxy_port}) - Klik untuk info"
            )
        else:
            self.tor_btn.setStyleSheet("""
                QPushButton {
                    background-color: rgba(124, 58, 237, 0.15);
                    color: #c084fc;
                    font-weight: bold;
                    border-radius: 12px;
                    padding: 0 8px;
                    font-size: 11px;
                    border: 1px solid rgba(167, 139, 250, 0.3);
                }
                QPushButton:hover {
                    background-color: rgba(124, 58, 237, 0.35);
                }
            """)
            self.tor_btn.setIcon(get_icon("onion", "#a78bfa", 14))
            self.tor_btn.setText(" Tor")
            self.tor_btn.setToolTip("Tor Network: Nonaktif - Klik untuk mengaktifkan")
        self._update_privacy_label()

    def _update_privacy_label(self) -> None:
        if hasattr(self, "privacy_mode_lbl"):
            parts = ["Shields Active"]
            if self.tor_engine.is_connected:
                parts.append("Tor Network (Encrypted)")
            else:
                parts.append("Direct Connection")
            self.privacy_mode_lbl.setText(" | ".join(parts))

    def _refresh_extension_action_icons(self) -> None:
        if hasattr(self, "extensions_btn"):
            is_dark = self.theme_manager.is_dark if hasattr(self, "theme_manager") else True
            icon_col = "#a78bfa" if is_dark else "#7c3aed"
            self.extensions_btn.setIcon(get_icon("puzzle", icon_col, 16))
            count = len(self.ext_engine.get_all_extensions())
            self.extensions_btn.setToolTip(f"Ekstensi ({count} terpasang - Buka Dropdown)")

    def _show_extensions_dropdown(self) -> None:
        popup = ExtensionsMenuPopup(self, self.extensions_btn)
        popup.show()

    def _show_extension_popup(self, ext, btn: QPushButton) -> None:
        pt = btn.mapToGlobal(QPoint(btn.width() // 2, btn.height()))
        popup = ExtensionPopupDialog(ext, pt, self)
        popup.exec()

    def _open_extensions_manager(self) -> None:
        dlg = ExtensionManagerDialog(self)
        dlg.exec()
        self._refresh_extension_action_icons()

    def _on_download_requested(self, download: QWebEngineDownloadRequest) -> None:
        download.accept()
        self.downloads.append(download)
        if not self._download_dialog or not self._download_dialog.isVisible():
            self._download_dialog = DownloadManagerDialog(
                self.downloads, is_dark=self.theme_manager.is_dark, parent=self
            )
            self._download_dialog.show()
        self._download_dialog.raise_()
        self._download_dialog.activateWindow()

    def _open_youtube_downloader(self, target_url: Optional[str] = None) -> None:
        """Open modern YouTube downloader dialog with MP4 1080p/720p/360p & MP3 support."""
        if not target_url:
            view = self._active_view()
            target_url = view.url().toString() if view else ""

        if not target_url or not is_youtube_watch_url(target_url):
            default_val = target_url if (target_url and "youtube.com" in target_url) else "https://www.youtube.com/watch?v="
            url_in, ok = QInputDialog.getText(
                self,
                "Unduh Video YouTube",
                "Masukkan URL Video atau Shorts YouTube:",
                text=default_val,
            )
            if not ok or not url_in.strip():
                return
            target_url = url_in.strip()

        dlg = YouTubeDownloadDialog(target_url, is_dark=self.theme_manager.is_dark, parent=self)
        dlg.exec()

    def _open_downloads_dialog(self) -> None:
        """Open high-speed multi-thread download manager (IDM-style)."""
        dlg = DownloadManagerDialog(
            self.downloads, is_dark=self.theme_manager.is_dark, parent=self
        )
        self._download_dialog = dlg
        dlg.exec()

    def closeEvent(self, event) -> None:
        """Clean shutdown of background Tor daemon, download threads, and child windows."""
        try:
            if hasattr(self, "tor_engine") and self.tor_engine:
                self.tor_engine.stop_tor()
            if hasattr(self, "accel_manager") and self.accel_manager:
                for task in self.accel_manager.get_all_tasks():
                    if task.status in ("Downloading", "Menyiapkan"):
                        task.cancel()
            if hasattr(self, "pip_window") and self.pip_window:
                self.pip_window.close()
            if hasattr(self, "settings") and self.settings:
                self.settings.flush()
            super().closeEvent(event)
        except Exception as e:
            print(f"[!] Error during MainWindow closeEvent: {e}")

    def _open_settings_dialog(self) -> None:
        QMessageBox.information(
            self,
            "Pengaturan XBrowser Pure",
            "Konfigurasi aktif tersimpan di ~/.xbrowser/config.json.\n\n"
            "* Tema Aktif: Dark / Light Mode\n"
            "* Mesin Pencari: Google / Brave / DuckDuckGo\n"
            "* Privasi & Anonimitas: Tor Network Engine Resmi (SOCKS5 9050 + Control 9051)\n"
            "* Pengoptimal Proses: Process Lasso ProBalance Thread Priority\n"
            "* AdBlocker & Pelindung: Brave Shields Real-time Engine\n"
            "* Dukungan Ekstensi: Chrome & Opera Manifest V2/V3 Aktif",
        )

    def _open_command_palette(self) -> None:
        """Open Arc/Spotlight style Command Palette (Ctrl+K / Ctrl+Shift+P)."""
        from src.command_palette import CommandPaletteDialog
        dlg = CommandPaletteDialog(self)
        dlg_x = self.x() + (self.width() - dlg.width()) // 2
        dlg_y = self.y() + 80
        dlg.move(dlg_x, dlg_y)
        dlg.exec()

    def _open_ai_summarizer(self) -> None:
        """Extract text from the active webpage and summarize key takeaways offline."""
        from src.ai_summarizer import AISummarizerDialog
        view = self._active_view()
        if not view:
            return
        title = view.title() or "Halaman Web"

        def on_text_extracted(text: str) -> None:
            dlg = AISummarizerDialog(title, text or "", main_window=self)
            dlg.exec()

        view.page().runJavaScript(
            "document.body ? document.body.innerText : ''",
            on_text_extracted,
        )

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            if hasattr(self, "max_btn"):
                icon_col = "#cbd5e1"
                if hasattr(self, "theme_manager") and not self.theme_manager.is_dark:
                    icon_col = "#475569"
                self.max_btn.setIcon(
                    get_icon("restore" if self.isMaximized() else "maximize", icon_col, 14)
                )
            if self.isMinimized():
                self.lasso_optimizer.on_focus_lost()
                if hasattr(self, "tab_widget") and self.tab_widget:
                    self.tab_widget.snooze_background_tabs()
                self.limiter.trim_memory()
            else:
                self.lasso_optimizer.on_focus_gained()
        elif event.type() == QEvent.Type.ActivationChange:
            is_active = self.isActiveWindow()
            if getattr(self, "_last_is_active_window", None) != is_active:
                self._last_is_active_window = is_active
                if is_active:
                    self.lasso_optimizer.on_focus_gained()
                else:
                    self.lasso_optimizer.on_focus_lost()

    def _get_edge_at(self, pos: QPoint) -> Optional[str]:
        if self.isMaximized():
            return None
        w = self.width()
        h = self.height()
        bw = self.BORDER_WIDTH
        x = pos.x()
        y = pos.y()
        left = x <= bw
        right = x >= (w - bw)
        top = y <= bw
        bottom = y >= (h - bw)

        if top and left:
            return "top-left"
        if top and right:
            return "top-right"
        if bottom and left:
            return "bottom-left"
        if bottom and right:
            return "bottom-right"
        if left:
            return "left"
        if right:
            return "right"
        if top:
            return "top"
        if bottom:
            return "bottom"
        return None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._get_edge_at(event.pos())
            if edge:
                self._resize_edge = edge
                self._resize_start_geom = self.geometry()
                self._resize_start_pos = event.globalPosition().toPoint()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._resize_edge and self._resize_start_geom and self._resize_start_pos:
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            g = self._resize_start_geom
            new_rect = self.geometry()
            if "right" in self._resize_edge:
                new_rect.setWidth(max(self.minimumWidth(), g.width() + delta.x()))
            if "bottom" in self._resize_edge:
                new_rect.setHeight(max(self.minimumHeight(), g.height() + delta.y()))
            if "left" in self._resize_edge:
                w = max(self.minimumWidth(), g.width() - delta.x())
                new_rect.setLeft(g.right() - w)
            if "top" in self._resize_edge:
                h = max(self.minimumHeight(), g.height() - delta.y())
                new_rect.setTop(g.bottom() - h)
            self.setGeometry(new_rect)
            event.accept()
            return

        if self.isMaximized():
            if getattr(self, "_active_border_cursor", None) is not None:
                self.unsetCursor()
                self._active_border_cursor = None
            super().mouseMoveEvent(event)
            return

        edge = self._get_edge_at(event.pos())
        target_cursor = None
        if edge in ("left", "right"):
            target_cursor = Qt.CursorShape.SizeHorCursor
        elif edge in ("top", "bottom"):
            target_cursor = Qt.CursorShape.SizeVerCursor
        elif edge in ("top-left", "bottom-right"):
            target_cursor = Qt.CursorShape.SizeFDiagCursor
        elif edge in ("top-right", "bottom-left"):
            target_cursor = Qt.CursorShape.SizeBDiagCursor

        cur = getattr(self, "_active_border_cursor", None)
        if target_cursor != cur:
            self._active_border_cursor = target_cursor
            if target_cursor is not None:
                self.setCursor(target_cursor)
            else:
                self.unsetCursor()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._resize_edge = None
        self._resize_start_geom = None
        self._resize_start_pos = None
        if getattr(self, "_active_border_cursor", None) is not None:
            self.unsetCursor()
            self._active_border_cursor = None
        super().mouseReleaseEvent(event)

    def _setup_win32_taskbar_styles(self) -> None:
        """Ensures Windows taskbar click toggles minimize/restore on frameless window."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = int(self.winId())
            GWL_STYLE = -16
            WS_MINIMIZEBOX = 0x20000
            WS_MAXIMIZEBOX = 0x10000
            WS_SYSMENU = 0x80000

            GetWindowLongPtr = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            SetWindowLongPtr = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            GetWindowLongPtr.argtypes = [ctypes.c_void_p, ctypes.c_int]
            GetWindowLongPtr.restype = ctypes.c_ssize_t
            SetWindowLongPtr.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
            SetWindowLongPtr.restype = ctypes.c_ssize_t

            style = GetWindowLongPtr(hwnd, GWL_STYLE)
            SetWindowLongPtr(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU)
        except Exception as e:
            print(f"[!] Win32 taskbar style error: {e}")

    def nativeEvent(self, eventType, message):
        """Handles native Win32 messages including taskbar minimize/restore commands & work area limits."""
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes

                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 274:  # WM_SYSCOMMAND
                    cmd = msg.wParam & 0xFFF0
                    if cmd == 0xF020:  # SC_MINIMIZE
                        self.showMinimized()
                        return True, 0
                    if cmd == 0xF120:  # SC_RESTORE
                        if self.isMaximized():
                            self.showMaximized()
                        else:
                            self.showNormal()
                        return True, 0

                if msg.message == 36:  # WM_GETMINMAXINFO
                    user32 = ctypes.windll.user32

                    class POINT(ctypes.Structure):
                        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

                    class MINMAXINFO(ctypes.Structure):
                        _fields_ = [
                            ("ptReserved", POINT),
                            ("ptMaxSize", POINT),
                            ("ptMaxPosition", POINT),
                            ("ptMinTrackSize", POINT),
                            ("ptMaxTrackSize", POINT),
                        ]

                    class RECT(ctypes.Structure):
                        _fields_ = [
                            ("left", ctypes.c_long),
                            ("top", ctypes.c_long),
                            ("right", ctypes.c_long),
                            ("bottom", ctypes.c_long),
                        ]

                    class MONITORINFO(ctypes.Structure):
                        _fields_ = [
                            ("cbSize", ctypes.c_ulong),
                            ("rcMonitor", RECT),
                            ("rcWork", RECT),
                            ("dwFlags", ctypes.c_ulong),
                        ]

                    user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
                    user32.MonitorFromWindow.restype = ctypes.c_void_p
                    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
                    user32.GetMonitorInfoW.restype = ctypes.c_int

                    mmi = MINMAXINFO.from_address(msg.lParam)
                    hMonitor = user32.MonitorFromWindow(int(self.winId()), 2)
                    if hMonitor:
                        mi = MONITORINFO()
                        mi.cbSize = ctypes.sizeof(MONITORINFO)
                        if user32.GetMonitorInfoW(hMonitor, ctypes.byref(mi)):
                            mmi.ptMaxPosition.x = abs(mi.rcWork.left - mi.rcMonitor.left)
                            mmi.ptMaxPosition.y = abs(mi.rcWork.top - mi.rcMonitor.top)
                            mmi.ptMaxSize.x = abs(mi.rcWork.right - mi.rcWork.left)
                            mmi.ptMaxSize.y = abs(mi.rcWork.bottom - mi.rcWork.top)
                            mmi.ptMaxTrackSize.x = mmi.ptMaxSize.x
                            mmi.ptMaxTrackSize.y = mmi.ptMaxSize.y
                            return True, 0
            except Exception:
                return False, 0
        return False, 0
