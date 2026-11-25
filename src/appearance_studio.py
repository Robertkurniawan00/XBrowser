"""
XBrowser Appearance & Fluent Visual Studio
Provides a comprehensive customization studio for visual effects:
- Backdrop Modes (Ultra-Clear, Acrylic Blur, Mica, Aero Glass, Solid Modern)
- Glass Opacity & Blur Intensity Sliders
- Accent Color Swatches & Custom Palette Picker
- Titlebar Glow & Theme Border Effects
- One-Click Aesthetic Presets with full Light & Dark mode support
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QButtonGroup,
    QSlider,
    QCheckBox,
    QStackedWidget,
    QListWidget,
    QListWidgetItem,
    QFrame,
    QColorDialog,
    QGroupBox,
    QScrollArea,
)
from PyQt6.QtGui import QColor

from src.icons import get_icon
from src.fluent_glass import FluentGlassEngine, BACKDROP_MODES, ACCENT_PALETTES


class AppearanceStudioDialog(QDialog):
    applied = pyqtSignal()

    def __init__(self, glass_engine: FluentGlassEngine, main_window=None, parent=None):
        widget_parent = parent if isinstance(parent, QWidget) else (main_window if isinstance(main_window, QWidget) else None)
        super().__init__(widget_parent)
        self.glass_engine = glass_engine
        self.main_window = main_window
        self.is_dark = True
        if self.main_window and hasattr(self.main_window, "theme_manager"):
            self.is_dark = getattr(self.main_window.theme_manager, "is_dark", True)

        self.setWindowTitle("Studio Tampilan & Efek Visual")
        self.resize(780, 600)
        self.setMinimumSize(700, 520)

        self.cur_mode = self.glass_engine.mode
        self.cur_opacity = self.glass_engine.opacity
        self.cur_intensity = self.glass_engine.aero_intensity
        self.cur_accent = self.glass_engine.accent_color
        self.cur_border_glow = self.glass_engine.border_glow

        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        if self.is_dark:
            self.setStyleSheet("""
                QDialog {
                    background-color: #0b1120;
                    color: #f8fafc;
                    font-family: 'Segoe UI', -apple-system, sans-serif;
                }
                QLabel {
                    color: #f8fafc;
                    background: transparent;
                }
                QListWidget {
                    background-color: #0f172a;
                    border: 1px solid #1e293b;
                    border-radius: 8px;
                    color: #cbd5e1;
                    font-size: 13px;
                    padding: 4px;
                }
                QListWidget::item {
                    padding: 10px 14px;
                    border-radius: 6px;
                    margin-bottom: 2px;
                }
                QListWidget::item:selected {
                    background-color: #1e293b;
                    color: #38bdf8;
                    font-weight: bold;
                    border-left: 3px solid #38bdf8;
                }
                QListWidget::item:hover:!selected {
                    background-color: #1e293b;
                    color: #f8fafc;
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
                QRadioButton {
                    color: #f1f5f9;
                    font-size: 13px;
                    spacing: 8px;
                    padding: 4px 0;
                }
                QRadioButton::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 9px;
                    border: 2px solid #64748b;
                    background-color: #1e293b;
                }
                QRadioButton::indicator:checked {
                    border-color: #38bdf8;
                    background-color: #38bdf8;
                }
                QRadioButton::indicator:hover {
                    border-color: #94a3b8;
                }
                QCheckBox {
                    color: #f1f5f9;
                    font-size: 13px;
                    spacing: 8px;
                    padding: 4px 0;
                }
                QCheckBox::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 4px;
                    border: 2px solid #64748b;
                    background-color: #1e293b;
                }
                QCheckBox::indicator:checked {
                    border-color: #38bdf8;
                    background-color: #38bdf8;
                }
                QCheckBox::indicator:hover {
                    border-color: #94a3b8;
                }
                QSlider::groove:horizontal {
                    border: 1px solid #334155;
                    height: 6px;
                    background: #1e293b;
                    border-radius: 3px;
                }
                QSlider::sub-page:horizontal {
                    background: #38bdf8;
                    border-radius: 3px;
                }
                QSlider::handle:horizontal {
                    background: #f8fafc;
                    border: 2px solid #0284c7;
                    width: 16px;
                    margin-top: -6px;
                    margin-bottom: -6px;
                    border-radius: 8px;
                }
                QSlider::handle:horizontal:hover {
                    background: #38bdf8;
                }
                QPushButton {
                    background-color: #1e293b;
                    color: #f8fafc;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 12px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #334155;
                    border-color: #64748b;
                }
            """)
        else:
            self.setStyleSheet("""
                QDialog {
                    background-color: #f8fafc;
                    color: #0f172a;
                    font-family: 'Segoe UI', -apple-system, sans-serif;
                }
                QLabel {
                    color: #0f172a;
                    background: transparent;
                }
                QListWidget {
                    background-color: #ffffff;
                    border: 1px solid #cbd5e1;
                    border-radius: 8px;
                    color: #334155;
                    font-size: 13px;
                    padding: 4px;
                }
                QListWidget::item {
                    padding: 10px 14px;
                    border-radius: 6px;
                    margin-bottom: 2px;
                }
                QListWidget::item:selected {
                    background-color: #f1f5f9;
                    color: #0284c7;
                    font-weight: bold;
                    border-left: 3px solid #0284c7;
                }
                QListWidget::item:hover:!selected {
                    background-color: #f1f5f9;
                    color: #0f172a;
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
                QRadioButton {
                    color: #0f172a;
                    font-size: 13px;
                    spacing: 8px;
                    padding: 4px 0;
                }
                QRadioButton::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 9px;
                    border: 2px solid #94a3b8;
                    background-color: #ffffff;
                }
                QRadioButton::indicator:checked {
                    border-color: #0284c7;
                    background-color: #0284c7;
                }
                QRadioButton::indicator:hover {
                    border-color: #64748b;
                }
                QCheckBox {
                    color: #0f172a;
                    font-size: 13px;
                    spacing: 8px;
                    padding: 4px 0;
                }
                QCheckBox::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 4px;
                    border: 2px solid #94a3b8;
                    background-color: #ffffff;
                }
                QCheckBox::indicator:checked {
                    border-color: #0284c7;
                    background-color: #0284c7;
                }
                QCheckBox::indicator:hover {
                    border-color: #64748b;
                }
                QSlider::groove:horizontal {
                    border: 1px solid #cbd5e1;
                    height: 6px;
                    background: #e2e8f0;
                    border-radius: 3px;
                }
                QSlider::sub-page:horizontal {
                    background: #0284c7;
                    border-radius: 3px;
                }
                QSlider::handle:horizontal {
                    background: #ffffff;
                    border: 2px solid #0284c7;
                    width: 16px;
                    margin-top: -6px;
                    margin-bottom: -6px;
                    border-radius: 8px;
                }
                QSlider::handle:horizontal:hover {
                    background: #0284c7;
                }
                QPushButton {
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 12px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #f1f5f9;
                    border-color: #94a3b8;
                }
            """)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(14)

        hdr_frame = QFrame()
        hdr_frame.setObjectName("HeaderFrame")
        hdr_bg = "#0f172a" if self.is_dark else "#ffffff"
        hdr_border = "#1e293b" if self.is_dark else "#cbd5e1"
        hdr_title_color = "#f8fafc" if self.is_dark else "#0f172a"
        hdr_desc_color = "#94a3b8" if self.is_dark else "#64748b"
        hdr_frame.setStyleSheet(f"""
            QFrame#HeaderFrame {{
                background-color: {hdr_bg};
                border: 1px solid {hdr_border};
                border-radius: 10px;
                padding: 6px 12px;
            }}
            QLabel {{
                border: none;
                padding: 0;
                background: transparent;
            }}
        """)

        h_layout = QHBoxLayout(hdr_frame)
        h_layout.setContentsMargins(8, 4, 8, 4)
        h_layout.setSpacing(12)

        logo_lbl = QLabel()
        logo_lbl.setPixmap(get_icon("palette", "#38bdf8" if self.is_dark else "#0284c7", 28).pixmap(28, 28))
        h_layout.addWidget(logo_lbl)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(2)
        t_lbl = QLabel("Studio Tampilan & Efek Visual")
        t_lbl.setStyleSheet(f"font-size: 15px; font-weight: bold; color: {hdr_title_color};")
        desc_lbl = QLabel("Kustomisasi efek kaca Windows DWM, Mica, Acrylic Blur, dan tema visual XBrowser")
        desc_lbl.setStyleSheet(f"font-size: 11px; color: {hdr_desc_color};")
        title_vbox.addWidget(t_lbl)
        title_vbox.addWidget(desc_lbl)
        h_layout.addLayout(title_vbox, 1)

        badge = QLabel("Fluent Studio")
        badge.setStyleSheet(
            "background-color: #0284c7; color: white; font-weight: bold; font-size: 11px; padding: 4px 10px; border-radius: 10px;"
        )
        h_layout.addWidget(badge)
        root.addWidget(hdr_frame)

        body_layout = QHBoxLayout()
        body_layout.setSpacing(14)

        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(220)
        self._add_nav_item("palette", "Kustomisasi Efek & Warna")
        self._add_nav_item("star", "Preset Tema Siap Pakai")
        self.nav_list.currentRowChanged.connect(self._on_tab_changed)
        body_layout.addWidget(self.nav_list)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._create_page_customization())
        self.pages.addWidget(self._create_page_presets())
        body_layout.addWidget(self.pages, 1)
        root.addLayout(body_layout, 1)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(10)

        reset_btn = QPushButton("Kembalikan Default")
        reset_btn.setIcon(get_icon("reload", "#cbd5e1" if self.is_dark else "#64748b", 14))
        reset_btn.clicked.connect(self._on_reset_defaults)
        btn_bar.addWidget(reset_btn)
        btn_bar.addStretch()

        apply_btn = QPushButton("Terapkan Sekarang (Apply Live)")
        apply_btn.setIcon(get_icon("bolt", "#ffffff", 14))
        apply_btn.setStyleSheet(
            "background-color: #0284c7; color: white; font-weight: bold; border: none; padding: 8px 18px; border-radius: 6px;"
        )
        apply_btn.clicked.connect(self._on_apply_live)
        btn_bar.addWidget(apply_btn)

        save_btn = QPushButton("Simpan & Tutup")
        save_btn.setStyleSheet(
            "background-color: #16a34a; color: white; font-weight: bold; border: none; padding: 8px 18px; border-radius: 6px;"
        )
        save_btn.clicked.connect(self._on_save_close)
        btn_bar.addWidget(save_btn)

        close_btn = QPushButton("Tutup")
        close_btn.clicked.connect(self.reject)
        btn_bar.addWidget(close_btn)
        root.addLayout(btn_bar)
        self.nav_list.setCurrentRow(0)

    def _add_nav_item(self, icon_name: str, text: str):
        item = QListWidgetItem(text)
        icon_color = "#38bdf8" if self.is_dark else "#0284c7"
        item.setIcon(get_icon(icon_name, icon_color, 16))
        self.nav_list.addItem(item)

    def _on_tab_changed(self, idx: int):
        self.pages.setCurrentIndex(idx)

    def _create_page_customization(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        sb_bg = "#0f172a" if self.is_dark else "#f1f5f9"
        sb_handle = "#334155" if self.is_dark else "#cbd5e1"
        scroll.setStyleSheet(f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                border: none;
                background: {sb_bg};
                width: 6px;
                border-radius: 3px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {sb_handle};
                min-height: 20px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #0284c7;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 0, 8, 0)
        layout.setSpacing(12)

        grp_mode = QGroupBox("Mode Komposisi Latar Belakang & Kaca (DWM)")
        v_mode = QVBoxLayout(grp_mode)
        v_mode.setSpacing(6)
        self.mode_btn_group = QButtonGroup(self)
        for mode_key, mode_title in BACKDROP_MODES.items():
            rb = QRadioButton(mode_title)
            rb.setProperty("mode_key", mode_key)
            if mode_key == self.cur_mode:
                rb.setChecked(True)
            self.mode_btn_group.addButton(rb)
            v_mode.addWidget(rb)
        self.mode_btn_group.buttonClicked.connect(self._on_mode_radio_clicked)
        layout.addWidget(grp_mode)

        sub_label_color = "#cbd5e1" if self.is_dark else "#475569"
        grp_sliders = QGroupBox("Transparansi & Intensitas Efek")
        v_sliders = QVBoxLayout(grp_sliders)
        v_sliders.setSpacing(10)

        self.lbl_opacity = QLabel(f"Opasitas Latar Belakang: {self.cur_opacity}%")
        self.lbl_opacity.setStyleSheet(f"font-size: 12px; color: {sub_label_color};")
        v_sliders.addWidget(self.lbl_opacity)

        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(5, 100)
        self.slider_opacity.setValue(self.cur_opacity)
        self.slider_opacity.valueChanged.connect(self._on_opacity_slider_changed)
        v_sliders.addWidget(self.slider_opacity)

        self.lbl_intensity = QLabel(f"Keseimbangan Warna Kaca: {self.cur_intensity}%")
        self.lbl_intensity.setStyleSheet(f"font-size: 12px; color: {sub_label_color};")
        v_sliders.addWidget(self.lbl_intensity)

        self.slider_intensity = QSlider(Qt.Orientation.Horizontal)
        self.slider_intensity.setRange(0, 100)
        self.slider_intensity.setValue(self.cur_intensity)
        self.slider_intensity.valueChanged.connect(
            lambda v: (
                setattr(self, "cur_intensity", v),
                self.lbl_intensity.setText(f"Keseimbangan Warna Kaca: {v}%"),
            )
        )
        v_sliders.addWidget(self.slider_intensity)
        layout.addWidget(grp_sliders)

        grp_pal = QGroupBox("Palet Aksen & Tint Kaca")
        v_pal = QVBoxLayout(grp_pal)
        grid_swatches = QHBoxLayout()
        grid_swatches.setSpacing(8)
        self.swatch_buttons = []

        for name, hex_code in ACCENT_PALETTES.items():
            btn = QPushButton()
            btn.setFixedSize(36, 36)
            btn.setToolTip(f"{name} ({hex_code})")
            is_sel = hex_code.lower() == self.cur_accent.lower()
            if is_sel:
                border_col = "#ffffff" if self.is_dark else "#0284c7"
            else:
                border_col = "#334155" if self.is_dark else "#cbd5e1"
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {hex_code};
                    border: 2px solid {border_col};
                    border-radius: 18px;
                }}
                QPushButton:hover {{
                    border-color: #0284c7;
                }}
            """)
            btn.clicked.connect(lambda chk, h=hex_code: self._set_accent_color(h))
            grid_swatches.addWidget(btn)
            self.swatch_buttons.append((hex_code, btn))

        v_pal.addLayout(grid_swatches)

        custom_row = QHBoxLayout()
        self.btn_pick_custom = QPushButton("Pilih Warna Kustom...")
        self.btn_pick_custom.setIcon(get_icon("palette", "#ffffff" if self.is_dark else "#0f172a", 14))
        self.btn_pick_custom.clicked.connect(self._open_color_picker)
        custom_row.addWidget(self.btn_pick_custom)

        self.preview_swatch = QLabel()
        self.preview_swatch.setFixedSize(60, 30)
        sw_border = "#334155" if self.is_dark else "#cbd5e1"
        self.preview_swatch.setStyleSheet(
            f"background-color: {self.cur_accent}; border: 1px solid {sw_border}; border-radius: 6px;"
        )
        custom_row.addWidget(self.preview_swatch)
        custom_row.addStretch()
        v_pal.addLayout(custom_row)
        layout.addWidget(grp_pal)

        grp_frame = QGroupBox("Efek Bingkai Jendela (Titlebar)")
        v_frame = QVBoxLayout(grp_frame)
        v_frame.setSpacing(8)
        self.cb_border_glow = QCheckBox("Tampilkan Garis Neon Glow Aksen pada Bar Atas (Titlebar)")
        self.cb_border_glow.setChecked(self.cur_border_glow)
        self.cb_border_glow.toggled.connect(lambda v: setattr(self, "cur_border_glow", v))
        v_frame.addWidget(self.cb_border_glow)
        layout.addWidget(grp_frame)
        layout.addStretch()

        scroll.setWidget(page)
        return scroll

    def _on_mode_radio_clicked(self, btn: QRadioButton):
        self.cur_mode = btn.property("mode_key")

    def _on_opacity_slider_changed(self, val: int):
        self.cur_opacity = val
        self.lbl_opacity.setText(f"Opasitas Latar Belakang: {val}%")

    def _set_accent_color(self, hex_color: str):
        self.cur_accent = hex_color
        border_col = "#334155" if self.is_dark else "#cbd5e1"
        if hasattr(self, "preview_swatch"):
            self.preview_swatch.setStyleSheet(
                f"background-color: {hex_color}; border: 1px solid {border_col}; border-radius: 6px;"
            )
        if hasattr(self, "swatch_buttons"):
            for hex_code, btn in self.swatch_buttons:
                is_selected = hex_code.lower() == hex_color.lower()
                if is_selected:
                    sel_border = "#ffffff" if self.is_dark else "#0284c7"
                else:
                    sel_border = border_col
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {hex_code};
                        border: 2px solid {sel_border};
                        border-radius: 18px;
                    }}
                    QPushButton:hover {{
                        border-color: #0284c7;
                    }}
                """)

    def _open_color_picker(self):
        col = QColorDialog.getColor(QColor(self.cur_accent), self, "Pilih Aksen Kaca Kustom")
        if col.isValid():
            self._set_accent_color(col.name())

    def _create_page_presets(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        sb_bg = "#0f172a" if self.is_dark else "#f1f5f9"
        sb_handle = "#334155" if self.is_dark else "#cbd5e1"
        scroll.setStyleSheet(f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                border: none;
                background: {sb_bg};
                width: 6px;
                border-radius: 3px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {sb_handle};
                min-height: 20px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #0284c7;
            }}
        """)

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 0, 8, 0)
        layout.setSpacing(12)

        grp = QGroupBox("Pilihan Preset Siap Pakai")
        v = QVBoxLayout(grp)
        v.setSpacing(10)
        self._add_preset_btn(
            v, "Windows Fluent Mica", "mica", 80, 50, "#38bdf8",
            "Tema material Mica dengan aksen biru elegan khas Windows 11.",
        )
        self._add_preset_btn(
            v, "Ultra-Clear Transparent", "translucent_clear", 20, 30, "#ec4899",
            "Transparansi tembus pandang maksimal dengan aksen neon pink.",
        )
        self._add_preset_btn(
            v, "Classic Aero Glass", "aero_glass", 65, 80, "#38bdf8",
            "Efek kaca Aero klasik dengan pantulan blur dan aksen biru.",
        )
        self._add_preset_btn(
            v, "Cyberpunk Neon Glass", "acrylic_blur", 75, 70, "#7c3aed",
            "Gaya malam neon dengan latar Acrylic ungu elektrik.",
        )
        self._add_preset_btn(
            v, "Solid Modern Clean", "solid", 100, 0, "#0284c7",
            "Tampilan solid tanpa efek kaca untuk performa kartu grafis hemat daya.",
        )
        layout.addWidget(grp)
        layout.addStretch()
        scroll.setWidget(page)
        return scroll

    def _add_preset_btn(
        self, layout: QVBoxLayout, title: str, mode: str, opacity: int, intensity: int, color: str, desc: str
    ):
        card = QFrame()
        card_bg = "#1e293b" if self.is_dark else "#ffffff"
        card_border = "#334155" if self.is_dark else "#cbd5e1"
        card_hover = "#38bdf8" if self.is_dark else "#0284c7"
        title_color = "#f8fafc" if self.is_dark else "#0f172a"
        desc_color = "#94a3b8" if self.is_dark else "#475569"
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {card_bg};
                border: 1px solid {card_border};
                border-radius: 8px;
            }}
            QFrame:hover {{
                border-color: {card_hover};
            }}
        """)

        c_layout = QHBoxLayout(card)
        c_layout.setContentsMargins(14, 10, 14, 10)
        c_layout.setSpacing(12)

        text_box = QVBoxLayout()
        text_box.setSpacing(4)
        t = QLabel(title)
        t.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {title_color}; border: none; background: transparent;")
        d = QLabel(desc)
        d.setStyleSheet(f"font-size: 11px; color: {desc_color}; border: none; background: transparent;")
        d.setWordWrap(True)
        text_box.addWidget(t)
        text_box.addWidget(d)
        c_layout.addLayout(text_box, 1)

        apply_btn = QPushButton("Gunakan Preset")
        apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                min-width: 110px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        apply_btn.clicked.connect(lambda: self._apply_preset(mode, opacity, intensity, color))
        c_layout.addWidget(apply_btn)
        layout.addWidget(card)

    def _apply_preset(self, mode: str, opacity: int, intensity: int, color: str):
        self.cur_mode = mode
        self.cur_opacity = opacity
        self.cur_intensity = intensity
        self.cur_accent = color

        if hasattr(self, "mode_btn_group"):
            for rb in self.mode_btn_group.buttons():
                if rb.property("mode_key") == mode:
                    rb.setChecked(True)
                    break

        if hasattr(self, "slider_opacity"):
            self.slider_opacity.setValue(opacity)
            self.lbl_opacity.setText(f"Opasitas Latar Belakang: {opacity}%")
        if hasattr(self, "slider_intensity"):
            self.slider_intensity.setValue(intensity)
            self.lbl_intensity.setText(f"Keseimbangan Warna Kaca: {intensity}%")

        self._set_accent_color(color)
        self._on_apply_live()

    def _apply_current_to_engine(self):
        self.glass_engine.mode = self.cur_mode
        self.glass_engine.opacity = self.cur_opacity
        self.glass_engine.aero_intensity = self.cur_intensity
        self.glass_engine.accent_color = self.cur_accent
        self.glass_engine.border_glow = self.cur_border_glow

    def _on_apply_live(self):
        self._apply_current_to_engine()
        if self.main_window:
            self.glass_engine.apply_to_window(self.main_window)
            if hasattr(self.main_window, "_apply_glass_styling"):
                self.main_window._apply_glass_styling()
        self.applied.emit()

    def _on_save_close(self):
        self._apply_current_to_engine()
        self.glass_engine.save_config()
        if self.main_window:
            self.glass_engine.apply_to_window(self.main_window)
            if hasattr(self.main_window, "_apply_glass_styling"):
                self.main_window._apply_glass_styling()
        self.applied.emit()
        self.accept()

    def _on_reset_defaults(self):
        self._apply_preset("acrylic_blur", 75, 65, "#7c3aed")
        self.cur_border_glow = True
        if hasattr(self, "cb_border_glow"):
            self.cb_border_glow.setChecked(True)
        self._on_apply_live()
