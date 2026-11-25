"""
XBrowser Modern Chrome-Style 3-Dot Overflow Menu
Provides:
- Fully dynamic Light Mode and Dark Mode support with high contrast (no invisible text)
- New Tab, New Window, New Incognito Window
- Passwords, History, Downloads, Bookmarks, Tab groups, Extensions, Clear browsing data
- Inline Interactive Zoom Controls ([-] 100% [+] [Full Screen])
- Print, Snapshot, PiP, Reader Mode, Split View, Appearance Studio, Memory Saver, Tor, DevTools, View Source, Google Lens, Translate, Find, Settings
- Robust crash-proof click handlers
"""

from typing import Callable, Optional

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QGraphicsDropShadowEffect
)
from PyQt6.QtGui import QColor

from src.icons import get_icon


class ChromeMenuItem(QFrame):
    clicked = pyqtSignal()

    def __init__(
        self,
        icon_name: str,
        text: str,
        shortcut: str = "",
        has_arrow: bool = False,
        icon_color: Optional[str] = None,
        is_dark: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        hover_bg = "#222738" if is_dark else "#f1f5f9"
        self.setStyleSheet(f"""
            ChromeMenuItem {{
                background-color: transparent;
                border-radius: 6px;
            }}
            ChromeMenuItem:hover {{
                background-color: {hover_bg};
            }}
            QLabel {{
                background: transparent;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(10)

        final_icon_color = icon_color or ("#94a3b8" if is_dark else "#475569")
        self.icon_lbl = QLabel()
        self.icon_lbl.setStyleSheet("background: transparent;")
        self.icon_lbl.setPixmap(get_icon(icon_name, final_icon_color, 16).pixmap(16, 16))
        layout.addWidget(self.icon_lbl)

        text_color = "#f8fafc" if is_dark else "#0f172a"
        self.text_lbl = QLabel(text)
        self.text_lbl.setStyleSheet(
            f"color: {text_color}; font-size: 13px; font-weight: 500; background: transparent;"
        )
        layout.addWidget(self.text_lbl, 1)

        if shortcut:
            self.sc_lbl = QLabel(shortcut)
            sc_bg = "#1e2436" if is_dark else "#f1f5f9"
            sc_border = "#2e3549" if is_dark else "#e2e8f0"
            sc_color = "#94a3b8" if is_dark else "#475569"
            self.sc_lbl.setStyleSheet(f"""
                QLabel {{
                    color: {sc_color};
                    background-color: {sc_bg};
                    border: 1px solid {sc_border};
                    border-radius: 4px;
                    padding: 2px 7px;
                    font-size: 11px;
                    font-weight: 600;
                }}
            """)
            layout.addWidget(self.sc_lbl)

        if has_arrow:
            self.arrow_lbl = QLabel()
            self.arrow_lbl.setStyleSheet("background: transparent;")
            arrow_color = "#94a3b8" if is_dark else "#64748b"
            self.arrow_lbl.setPixmap(get_icon("chevron_right", arrow_color, 12).pixmap(12, 12))
            layout.addWidget(self.arrow_lbl)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ChromeMenuPopup(QWidget):
    """
    Floating Chrome-style 3-dot dropdown popup with dynamic Dark/Light theme.
    Spacious 380px width with keyboard shortcut chips and zero text clipping.
    """

    def __init__(self, main_window, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.main_window = main_window
        self.is_dark = (
            self.main_window.theme_manager.is_dark
            if hasattr(self.main_window, "theme_manager")
            else True
        )

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setMaximumHeight(740)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        card_bg = "#161926" if self.is_dark else "#ffffff"
        card_border = "#2e3549" if self.is_dark else "#cbd5e1"

        card = QFrame()
        card.setObjectName("ChromeMenuCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setStyleSheet(f"""
            QFrame#ChromeMenuCard {{
                background-color: {card_bg};
                border: 1px solid {card_border};
                border-radius: 12px;
            }}
        """)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 160 if self.is_dark else 70))
        shadow.setOffset(0, 6)
        card.setGraphicsEffect(shadow)
        root.addWidget(card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        handle_col = "#475569" if self.is_dark else "#cbd5e1"
        handle_hover = "#64748b" if self.is_dark else "#94a3b8"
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

        content = QWidget()
        content.setStyleSheet(f"background-color: {card_bg};")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(8, 8, 14, 8)
        content_layout.setSpacing(2)

        name_color = "#f8fafc" if self.is_dark else "#0f172a"

        self._add_action(content_layout, "plus", "New tab", "Ctrl+T", self._on_new_tab)
        self._add_action(content_layout, "history", "Buka Kembali Tab yang Ditutup", "Ctrl+Shift+T", self._on_reopen_tab)
        self._add_action(content_layout, "window_new", "New window", "Ctrl+N", self._on_new_window)
        self._add_action(content_layout, "incognito", "New Incognito / Tor window", "Ctrl+Shift+N", self._on_new_tor_window)

        self._add_divider(content_layout)

        self._add_action(content_layout, "vault", "Passwords and autofill", has_arrow=True, callback=self._on_passwords)
        self._add_action(content_layout, "history", "History", "Ctrl+H", has_arrow=True, callback=self._on_history)
        self._add_action(content_layout, "downloads", "Downloads", "Ctrl+J", callback=self._on_downloads)
        self._add_action(content_layout, "downloads", "Unduh Video YouTube...", icon_color="#ef4444", callback=self._on_youtube_download)
        self._add_action(content_layout, "star", "Bookmarks and lists", has_arrow=True, callback=self._on_bookmarks)
        self._add_action(content_layout, "globe", "Impor dari Google Chrome...", icon_color="#3b82f6", callback=self._on_import_chrome)
        self._add_action(content_layout, "shield", "Impor dari Brave Browser...", icon_color="#f97316", callback=self._on_import_brave)
        self._add_action(content_layout, "tab_groups", "Tab groups", has_arrow=True, callback=self._on_tab_groups)
        self._add_action(content_layout, "puzzle", "Extensions", has_arrow=True, callback=self._on_extensions)
        self._add_action(content_layout, "trash", "Delete browsing data...", "Ctrl+Shift+Del", callback=self._on_clear_data)

        self._add_divider(content_layout)

        # Inline Zoom Control Bar
        zoom_frame = QFrame()
        zoom_frame.setFixedHeight(38)
        zoom_frame.setStyleSheet("background: transparent; border-radius: 6px; padding: 0 4px;")
        z_layout = QHBoxLayout(zoom_frame)
        z_layout.setContentsMargins(6, 0, 6, 0)
        z_layout.setSpacing(6)

        zoom_icon = QLabel()
        zoom_icon.setStyleSheet("background: transparent;")
        zoom_icon.setPixmap(get_icon("zoom", "#94a3b8" if self.is_dark else "#475569", 16).pixmap(16, 16))
        z_layout.addWidget(zoom_icon)

        zoom_title = QLabel("Zoom")
        zoom_title.setStyleSheet(
            f"color: {name_color}; font-size: 13px; font-weight: 500; background: transparent;"
        )
        z_layout.addWidget(zoom_title, 1)

        icon_btn_color = "#cbd5e1" if self.is_dark else "#475569"

        btn_minus = QPushButton()
        btn_minus.setFixedSize(28, 28)
        btn_minus.setIcon(get_icon("minus", icon_btn_color, 14))
        btn_minus.setIconSize(QSize(14, 14))
        btn_minus.setStyleSheet(self._pill_btn_style())
        btn_minus.setToolTip("Perkecil Tampilan (Ctrl+-)")
        btn_minus.clicked.connect(self._on_zoom_out)
        z_layout.addWidget(btn_minus)

        val_bg = "#222738" if self.is_dark else "#f1f5f9"
        val_border = "#2e3549" if self.is_dark else "#cbd5e1"
        val_text = "#f8fafc" if self.is_dark else "#0f172a"
        val_hover = "#2e3549" if self.is_dark else "#e2e8f0"

        self.zoom_val_lbl = QPushButton(self._get_current_zoom_str())
        self.zoom_val_lbl.setFixedWidth(52)
        self.zoom_val_lbl.setFixedHeight(28)
        self.zoom_val_lbl.setStyleSheet(f"""
            QPushButton {{
                background-color: {val_bg};
                border: 1px solid {val_border};
                border-radius: 6px;
                color: {val_text};
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {val_hover};
            }}
        """)
        self.zoom_val_lbl.setToolTip("Klik untuk Reset ke 100% (Ctrl+0)")
        self.zoom_val_lbl.clicked.connect(self._on_zoom_reset)
        z_layout.addWidget(self.zoom_val_lbl)

        btn_plus = QPushButton()
        btn_plus.setFixedSize(28, 28)
        btn_plus.setIcon(get_icon("plus", icon_btn_color, 14))
        btn_plus.setIconSize(QSize(14, 14))
        btn_plus.setStyleSheet(self._pill_btn_style())
        btn_plus.setToolTip("Perbesar Tampilan (Ctrl++)")
        btn_plus.clicked.connect(self._on_zoom_in)
        z_layout.addWidget(btn_plus)

        btn_fs = QPushButton()
        btn_fs.setFixedSize(28, 28)
        btn_fs.setIcon(get_icon("fullscreen", icon_btn_color, 14))
        btn_fs.setIconSize(QSize(14, 14))
        btn_fs.setStyleSheet(self._pill_btn_style())
        btn_fs.setToolTip("Layar Penuh (F11)")
        btn_fs.clicked.connect(self._on_fullscreen_toggle)
        z_layout.addWidget(btn_fs)

        content_layout.addWidget(zoom_frame)
        self._add_divider(content_layout)

        self._add_action(content_layout, "printer", "Print...", "Ctrl+P", callback=self._on_print)
        self._add_action(content_layout, "camera", "Ambil Tangkapan Layar (Snapshot)", "Ctrl+Shift+S", callback=self._on_snapshot)
        self._add_action(content_layout, "pip", "Picture-in-Picture Floating Player", "F10", callback=self._on_pip)
        self._add_action(content_layout, "reader", "Distraction-Free Reader Mode", "F9", callback=self._on_reader_mode)
        self._add_action(
            content_layout, "workspace_2", "Mode Layar Belah (Split View Dua Tab)", "Alt+S",
            icon_color="#a855f7" if self.is_dark else "#7c3aed", callback=self._on_toggle_split,
        )
        self._add_action(
            content_layout, "palette", "Pengaturan Tampilan & Efek Visual",
            icon_color="#38bdf8" if self.is_dark else "#0284c7", callback=self._on_open_appearance,
        )
        self._add_action(
            content_layout, "moon", "Penghemat Memori (Sleeping Tabs)...",
            icon_color="#38bdf8" if self.is_dark else "#0284c7", callback=self._on_open_memory_saver,
        )
        self._add_action(
            content_layout, "onion", "Koneksi Anonim Tor Network",
            icon_color="#c084fc" if self.is_dark else "#a78bfa", callback=self._on_open_tor,
        )
        self._add_action(
            content_layout, "code", "Developer Tools", "F12",
            icon_color="#38bdf8" if self.is_dark else "#0284c7", callback=self._on_devtools,
        )
        self._add_action(
            content_layout, "inspect", "Lihat Sumber Halaman", "Ctrl+U",
            icon_color="#94a3b8" if self.is_dark else "#64748b", callback=self._on_view_source,
        )
        self._add_action(content_layout, "lens", "Search this tab with Google Lens", callback=self._on_google_lens)
        self._add_action(content_layout, "translate", "Translate...", callback=self._on_translate)
        self._add_action(content_layout, "find", "Find and edit", "Ctrl+F", has_arrow=True, callback=self._on_find)

        self._add_divider(content_layout)

        self._add_action(content_layout, "settings", "Settings", callback=self._on_settings)
        self._add_action(content_layout, "close", "Exit XBrowser", callback=self._on_exit)

        scroll.setWidget(content)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(2, 2, 2, 2)
        c_layout.addWidget(scroll)

    def _pill_btn_style(self) -> str:
        bg = "#222738" if self.is_dark else "#f1f5f9"
        border = "#2e3549" if self.is_dark else "#cbd5e1"
        hover = "#2e3549" if self.is_dark else "#e2e8f0"
        return f"""
            QPushButton {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
        """

    def _add_action(
        self,
        layout: QVBoxLayout,
        icon_name: str,
        text: str,
        shortcut: str = "",
        callback: Optional[Callable] = None,
        has_arrow: bool = False,
        icon_color: Optional[str] = None,
    ) -> None:
        item = ChromeMenuItem(icon_name, text, shortcut, has_arrow, icon_color, self.is_dark, self)
        if callback:
            item.clicked.connect(lambda: self._trigger_and_close(callback))
        layout.addWidget(item)

    def _add_divider(self, layout: QVBoxLayout) -> None:
        div_col = "#252b3d" if self.is_dark else "#e2e8f0"
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {div_col}; margin: 4px 6px; border: none;")
        layout.addWidget(line)

    def _trigger_and_close(self, cb: Callable) -> None:
        self.close()
        try:
            cb()
        except Exception as e:
            print(f"[!] Menu action error: {e}")

    def _get_current_zoom_str(self) -> str:
        try:
            view = self.main_window._active_view()
            if view and hasattr(view, "get_zoom_percent"):
                return f"{view.get_zoom_percent()}%"
        except Exception:
            pass
        return "100%"

    def _on_zoom_in(self) -> None:
        try:
            view = self.main_window._active_view()
            if view and hasattr(view, "zoom_in"):
                view.zoom_in()
                self.zoom_val_lbl.setText(f"{view.get_zoom_percent()}%")
        except Exception as e:
            print(f"[!] Zoom in error: {e}")

    def _on_zoom_out(self) -> None:
        try:
            view = self.main_window._active_view()
            if view and hasattr(view, "zoom_out"):
                view.zoom_out()
                self.zoom_val_lbl.setText(f"{view.get_zoom_percent()}%")
        except Exception as e:
            print(f"[!] Zoom out error: {e}")

    def _on_zoom_reset(self) -> None:
        try:
            view = self.main_window._active_view()
            if view and hasattr(view, "reset_zoom"):
                view.reset_zoom()
                self.zoom_val_lbl.setText("100%")
        except Exception as e:
            print(f"[!] Zoom reset error: {e}")

    def _on_fullscreen_toggle(self) -> None:
        self.close()
        try:
            if self.main_window.isFullScreen():
                self.main_window.showNormal()
            else:
                self.main_window.showFullScreen()
        except Exception as e:
            print(f"[!] Fullscreen error: {e}")

    def _on_new_tab(self) -> None:
        try:
            self.main_window.tab_widget.add_new_tab()
        except Exception as e:
            print(f"[!] New tab error: {e}")

    def _on_new_window(self) -> None:
        try:
            from src.main_window import MainWindow
            win = MainWindow()
            win.show()
        except Exception as e:
            print(f"[!] New window error: {e}")

    def _on_new_tor_window(self) -> None:
        try:
            self.main_window.tab_widget.add_new_tab(workspace="Tor Privacy")
        except Exception as e:
            print(f"[!] New Tor window error: {e}")

    def _on_passwords(self) -> None:
        try:
            from src.vault import PasswordVaultDialog
            import urllib.parse
            cur_dom = ""
            v = self.main_window._active_view()
            if v:
                cur_dom = urllib.parse.urlparse(v.url().toString()).netloc
            PasswordVaultDialog(cur_dom, self.main_window).exec()
        except Exception as e:
            print(f"[!] Password vault error: {e}")

    def _on_history(self) -> None:
        try:
            if hasattr(self.main_window, "sidebar") and hasattr(self.main_window.sidebar, "drawer"):
                self.close()
                self.main_window.sidebar.drawer.show_panel("history")
                return
            from src.features_hub import HistoryViewerDialog
            from PyQt6.QtCore import QUrl
            dlg = HistoryViewerDialog(self.main_window)
            dlg.open_url.connect(
                lambda url: self.main_window._active_view().load(QUrl(url))
                if self.main_window._active_view()
                else None
            )
            dlg.exec()
        except Exception as e:
            print(f"[!] History error: {e}")

    def _on_downloads(self) -> None:
        try:
            if hasattr(self.main_window, "_open_downloads_dialog"):
                self.main_window._open_downloads_dialog()
            else:
                from src.downloads import DownloadManagerDialog
                DownloadManagerDialog(
                    self.main_window.downloads, is_dark=self.is_dark, parent=self.main_window
                ).exec()
        except Exception as e:
            print(f"[!] Downloads error: {e}")

    def _on_youtube_download(self) -> None:
        try:
            if hasattr(self.main_window, "_open_youtube_downloader"):
                self.main_window._open_youtube_downloader()
            else:
                from src.youtube_downloader import YouTubeDownloadDialog
                v = self.main_window._active_view()
                url = v.url().toString() if v else ""
                dlg = YouTubeDownloadDialog(url, is_dark=self.is_dark, parent=self.main_window)
                dlg.exec()
        except Exception as e:
            print(f"[!] YouTube download error: {e}")

    def _on_bookmarks(self) -> None:
        try:
            if hasattr(self.main_window, "bookmark_bar"):
                self.main_window.bookmark_bar.setVisible(not self.main_window.bookmark_bar.isVisible())
                return
            view = self.main_window._active_view()
            if view:
                title = view.title() or "New Bookmark"
                url = view.url().toString()
                if url and url != "xbrowser://speeddial":
                    self.main_window.settings.add_bookmark(title, url)
                    if hasattr(self.main_window, "bookmark_bar"):
                        self.main_window.bookmark_bar.refresh_bookmarks()
                    if hasattr(self.main_window, "status_msg_lbl"):
                        self.main_window.status_msg_lbl.setText(f"Bookmark ditambahkan: {title}")
        except Exception as e:
            print(f"[!] Bookmarks error: {e}")

    def _on_import_chrome(self) -> None:
        try:
            self.close()
            from src.chrome_importer import ChromeImportDialog
            dlg = ChromeImportDialog(is_dark=self.is_dark, parent=self.main_window)
            if hasattr(self.main_window, "bookmark_bar"):
                dlg.data_imported.connect(
                    lambda stats: self.main_window.bookmark_bar.refresh_bookmarks()
                    if hasattr(self.main_window.bookmark_bar, "refresh_bookmarks")
                    else None
                )
            dlg.exec()
        except Exception as e:
            print(f"[!] Chrome Import error: {e}")

    def _on_import_brave(self) -> None:
        try:
            self.close()
            from src.brave_importer import BraveImportDialog
            dlg = BraveImportDialog(is_dark=self.is_dark, parent=self.main_window)
            if hasattr(self.main_window, "bookmark_bar"):
                dlg.data_imported.connect(
                    lambda stats: self.main_window.bookmark_bar.refresh_bookmarks()
                    if hasattr(self.main_window.bookmark_bar, "refresh_bookmarks")
                    else None
                )
            dlg.exec()
        except Exception as e:
            print(f"[!] Brave Import error: {e}")

    def _on_tab_groups(self) -> None:
        try:
            if hasattr(self.main_window, "drawer"):
                self.main_window.drawer.show_panel("notes")
            elif hasattr(self.main_window, "sidebar") and hasattr(self.main_window.sidebar, "drawer"):
                self.main_window.sidebar.drawer.show_panel("notes")
        except Exception as e:
            print(f"[!] Tab groups error: {e}")

    def _on_extensions(self) -> None:
        try:
            self.main_window._open_extensions_manager()
        except Exception as e:
            print(f"[!] Extensions error: {e}")

    def _on_clear_data(self) -> None:
        try:
            from src.features_hub import ClearBrowsingDataDialog
            ClearBrowsingDataDialog(self.main_window.profile, self.main_window).exec()
        except Exception as e:
            print(f"[!] Clear data error: {e}")

    def _on_print(self) -> None:
        try:
            view = self.main_window._active_view()
            if view:
                from PyQt6.QtWidgets import QFileDialog, QMessageBox
                path, _ = QFileDialog.getSaveFileName(
                    self.main_window,
                    "Cetak Halaman ke Dokumen PDF",
                    "Halaman_Web.pdf",
                    "Dokumen PDF (*.pdf)",
                )
                if path:
                    view.page().printToPdf(path)
                    QMessageBox.information(
                        self.main_window,
                        "Cetak Selesai",
                        f"Halaman web berhasil dicetak ke PDF:\n{path}",
                    )
        except Exception as e:
            print(f"[!] Print error: {e}")

    def _on_open_gemini(self) -> None:
        try:
            from PyQt6.QtCore import QUrl
            self.main_window.tab_widget.add_new_tab(QUrl("https://gemini.google.com"))
        except Exception as e:
            print(f"[!] Open Gemini error: {e}")

    def _on_open_appearance(self) -> None:
        try:
            from src.appearance_studio import AppearanceStudioDialog
            AppearanceStudioDialog(self.main_window.glass_engine, self.main_window, self.main_window).exec()
        except Exception as e:
            print(f"[!] Appearance error: {e}")

    def _on_open_memory_saver(self) -> None:
        try:
            if hasattr(self.main_window, "_open_memory_saver"):
                self.main_window._open_memory_saver()
            else:
                from src.memory_saver import MemorySaverManager, MemorySaverDialog
                mgr = MemorySaverManager.get_instance(getattr(self.main_window, "tab_widget", None))
                MemorySaverDialog(mgr, is_dark=self.is_dark, parent=self.main_window).exec()
        except Exception as e:
            print(f"[!] Memory saver error: {e}")

    def _on_open_lasso(self) -> None:
        try:
            from src.process_lasso import ProcessLassoDialog
            ProcessLassoDialog(self.main_window.lasso_optimizer, self.main_window).exec()
        except Exception as e:
            print(f"[!] Process Lasso error: {e}")

    def _on_open_tor(self) -> None:
        try:
            self.main_window._open_tor_circuit()
        except Exception as e:
            print(f"[!] Tor error: {e}")

    def _on_devtools(self) -> None:
        try:
            v = self.main_window._active_view()
            if v:
                from src.devtools import DevToolsManager
                DevToolsManager.get_instance().toggle_devtools(v, self.main_window)
        except Exception as e:
            print(f"[!] DevTools error: {e}")

    def _on_view_source(self) -> None:
        try:
            self.main_window._view_active_source()
        except Exception as e:
            print(f"[!] View source error: {e}")

    def _on_snapshot(self) -> None:
        self.close()
        try:
            from src.snapshot import take_snapshot
            v = self.main_window._active_view()
            if v:
                take_snapshot(v, self.main_window)
        except Exception as e:
            print(f"[!] Snapshot error: {e}")

    def _on_pip(self) -> None:
        self.close()
        try:
            from src.pip_window import trigger_web_pip
            v = self.main_window._active_view()
            if v and hasattr(self.main_window, "pip_window"):
                trigger_web_pip(v, self.main_window.pip_window)
        except Exception as e:
            print(f"[!] PiP error: {e}")

    def _on_reader_mode(self) -> None:
        self.close()
        try:
            from src.reader_mode import toggle_reader_mode
            v = self.main_window._active_view()
            if v:
                toggle_reader_mode(v)
        except Exception as e:
            print(f"[!] Reader mode error: {e}")

    def _on_google_lens(self) -> None:
        try:
            view = self.main_window._active_view()
            if view:
                url = view.url().toString()
                from PyQt6.QtCore import QUrl
                import urllib.parse
                lens_url = f"https://lens.google.com/uploadbyurl?url={urllib.parse.quote(url)}"
                self.main_window.tab_widget.add_new_tab(QUrl(lens_url))
        except Exception as e:
            print(f"[!] Google Lens error: {e}")

    def _on_translate(self) -> None:
        try:
            view = self.main_window._active_view()
            if view:
                url = view.url().toString()
                from PyQt6.QtCore import QUrl
                import urllib.parse
                tr_url = f"https://translate.google.com/translate?u={urllib.parse.quote(url)}"
                self.main_window.tab_widget.add_new_tab(QUrl(tr_url))
        except Exception as e:
            print(f"[!] Translate error: {e}")

    def _on_find(self) -> None:
        try:
            from PyQt6.QtWidgets import QInputDialog
            v = self.main_window._active_view()
            if v:
                text, ok = QInputDialog.getText(
                    self.main_window, "Cari di Halaman", "Masukkan kata pencarian:"
                )
                if ok and text.strip():
                    v.findText(text.strip())
        except Exception as e:
            print(f"[!] Find error: {e}")

    def _on_reopen_tab(self) -> None:
        self.close()
        try:
            if hasattr(self.main_window, "reopen_closed_tab"):
                self.main_window.reopen_closed_tab()
            elif hasattr(self.main_window, "tab_widget"):
                self.main_window.tab_widget.reopen_closed_tab()
        except Exception as e:
            print(f"[!] Reopen tab error: {e}")

    def _on_toggle_split(self) -> None:
        self.close()
        try:
            if hasattr(self.main_window, "toggle_split_view"):
                self.main_window.toggle_split_view()
            elif hasattr(self.main_window, "tab_widget"):
                self.main_window.tab_widget.toggle_split_view()
        except Exception as e:
            print(f"[!] Split view error: {e}")

    def _on_settings(self) -> None:
        try:
            self.main_window._open_settings_dialog()
        except Exception as e:
            print(f"[!] Settings error: {e}")

    def _on_exit(self) -> None:
        try:
            self.main_window.close()
        except Exception as e:
            print(f"[!] Exit error: {e}")
