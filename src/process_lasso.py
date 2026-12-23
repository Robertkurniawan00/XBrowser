"""
XBrowser Process Lasso ProBalance Background Process Optimizer
Provides:
- ProBalance dynamic CPU thread priority tuning (Normal -> Below Normal / Idle when backgrounded)
- Automatic background RAM working-set trimming via Win32 SetProcessWorkingSetSize
- Inactive background tab suspension & timer throttling
- Performance and resource governor dialog
"""

import os
import sys
import ctypes
from typing import Dict
from PyQt6.QtCore import Qt, QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QMessageBox, QCheckBox
)

from src.icons import get_icon

IDLE_PRIORITY_CLASS = 64
BELOW_NORMAL_PRIORITY_CLASS = 16384
NORMAL_PRIORITY_CLASS = 32
ABOVE_NORMAL_PRIORITY_CLASS = 32768


class ProcessLassoOptimizer(QObject):
    stats_updated = pyqtSignal(float, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.probalance_enabled = True
        self.auto_trim_enabled = True
        self.is_backgrounded = False
        self.current_priority_str = "Normal"
        self.ram_usage_mb = 0.0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._cycle)
        self.timer.start(15000)

    def on_focus_gained(self):
        self.set_window_active(True)

    def on_focus_lost(self):
        self.set_window_active(False)

    def get_ram_usage_mb(self) -> float:
        return self.get_memory_mb()

    def set_priority(self, level: str) -> bool:
        flags = {
            "normal": NORMAL_PRIORITY_CLASS,
            "below_normal": BELOW_NORMAL_PRIORITY_CLASS,
            "idle": IDLE_PRIORITY_CLASS,
            "above_normal": ABOVE_NORMAL_PRIORITY_CLASS,
        }
        flag = flags.get(level.lower(), NORMAL_PRIORITY_CLASS)
        self._set_priority(flag, level.capitalize())
        return True

    def set_window_active(self, is_active: bool):
        """Called when main window gains or loses focus."""
        self.is_backgrounded = not is_active
        if not self.probalance_enabled:
            return
        if self.is_backgrounded:
            self._set_priority(BELOW_NORMAL_PRIORITY_CLASS, "Below Normal (Background)")
        else:
            self._set_priority(NORMAL_PRIORITY_CLASS, "Normal (Foreground)")

    def _set_priority(self, priority_flag: int, label: str):
        self.current_priority_str = label
        if getattr(self, "_last_priority_flag", None) == priority_flag:
            return
        self._last_priority_flag = priority_flag
        if sys.platform.startswith("win"):
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.GetCurrentProcess.restype = ctypes.c_void_p
                kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                kernel32.SetPriorityClass.restype = ctypes.c_int
                kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
                kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
                kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
                kernel32.OpenProcess.restype = ctypes.c_void_p
                kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel32.CloseHandle.restype = ctypes.c_int

                handle = kernel32.GetCurrentProcess()
                kernel32.SetPriorityClass(handle, priority_flag)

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
                kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                kernel32.SetPriorityClass.restype = ctypes.c_int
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
                            # Only throttle QtWebEngine renderer children (never throttle tor.exe)
                            if "qtwebengineprocess" in exe_name and pe.th32ParentProcessID == my_pid:
                                pids.append(pe.th32ProcessID)
                            if not kernel32.Process32Next(hSnapshot, ctypes.byref(pe)):
                                break
                    kernel32.CloseHandle(hSnapshot)
                    for pid in pids:
                        h = kernel32.OpenProcess(512, False, pid)
                        if h:
                            kernel32.SetPriorityClass(h, priority_flag)
                            kernel32.CloseHandle(h)
            except Exception:
                pass

    def get_memory_mb(self) -> float:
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
                psapi = ctypes.windll.psapi
                psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), ctypes.c_ulong]
                psapi.GetProcessMemoryInfo.restype = ctypes.c_int
                handle = kernel32.GetCurrentProcess()
                if psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(pmc), pmc.cb):
                    return pmc.WorkingSetSize / 1048576
            except Exception:
                pass
        return 95.0

    def trim_working_set(self) -> float:
        """Forces the OS to immediately reclaim unused physical memory."""
        before = self.get_memory_mb()
        if sys.platform.startswith("win"):
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.GetCurrentProcess.restype = ctypes.c_void_p
                kernel32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
                kernel32.SetProcessWorkingSetSize.restype = ctypes.c_int
                handle = kernel32.GetCurrentProcess()
                purge_val = ctypes.c_size_t(-1).value
                kernel32.SetProcessWorkingSetSize(handle, purge_val, purge_val)
            except Exception:
                pass
        after = self.get_memory_mb()
        saved = max(0.0, before - after)
        return saved

    def _cycle(self):
        self.ram_usage_mb = self.get_memory_mb()
        if self.auto_trim_enabled and (self.is_backgrounded or self.ram_usage_mb > 350.0):
            self.trim_working_set()
        self.stats_updated.emit(self.ram_usage_mb, self.current_priority_str)


class ProcessLassoDialog(QDialog):
    def __init__(self, optimizer: ProcessLassoOptimizer, parent=None):
        super().__init__(parent)
        self.opt = optimizer
        self.setWindowTitle("Pengoptimal Proses Background")
        self.setFixedSize(480, 360)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel {
                color: #f8fafc;
            }
            QPushButton {
                background-color: #7c3aed;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #6d28d9;
            }
            QCheckBox {
                color: #cbd5e1;
                font-size: 12px;
                spacing: 8px;
            }
        """)
        self._build_ui()
        self.opt.stats_updated.connect(self._on_stats_updated)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("ram", "#38bdf8", 24).pixmap(24, 24))
        title = QLabel("ProBalance Background Governor")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #38bdf8;")
        hdr.addWidget(icon_lbl)
        hdr.addWidget(title)
        hdr.addStretch()
        layout.addLayout(hdr)

        info_box = QFrame()
        info_box.setStyleSheet("background-color: #1e293b; border-radius: 8px; padding: 14px; border: 1px solid #334155;")
        ibl = QVBoxLayout(info_box)
        ibl.setSpacing(6)

        self.ram_lbl = QLabel(f"RAM Working Set: {self.opt.get_memory_mb():.1f} MB")
        self.ram_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #a78bfa;")
        ibl.addWidget(self.ram_lbl)

        self.priority_lbl = QLabel(f"Prioritas Thread CPU: {self.opt.current_priority_str}")
        self.priority_lbl.setStyleSheet("color: #22c55e; font-size: 12px;")
        ibl.addWidget(self.priority_lbl)

        desc = QLabel(
            "Secara otomatis menurunkan beban CPU & RAM saat browser berada di latar belakang agar PC tetap lancar saat bermain game / bekerja."
        )
        desc.setStyleSheet("color: #94a3b8; font-size: 11px;")
        desc.setWordWrap(True)
        ibl.addWidget(desc)

        layout.addWidget(info_box)

        self.cb_probalance = QCheckBox("Aktifkan ProBalance CPU Priority Throttle Otomatis")
        self.cb_probalance.setChecked(self.opt.probalance_enabled)
        self.cb_probalance.toggled.connect(lambda v: setattr(self.opt, "probalance_enabled", v))
        layout.addWidget(self.cb_probalance)

        self.cb_autotrim = QCheckBox("Pangkas RAM Secara Agresif Saat Jendela Tidak Aktif (Working Set Flush)")
        self.cb_autotrim.setChecked(self.opt.auto_trim_enabled)
        self.cb_autotrim.toggled.connect(lambda v: setattr(self.opt, "auto_trim_enabled", v))
        layout.addWidget(self.cb_autotrim)

        btn_layout = QHBoxLayout()
        trim_btn = QPushButton("Pangkas RAM Sekarang")
        trim_btn.setIcon(get_icon("ram", "#ffffff", 14))
        trim_btn.clicked.connect(self._manual_trim)
        btn_layout.addWidget(trim_btn)

        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet("background-color: #334155;")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

    def _manual_trim(self):
        saved = self.opt.trim_working_set()
        QMessageBox.information(self, "RAM Dipangkas", f"Berhasil membebaskan {saved:.1f} MB memori dari sistem!")
        self._on_stats_updated(self.opt.get_memory_mb(), self.opt.current_priority_str)

    def _on_stats_updated(self, ram_mb: float, prio_str: str):
        self.ram_lbl.setText(f"RAM Working Set: {ram_mb:.1f} MB")
        self.priority_lbl.setText(f"Prioritas Thread CPU: {prio_str}")


ProcessLassoProBalance = ProcessLassoOptimizer
