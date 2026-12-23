"""
XBrowser Modern Download Manager & Multi-Thread Accelerator (IDM-Style)
Provides:
- High-speed multipart chunked downloads via HTTP Range headers
- Real-time download speed (MB/s / KB/s), thread count, ETA, and progress tracking
- Pause, Resume, Cancel, Open File, and Open Folder controls
- Support for browser downloads and custom direct URL downloads
- Theme-aware design for Dark Mode and Light Mode
"""

import os
from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QWidget,
    QFrame,
    QTabWidget,
    QLineEdit,
    QSpinBox,
    QMessageBox,
)
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest

from src.icons import get_icon
from src.download_accelerator import DownloadAcceleratorManager, AcceleratedDownloadTask


class AcceleratedItemWidget(QFrame):
    """UI Widget representing an active or completed accelerated multi-thread download."""

    def __init__(self, task: AcceleratedDownloadTask, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.task = task
        self.is_dark = is_dark
        self.setObjectName("AcceleratedItemFrame")
        bg_col = "#1e293b" if is_dark else "#f8fafc"
        border_col = "#334155" if is_dark else "#e2e8f0"
        self.setStyleSheet(f"""
            QFrame#AcceleratedItemFrame {{
                background-color: {bg_col};
                border: 1px solid {border_col};
                border-radius: 8px;
            }}
            QLabel {{
                background: transparent;
            }}
        """)
        self._build_ui()

        self.task.progress_updated.connect(self._on_progress)
        self.task.status_changed.connect(self._on_status)
        self.task.finished.connect(self._on_finished)
        self.task.error_occurred.connect(self._on_error)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.name_lbl = QLabel(self.task.file_name)
        self.name_lbl.setStyleSheet(
            f"font-weight: 600; color: {'#f8fafc' if self.is_dark else '#0f172a'}; font-size: 13px;"
        )
        top_row.addWidget(self.name_lbl, 1)

        thread_badge = QLabel(f"{self.task.num_threads} Threads")
        thread_badge.setStyleSheet("""
            background-color: #0284c7;
            color: #ffffff;
            font-size: 10px;
            font-weight: bold;
            padding: 2px 6px;
            border-radius: 6px;
        """)
        top_row.addWidget(thread_badge)

        self.pause_btn = QPushButton()
        self.pause_btn.setFixedSize(26, 26)
        self.pause_btn.setIcon(get_icon("pause", "#38bdf8", 12))
        self.pause_btn.setToolTip("Jeda / Lanjut")
        self.pause_btn.setAccessibleName("Jeda atau lanjutkan unduhan")
        self.pause_btn.clicked.connect(self._toggle_pause)
        top_row.addWidget(self.pause_btn)

        self.cancel_btn = QPushButton()
        self.cancel_btn.setFixedSize(26, 26)
        self.cancel_btn.setIcon(get_icon("close", "#ef4444", 12))
        self.cancel_btn.setToolTip("Batalkan")
        self.cancel_btn.setAccessibleName("Batalkan unduhan")
        self.cancel_btn.clicked.connect(self.task.cancel)
        top_row.addWidget(self.cancel_btn)

        self.open_btn = QPushButton("Buka")
        self.open_btn.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-size: 11px;
                font-weight: bold;
                padding: 3px 10px;
                border-radius: 4px;
                border: none;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.open_btn.clicked.connect(self._open_file)
        self.open_btn.hide()
        top_row.addWidget(self.open_btn)

        layout.addLayout(top_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setFixedHeight(8)
        self.progress.setValue(0)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {'#0f172a' if self.is_dark else '#e2e8f0'};
                border-radius: 4px;
                border: none;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 4px;
            }}
        """)
        layout.addWidget(self.progress)

        info_row = QHBoxLayout()
        self.status_lbl = QLabel(self.task.status)
        self.status_lbl.setStyleSheet(
            f"color: {'#94a3b8' if self.is_dark else '#64748b'}; font-size: 11px;"
        )
        info_row.addWidget(self.status_lbl)
        info_row.addStretch()

        self.metrics_lbl = QLabel("0.0 MB/s | ETA: --:--")
        self.metrics_lbl.setStyleSheet(
            f"color: {'#38bdf8' if self.is_dark else '#0284c7'}; font-size: 11px; font-weight: 500;"
        )
        info_row.addWidget(self.metrics_lbl)
        layout.addLayout(info_row)

    def _on_progress(self, pct: int, speed: float, downloaded: int, total: int, eta: str):
        self.progress.setValue(pct)
        d_mb = downloaded / 1048576
        t_mb = total / 1048576 if total > 0 else 0.0
        speed_str = f"{speed:.2f} MB/s" if speed >= 1.0 else f"{speed * 1024:.0f} KB/s"
        if total > 0:
            self.status_lbl.setText(f"{d_mb:.1f} MB / {t_mb:.1f} MB ({pct}%)")
        else:
            self.status_lbl.setText(f"{d_mb:.1f} MB terunduh")
        self.metrics_lbl.setText(f"{speed_str} | ETA: {eta}")

    def _on_status(self, status_text: str):
        if self.task.status == "Paused":
            self.pause_btn.setIcon(get_icon("play", "#22c55e", 12))
            self.status_lbl.setText("Dijeda (Paused)")
        elif self.task.status == "Downloading":
            self.pause_btn.setIcon(get_icon("pause", "#38bdf8", 12))
            self.status_lbl.setText(status_text)
        elif self.task.status == "Dibatalkan":
            self.status_lbl.setText("Dibatalkan")
            self.status_lbl.setStyleSheet("color: #ef4444; font-size: 11px;")
            self.pause_btn.setEnabled(False)

    def _on_finished(self, file_path: str):
        self.progress.setValue(100)
        self.status_lbl.setText("Selesai (100%)")
        self.status_lbl.setStyleSheet("color: #22c55e; font-size: 11px; font-weight: bold;")
        self.metrics_lbl.setText("Download Selesai")
        self.pause_btn.hide()
        self.cancel_btn.hide()
        self.open_btn.show()

    def _on_error(self, err: str):
        self.status_lbl.setText(f"Gagal: {err[:35]}")
        self.status_lbl.setStyleSheet("color: #ef4444; font-size: 11px;")

    def _toggle_pause(self):
        if self.task.status == "Downloading":
            self.task.pause()
        elif self.task.status == "Paused":
            self.task.resume()

    def _open_file(self):
        if not os.path.exists(self.task.final_path):
            return
        ext = os.path.splitext(self.task.final_path)[1].lower()
        dangerous_exts = {
            ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".vbe",
            ".jse", ".wsf", ".wsh", ".scr", ".pif", ".com", ".hta",
            ".reg", ".cpl", ".jar", ".lnk", ".py", ".pyw", ".js",
            ".dll", ".msc", ".chm", ".iso", ".img", ".url", ".scf",
        }
        if ext in dangerous_exts:
            reply = QMessageBox.warning(
                self,
                "Peringatan Keamanan",
                f"Berkas ini adalah program yang dapat dieksekusi ({ext}):\n\n"
                f"{os.path.basename(self.task.final_path)}\n\n"
                f"Apakah Anda yakin ingin membukanya?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            os.startfile(self.task.final_path)
        except Exception:
            if os.path.exists(self.task.dest_dir):
                os.startfile(self.task.dest_dir)


class DownloadItemWidget(QFrame):
    """UI Widget for standard QWebEngine downloads."""

    def __init__(self, download: QWebEngineDownloadRequest, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.download = download
        self.is_dark = is_dark
        self.setObjectName("WebDownloadItemFrame")
        bg_col = "#1e293b" if is_dark else "#f8fafc"
        border_col = "#334155" if is_dark else "#e2e8f0"
        self.setStyleSheet(f"""
            QFrame#WebDownloadItemFrame {{
                background-color: {bg_col};
                border: 1px solid {border_col};
                border-radius: 8px;
            }}
            QLabel {{
                background: transparent;
            }}
        """)
        self._build_ui()
        self.download.receivedBytesChanged.connect(self._update_progress)
        self.download.isFinishedChanged.connect(self._on_finished)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        fn = self.download.downloadFileName() or "Downloading file..."
        self.name_lbl = QLabel(os.path.basename(fn))
        self.name_lbl.setStyleSheet(
            f"font-weight: 600; color: {'#f8fafc' if self.is_dark else '#0f172a'}; font-size: 13px;"
        )
        top_row.addWidget(self.name_lbl, 1)

        self.open_btn = QPushButton("Buka Folder")
        self.open_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                border: none;
                border-radius: 4px;
                padding: 3px 8px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #0284c7;
            }
        """)
        self.open_btn.clicked.connect(self._open_folder)
        self.open_btn.hide()
        top_row.addWidget(self.open_btn)
        layout.addLayout(top_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setFixedHeight(8)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {'#0f172a' if self.is_dark else '#e2e8f0'};
                border-radius: 4px;
                border: none;
            }}
            QProgressBar::chunk {{
                background-color: #0284c7;
                border-radius: 4px;
            }}
        """)
        layout.addWidget(self.progress)

        row = QHBoxLayout()
        self.status_lbl = QLabel("Mengunduh...")
        self.status_lbl.setStyleSheet(
            f"color: {'#94a3b8' if self.is_dark else '#64748b'}; font-size: 11px;"
        )
        row.addWidget(self.status_lbl)
        row.addStretch()
        layout.addLayout(row)

    def _update_progress(self):
        total = self.download.totalBytes()
        rec = self.download.receivedBytes()
        if total > 0:
            pct = int((rec / total) * 100)
            self.progress.setValue(pct)
            mb_rec = rec / 1048576
            mb_tot = total / 1048576
            self.status_lbl.setText(f"{mb_rec:.1f} MB / {mb_tot:.1f} MB ({pct}%)")

    def _on_finished(self):
        self.progress.setValue(100)
        self.status_lbl.setText("Selesai")
        self.status_lbl.setStyleSheet("color: #22c55e; font-size: 11px; font-weight: bold;")
        self.open_btn.show()

    def _open_folder(self):
        path = self.download.downloadDirectory()
        if os.path.exists(path):
            os.startfile(path)


class AddDownloadDialog(QDialog):
    """Dialog allowing user to input a direct download URL and configure multi-threading."""

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setWindowTitle("Tambah Unduhan Dipercepat (IDM-Style)")
        self.setFixedSize(480, 240)
        bg_col = "#0f172a" if is_dark else "#ffffff"
        txt_col = "#f8fafc" if is_dark else "#0f172a"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg_col};
                color: {txt_col};
                font-family: 'Segoe UI', sans-serif;
            }}
            QLineEdit {{
                background-color: {'#1e293b' if is_dark else '#f1f5f9'};
                color: {txt_col};
                border: 1px solid {'#334155' if is_dark else '#cbd5e1'};
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
            }}
            QPushButton {{
                background-color: #0284c7;
                color: #ffffff;
                font-weight: 600;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background-color: #0369a1;
            }}
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        lbl_url = QLabel("Masukkan URL File yang ingin diunduh:")
        lbl_url.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_url)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com/file.zip atau tautan video...")
        layout.addWidget(self.url_input)

        row_settings = QHBoxLayout()
        lbl_threads = QLabel("Jumlah Koneksi Paralel:")
        lbl_threads.setStyleSheet("font-size: 12px;")
        row_settings.addWidget(lbl_threads)

        self.threads_spin = QSpinBox()
        self.threads_spin.setRange(1, 16)
        self.threads_spin.setValue(8)
        self.threads_spin.setStyleSheet(
            f"background-color: {'#1e293b' if self.is_dark else '#f1f5f9'}; color: {'#f8fafc' if self.is_dark else '#0f172a'};"
        )
        row_settings.addWidget(self.threads_spin)
        row_settings.addStretch()
        layout.addLayout(row_settings)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Batal")
        c_bg = "#334155" if self.is_dark else "#e2e8f0"
        c_fg = "#f8fafc" if self.is_dark else "#0f172a"
        c_hv = "#475569" if self.is_dark else "#cbd5e1"
        cancel_btn.setStyleSheet(
            f"QPushButton {{ background-color: {c_bg}; color: {c_fg}; }} "
            f"QPushButton:hover {{ background-color: {c_hv}; }}"
        )
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        start_btn = QPushButton("Mulai Unduh Cepat")
        start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(start_btn)
        layout.addLayout(btn_row)

    def _on_start(self):
        url = self.url_input.text().strip()
        if not url or not (url.startswith("http://") or url.startswith("https://")):
            QMessageBox.warning(self, "URL Tidak Valid", "Silakan masukkan URL http:// atau https:// yang valid.")
            return
        self.accept()

    def get_url(self) -> str:
        return self.url_input.text().strip()

    def get_threads(self) -> int:
        return self.threads_spin.value()


class DownloadManagerDialog(QDialog):
    """Full-featured modern Download Manager with Accelerated Multi-Thread downloads."""

    def __init__(self, web_downloads: List[QWebEngineDownloadRequest], is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.web_downloads = web_downloads
        self.is_dark = is_dark
        self.accel_manager = DownloadAcceleratorManager.get_instance()

        self.setWindowTitle("Pengelola Unduhan Dipercepat (X-Download Accelerator)")
        self.resize(680, 480)
        bg_col = "#0f172a" if is_dark else "#ffffff"
        txt_col = "#f8fafc" if is_dark else "#0f172a"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg_col};
                color: {txt_col};
                font-family: 'Segoe UI', sans-serif;
            }}
            QTabWidget::pane {{
                border: 1px solid {'#334155' if is_dark else '#e2e8f0'};
                background-color: {bg_col};
                border-radius: 8px;
            }}
            QTabBar::tab {{
                background: {'#1e293b' if is_dark else '#f1f5f9'};
                color: {'#94a3b8' if is_dark else '#64748b'};
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: 500;
            }}
            QTabBar::tab:selected {{
                background: #0284c7;
                color: #ffffff;
                font-weight: bold;
            }}
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        hdr_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("downloads", "#38bdf8", 20).pixmap(20, 20))
        header = QLabel("Pengelola Unduhan & Akselerator Multi-Thread")
        header.setStyleSheet(
            f"font-size: 16px; font-weight: bold; color: {'#38bdf8' if self.is_dark else '#0284c7'};"
        )
        hdr_layout.addWidget(icon_lbl)
        hdr_layout.addWidget(header)
        hdr_layout.addStretch()

        add_btn = QPushButton("+ Tambah URL")
        add_btn.setStyleSheet("""
            background-color: #0284c7;
            color: white;
            font-size: 11px;
            font-weight: bold;
            border-radius: 6px;
            padding: 6px 12px;
        """)
        add_btn.clicked.connect(self._on_add_url)
        hdr_layout.addWidget(add_btn)
        layout.addLayout(hdr_layout)

        self.tabs = QTabWidget()

        tab_accel = QWidget()
        accel_lay = QVBoxLayout(tab_accel)
        accel_lay.setContentsMargins(10, 10, 10, 10)
        scroll_accel = QScrollArea()
        scroll_accel.setWidgetResizable(True)
        scroll_accel.setStyleSheet("background: transparent; border: none;")
        self.accel_container = QWidget()
        self.accel_container.setStyleSheet("background: transparent;")
        self.accel_vbox = QVBoxLayout(self.accel_container)
        self.accel_vbox.setSpacing(8)

        if not self.accel_manager.tasks:
            empty_accel = QLabel(
                "Belum ada unduhan multi-thread aktif.\nKlik '+ Tambah URL' atau unduh file dari web untuk memulai."
            )
            empty_accel.setStyleSheet("color: #64748b; font-style: italic; padding: 30px;")
            empty_accel.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.accel_vbox.addWidget(empty_accel)
        else:
            for task in reversed(self.accel_manager.tasks):
                w = AcceleratedItemWidget(task, is_dark=self.is_dark)
                self.accel_vbox.addWidget(w)

        self.accel_vbox.addStretch()
        scroll_accel.setWidget(self.accel_container)
        accel_lay.addWidget(scroll_accel)
        self.tabs.addTab(tab_accel, f"Akselerator Multi-Thread ({len(self.accel_manager.tasks)})")

        tab_browser = QWidget()
        browser_lay = QVBoxLayout(tab_browser)
        browser_lay.setContentsMargins(10, 10, 10, 10)
        scroll_web = QScrollArea()
        scroll_web.setWidgetResizable(True)
        scroll_web.setStyleSheet("background: transparent; border: none;")
        web_container = QWidget()
        web_container.setStyleSheet("background: transparent;")
        web_vbox = QVBoxLayout(web_container)
        web_vbox.setSpacing(8)

        if not self.web_downloads:
            empty_web = QLabel("Tidak ada unduhan browser standar saat ini.")
            empty_web.setStyleSheet("color: #64748b; font-style: italic; padding: 30px;")
            empty_web.setAlignment(Qt.AlignmentFlag.AlignCenter)
            web_vbox.addWidget(empty_web)
        else:
            for item in reversed(self.web_downloads):
                w = DownloadItemWidget(item, is_dark=self.is_dark)
                web_vbox.addWidget(w)

        web_vbox.addStretch()
        scroll_web.setWidget(web_container)
        browser_lay.addWidget(scroll_web)
        self.tabs.addTab(tab_browser, f"Unduhan Browser ({len(self.web_downloads)})")

        layout.addWidget(self.tabs, 1)

        footer_row = QHBoxLayout()
        open_folder_btn = QPushButton("Buka Folder Downloads")
        open_folder_btn.setStyleSheet(
            "background-color: #334155; color: #f8fafc; padding: 6px 12px; border-radius: 6px;"
        )
        open_folder_btn.clicked.connect(self._open_downloads_dir)
        footer_row.addWidget(open_folder_btn)
        footer_row.addStretch()

        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet(
            "background-color: #334155; color: #f8fafc; padding: 6px 14px; border-radius: 6px;"
        )
        close_btn.clicked.connect(self.accept)
        footer_row.addWidget(close_btn)
        layout.addLayout(footer_row)

    def _on_add_url(self):
        dlg = AddDownloadDialog(is_dark=self.is_dark, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            url = dlg.get_url()
            threads = dlg.get_threads()
            self.accel_manager.add_download(url, num_threads=threads)
            self.tabs.setCurrentIndex(0)
            self._refresh_accel_list()

    def _refresh_accel_list(self):
        while self.accel_vbox.count():
            item = self.accel_vbox.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for task in reversed(self.accel_manager.tasks):
            w = AcceleratedItemWidget(task, is_dark=self.is_dark)
            self.accel_vbox.addWidget(w)
        self.accel_vbox.addStretch()
        self.tabs.setTabText(0, f"Akselerator Multi-Thread ({len(self.accel_manager.tasks)})")

    def _open_downloads_dir(self):
        d = self.accel_manager.default_dir
        if os.path.exists(d):
            os.startfile(d)
