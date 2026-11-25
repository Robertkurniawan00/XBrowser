"""
XBrowser Fluent Glass Engine
Implements native Windows 10 & 11 Desktop Window Manager (DWM) composition:
- Fluent Acrylic Blur Behind (ACCENT_ENABLE_ACRYLICBLURBEHIND)
- Windows 11 Mica & Mica Alt Backdrop (DWMWA_SYSTEMBACKDROP_TYPE)
- Classic Aero Glass Backdrop (ACCENT_ENABLE_BLURBEHIND)
- Ultra-Clear Translucent Gradient
- Customizable Glass Opacity, Blur Intensity, Tint, and Titlebar Glow
"""

import sys
import ctypes
from typing import Optional, Dict

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QColor

from src.settings import SettingsManager


WCA_ACCENT_POLICY = 19
ACCENT_DISABLED = 0
ACCENT_ENABLE_GRADIENT = 1
ACCENT_ENABLE_TRANSPARENTGRADIENT = 2
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
ACCENT_ENABLE_HOSTBACKDROP = 5

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38

DWMSBT_AUTO = 0
DWMSBT_NONE = 1
DWMSBT_MAINWINDOW = 2
DWMSBT_TRANSIENTWINDOW = 3
DWMSBT_TABBEDWINDOW = 4

DWMWCP_ROUND = 2


class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_int),
        ("AnimationId", ctypes.c_int),
    ]


class WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.c_void_p),
        ("SizeOfData", ctypes.c_size_t),
    ]


BACKDROP_MODES = {
    "acrylic_blur": "Fluent Acrylic Blur (Frosted Glass)",
    "translucent_clear": "Ultra-Clear Glass (Transparan)",
    "mica": "Windows 11 Mica Material",
    "mica_alt": "Windows 11 Mica Alt (Tabbed)",
    "aero_glass": "Aero Glass Classic (Windows DWM)",
    "solid": "Solid Opaque (Hemat Daya)",
}

ACCENT_PALETTES = {
    "Aero Cyan": "#38bdf8",
    "Electric Violet": "#7c3aed",
    "Neon Green": "#22c55e",
    "Crimson Glass": "#ef4444",
    "Amber Glow": "#f59e0b",
    "Cyber Pink": "#ec4899",
    "Crystal White": "#f8fafc",
}


class FluentGlassEngine(QObject):
    glass_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        self._load_config()

    def _load_config(self):
        glass_cfg = self.settings.get("glass", default={})
        self.mode = glass_cfg.get("mode", "solid")
        self.opacity = int(glass_cfg.get("opacity", 75))
        self.aero_intensity = int(glass_cfg.get("aero_intensity", 65))
        self.accent_color = glass_cfg.get("accent_color", "#7c3aed")
        self.border_glow = glass_cfg.get("border_glow", True)

    def save_config(self):
        self.settings.set("glass", "mode", self.mode)
        self.settings.set("glass", "opacity", self.opacity)
        self.settings.set("glass", "aero_intensity", self.aero_intensity)
        self.settings.set("glass", "accent_color", self.accent_color)
        self.settings.set("glass", "border_glow", self.border_glow)
        self.glass_changed.emit()

    def apply_to_window(self, window: QWidget, is_dark: Optional[bool] = None):
        if not sys.platform.startswith("win"):
            return
        if is_dark is None:
            if hasattr(window, "theme_manager") and hasattr(window.theme_manager, "is_dark"):
                is_dark = window.theme_manager.is_dark
            else:
                is_dark = self.settings.get("theme", "mode", default="dark") == "dark"
        try:
            hwnd = int(window.winId())
            self._apply_native_dwm(hwnd, is_dark=is_dark)
        except Exception as e:
            print(f"[!] Glass composition warning: {e}")

    def _apply_native_dwm(self, hwnd: int, is_dark: bool = True):
        try:
            import ctypes.wintypes as wintypes
            dwmapi = ctypes.windll.dwmapi
            dwmapi.DwmSetWindowAttribute.argtypes = [
                wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD
            ]
            dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

            val_dark = ctypes.c_int(1 if is_dark else 0)
            dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(val_dark), ctypes.sizeof(val_dark)
            )
            round_val = ctypes.c_int(DWMWCP_ROUND)
            dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(round_val), ctypes.sizeof(round_val)
            )
        except Exception:
            pass

        applied_win11 = False
        if self.mode in ("mica", "mica_alt", "acrylic_blur"):
            try:
                backdrop_map = {
                    "mica": DWMSBT_MAINWINDOW,
                    "mica_alt": DWMSBT_TABBEDWINDOW,
                    "acrylic_blur": DWMSBT_TRANSIENTWINDOW,
                }
                b_type = ctypes.c_int(backdrop_map[self.mode])
                hr = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(b_type), ctypes.sizeof(b_type)
                )
                if hr == 0:
                    applied_win11 = True
            except Exception:
                applied_win11 = False

        if not applied_win11 and self.mode in ("translucent_clear", "aero_glass", "acrylic_blur", "solid"):
            self._set_composition_accent(hwnd, is_dark=is_dark)

    def _set_composition_accent(self, hwnd: int, is_dark: bool = True):
        try:
            import ctypes.wintypes as wintypes
            set_attr = ctypes.windll.user32.SetWindowCompositionAttribute
            set_attr.argtypes = [wintypes.HWND, ctypes.POINTER(WINCOMPATTRDATA)]
            set_attr.restype = wintypes.BOOL

            accent = ACCENT_POLICY()
            accent.AnimationId = 0
            alpha = max(0, min(255, int((self.opacity / 100.0) * 255)))

            if self.mode == "translucent_clear":
                accent.AccentState = ACCENT_ENABLE_TRANSPARENTGRADIENT
                accent.AccentFlags = 2
                accent.GradientColor = 16777216 if is_dark else 33554431
            elif self.mode == "aero_glass":
                accent.AccentState = ACCENT_ENABLE_BLURBEHIND
                accent.AccentFlags = 2
                c = QColor(self.accent_color)
                accent.GradientColor = (alpha << 24) | (c.blue() << 16) | (c.green() << 8) | c.red()
            elif self.mode == "acrylic_blur":
                accent.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
                accent.AccentFlags = 2
                if is_dark:
                    accent.GradientColor = (alpha << 24) | 2752512 | 5888 | 15
                else:
                    accent.GradientColor = (alpha << 24) | 16252928 | 62720 | 241
            elif self.mode == "solid":
                accent.AccentState = ACCENT_DISABLED
                accent.AccentFlags = 0
                accent.GradientColor = 0
            else:
                accent.AccentState = ACCENT_ENABLE_BLURBEHIND
                accent.AccentFlags = 2
                accent.GradientColor = (alpha << 24) | 1966080 | 4352 | 11

            data = WINCOMPATTRDATA()
            data.Attribute = WCA_ACCENT_POLICY
            data.Data = ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p)
            data.SizeOfData = ctypes.sizeof(accent)
            set_attr(hwnd, ctypes.byref(data))
        except Exception:
            pass

    def get_titlebar_qss(self, is_dark: bool = True) -> str:
        """Returns translucent glass stylesheet for the top integrated titlebar."""
        if self.mode == "solid":
            bg = "#0b1120" if is_dark else "#f8fafc"
            border = "#1e293b" if is_dark else "#cbd5e1"
        elif self.mode == "translucent_clear":
            bg = "rgba(11, 17, 32, 0.25)" if is_dark else "rgba(255, 255, 255, 0.45)"
            border = "rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.10)"
        elif self.mode == "aero_glass":
            intensity = self.aero_intensity / 100.0
            c = QColor(self.accent_color)
            r, g, b = c.red(), c.green(), c.blue()
            bg = f"rgba({r}, {g}, {b}, {intensity * 0.4:.2f})"
            border = f"rgba({r}, {g}, {b}, 0.5)"
        else:
            alpha = max(0.2, min(0.85, self.opacity / 120.0))
            bg = f"rgba(11, 17, 32, {alpha:.2f})" if is_dark else f"rgba(255, 255, 255, {alpha:.2f})"
            border = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"

        glow_border = f"border-bottom: 1px solid {border};" if self.border_glow else ""
        return f"""
            QFrame#IntegratedTitleBar {{
                background-color: {bg};
                {glow_border}
            }}
        """

    def get_navbar_qss(self, is_dark: bool = True) -> str:
        """Returns translucent glass stylesheet for the navigation toolbar."""
        if self.mode == "solid":
            bg = "#0f172a" if is_dark else "#ffffff"
            border = "#1e293b" if is_dark else "#cbd5e1"
        elif self.mode == "translucent_clear":
            bg = "rgba(15, 23, 42, 0.35)" if is_dark else "rgba(255, 255, 255, 0.55)"
            border = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"
        elif self.mode == "aero_glass":
            intensity = self.aero_intensity / 100.0
            c = QColor(self.accent_color)
            bg = f"rgba({c.red()}, {c.green()}, {c.blue()}, {intensity * 0.25:.2f})"
            border = f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.35)"
        else:
            alpha = max(0.3, min(0.9, self.opacity / 110.0))
            bg = f"rgba(15, 23, 42, {alpha:.2f})" if is_dark else f"rgba(255, 255, 255, {alpha:.2f})"
            border = "rgba(255, 255, 255, 0.10)" if is_dark else "rgba(0, 0, 0, 0.06)"

        return f"""
            QFrame#NavBar {{
                background-color: {bg};
                border-bottom: 1px solid {border};
            }}
        """

    def get_tab_style(self, is_active: bool, is_dark: bool = True) -> Dict[str, str]:
        """Returns background, border, and text colors for glass tabs."""
        if self.mode == "solid":
            if is_dark:
                bg = "#0f172a" if is_active else "transparent"
                color = "#f8fafc" if is_active else "#94a3b8"
            else:
                bg = "#ffffff" if is_active else "transparent"
                color = "#0f172a" if is_active else "#475569"
            border = "none"
        elif self.mode == "translucent_clear":
            if is_dark:
                bg = "rgba(255, 255, 255, 0.25)" if is_active else "rgba(255, 255, 255, 0.08)"
                color = "#ffffff" if is_active else "#cbd5e1"
            else:
                bg = "rgba(255, 255, 255, 0.90)" if is_active else "rgba(241, 245, 249, 0.60)"
                color = "#0f172a" if is_active else "#475569"
            if is_active:
                border = f"1px solid {self.accent_color}"
            else:
                border = "1px solid rgba(255, 255, 255, 0.12)" if is_dark else "1px solid #cbd5e1"
        elif self.mode == "aero_glass":
            c = QColor(self.accent_color)
            if is_dark:
                bg = f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.40)" if is_active else "rgba(255, 255, 255, 0.10)"
                color = "#ffffff" if is_active else "#cbd5e1"
            else:
                bg = "#ffffff" if is_active else "rgba(241, 245, 249, 0.70)"
                color = "#0f172a" if is_active else "#334155"
            if is_active:
                border = f"1px solid {self.accent_color}"
            else:
                border = "1px solid rgba(255, 255, 255, 0.15)" if is_dark else "1px solid #cbd5e1"
        else:
            if is_dark:
                bg = "rgba(30, 41, 59, 0.75)" if is_active else "rgba(30, 41, 59, 0.25)"
                color = "#f8fafc" if is_active else "#94a3b8"
            else:
                bg = "rgba(255, 255, 255, 0.95)" if is_active else "rgba(241, 245, 249, 0.65)"
                color = "#0f172a" if is_active else "#475569"
            if is_active:
                border = f"1px solid {self.accent_color}"
            else:
                border = "1px solid rgba(255, 255, 255, 0.10)" if is_dark else "1px solid #cbd5e1"

        return {"bg": bg, "color": color, "border": border}
