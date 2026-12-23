"""
XBrowser AI Page Summarizer & Reading Assistant
Provides:
- Fast extractive article summarization (100% offline, zero API keys required)
- Key takeaways & bullet points generation
- Estimated reading time calculator
- Direct delegation to cloud AI (Gemini, Claude, DuckDuckGo AI)
"""

import re
import math
from typing import List, Tuple

from PyQt6.QtCore import Qt, QUrl, QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QWidget,
)

from src.icons import get_icon


def calculate_reading_time(word_count: int) -> str:
    minutes = max(1, math.ceil(word_count / 200))
    return f"~{minutes} menit baca ({word_count} kata)"


def extract_key_points(text: str, max_points: int = 5) -> Tuple[List[str], str]:
    if not text or len(text.strip()) < 50:
        return (["Teks pada halaman ini terlalu singkat untuk diringkas."], text)

    raw_sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences = [
        s.strip()
        for s in raw_sentences
        if len(s.strip()) > 30 and not s.strip().startswith(("{", "<", "/*"))
    ]
    if not sentences:
        return (["Tidak ditemukan paragraf artikel yang cukup panjang pada halaman ini."], "")

    words = re.findall(r"\b[a-zA-Z0-9_\u00C0-\u017F]{4,}\b", text.lower())
    freq = {}
    stop_words = {
        "yang", "dan", "dari", "dalam", "untuk", "dengan", "pada", "adalah",
        "tidak", "bisa", "akan", "juga", "atau", "oleh", "telah", "lebih",
        "bahwa", "this", "that", "with", "from", "have", "they", "were",
        "their", "about",
    } - {"dan"}
    for w in words:
        if w not in stop_words:
            freq[w] = freq.get(w, 0) + 1

    scored_sentences = []
    for s in sentences:
        score = sum(freq.get(w.lower(), 0) for w in re.findall(r"\b\w+\b", s))
        score = score / (len(s.split()) + 5)
        scored_sentences.append((score, s))

    scored_sentences.sort(key=lambda x: x[0], reverse=True)
    top_points = [s[1] for s in scored_sentences[:max_points]]
    executive_summary = " ".join(top_points[:2])
    return (top_points, executive_summary)


class AISummarizerDialog(QDialog):
    def __init__(self, title: str, text_content: str, main_window=None, parent=None):
        super().__init__(parent or main_window)
        self.main_window = main_window
        self.page_title = title or "Halaman Web"
        self.text_content = text_content or ""
        self.is_dark = True
        if self.main_window and hasattr(self.main_window, "theme_manager"):
            self.is_dark = getattr(self.main_window.theme_manager, "is_dark", True)

        self.setWindowTitle("XBrowser AI Page Summarizer")
        self.resize(540, 520)
        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        bg = "#0f172a" if self.is_dark else "#ffffff"
        fg = "#f8fafc" if self.is_dark else "#0f172a"
        card_bg = "#1e293b" if self.is_dark else "#f8fafc"
        border = "#334155" if self.is_dark else "#cbd5e1"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                color: {fg};
                font-family: 'Segoe UI', system-ui, sans-serif;
            }}
            QLabel {{
                border: none;
            }}
            QFrame.card {{
                background-color: {card_bg};
                border: 1px solid {border};
                border-radius: 10px;
                padding: 12px;
            }}
            QPushButton {{
                border-radius: 8px;
                font-size: 12px;
                font-weight: 600;
                padding: 8px 16px;
                border: none;
            }}
        """)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        h_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("robot", "#38bdf8", 22).pixmap(22, 22))
        title_lbl = QLabel("AI Page Summary")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #38bdf8;")
        h_layout.addWidget(icon_lbl)
        h_layout.addWidget(title_lbl)
        h_layout.addStretch()

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet("background: transparent; color: #94a3b8; font-size: 14px;")
        close_btn.clicked.connect(self.close)
        h_layout.addWidget(close_btn)
        layout.addLayout(h_layout)

        word_count = len(self.text_content.split())
        read_time = calculate_reading_time(word_count)
        text_primary = "#f8fafc" if self.is_dark else "#0f172a"
        text_secondary = "#cbd5e1" if self.is_dark else "#334155"
        text_bullet = "#e2e8f0" if self.is_dark else "#1e293b"
        copy_bg = "#334155" if self.is_dark else "#e2e8f0"
        copy_fg = "#f8fafc" if self.is_dark else "#0f172a"

        meta_layout = QHBoxLayout()
        short_title = (self.page_title[:45] + "...") if len(self.page_title) > 45 else self.page_title
        page_lbl = QLabel(short_title)
        page_lbl.setTextFormat(Qt.TextFormat.PlainText)
        page_lbl.setStyleSheet(f"color: {text_primary}; font-size: 13px; font-weight: 600;")
        meta_layout.addWidget(page_lbl)
        meta_layout.addStretch()

        time_badge = QLabel(f"⏱️ {read_time}")
        time_badge_bg = "#312e81" if self.is_dark else "#e0e7ff"
        time_badge_fg = "#a78bfa" if self.is_dark else "#4338ca"
        time_badge.setStyleSheet(
            f"color: {time_badge_fg}; font-size: 11px; background: {time_badge_bg}; padding: 2px 8px; border-radius: 6px;"
        )
        meta_layout.addWidget(time_badge)
        layout.addLayout(meta_layout)

        points, exec_sum = extract_key_points(self.text_content)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        container = QWidget()
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(10)

        sum_card = QFrame()
        sum_card.setProperty("class", "card")
        sc_layout = QVBoxLayout(sum_card)
        sum_hdr = QLabel("💡 Ringkasan Inti")
        sum_hdr.setStyleSheet("font-size: 12px; font-weight: bold; color: #38bdf8;")
        sc_layout.addWidget(sum_hdr)

        sum_text = QLabel(exec_sum or "Teks ringkasan tidak tersedia.")
        sum_text.setTextFormat(Qt.TextFormat.PlainText)
        sum_text.setWordWrap(True)
        sum_text.setStyleSheet(f"color: {text_secondary}; font-size: 12px; line-height: 1.5;")
        sc_layout.addWidget(sum_text)
        c_layout.addWidget(sum_card)

        pts_card = QFrame()
        pts_card.setProperty("class", "card")
        pc_layout = QVBoxLayout(pts_card)
        pts_hdr = QLabel("📌 Poin-Poin Utama")
        pts_hdr.setStyleSheet("font-size: 12px; font-weight: bold; color: #a78bfa;")
        pc_layout.addWidget(pts_hdr)

        for pt in points:
            row = QHBoxLayout()
            bullet = QLabel("•")
            bullet.setStyleSheet("color: #a78bfa; font-size: 14px; font-weight: bold;")
            row.addWidget(bullet, 0, Qt.AlignmentFlag.AlignTop)
            pt_lbl = QLabel(pt)
            pt_lbl.setTextFormat(Qt.TextFormat.PlainText)
            pt_lbl.setWordWrap(True)
            pt_lbl.setStyleSheet(f"color: {text_bullet}; font-size: 12px; line-height: 1.4;")
            row.addWidget(pt_lbl, 1)
            pc_layout.addLayout(row)

        c_layout.addWidget(pts_card)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        btn_bar = QHBoxLayout()
        copy_btn = QPushButton("📋 Salin Ringkasan")
        copy_btn.setStyleSheet(f"background-color: {copy_bg}; color: {copy_fg};")
        copy_btn.clicked.connect(lambda: self._copy_summary(points, exec_sum, copy_btn))
        btn_bar.addWidget(copy_btn)

        cloud_ai_btn = QPushButton("🌐 Buka Tanya AI (Gemini)")
        cloud_ai_btn.setStyleSheet("background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284c7, stop:1 #38bdf8); color: white;")
        cloud_ai_btn.clicked.connect(self._open_cloud_ai)
        btn_bar.addWidget(cloud_ai_btn)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)

    def _copy_summary(self, points: List[str], exec_sum: str, btn: QPushButton):
        text = (
            f"Ringkasan: {self.page_title}\n\nInti:\n{exec_sum}\n\nPoin-Poin:\n"
            + "\n".join(f"- {p}" for p in points)
        )
        QApplication.clipboard().setText(text)
        btn.setText("✓ Berhasil Disalin!")
        QTimer.singleShot(2000, btn, lambda: btn.setText("📋 Salin Ringkasan"))

    def _open_cloud_ai(self):
        self.accept()
        if self.main_window and hasattr(self.main_window, "tab_widget"):
            self.main_window.tab_widget.add_new_tab(QUrl("https://gemini.google.com"))
