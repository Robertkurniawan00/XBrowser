"""
XBrowser Sleeping Tabs & Memory Saver Engine
Automatically hibernates inactive background tabs to drastically free RAM
and keep the browser responsive, inspired by Microsoft Edge Sleeping Tabs
and Google Chrome Memory Saver.
"""

import sys
import time
import html
import urllib.parse

from PyQt6.QtCore import Qt, QObject, QTimer, pyqtSignal, QUrl
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QComboBox,
    QFrame,
    QMessageBox,
)

from src.settings import SettingsManager
from src.resource_limiter import ResourceLimiter
from src.icons import get_icon


SLEEPING_TAB_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} (Tertidur)</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 0;
    background: {bg_color};
    color: {text_color};
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 100vh;
    overflow: hidden;
    user-select: none;
    cursor: pointer;
  }}
  .card {{
    background: {card_bg};
    border: 1px solid {card_border};
    border-radius: 16px;
    padding: 36px 44px;
    text-align: center;
    max-width: 480px;
    box-shadow: 0 20px 45px rgba(0,0,0,0.35);
    backdrop-filter: blur(20px);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }}
  .card:hover {{
    transform: translateY(-2px);
    box-shadow: 0 24px 55px rgba(0,0,0,0.45);
  }}
  .icon {{
    font-size: 52px;
    margin-bottom: 16px;
    filter: drop-shadow(0 4px 12px rgba(56, 189, 248, 0.4));
  }}
  h2 {{
    margin: 0 0 10px 0;
    font-size: 20px;
    font-weight: 700;
    color: #38bdf8;
    letter-spacing: -0.3px;
  }}
  p {{
    margin: 0 0 22px 0;
    font-size: 13px;
    color: {sub_color};
    line-height: 1.6;
  }}
  .url-badge {{
    background: {url_bg};
    border: 1px solid {url_border};
    border-radius: 8px;
    padding: 8px 14px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 12px;
    color: {url_color};
    max-width: 380px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    margin: 0 auto 24px auto;
  }}
  .btn-wake {{
    background: linear-gradient(135deg, #0284c7, #2563eb);
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 11px 26px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 4px 14px rgba(2, 132, 199, 0.4);
    transition: opacity 0.15s ease, transform 0.15s ease;
  }}
  .btn-wake:hover {{
    opacity: 0.95;
    transform: scale(1.02);
  }}
  .hint {{
    margin-top: 14px;
    font-size: 11px;
    color: {hint_color};
  }}
</style>
</head>
<body onclick="wake()">
  <div class="card" onclick="event.stopPropagation(); wake();">
    <div class="icon">&#x1F4A4;</div>
    <h2>Tab Sedang Tertidur</h2>
    <p>Tab ini ditidurkan secara otomatis untuk menghemat RAM dan menjaga performa browser tetap super cepat dan responsif.</p>
    <div class="url-badge" title="{orig_url}">{display_url}</div>
    <button class="btn-wake" onclick="wake()">Bangunkan Tab Sekarang</button>
    <div class="hint">Atau cukup klik di mana saja pada halaman ini untuk melanjutkan.</div>
  </div>

  <script>
    function wake() {{
      window.location.href = 'xbrowser://wake-tab';
    }}
  </script>
</body>
</html>
"""


class MemorySaverManager(QObject):
    """
    Central coordinator for background tab inactivity monitoring,
    tab snoozing / hibernation, and instant wake-up.
    """

    tab_snoozed = pyqtSignal(int)
    tab_woken = pyqtSignal(int)
    stats_updated = pyqtSignal()

    _instance = None

    @classmethod
    def get_instance(cls, tab_widget=None):
        if cls._instance is None:
            cls._instance = MemorySaverManager(tab_widget)
            return cls._instance
        if tab_widget is not None:
            cls._instance.set_tab_widget(tab_widget)
        return cls._instance

    def __init__(self, tab_widget=None, parent=None):
        super().__init__(parent)
        self.tab_widget = tab_widget
        self.settings = SettingsManager()
        self.limiter = ResourceLimiter.get_instance()

        perf_cfg = self.settings.get("performance", default={})
        self.enabled = perf_cfg.get("memory_saver_enabled", True)
        configured_timeout = perf_cfg.get("inactive_timeout_minutes", 15)

        is_constrained = False
        if sys.platform.startswith("win"):
            try:
                import ctypes

                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]

                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                    if (
                        (stat.ullTotalPhys / 1073741824) <= 6.5
                        or (stat.ullAvailPhys / 1073741824) <= 2.0
                        or stat.dwMemoryLoad >= 75
                    ) and perf_cfg.get("ultra_light_mode", True):
                        is_constrained = True
            except Exception:
                pass

        self.timeout_minutes = 2 if is_constrained else configured_timeout
        self.auto_trim = perf_cfg.get("auto_trim_ram", True)
        self.total_snooze_events = 0

        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.check_inactive_tabs)
        self.check_timer.start(15000)

    def set_tab_widget(self, tab_widget):
        self.tab_widget = tab_widget

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        self.settings.set("performance", "memory_saver_enabled", enabled)
        if not enabled:
            self.wake_all()
        self.stats_updated.emit()

    def set_timeout_minutes(self, minutes: int):
        self.timeout_minutes = max(1, minutes)
        self.settings.set("performance", "inactive_timeout_minutes", self.timeout_minutes)
        self.stats_updated.emit()

    def get_sleeping_count(self) -> int:
        if not self.tab_widget or not hasattr(self.tab_widget, "tabs_data"):
            return 0
        return sum(1 for t in self.tab_widget.tabs_data if t.get("is_sleeping", False))

    def get_estimated_ram_saved_mb(self) -> float:
        return float(self.get_sleeping_count() * 55.0)

    def is_tab_eligible_for_sleep(self, index: int) -> bool:
        if not self.enabled:
            return False
        if not self.tab_widget or not hasattr(self.tab_widget, "tabs_data"):
            return False
        if not (0 <= index < len(self.tab_widget.tabs_data)):
            return False

        info = self.tab_widget.tabs_data[index]
        if index == self.tab_widget.stack.currentIndex():
            return False
        if info.get("btn") and getattr(info["btn"], "is_active", False):
            return False
        if info.get("is_sleeping", False):
            return False
        if info.get("is_pinned", False):
            return False
        if info.get("btn") and getattr(info["btn"], "is_audible", False):
            return False
        if info.get("view") and hasattr(info["view"], "page") and info["view"].page().recentlyAudible():
            return False

        view = info.get("view")
        view_url = ""
        if view and hasattr(view, "url"):
            view_url = view.url().toString().lower()
        if not view_url or view_url == "about:blank":
            view_url = info.get("last_url", "").lower()

        whitelist = self.settings.get("performance", "never_sleep_domains", [])
        protected_hosts = (
            "meet.google.com", "zoom.us", "teams.microsoft.com", "discord.com",
            "spotify.com", "soundcloud.com", "music.youtube.com",
        )
        if any(w in view_url for w in whitelist) or any(h in view_url for h in protected_hosts):
            return False

        now = time.time()
        last_active = info.get("last_active_time", now)
        inactive_seconds = now - last_active
        threshold_seconds = self.timeout_minutes * 60
        return inactive_seconds >= threshold_seconds

    def check_inactive_tabs(self):
        if not self.enabled or not self.tab_widget or not hasattr(self.tab_widget, "tabs_data"):
            return
        snoozed_any = False
        for idx in range(len(self.tab_widget.tabs_data)):
            if self.is_tab_eligible_for_sleep(idx):
                if self.snooze_tab(idx):
                    snoozed_any = True
        if snoozed_any and self.auto_trim:
            self.limiter.trim_memory()

    def snooze_tab(self, index: int) -> bool:
        if not self.tab_widget or not (0 <= index < len(self.tab_widget.tabs_data)):
            return False
        info = self.tab_widget.tabs_data[index]
        if index == self.tab_widget.stack.currentIndex():
            return False
        if info.get("btn") and getattr(info["btn"], "is_audible", False):
            return False
        if info.get("is_sleeping", False):
            return False

        view = info["view"]
        curr_url = view.url().toString()
        if not curr_url or curr_url == "about:blank" or curr_url.startswith("xbrowser://sleeping-tab"):
            curr_url = info.get("last_url", "")
        if not curr_url:
            curr_url = "xbrowser://speeddial"

        info["sleeping_url"] = curr_url
        info["sleeping_title"] = info["btn"].raw_title or view.title() or "Web Page"
        info["is_sleeping"] = True

        if info.get("btn"):
            info["btn"].set_sleeping(True)

        is_dark = getattr(self.tab_widget, "is_dark", True)
        rendered_html = self._render_sleeping_html(info["sleeping_title"], info["sleeping_url"], is_dark)
        view.setHtml(rendered_html, QUrl("xbrowser://sleeping-tab"))

        if self.auto_trim:
            import gc
            gc.collect()
            self.limiter.trim_memory()

        self.total_snooze_events += 1
        self.tab_snoozed.emit(index)
        self.stats_updated.emit()
        return True

    def wake_tab(self, index: int) -> bool:
        if not self.tab_widget or not (0 <= index < len(self.tab_widget.tabs_data)):
            return False
        info = self.tab_widget.tabs_data[index]
        if not info.get("is_sleeping", False):
            info["last_active_time"] = time.time()
            return False

        orig_url = info.get("sleeping_url", "")
        orig_title = info.get("sleeping_title", "Tab")
        info["is_sleeping"] = False
        info["last_active_time"] = time.time()

        if info.get("btn"):
            info["btn"].set_sleeping(False)
            if orig_title:
                info["btn"].set_title(orig_title)

        if orig_url and orig_url != "xbrowser://sleeping-tab":
            if orig_url == "xbrowser://speeddial" or orig_url.startswith("xbrowser://speeddial"):
                info["view"].load_start_page()
            else:
                info["view"].load(QUrl(orig_url))
        else:
            info["view"].load_start_page()

        self.tab_woken.emit(index)
        self.stats_updated.emit()
        return True

    def snooze_all_background(self) -> int:
        if not self.tab_widget or not hasattr(self.tab_widget, "tabs_data"):
            return 0
        active_idx = self.tab_widget.stack.currentIndex()
        count = 0
        for idx, info in enumerate(self.tab_widget.tabs_data):
            if idx == active_idx:
                continue
            if info.get("is_sleeping", False):
                continue
            if info.get("btn") and getattr(info["btn"], "is_audible", False):
                continue
            if self.snooze_tab(idx):
                count += 1
        if count > 0 and self.auto_trim:
            self.limiter.trim_memory()
        return count

    def wake_all(self) -> int:
        if not self.tab_widget or not hasattr(self.tab_widget, "tabs_data"):
            return 0
        count = 0
        for idx, info in enumerate(self.tab_widget.tabs_data):
            if info.get("is_sleeping", False):
                if self.wake_tab(idx):
                    count += 1
        return count

    def _render_sleeping_html(self, title: str, orig_url: str, is_dark: bool = True) -> str:
        bg_color = "#0b0f19" if is_dark else "#f8fafc"
        card_bg = "rgba(22, 27, 46, 0.88)" if is_dark else "rgba(255, 255, 255, 0.94)"
        card_border = "rgba(255, 255, 255, 0.1)" if is_dark else "rgba(0, 0, 0, 0.08)"
        text_color = "#f8fafc" if is_dark else "#0f172a"
        sub_color = "#94a3b8" if is_dark else "#64748b"
        url_bg = "#0f172a" if is_dark else "#f1f5f9"
        url_border = "#334155" if is_dark else "#cbd5e1"
        url_color = "#38bdf8" if is_dark else "#0284c7"
        hint_color = "#64748b" if is_dark else "#94a3b8"

        parsed = urllib.parse.urlparse(orig_url)
        display_url = parsed.netloc if parsed.netloc else orig_url

        safe_title = html.escape(title, quote=True)
        safe_orig_url = html.escape(orig_url, quote=True)
        safe_display_url = html.escape(display_url, quote=True)

        return SLEEPING_TAB_HTML.format(
            title=safe_title,
            orig_url=safe_orig_url,
            display_url=safe_display_url,
            bg_color=bg_color,
            card_bg=card_bg,
            card_border=card_border,
            text_color=text_color,
            sub_color=sub_color,
            url_bg=url_bg,
            url_border=url_border,
            url_color=url_color,
            hint_color=hint_color,
        )


class MemorySaverDialog(QDialog):
    """
    Modern Fluent Glass dialog for managing Sleeping Tabs and Memory Saver settings,
    inspecting real-time RAM savings, and snoozing background tabs on demand.
    """

    def __init__(self, manager: MemorySaverManager, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.is_dark = is_dark
        self.setWindowTitle("Penghemat Memori & Sleeping Tabs")
        self.setFixedSize(460, 480)
        self._setup_style()
        self._build_ui()
        self.manager.stats_updated.connect(self._refresh_stats)
        self._refresh_stats()

    def _setup_style(self):
        bg = "#0f172a" if self.is_dark else "#ffffff"
        text = "#f8fafc" if self.is_dark else "#0f172a"
        border = "#2e3549" if self.is_dark else "#cbd5e1"
        ind_bg = "#1e293b" if self.is_dark else "#f1f5f9"
        combo_bg = "#1e293b" if self.is_dark else "#f8fafc"
        popup_bg = "#1e293b" if self.is_dark else "#ffffff"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                color: {text};
                font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            }}
            QLabel {{
                color: {text};
            }}
            QCheckBox {{
                color: {text};
                font-size: 13px;
                font-weight: 600;
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 1px solid {border};
                background: {ind_bg};
            }}
            QCheckBox::indicator:checked {{
                background-color: #0284c7;
                border-color: #38bdf8;
            }}
            QComboBox {{
                background-color: {combo_bg};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 6px 12px;
                color: {text};
                font-size: 13px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {popup_bg};
                border: 1px solid {border};
                selection-background-color: #0284c7;
                selection-color: #ffffff;
                color: {text};
            }}
        """)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(28, 28)
        icon_lbl.setPixmap(get_icon("moon", "#38bdf8", 24).pixmap(24, 24))
        hdr.addWidget(icon_lbl)

        hdr_text_layout = QVBoxLayout()
        hdr_text_layout.setSpacing(2)
        title_lbl = QLabel("Penghemat Memori & Sleeping Tabs")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #38bdf8;")
        hdr_text_layout.addWidget(title_lbl)

        sub_lbl = QLabel("Otomatis membekukan tab latar belakang untuk menghemat RAM.")
        sub_lbl.setStyleSheet(f"font-size: 12px; color: {'#94a3b8' if self.is_dark else '#64748b'};")
        hdr_text_layout.addWidget(sub_lbl)
        hdr.addLayout(hdr_text_layout, 1)
        layout.addLayout(hdr)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background-color: {'#252b3d' if self.is_dark else '#e2e8f0'}; border: none;")
        layout.addWidget(div)

        self.enable_cb = QCheckBox("Aktifkan Mode Sleeping Tabs Otomatis")
        self.enable_cb.setChecked(self.manager.enabled)
        self.enable_cb.toggled.connect(self._on_enable_toggled)
        layout.addWidget(self.enable_cb)

        t_row = QHBoxLayout()
        t_lbl = QLabel("Waktu tidak aktif sebelum tab tidur:")
        t_lbl.setStyleSheet("font-size: 13px; font-weight: 500;")
        t_row.addWidget(t_lbl, 1)

        self.timeout_combo = QComboBox()
        self.timeout_combo.addItem("5 Menit (Agresif)", 5)
        self.timeout_combo.addItem("15 Menit (Disarankan)", 15)
        self.timeout_combo.addItem("30 Menit (Sedang)", 30)
        self.timeout_combo.addItem("1 Jam (Minimal)", 60)
        cur_min = self.manager.timeout_minutes
        idx = self.timeout_combo.findData(cur_min)
        if idx >= 0:
            self.timeout_combo.setCurrentIndex(idx)
        else:
            self.timeout_combo.setCurrentIndex(1)
        self.timeout_combo.currentIndexChanged.connect(self._on_timeout_changed)
        t_row.addWidget(self.timeout_combo)
        layout.addLayout(t_row)

        stats_card = QFrame()
        card_bg = "#161d2f" if self.is_dark else "#f1f5f9"
        card_border = "#252e46" if self.is_dark else "#e2e8f0"
        stats_card.setStyleSheet(f"""
            QFrame {{
                background-color: {card_bg};
                border: 1px solid {card_border};
                border-radius: 10px;
                padding: 12px;
            }}
        """)
        s_layout = QVBoxLayout(stats_card)
        s_layout.setSpacing(8)

        self.sleeping_count_lbl = QLabel("Tab Tertidur: 0 Tab")
        self.sleeping_count_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #38bdf8;")
        s_layout.addWidget(self.sleeping_count_lbl)

        self.ram_saved_lbl = QLabel("Estimasi Penghematan RAM: ~0 MB")
        self.ram_saved_lbl.setStyleSheet("font-size: 12px; font-weight: 500; color: #22c55e;")
        s_layout.addWidget(self.ram_saved_lbl)

        self.curr_ram_lbl = QLabel(
            f"Penggunaan RAM Browser Saat Ini: {self.manager.limiter.get_memory_usage_mb():.1f} MB"
        )
        self.curr_ram_lbl.setStyleSheet(f"font-size: 12px; color: {'#94a3b8' if self.is_dark else '#64748b'};")
        s_layout.addWidget(self.curr_ram_lbl)

        info_note = QLabel("Tab yang memutar audio dan tab aktif dilindungi dari tidur.")
        info_note.setStyleSheet(f"font-size: 11px; font-style: italic; color: {'#64748b' if self.is_dark else '#94a3b8'};")
        s_layout.addWidget(info_note)
        layout.addWidget(stats_card)

        act_layout = QVBoxLayout()
        act_layout.setSpacing(8)

        self.btn_snooze_all = QPushButton("💤 Tidurkan Semua Tab Latar Belakang Sekarang")
        self.btn_snooze_all.setFixedHeight(36)
        self.btn_snooze_all.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284c7, stop:1 #2563eb);
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                border: none;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0369a1, stop:1 #1d4ed8);
            }
        """)
        self.btn_snooze_all.clicked.connect(self._on_snooze_all_clicked)
        act_layout.addWidget(self.btn_snooze_all)

        self.btn_trim = QPushButton("⚡ Bebaskan RAM (Trim Working Set)")
        self.btn_trim.setFixedHeight(36)
        trim_bg = "#1e293b" if self.is_dark else "#f1f5f9"
        trim_border = "#334155" if self.is_dark else "#cbd5e1"
        trim_text = "#f8fafc" if self.is_dark else "#0f172a"
        trim_hover = "#334155" if self.is_dark else "#e2e8f0"
        self.btn_trim.setStyleSheet(f"""
            QPushButton {{
                background-color: {trim_bg};
                border: 1px solid {trim_border};
                border-radius: 6px;
                color: {trim_text};
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {trim_hover};
            }}
        """)
        self.btn_trim.clicked.connect(self._on_trim_clicked)
        act_layout.addWidget(self.btn_trim)
        layout.addLayout(act_layout)
        layout.addStretch()

        btn_close = QPushButton("Tutup")
        btn_close.setFixedHeight(34)
        close_bg = "#334155" if self.is_dark else "#e2e8f0"
        close_hover = "#475569" if self.is_dark else "#cbd5e1"
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background-color: {close_bg};
                color: {trim_text};
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {close_hover};
            }}
        """)
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

    def _on_enable_toggled(self, checked: bool):
        self.manager.set_enabled(checked)
        self.timeout_combo.setEnabled(checked)
        self.btn_snooze_all.setEnabled(checked)

    def _on_timeout_changed(self, idx: int):
        mins = self.timeout_combo.itemData(idx)
        if mins:
            self.manager.set_timeout_minutes(mins)

    def _on_snooze_all_clicked(self):
        count = self.manager.snooze_all_background()
        self._refresh_stats()
        if count > 0:
            QMessageBox.information(
                self,
                "Tab Ditidurkan",
                f"{count} tab latar belakang berhasil ditidurkan!\nRAM yang dihemat: ~{count * 55} MB.",
            )
        else:
            QMessageBox.information(
                self,
                "Info Sleeping Tabs",
                "Tidak ada tab latar belakang yang memenuhi syarat untuk ditidurkan saat ini.\n(Tab aktif dan tab yang memutar audio dilindungi).",
            )

    def _on_trim_clicked(self):
        self.manager.limiter.trim_memory()
        self._refresh_stats()
        QMessageBox.information(
            self,
            "RAM Dibersihkan",
            f"Memori kerja browser berhasil dirampingkan!\nPenggunaan RAM saat ini: {self.manager.limiter.get_memory_usage_mb():.1f} MB.",
        )

    def _refresh_stats(self):
        sleeping = self.manager.get_sleeping_count()
        total = (
            len(self.manager.tab_widget.tabs_data)
            if self.manager.tab_widget and hasattr(self.manager.tab_widget, "tabs_data")
            else 0
        )
        saved_mb = self.manager.get_estimated_ram_saved_mb()
        curr_ram = self.manager.limiter.get_memory_usage_mb()
        self.sleeping_count_lbl.setText(f"Tab Tertidur: {sleeping} dari {total} tab 💤")
        self.ram_saved_lbl.setText(f"Estimasi Penghematan RAM: ~{saved_mb:.0f} MB")
        self.curr_ram_lbl.setText(f"Penggunaan RAM Browser Saat Ini: {curr_ram:.1f} MB")
