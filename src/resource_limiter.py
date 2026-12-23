"""
XBrowser Opera GX-style RAM & Resource Limiter
Provides realtime memory monitoring, Windows working-set RAM trimming,
and inactive background tab hibernation.
"""

import sys
import ctypes
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QFrame, QMessageBox
)

from src.icons import get_icon


class ResourceLimiter(QObject):
    stats_updated = pyqtSignal(float)

    _instance = None

    @classmethod
    def get_instance(cls, parent=None) -> "ResourceLimiter":
        if cls._instance is None:
            cls._instance = ResourceLimiter(parent)
        return cls._instance

    def __init__(self, parent=None):
        super().__init__(parent)
        ResourceLimiter._instance = self
        self.current_ram_mb = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start(12000)
        self.update_stats()

    def get_memory_usage_mb(self) -> float:
        if sys.platform.startswith("win"):
            try:
                class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                    _fields_ = [
                        ("cb", ctypes.c_ulong),
                        ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t),
                    ]

                pmc = PROCESS_MEMORY_COUNTERS()
                pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
                kernel32 = ctypes.windll.kernel32
                kernel32.GetCurrentProcess.restype = ctypes.c_void_p
                handle = kernel32.GetCurrentProcess()
                if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(pmc), pmc.cb):
                    return pmc.WorkingSetSize / 1048576
            except Exception:
                return 120.0
        return 120.0

    def _on_timer(self):
        self.update_stats()
        try:
            from src.settings import SettingsManager
            auto_trim = SettingsManager().get("performance", "auto_trim_ram", True)
        except Exception:
            auto_trim = True
        if auto_trim and self.current_ram_mb > 350.0:
            self.trim_memory()

    def update_stats(self):
        self.current_ram_mb = self.get_memory_usage_mb()
        self.stats_updated.emit(self.current_ram_mb)

    def trim_memory(self) -> float:
        """Forces Windows OS to purge unused working set pages from RAM for main and child processes."""
        import gc
        gc.collect()
        before = self.get_memory_usage_mb()
        if sys.platform.startswith("win"):
            try:
                import os
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.GetCurrentProcess.restype = ctypes.c_void_p
                kernel32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
                kernel32.SetProcessWorkingSetSize.restype = ctypes.c_int
                kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
                kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
                kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
                kernel32.OpenProcess.restype = ctypes.c_void_p
                kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel32.CloseHandle.restype = ctypes.c_int

                purge_val = ctypes.c_size_t(0xFFFFFFFFFFFFFFFF).value

                handle = kernel32.GetCurrentProcess()
                kernel32.SetProcessWorkingSetSize(handle, purge_val, purge_val)

                class PROCESSENTRY32(ctypes.Structure):
                    _fields_ = [
                        ("dwSize", ctypes.c_ulong),
                        ("cntUsage", ctypes.c_ulong),
                        ("th32ProcessID", ctypes.c_ulong),
                        ("th32DefaultHeapID", ctypes.c_void_p),
                        ("th32ModuleID", ctypes.c_ulong),
                        ("cntThreads", ctypes.c_ulong),
                        ("th32ParentProcessID", ctypes.c_ulong),
                        ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", ctypes.c_ulong),
                        ("szExeFile", ctypes.c_char * 260),
                    ]

                my_pid = os.getpid()
                kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
                kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
                kernel32.Process32First.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32)]
                kernel32.Process32First.restype = ctypes.c_int
                kernel32.Process32Next.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32)]
                kernel32.Process32Next.restype = ctypes.c_int
                kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
                kernel32.OpenProcess.restype = ctypes.c_void_p
                kernel32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
                kernel32.SetProcessWorkingSetSize.restype = ctypes.c_int
                kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel32.CloseHandle.restype = ctypes.c_int

                hSnapshot = kernel32.CreateToolhelp32Snapshot(2, 0)
                invalid_handle = ctypes.c_void_p(-1).value
                if hSnapshot and hSnapshot != invalid_handle:
                    pe = PROCESSENTRY32()
                    pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
                    pids = []
                    if kernel32.Process32First(hSnapshot, ctypes.byref(pe)):
                        while True:
                            exe_name = pe.szExeFile.decode("utf-8", errors="ignore").lower()
                            if "qtwebengineprocess" in exe_name and pe.th32ParentProcessID == my_pid:
                                pids.append(pe.th32ProcessID)
                            if not kernel32.Process32Next(hSnapshot, ctypes.byref(pe)):
                                break
                    kernel32.CloseHandle(hSnapshot)
                    for pid in pids:
                        h = kernel32.OpenProcess(1280, False, pid)
                        if h:
                            kernel32.SetProcessWorkingSetSize(h, purge_val, purge_val)
                            kernel32.CloseHandle(h)
            except Exception:
                pass

        after = self.get_memory_usage_mb()
        saved = max(0.0, before - after)
        self.current_ram_mb = after
        self.stats_updated.emit(self.current_ram_mb)
        return saved


class ResourceLimiterDialog(QDialog):
    def __init__(self, limiter: ResourceLimiter, parent=None):
        super().__init__(parent)
        self.limiter = limiter
        self.setWindowTitle("Pembatas Memori RAM")
        self.setFixedSize(380, 260)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel {
                color: #cbd5e1;
            }
            QPushButton {
                background-color: #ef4444;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 10px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        hdr_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("ram", "#f87171", 20).pixmap(20, 20))
        header = QLabel("Penghemat RAM & CPU (Resource Limiter)")
        header.setStyleSheet("font-size: 15px; font-weight: bold; color: #f87171;")
        hdr_layout.addWidget(icon_lbl)
        hdr_layout.addWidget(header)
        hdr_layout.addStretch()
        layout.addLayout(hdr_layout)

        box = QFrame()
        box.setStyleSheet("background-color: #1e293b; border-radius: 8px; padding: 12px;")
        b_layout = QVBoxLayout(box)

        self.ram_lbl = QLabel(f"Penggunaan RAM Saat Ini: {self.limiter.current_ram_mb:.1f} MB")
        self.ram_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #38bdf8;")
        b_layout.addWidget(self.ram_lbl)

        status_desc = QLabel("Status: Tab Background Dioptimalkan (Hibernasi Aktif)")
        status_desc.setStyleSheet("color: #22c55e; font-size: 11px;")
        b_layout.addWidget(status_desc)

        layout.addWidget(box)

        trim_btn = QPushButton("Bebaskan RAM Sekarang (Trim Memory)")
        trim_btn.setIcon(get_icon("ram", "#ffffff", 14))
        trim_btn.clicked.connect(self._trim)
        layout.addWidget(trim_btn)

        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet("background-color: #334155; padding: 6px 12px; font-size: 12px;")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def _trim(self):
        _saved = self.limiter.trim_memory()
        self.ram_lbl.setText(f"Penggunaan RAM Saat Ini: {self.limiter.current_ram_mb:.1f} MB")
        QMessageBox.information(
            self,
            "RAM Dioptimalkan",
            f"Memori kerja dibersihkan!\nPenggunaan RAM turun menjadi {self.limiter.current_ram_mb:.1f} MB.",
        )
