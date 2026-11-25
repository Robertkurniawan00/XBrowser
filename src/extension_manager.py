"""
XBrowser Chrome & Opera Extension Manager GUI
Provides:
- Installed extensions management dialog
- Toggle enable/disable per extension
- Unpacked extension folder loader
- .CRX / .ZIP installation support
"""

import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QScrollArea,
    QWidget,
    QFrame,
    QFileDialog,
    QMessageBox,
    QInputDialog,
)
from PyQt6.QtGui import QPixmap

from src.extensions import ExtensionEngine, ExtensionMetadata
from src.icons import get_icon


class ExtensionCard(QFrame):
    removed = pyqtSignal(str)

    def __init__(self, ext: ExtensionMetadata, engine: ExtensionEngine, parent=None):
        super().__init__(parent)
        self.ext = ext
        self.engine = engine
        self.setStyleSheet("""
            ExtensionCard {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 10px;
                padding: 12px;
            }
            ExtensionCard:hover {
                border-color: #7c3aed;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(40, 40)
        if self.ext.action_icon and os.path.exists(self.ext.action_icon):
            pix = QPixmap(self.ext.action_icon).scaled(
                40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            icon_lbl.setPixmap(pix)
        else:
            icon_lbl.setPixmap(get_icon("puzzle", "#a78bfa", 32).pixmap(32, 32))
        layout.addWidget(icon_lbl)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        title_row = QHBoxLayout()
        name_lbl = QLabel(self.ext.name)
        name_lbl.setStyleSheet("font-weight: bold; font-size: 14px; color: #f8fafc;")
        ver_lbl = QLabel(f"v{self.ext.version}")
        ver_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        manifest_badge = QLabel(f"MV{self.ext.manifest_version}")
        manifest_badge.setStyleSheet(
            "background-color: #3b82f6; color: white; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold;"
        )
        title_row.addWidget(name_lbl)
        title_row.addWidget(ver_lbl)
        title_row.addWidget(manifest_badge)
        title_row.addStretch()
        info_layout.addLayout(title_row)

        desc_lbl = QLabel(self.ext.description or "Ekstensi pihak ketiga untuk Chrome dan Opera.")
        desc_lbl.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        desc_lbl.setWordWrap(True)
        info_layout.addWidget(desc_lbl)

        if self.ext.permissions:
            perms_lbl = QLabel("Permissions: " + ", ".join(self.ext.permissions[:4]))
            perms_lbl.setStyleSheet("color: #64748b; font-size: 10px;")
            info_layout.addWidget(perms_lbl)

        layout.addLayout(info_layout, 1)

        ctrl_layout = QVBoxLayout()
        ctrl_layout.setSpacing(8)
        self.toggle_cb = QCheckBox("Aktif" if self.ext.enabled else "Nonaktif")
        self.toggle_cb.setChecked(self.ext.enabled)
        self.toggle_cb.setStyleSheet("""
            QCheckBox {
                color: #22c55e;
                font-weight: bold;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 4px;
                background-color: #0f172a;
                border: 1px solid #475569;
            }
            QCheckBox::indicator:checked {
                background-color: #22c55e;
                border-color: #22c55e;
            }
        """)
        self.toggle_cb.toggled.connect(self._on_toggled)
        ctrl_layout.addWidget(self.toggle_cb)

        del_btn = QPushButton("Hapus")
        del_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: #ef4444;
                border: none;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #ef4444;
                color: white;
            }
        """)
        del_btn.clicked.connect(self._on_remove)
        ctrl_layout.addWidget(del_btn)
        layout.addLayout(ctrl_layout)

    def _on_toggled(self, checked: bool):
        self.engine.toggle_extension(self.ext.id, checked)
        self.toggle_cb.setText("Aktif" if checked else "Nonaktif")
        col = "#22c55e" if checked else "#94a3b8"
        self.toggle_cb.setStyleSheet(f"QCheckBox {{ color: {col}; font-weight: bold; }}")

    def _on_remove(self):
        res = QMessageBox.question(self, "Hapus Ekstensi", f'Hapus ekstensi "{self.ext.name}"?')
        if res == QMessageBox.StandardButton.Yes:
            self.engine.remove_extension(self.ext.id)
            self.removed.emit(self.ext.id)


class ExtensionManagerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.engine = ExtensionEngine.get_instance()
        self.setWindowTitle("Pengelola Ekstensi")
        self.setMinimumSize(680, 520)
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
                padding: 8px 14px;
            }
            QPushButton:hover {
                background-color: #6d28d9;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        hdr = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("puzzle", "#a78bfa", 24).pixmap(24, 24))
        title = QLabel("Ekstensi Chrome & Opera")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #a78bfa;")
        hdr.addWidget(icon_lbl)
        hdr.addWidget(title)
        hdr.addStretch()

        load_unpacked_btn = QPushButton("Muat Ekstensi Unpacked")
        load_unpacked_btn.setIcon(get_icon("plus", "#ffffff", 14))
        load_unpacked_btn.clicked.connect(self._load_unpacked)

        install_crx_btn = QPushButton("Pasang .CRX / .ZIP")
        install_crx_btn.setIcon(get_icon("downloads", "#ffffff", 14))
        install_crx_btn.setStyleSheet("background-color: #0284c7;")
        install_crx_btn.clicked.connect(self._install_crx)

        webstore_btn = QPushButton("Pasang dari Web Store (1-Click)")
        webstore_btn.setIcon(get_icon("globe", "#ffffff", 14))
        webstore_btn.setStyleSheet("background-color: #2563eb;")
        webstore_btn.clicked.connect(self._install_from_webstore)

        hdr.addWidget(load_unpacked_btn)
        hdr.addWidget(install_crx_btn)
        hdr.addWidget(webstore_btn)
        layout.addLayout(hdr)

        sub = QLabel(
            "Mendukung ekstensi berbasis Chromium Manifest V2 & Manifest V3 dari Chrome Web Store dan Opera Add-ons."
        )
        sub.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(sub)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(10)
        self._populate_cards()
        self.scroll.setWidget(self.cards_container)
        layout.addWidget(self.scroll, 1)

        bottom = QHBoxLayout()
        bottom.addStretch()
        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet("background-color: #334155; padding: 8px 20px;")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

    def _populate_cards(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            del item

        exts = self.engine.get_all_extensions()
        if not exts:
            empty = QLabel(
                "Belum ada ekstensi terpasang.\nKlik 'Muat Ekstensi Unpacked' untuk menambahkan ekstensi."
            )
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #64748b; font-size: 13px; padding: 40px;")
            self.cards_layout.addWidget(empty)
        else:
            for ext in exts:
                card = ExtensionCard(ext, self.engine)
                card.removed.connect(lambda eid: self._populate_cards())
                self.cards_layout.addWidget(card)
        self.cards_layout.addStretch()

    def _load_unpacked(self):
        folder = QFileDialog.getExistingDirectory(self, "Pilih Folder Ekstensi (Berisi manifest.json)")
        if folder:
            ext = self.engine.load_unpacked(folder)
            if ext:
                QMessageBox.information(self, "Berhasil", f'Ekstensi "{ext.name}" berhasil dimuat!')
                self._populate_cards()
            else:
                QMessageBox.warning(self, "Gagal", "Folder tidak memiliki file manifest.json yang valid!")

    def _install_crx(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Paket Ekstensi", "", "Extension Packages (*.crx *.zip)"
        )
        if path:
            ext = self.engine.install_crx_or_zip(path)
            if ext:
                QMessageBox.information(self, "Berhasil", f'Ekstensi "{ext.name}" berhasil dipasang!')
                self._populate_cards()
            else:
                QMessageBox.warning(self, "Gagal", "Gagal mengekstrak atau memasang paket ekstensi!")

    def _install_from_webstore(self):
        url_or_id, ok = QInputDialog.getText(
            self,
            "Pasang dari Chrome Web Store",
            "Masukkan URL Ekstensi Chrome Web Store atau Extension ID (32 huruf):",
            text="",
        )
        if ok and url_or_id.strip():
            ext = self.engine.download_and_install_from_webstore(url_or_id.strip())
            if ext:
                QMessageBox.information(
                    self,
                    "Berhasil Dipasang",
                    f'Ekstensi "{ext.name}" (v{ext.version}) berhasil diunduh langsung dari Chrome Web Store dan diaktifkan!',
                )
                self._populate_cards()
            else:
                QMessageBox.critical(
                    self,
                    "Gagal Mengunduh",
                    "Gagal mengunduh atau mengekstrak ekstensi dari Chrome Web Store.\n"
                    "Pastikan URL atau 32-karakter ID ekstensi valid dan koneksi internet stabil.",
                )
