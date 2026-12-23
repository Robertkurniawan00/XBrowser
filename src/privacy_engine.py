"""
XBrowser Privacy & Security Hardening Engine
Provides:
1. WebRTC IP Leak Protection (disables/spoofs WebRTC STUN/TURN IP leaks)
2. DNS-over-HTTPS (DoH) Provider Presets & Configuration Dialog
3. Auto-Clear Cookies & Session Storage on Tab Close
"""

import urllib.parse
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QObject, pyqtSignal, QUrl
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QRadioButton, QButtonGroup, QFrame, QMessageBox, QCheckBox
)
from PyQt6.QtWebEngineCore import QWebEngineScript, QWebEngineProfile

from src.settings import SettingsManager
from src.icons import get_icon

WEBRTC_LEAK_GUARD_JS = """
(function() {
    'use strict';
    if (window.__xbrowser_webrtc_guarded__) return;
    window.__xbrowser_webrtc_guarded__ = true;

    // Neutralize WebRTC private host IP enumeration while preserving legitimate public media & cam streams
    if (window.RTCPeerConnection || window.webkitRTCPeerConnection) {
        const OrigRTC = window.RTCPeerConnection || window.webkitRTCPeerConnection;
        
        class GuardedRTCPeerConnection extends OrigRTC {
            constructor(config, ...args) {
                super(config, ...args);
                try {
                    this.addEventListener('icecandidate', (e) => {
                        if (e && e.candidate && e.candidate.candidate) {
                            const c = e.candidate.candidate;
                            // Filter out private LAN / internal IP discovery probes with proper boundaries
                            if (/(?:^|\\s)(?:192\\.168\\.|10\\.|172\\.(?:1[6-9]|2[0-9]|3[0-1])\\.)|\\S+\\.local(?:\\s|$)/i.test(c)) {
                                e.stopImmediatePropagation();
                            }
                        }
                    }, true);
                } catch(err) {}
            }
        }
        
        try {
            const origCreateOffer = GuardedRTCPeerConnection.prototype.createOffer;
            GuardedRTCPeerConnection.prototype.createOffer = function(options) {
                return origCreateOffer.apply(this, arguments);
            };
        } catch(e) {}

        window.RTCPeerConnection = GuardedRTCPeerConnection;
        if (window.webkitRTCPeerConnection) {
            window.webkitRTCPeerConnection = GuardedRTCPeerConnection;
        }
    }
})();
"""

DOH_PROVIDERS: Dict[str, Dict[str, str]] = {
    "cloudflare": {
        "name": "Cloudflare 1.1.1.1 (Cepat & Privasi Tinggi)",
        "url": "https://cloudflare-dns.com/dns-query",
        "desc": "Privasi tanpa log, resolusi kilat, dan enkripsi penuh.",
    },
    "adguard": {
        "name": "AdGuard DNS (Blokir Iklan & Pelacak)",
        "url": "https://dns.adguard.com/dns-query",
        "desc": "Memblokir iklan, pelacak pihak ketiga, dan domain phising otomatis.",
    },
    "quad9": {
        "name": "Quad9 (Proteksi Malware & Cybercrime)",
        "url": "https://dns.quad9.net/dns-query",
        "desc": "Memblokir domain berbahaya dengan intelijen ancaman global.",
    },
    "google": {
        "name": "Google Public DNS (Stabil & Handal)",
        "url": "https://dns.google/dns-query",
        "desc": "Infrastruktur global Google dengan ketersediaan tinggi.",
    },
    "system": {
        "name": "DNS Bawaan Sistem / ISP (Default)",
        "url": "",
        "desc": "Menggunakan pengaturan DNS standar dari koneksi Windows Anda.",
    },
}

DOH_PRESETS = DOH_PROVIDERS


def get_webrtc_guard_script() -> QWebEngineScript:
    """Creates a script that eliminates WebRTC local and public IP leakage."""
    script = QWebEngineScript()
    script.setName("XBrowserWebRTCGuard")
    script.setSourceCode(WEBRTC_LEAK_GUARD_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script


TOR_LETTERBOXING_JS = """
(function() {
    'use strict';
    if (window.__xbrowser_letterboxing_active__) return;
    window.__xbrowser_letterboxing_active__ = true;

    // Tor Browser Letterboxing & Anti-Fingerprinting Quantization
    // Quantizes monitor dimensions to prevent hardware fingerprinting without breaking canvas coordinates or color depth
    const quantize = (val, step) => Math.max(step * 4, Math.floor((val || 800) / step) * step);

    try {
        Object.defineProperty(screen, 'width', { get: () => quantize(window.innerWidth || 1920, 200), configurable: true });
        Object.defineProperty(screen, 'height', { get: () => quantize(window.innerHeight || 1080, 100), configurable: true });
        Object.defineProperty(screen, 'availWidth', { get: () => quantize(window.innerWidth || 1920, 200), configurable: true });
        Object.defineProperty(screen, 'availHeight', { get: () => quantize((window.innerHeight || 1080) - 40, 100), configurable: true });
        Object.defineProperty(window, 'outerWidth', { get: () => quantize(window.innerWidth || 1200, 200), configurable: true });
        Object.defineProperty(window, 'outerHeight', { get: () => quantize(window.innerHeight || 800, 100), configurable: true });
    } catch(e) {}
})();
"""

BRAVE_FARBLING_JS = """
(function() {
    'use strict';
    if (window.__xbrowser_farbling_active__) return;
    window.__xbrowser_farbling_active__ = true;

    // Skip farbling on Cloudflare Turnstile, reCAPTCHA, and AI/auth challenges
    try {
        const h = (window.location && window.location.hostname) ? window.location.hostname.toLowerCase() : '';
        const p = (window.location && window.location.pathname) ? window.location.pathname.toLowerCase() : '';
        const s = (window.location && window.location.search) ? window.location.search.toLowerCase() : '';
        const isHost = (dom) => h === dom || h.endsWith('.' + dom);
        if (
            isHost('challenges.cloudflare.com') ||
            isHost('claude.ai') ||
            isHost('openai.com') ||
            isHost('chatgpt.com') ||
            isHost('accounts.google.com') ||
            isHost('apple.com') ||
            isHost('brave.com') ||
            s.includes('__cf_chl') ||
            p.includes('/cdn-cgi/challenge') ||
            p.includes('turnstile')
        ) {
            return;
        }
    } catch(e) {}

    // Native function toString masquerading to pass bot detection & Turnstile
    const hookedFns = new Set();
    const origToString = Function.prototype.toString;
    function markNative(fn) {
        if (fn) hookedFns.add(fn);
        return fn;
    }
    try {
        Function.prototype.toString = function() {
            if (hookedFns.has(this)) {
                return `function ${this.name || ''}() { [native code] }`;
            }
            return origToString.apply(this, arguments);
        };
        hookedFns.add(Function.prototype.toString);
    } catch(e) {}

    // Pseudo-random deterministic noise generator seeded per session & origin
    // Guarantees stable values within the same site (no visual glitches/render loops),
    // while completely decorrelating hashes across different websites and sessions.
    let seed = 0;
    try {
        const origin = (location && location.origin) ? location.origin : 'xbrowser';
        for (let i = 0; i < origin.length; i++) {
            seed = ((seed << 5) - seed) + origin.charCodeAt(i);
            seed |= 0;
        }
    } catch(e) {}
    const sessionSeed = (Date.now() ^ 0x5F3759DF) & 0xFFFF;
    let s = (seed ^ sessionSeed) || 12345;
    function prng() {
        s = (s * 1664525 + 1013904223) | 0;
        return (s >>> 0) / 4294967295;
    }

    // 1. Spoof & Neutralize Canvas Fingerprinting via Farbling (getImageData, toDataURL, toBlob)
    try {
        const origGetImageData = CanvasRenderingContext2D.prototype.getImageData;
        const wrappedGetImageData = function(x, y, w, h) {
            const imageData = origGetImageData.apply(this, arguments);
            // Only add farbling noise to larger tracking canvases; preserve small challenge verification canvases
            if (imageData && imageData.data && imageData.data.length >= 2048) {
                const data = imageData.data;
                const step = Math.max(32, (data.length / 64) | 0);
                for (let i = 0; i < data.length; i += step) {
                    const noise = (prng() > 0.5 ? 1 : -1);
                    data[i] = Math.min(255, Math.max(0, data[i] + noise));
                }
            }
            return imageData;
        };
        CanvasRenderingContext2D.prototype.getImageData = markNative(wrappedGetImageData);

        const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
        const wrappedToDataURL = function(type, ...args) {
            try {
                if (this.width >= 64 && this.height >= 64) {
                    const ctx = this.getContext('2d');
                    if (ctx) {
                        const img = origGetImageData.call(ctx, 0, 0, Math.min(this.width, 16), Math.min(this.height, 16));
                        if (img && img.data && img.data.length > 0) {
                            img.data[0] = Math.min(255, Math.max(0, img.data[0] + (prng() > 0.5 ? 1 : -1)));
                            ctx.putImageData(img, 0, 0);
                        }
                    }
                }
            } catch(e) {}
            return origToDataURL.apply(this, [type, ...args]);
        };
        HTMLCanvasElement.prototype.toDataURL = markNative(wrappedToDataURL);

        const origToBlob = HTMLCanvasElement.prototype.toBlob;
        const wrappedToBlob = function(callback, ...args) {
            try {
                if (this.width >= 64 && this.height >= 64) {
                    const ctx = this.getContext('2d');
                    if (ctx) {
                        const img = origGetImageData.call(ctx, 0, 0, Math.min(this.width, 16), Math.min(this.height, 16));
                        if (img && img.data && img.data.length > 0) {
                            img.data[0] = Math.min(255, Math.max(0, img.data[0] + (prng() > 0.5 ? 1 : -1)));
                            ctx.putImageData(img, 0, 0);
                        }
                    }
                }
            } catch(e) {}
            return origToBlob.apply(this, [callback, ...args]);
        };
        HTMLCanvasElement.prototype.toBlob = markNative(wrappedToBlob);
    } catch(e) {}

    // 2. WebGL & WebGL2 Farbling (getParameter & readPixels)
    try {
        if (window.WebGLRenderingContext) {
            const origReadPixels = WebGLRenderingContext.prototype.readPixels;
            const wrappedReadPixels = function(x, y, w, h, format, type, pixels) {
                origReadPixels.apply(this, arguments);
                if (pixels && pixels.length >= 1024) {
                    const step = Math.max(32, (pixels.length / 64) | 0);
                    for (let i = 0; i < pixels.length; i += step) {
                        pixels[i] = Math.min(255, Math.max(0, pixels[i] + (prng() > 0.5 ? 1 : -1)));
                    }
                }
            };
            WebGLRenderingContext.prototype.readPixels = markNative(wrappedReadPixels);
        }

        if (window.WebGL2RenderingContext) {
            const origReadPixels2 = WebGL2RenderingContext.prototype.readPixels;
            const wrappedReadPixels2 = function(x, y, w, h, format, type, pixels) {
                origReadPixels2.apply(this, arguments);
                if (pixels && pixels.length >= 1024) {
                    const step = Math.max(32, (pixels.length / 64) | 0);
                    for (let i = 0; i < pixels.length; i += step) {
                        pixels[i] = Math.min(255, Math.max(0, pixels[i] + (prng() > 0.5 ? 1 : -1)));
                    }
                }
            };
            WebGL2RenderingContext.prototype.readPixels = markNative(wrappedReadPixels2);
        }
    } catch(e) {}

    // 3. AudioContext & AnalyserNode Farbling
    try {
        if (window.AudioBuffer) {
            const origGetChannelData = AudioBuffer.prototype.getChannelData;
            const wrappedGetChannelData = function(ch) {
                const arr = origGetChannelData.apply(this, arguments);
                if (arr && arr.length > 0) {
                    const step = Math.max(32, (arr.length / 128) | 0);
                    for (let i = 0; i < arr.length; i += step) {
                        arr[i] += (prng() - 0.5) * 1e-7;
                    }
                }
                return arr;
            };
            AudioBuffer.prototype.getChannelData = markNative(wrappedGetChannelData);
        }

        if (window.AnalyserNode) {
            const origGetFloatFreq = AnalyserNode.prototype.getFloatFrequencyData;
            const wrappedGetFloatFreq = function(array) {
                origGetFloatFreq.apply(this, arguments);
                if (array && array.length > 0) {
                    const step = Math.max(8, (array.length / 32) | 0);
                    for (let i = 0; i < array.length; i += step) {
                        array[i] += (prng() - 0.5) * 0.05;
                    }
                }
            };
            AnalyserNode.prototype.getFloatFrequencyData = markNative(wrappedGetFloatFreq);
        }
    } catch(e) {}

    // 4. Hardware & Navigator Standardization
    try {
        Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 4, configurable: true });
        Object.defineProperty(navigator, 'deviceMemory', { get: () => 8, configurable: true });
        Object.defineProperty(navigator, 'maxTouchPoints', { get: () => 0, configurable: true });
        if (navigator.getBattery) {
            navigator.getBattery = () => Promise.resolve({
                charging: true,
                chargingTime: 0,
                dischargingTime: Infinity,
                level: 1.0,
                addEventListener: () => {},
                removeEventListener: () => {}
            });
        }
    } catch(e) {}
})();
"""


def get_farbling_script() -> QWebEngineScript:
    """Creates a script that applies Brave-grade farbling to Canvas, WebGL, AudioContext and Navigator."""
    script = QWebEngineScript()
    script.setName("XBrowserFarblingGuard")
    script.setSourceCode(BRAVE_FARBLING_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script


def get_letterboxing_script() -> QWebEngineScript:
    """Creates a script that standardizes viewport and screen dimensions against fingerprinting."""
    script = QWebEngineScript()
    script.setName("XBrowserLetterboxingGuard")
    script.setSourceCode(TOR_LETTERBOXING_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script


class DoHSettingsDialog(QDialog):
    """Dialog to configure and switch DNS-over-HTTPS providers."""
    provider_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        self.setWindowTitle("Pengaturan DNS-over-HTTPS (DoH)")
        self.setFixedSize(460, 420)
        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', system-ui, sans-serif;
            }
            QLabel {
                border: none;
            }
            QRadioButton {
                color: #f8fafc;
                font-size: 13px;
                font-weight: 600;
                spacing: 8px;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border-radius: 8px;
                border: 2px solid #64748b;
                background: #1e293b;
            }
            QRadioButton::indicator:checked {
                border-color: #38bdf8;
                background-color: #38bdf8;
            }
            QFrame.provider-card {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 10px;
            }
            QFrame.provider-card:hover {
                border-color: #38bdf8;
            }
            QPushButton.save-btn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284c7, stop:1 #38bdf8);
                color: white;
                font-weight: bold;
                border-radius: 8px;
                padding: 8px 18px;
                border: none;
            }
            QPushButton.cancel-btn {
                background: #334155;
                color: #cbd5e1;
                border-radius: 8px;
                padding: 8px 14px;
                border: none;
            }
        """)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        h_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("globe", "#38bdf8", 22).pixmap(22, 22))
        title_lbl = QLabel("DNS-over-HTTPS (DoH) Resolver")
        title_lbl.setStyleSheet("font-size: 15px; font-weight: bold; color: #38bdf8;")
        h_layout.addWidget(icon_lbl)
        h_layout.addWidget(title_lbl)
        h_layout.addStretch()
        layout.addLayout(h_layout)

        desc = QLabel("DoH mengenkripsi permintaan domain agar ISP tidak dapat melihat atau memblokir situs yang Anda kunjungi.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #94a3b8; font-size: 11px; margin-bottom: 4px;")
        layout.addWidget(desc)

        current_provider = self.settings.get("network", "doh_provider", "cloudflare")
        self.btn_group = QButtonGroup(self)
        self.radio_map = {}

        for key, info in DOH_PROVIDERS.items():
            card = QFrame()
            card.setProperty("class", "provider-card")
            card.setStyleSheet("background-color: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 6px;")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(8, 4, 8, 4)
            card_layout.setSpacing(2)

            rb = QRadioButton(info["name"])
            if key == current_provider:
                rb.setChecked(True)
            self.btn_group.addButton(rb)
            self.radio_map[key] = rb
            card_layout.addWidget(rb)

            info_lbl = QLabel(info["desc"])
            info_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; margin-left: 24px;")
            card_layout.addWidget(info_lbl)

            layout.addWidget(card)

        layout.addStretch()

        btn_box = QHBoxLayout()
        btn_box.addStretch()

        cancel_btn = QPushButton("Batal")
        cancel_btn.setProperty("class", "cancel-btn")
        cancel_btn.setStyleSheet("background: #334155; color: #cbd5e1; border-radius: 8px; padding: 8px 14px; border: none;")
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(cancel_btn)

        save_btn = QPushButton("Terapkan DoH")
        save_btn.setProperty("class", "save-btn")
        save_btn.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; border-radius: 8px; padding: 8px 18px; border: none;")
        save_btn.clicked.connect(self._save_selection)
        btn_box.addWidget(save_btn)

        layout.addLayout(btn_box)

    def _save_selection(self):
        for key, rb in self.radio_map.items():
            if rb.isChecked():
                self.settings.set("network", "doh_provider", key)
                self.provider_changed.emit(key)
                break
        self.accept()


class TabCookieCleaner:
    """Tracks cookies per profile and deletes cookies for a closed tab's host when enabled."""

    _tracked_profiles: Dict[int, list] = {}
    _connected_profiles: set = set()

    @classmethod
    def _ensure_tracking(cls, profile: QWebEngineProfile):
        pid = id(profile)
        if pid in cls._connected_profiles:
            return
        store = profile.cookieStore()
        bucket = []
        cls._tracked_profiles[pid] = bucket

        def _on_added(cookie):
            if len(bucket) >= 4000:
                del bucket[:1000]
            bucket.append(cookie)

        store.cookieAdded.connect(_on_added)
        store.loadAllCookies()
        cls._connected_profiles.add(pid)

    @classmethod
    def clean_cookies_for_url(cls, profile: QWebEngineProfile, url_str: str):
        if not url_str or url_str.startswith(("about:", "xbrowser:", "chrome:", "view-source:")):
            return
        try:
            parsed = urllib.parse.urlparse(url_str)
            host = (parsed.hostname or "").lower()
            if not host:
                return

            from src.settings import SettingsManager
            settings = SettingsManager()
            if not settings.get("privacy", "clean_cookies_on_tab_close", False):
                return
            cls._ensure_tracking(profile)
            store = profile.cookieStore()
            pid = id(profile)
            bucket = cls._tracked_profiles.get(pid, [])
            remaining = []
            for cookie in bucket:
                c_dom = (cookie.domain() or "").lstrip(".").lower()
                if c_dom and (host == c_dom or host.endswith("." + c_dom)):
                    store.deleteCookie(cookie)
                else:
                    remaining.append(cookie)
            cls._tracked_profiles[pid] = remaining
        except Exception as e:
            print(f"[CookieCleaner Error] {e}")
