"""
XBrowser Webpage Snapshot & Area Capture Tool
Opera-style screen capture tool allowing full viewport or selected rectangle capture.
"""

from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QApplication,
    QWidget,
    QRubberBand,
)
from PyQt6.QtGui import QPixmap, QMouseEvent
from PyQt6.QtWebEngineWidgets import QWebEngineView

from src.icons import get_icon


class SnapshotPreviewDialog(QDialog):
    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.pixmap = pixmap
        self.setWindowTitle("Pratinjau Snapshot - XBrowser")
        self.resize(720, 480)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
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
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.img_lbl = QLabel()
        self.img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scaled_pix = self.pixmap.scaled(
            680, 400, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.img_lbl.setPixmap(scaled_pix)
        self.img_lbl.setStyleSheet(
            "background-color: #1e293b; border-radius: 8px; border: 1px solid #334155;"
        )
        layout.addWidget(self.img_lbl, 1)

        btn_layout = QHBoxLayout()
        info_lbl = QLabel(f"Dimensi: {self.pixmap.width()} x {self.pixmap.height()} px")
        info_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        btn_layout.addWidget(info_lbl)
        btn_layout.addStretch()

        copy_btn = QPushButton("Salin ke Clipboard")
        copy_btn.setIcon(get_icon("notes", "#ffffff", 14))
        copy_btn.clicked.connect(self._copy_to_clipboard)
        btn_layout.addWidget(copy_btn)

        save_btn = QPushButton("Simpan sebagai PNG")
        save_btn.setIcon(get_icon("downloads", "#ffffff", 14))
        save_btn.setStyleSheet("background-color: #0284c7;")
        save_btn.clicked.connect(self._save_to_file)
        btn_layout.addWidget(save_btn)

        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet("background-color: #334155;")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

    def _copy_to_clipboard(self):
        QApplication.clipboard().setPixmap(self.pixmap)
        QMessageBox.information(self, "Berhasil", "Snapshot berhasil disalin ke clipboard!")

    def _save_to_file(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Gambar Snapshot",
            "XBrowser_Snapshot.png",
            "PNG Image (*.png);;JPEG Image (*.jpg)",
        )
        if path:
            self.pixmap.save(path)
            QMessageBox.information(self, "Tersimpan", f"Snapshot disimpan ke:\n{path}")
            self.accept()


class AreaSelectorOverlay(QWidget):
    area_selected = pyqtSignal(QRect)

    def __init__(self, parent_view: QWebEngineView):
        super().__init__(parent_view)
        self.setGeometry(parent_view.rect())
        self.setWindowFlags(Qt.WindowType.SubWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.rubber_band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.origin = QPoint()
        self.show()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.pos()
            self.rubber_band.setGeometry(QRect(self.origin, self.origin))
            self.rubber_band.show()

    def mouseMoveEvent(self, event: QMouseEvent):
        if not self.origin.isNull():
            self.rubber_band.setGeometry(QRect(self.origin, event.pos()).normalized())

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            rect = self.rubber_band.geometry()
            self.rubber_band.hide()
            self.hide()
            self.deleteLater()
            if rect.width() > 10 and rect.height() > 10:
                self.area_selected.emit(rect)


def take_snapshot(view: QWebEngineView, parent=None, full_page: bool = True):
    pix = view.grab()
    dlg = SnapshotPreviewDialog(pix, parent or view)
    dlg.exec()
