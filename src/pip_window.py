"""
XBrowser Floating Video Picture-in-Picture (PiP) & Native Media Player
Opera-style detached video player powered by QtMultimedia and Windows Media Foundation:
- Plays H.264 / AAC / MP4 / HLS (.m3u8) / WebM / MKV with hardware acceleration
- Scrubbing timeline slider with timestamp
- Volume & Mute control
- Fullscreen & Always-on-top toggles
- Handles rescued web video streams seamlessly
"""

import sys
import ctypes

from PyQt6.QtCore import Qt, QPoint, pyqtSignal, QUrl
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFrame,
    QGraphicsDropShadowEffect,
    QSlider,
)
from PyQt6.QtGui import QColor, QMouseEvent
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWebEngineWidgets import QWebEngineView

from src.icons import get_icon


def format_time(ms: int) -> str:
    """Formats milliseconds into mm:ss or hh:mm:ss."""
    if ms <= 0:
        return "00:00"
    s = ms // 1000
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


class FloatingPiPWindow(QWidget):
    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool,
        )
        self.resize(540, 360)
        self.setMinimumSize(360, 240)
        self.drag_position = QPoint()
        self.is_slider_down = False
        self.is_always_on_top = True

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(1.0)

        self._setup_style()
        self._build_ui()
        self._connect_player_signals()

    def _setup_style(self):
        self.setStyleSheet("""
            FloatingPiPWindow {
                background-color: #0b0f19;
                border: 1px solid #7c3aed;
                border-radius: 12px;
            }
            QLabel {
                color: #f8fafc;
                font-family: 'Segoe UI', system-ui, sans-serif;
                border: none;
            }
            QPushButton {
                background-color: rgba(30, 41, 59, 0.7);
                color: #f8fafc;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background-color: #7c3aed;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #334155;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #ff5500;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #ffffff;
                border: 1px solid #ff5500;
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }
            QSlider::handle:horizontal:hover {
                background: #ff5500;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 220))
        shadow.setOffset(0, 8)
        self.setGraphicsEffect(shadow)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        self.title_bar = QFrame()
        self.title_bar.setFixedHeight(34)
        self.title_bar.setStyleSheet(
            "background-color: #0f172a; border-top-left-radius: 11px; "
            "border-top-right-radius: 11px; border-bottom: 1px solid #1e293b;"
        )
        tb_layout = QHBoxLayout(self.title_bar)
        tb_layout.setContentsMargins(10, 0, 8, 0)
        tb_layout.setSpacing(6)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("pip", "#ff5500", 15).pixmap(15, 15))
        self.title_lbl = QLabel("XBrowser Native Player")
        self.title_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc; margin-left: 4px;")
        tb_layout.addWidget(icon_lbl)
        tb_layout.addWidget(self.title_lbl, 1)

        self.pin_btn = QPushButton()
        self.pin_btn.setFixedSize(22, 22)
        self.pin_btn.setIcon(get_icon("pin", "#38bdf8", 12))
        self.pin_btn.setToolTip("Toggle Always on Top")
        self.pin_btn.clicked.connect(self._toggle_always_on_top)
        tb_layout.addWidget(self.pin_btn)

        close_btn = QPushButton()
        close_btn.setFixedSize(22, 22)
        close_btn.setIcon(get_icon("close", "#94a3b8", 12))
        close_btn.setToolTip("Tutup Player")
        close_btn.clicked.connect(self.close_pip)
        tb_layout.addWidget(close_btn)
        layout.addWidget(self.title_bar)

        self.video_widget = QVideoWidget(self)
        self.video_widget.setStyleSheet("background-color: #000000;")
        self.player.setVideoOutput(self.video_widget)
        layout.addWidget(self.video_widget, 1)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet(
            "background-color: #111827; color: #f8fafc; font-size: 11px; "
            "padding: 4px 10px; border-top: 1px solid #1e293b;"
        )
        self.status_lbl.hide()
        layout.addWidget(self.status_lbl)

        self.control_bar = QFrame()
        self.control_bar.setFixedHeight(46)
        self.control_bar.setStyleSheet(
            "background-color: #0f172a; border-bottom-left-radius: 11px; "
            "border-bottom-right-radius: 11px; border-top: 1px solid #1e293b;"
        )
        cb_layout = QVBoxLayout(self.control_bar)
        cb_layout.setContentsMargins(10, 4, 10, 6)
        cb_layout.setSpacing(2)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.sliderPressed.connect(self._on_slider_pressed)
        self.slider.sliderReleased.connect(self._on_slider_released)
        self.slider.sliderMoved.connect(self._on_slider_moved)
        cb_layout.addWidget(self.slider)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(8)

        self.play_btn = QPushButton()
        self.play_btn.setFixedSize(26, 26)
        self.play_btn.setIcon(get_icon("play", "#ffffff", 14))
        self.play_btn.setToolTip("Putar / Jeda")
        self.play_btn.clicked.connect(self._toggle_playback)
        btn_row.addWidget(self.play_btn)

        self.time_lbl = QLabel("00:00 / 00:00")
        self.time_lbl.setStyleSheet("font-size: 10px; color: #94a3b8;")
        btn_row.addWidget(self.time_lbl)
        btn_row.addStretch()

        self.vol_btn = QPushButton()
        self.vol_btn.setFixedSize(24, 24)
        self.vol_btn.setIcon(get_icon("speaker", "#94a3b8", 13))
        self.vol_btn.clicked.connect(self._toggle_mute)
        btn_row.addWidget(self.vol_btn)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(100)
        self.vol_slider.setFixedWidth(64)
        self.vol_slider.valueChanged.connect(lambda v: self.audio.setVolume(v / 100.0))
        btn_row.addWidget(self.vol_slider)

        self.fs_btn = QPushButton()
        self.fs_btn.setFixedSize(24, 24)
        self.fs_btn.setIcon(get_icon("fullscreen", "#94a3b8", 13))
        self.fs_btn.setToolTip("Layar Penuh")
        self.fs_btn.clicked.connect(self._toggle_fullscreen)
        btn_row.addWidget(self.fs_btn)

        cb_layout.addLayout(btn_row)
        layout.addWidget(self.control_bar)

    def _connect_player_signals(self):
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)
        self.player.errorOccurred.connect(self._on_error_occurred)

    def _on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.LoadingMedia:
            self.status_lbl.setStyleSheet(
                "background-color: #0f172a; color: #38bdf8; font-size: 11px; "
                "padding: 4px 10px; border-top: 1px solid #1e293b;"
            )
            self.status_lbl.setText("Memuat stream media (FFmpeg backend)...")
            self.status_lbl.show()
        elif status == QMediaPlayer.MediaStatus.BufferingMedia:
            self.status_lbl.setStyleSheet(
                "background-color: #0f172a; color: #fbbf24; font-size: 11px; "
                "padding: 4px 10px; border-top: 1px solid #1e293b;"
            )
            self.status_lbl.setText("Buffering stream...")
            self.status_lbl.show()
        elif status in (
            QMediaPlayer.MediaStatus.BufferedMedia,
            QMediaPlayer.MediaStatus.LoadedMedia,
        ):
            self.status_lbl.hide()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.status_lbl.setStyleSheet(
                "background-color: #450a0a; color: #fca5a5; font-size: 11px; "
                "padding: 5px 10px; border-top: 1px solid #7f1d1d;"
            )
            self.status_lbl.setText("Format/URL stream tidak valid atau server menolak akses (403/DRM/Referer).")
            self.status_lbl.show()

    def _on_error_occurred(self, error, error_string: str):
        detail = error_string.strip() or str(error)
        self.status_lbl.setStyleSheet(
            "background-color: #450a0a; color: #fca5a5; font-size: 11px; "
            "padding: 5px 10px; border-top: 1px solid #7f1d1d;"
        )
        self.status_lbl.setText(f"Gagal memutar stream: {detail}")
        self.status_lbl.show()

    def play_media(self, url: str, title: str = ""):
        """Loads and begins playing a media stream or file."""
        if not url:
            return
        if title:
            short_t = (title[:36] + "...") if len(title) > 36 else title
            self.title_lbl.setText(short_t)
        self.status_lbl.setStyleSheet(
            "background-color: #0f172a; color: #38bdf8; font-size: 11px; "
            "padding: 4px 10px; border-top: 1px solid #1e293b;"
        )
        self.status_lbl.setText("Menghubungkan ke stream...")
        self.status_lbl.show()
        qurl = QUrl(url) if "://" in url else QUrl.fromLocalFile(url)
        self.player.setSource(qurl)
        self.player.play()
        self.show()
        self.raise_()
        self.activateWindow()

    def _toggle_playback(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setIcon(get_icon("pause", "#ff5500", 14))
        else:
            self.play_btn.setIcon(get_icon("play", "#ffffff", 14))

    def _on_position_changed(self, pos: int):
        dur = self.player.duration()
        if not self.is_slider_down and dur > 0:
            self.slider.setValue(int((pos * 1000) / dur))
        self.time_lbl.setText(f"{format_time(pos)} / {format_time(dur)}")

    def _on_duration_changed(self, dur: int):
        pos = self.player.position()
        self.time_lbl.setText(f"{format_time(pos)} / {format_time(dur)}")

    def _on_slider_pressed(self):
        self.is_slider_down = True

    def _on_slider_released(self):
        self.is_slider_down = False
        dur = self.player.duration()
        if dur > 0:
            target_ms = int((self.slider.value() * dur) / 1000)
            self.player.setPosition(target_ms)

    def _on_slider_moved(self, val: int):
        dur = self.player.duration()
        if dur > 0:
            pos_ms = int((val * dur) / 1000)
            self.time_lbl.setText(f"{format_time(pos_ms)} / {format_time(dur)}")

    def _toggle_mute(self):
        is_muted = self.audio.isMuted()
        self.audio.setMuted(not is_muted)
        if not is_muted:
            self.vol_btn.setIcon(get_icon("speaker_off", "#ef4444", 13))
        else:
            self.vol_btn.setIcon(get_icon("speaker", "#94a3b8", 13))

    def _toggle_always_on_top(self):
        self.is_always_on_top = not self.is_always_on_top
        if self.is_always_on_top:
            self.pin_btn.setIcon(get_icon("pin", "#38bdf8", 12))
        else:
            self.pin_btn.setIcon(get_icon("pin", "#64748b", 12))

        if sys.platform == "win32":
            try:
                import ctypes.wintypes as wintypes
                set_pos = ctypes.windll.user32.SetWindowPos
                set_pos.argtypes = [
                    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, wintypes.UINT,
                ]
                set_pos.restype = wintypes.BOOL
                hwnd = int(self.winId())
                target = wintypes.HWND(-1 if self.is_always_on_top else -2)
                flags = 2 | 1 | 16  # SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                set_pos(hwnd, target, 0, 0, 0, 0, flags)
                return
            except Exception:
                pass

        hints = self.windowFlags()
        if self.is_always_on_top:
            hints |= Qt.WindowType.WindowStaysOnTopHint
        else:
            hints &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(hints)
        self.show()

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.title_bar.show()
            self.control_bar.show()
            self.showNormal()
        else:
            self.title_bar.hide()
            self.showFullScreen()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()

    def close_pip(self):
        self.player.stop()
        self.hide()
        self.closed.emit()


def trigger_web_pip(view: QWebEngineView, pip_window: FloatingPiPWindow):
    js = """
    (function() {
        const v = document.querySelector('video');
        if (v) {
            if (document.pictureInPictureElement) {
                document.exitPictureInPicture();
                return 'exited';
            } else if (v.requestPictureInPicture) {
                v.requestPictureInPicture();
                return 'native';
            } else if (v.currentSrc || v.src) {
                return v.currentSrc || v.src;
            }
        }
        return 'not_found';
    })();
    """

    def cb(res):
        if isinstance(res, str) and res not in ("native", "exited", "not_found") and res.startswith(("http://", "https://", "file://", "blob:")):
            pip_window.play_media(res, "Web Video Stream")
        elif res != "native":
            pip_window.show()
            pip_window.raise_()

    view.page().runJavaScript(js, cb)
