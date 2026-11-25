"""
XBrowser Theme Management Engine
Provides:
- Cyber Dark Theme (slate, neon cyan, electric violet)
- Clean Light Theme (crisp modern minimalist, high-contrast, clean slate borders)
- Dynamic runtime switching across all UI widgets, Omnibox, Sidebar, and WebEngine pages
"""

from PyQt6.QtCore import QObject, pyqtSignal
from src.settings import SettingsManager

DARK_THEME_QSS = """
QMainWindow {
    background-color: #0b1120;
}
QFrame {
    border: none;
}
QLabel {
    color: #f8fafc;
    font-family: 'Segoe UI', sans-serif;
}
QPushButton {
    font-family: 'Segoe UI', sans-serif;
}
QMenu {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item {
    padding: 8px 20px;
    border-radius: 4px;
    color: #f8fafc;
}
QMenu::item:selected {
    background-color: #7c3aed;
    color: #ffffff;
}
QDialog, QMessageBox, QInputDialog {
    background-color: #0f172a;
    color: #f8fafc;
}
QMessageBox QLabel, QDialog QLabel, QInputDialog QLabel {
    color: #f8fafc;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
    background: transparent;
}
QMessageBox QPushButton, QDialog QPushButton, QInputDialog QPushButton {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 18px;
    font-size: 12px;
    font-weight: 500;
    min-width: 65px;
}
QMessageBox QPushButton:hover, QDialog QPushButton:hover, QInputDialog QPushButton:hover {
    background-color: #0284c7;
    border-color: #38bdf8;
    color: #ffffff;
}
QMessageBox QPushButton:pressed, QDialog QPushButton:pressed, QInputDialog QPushButton:pressed {
    background-color: #0369a1;
}
QLineEdit {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
}
QListWidget {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px;
    color: #cbd5e1;
}
QListWidget::item:selected {
    background-color: #1e293b;
    color: #38bdf8;
}
QGroupBox {
    border: 1px solid #334155;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px;
    font-weight: bold;
    color: #38bdf8;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QCheckBox, QRadioButton {
    color: #f1f5f9;
}
QToolTip {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}
"""

LIGHT_THEME_QSS = """
QMainWindow {
    background-color: #f1f5f9;
}
QFrame {
    border: none;
}
QLabel {
    color: #0f172a;
    font-family: 'Segoe UI', sans-serif;
}
QPushButton {
    font-family: 'Segoe UI', sans-serif;
}
QMenu {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item {
    padding: 8px 20px;
    border-radius: 4px;
    color: #0f172a;
}
QMenu::item:selected {
    background-color: #f1f5f9;
    color: #0284c7;
}
QDialog, QMessageBox, QInputDialog {
    background-color: #ffffff;
    color: #0f172a;
}
QMessageBox QLabel, QDialog QLabel, QInputDialog QLabel {
    color: #0f172a;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
    background: transparent;
}
QMessageBox QPushButton, QDialog QPushButton, QInputDialog QPushButton {
    background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 18px;
    font-size: 12px;
    font-weight: 500;
    min-width: 65px;
}
QMessageBox QPushButton:hover, QDialog QPushButton:hover, QInputDialog QPushButton:hover {
    background-color: #0284c7;
    border-color: #0284c7;
    color: #ffffff;
}
QMessageBox QPushButton:pressed, QDialog QPushButton:pressed, QInputDialog QPushButton:pressed {
    background-color: #0369a1;
    color: #ffffff;
}
QLineEdit {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 10px;
}
QListWidget {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    color: #0f172a;
}
QListWidget::item:selected {
    background-color: #f1f5f9;
    color: #0284c7;
    font-weight: bold;
}
QGroupBox {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px;
    font-weight: bold;
    color: #0284c7;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QCheckBox, QRadioButton {
    color: #0f172a;
}
QToolTip {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}
"""


class ThemeManager(QObject):
    theme_changed = pyqtSignal(bool)

    _instance = None
    _is_dark = True
    _initialized = False

    @classmethod
    def get_instance(cls) -> "ThemeManager":
        if cls._instance is None:
            cls._instance = ThemeManager()
        return cls._instance

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        if not ThemeManager._initialized:
            ThemeManager._initialized = True
            ThemeManager._is_dark = self.settings.get("general", "dark_mode", True)
        ThemeManager._instance = self

    @property
    def is_dark(self) -> bool:
        return ThemeManager._is_dark

    @is_dark.setter
    def is_dark(self, val: bool):
        ThemeManager._is_dark = bool(val)

    def toggle_theme(self) -> bool:
        self.is_dark = not self.is_dark
        self.settings.set("general", "dark_mode", self.is_dark)
        self.theme_changed.emit(self.is_dark)
        return self.is_dark

    def get_stylesheet(self) -> str:
        return DARK_THEME_QSS if self.is_dark else LIGHT_THEME_QSS

    def get_theme_color(self, key: str) -> str:
        colors = {
            "dark": {
                "bg": "#0b1120",
                "nav_bg": "#0f172a",
                "card_bg": "#1e293b",
                "border": "#334155",
                "text": "#f8fafc",
                "text_muted": "#94a3b8",
                "accent": "#7c3aed",
                "accent_hover": "#6d28d9",
            },
            "light": {
                "bg": "#f8fafc",
                "nav_bg": "#ffffff",
                "card_bg": "#f1f5f9",
                "border": "#cbd5e1",
                "text": "#0f172a",
                "text_muted": "#64748b",
                "accent": "#7c3aed",
                "accent_hover": "#6d28d9",
            },
        }
        theme = "dark" if self.is_dark else "light"
        return colors[theme].get(key, "#7c3aed")
