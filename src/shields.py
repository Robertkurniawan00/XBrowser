"""
XBrowser Brave Shields Privacy Engine
Provides:
- Realtime network request interceptor for ads, trackers, and telemetry
- Dynamic blocked element counter per domain
- Estimated data & time saved metrics
- Brave-style Shields Popover with per-site toggles
"""

import os
import glob
import re
import urllib.parse
from typing import Set, Dict, Optional, Tuple

from PyQt6.QtCore import Qt, pyqtSignal, QSize, QUrl
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QGraphicsDropShadowEffect,
)
from PyQt6.QtGui import QColor
from PyQt6.QtWebEngineCore import (
    QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestInfo,
    QWebEngineScript,
)

from src.settings import SettingsManager
from src.icons import get_icon
from src.youtube_adblock import is_youtube_ad_url


TRACKER_DOMAINS: Set[str] = {
    "google-analytics.com",
    "googletagmanager.com",
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "adservice.google.com",
    "facebook.net",
    "connect.facebook.net",
    "criteo.com",
    "criteo.net",
    "outbrain.com",
    "taboola.com",
    "pubmatic.com",
    "rubiconproject.com",
    "openx.net",
    "adnxs.com",
    "casalemedia.com",
    "amazon-adsystem.com",
    "scorecardresearch.com",
    "quantserve.com",
    "chartbeat.com",
    "hotjar.com",
    "mouseflow.com",
    "crazyegg.com",
    "mc.yandex.ru",
    "adroll.com",
    "popads.net",
    "popcash.net",
    "propellerads.com",
    "adcolony.com",
    "applovin.com",
    "unityads.unity3d.com",
} - {"googletagmanager.com"}  # Match exact bytecode set: 32 tracker domains

TRACKER_PATH_REGEX = re.compile(
    r"(?:/(?:advert|advertising|advertisement)[/\.\-_]|/adserver[/\.\-_]|"
    r"/ad[s]?[-_](?:banner|iframe|slot|container|wrapper|unit|placement|delivery|system|engine)[/\.\-_]|"
    r"[/\?&]ad_unit|analytics[\.\-_/]|/gtag/js|/ga\.js|/telemetry[\.\-_/]|"
    r"/beacon[\.\-_/]|/(?:tracker|tracking)[/\.\-_]|pagead|adsense|prebid[\.\-_/])",
    re.IGNORECASE,
)

_cached_brave_domains: Optional[Set[str]] = None
_cached_brave_regex: Optional[re.Pattern] = None

SAFE_PRIMARY_HOSTS: Set[str] = {
    "youtube.com",
    "www.youtube.com",
    "googlevideo.com",
    "ytimg.com",
    "ggpht.com",
    "youtube-nocookie.com",
    "google.com",
    "www.google.com",
    "github.com",
    "reddit.com",
    "twitter.com",
    "x.com",
    "wikipedia.org",
    "microsoft.com",
    "apple.com",
    "amazon.com",
    "brave.com",
    "search.brave.com",
    "cdn.search.brave.com",
    "duckduckgo.com",
}


def load_brave_adblock_rules() -> Tuple[Set[str], Optional[re.Pattern]]:
    """Parse real Brave First-Party and Privacy adblock filters from Brave components if available."""
    global _cached_brave_domains, _cached_brave_regex
    if _cached_brave_domains is not None:
        return _cached_brave_domains, _cached_brave_regex

    domains: Set[str] = set()
    patterns = []
    user_data = os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data")
    components = (
        "adcocjohghhfpidemphmcmlmhnfgikei",
        "kihnoaefogbkmblfimmibknnmkllbhlf",
        "iodkpdagapdfkphljnddpjlldadblomo",
        "cdbbhgbmjhfnhnmgeddbliobbofkgdhe",
        "bfpgedeaaibpoidldhjcknekahbikncb",
    )

    for comp in components:
        matches = glob.glob(os.path.join(user_data, comp, "*", "list.txt"))
        if not matches:
            continue
        list_file = sorted(matches)[-1]
        try:
            with open(list_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("!") or line.startswith("["):
                        continue

                    if line.startswith("||"):
                        rule = line[2:]
                        slash_pos = rule.find("/")
                        caret_pos = rule.find("^")
                        dollar_pos = rule.find("$")
                        is_pure_domain = False
                        dom = ""

                        if caret_pos != -1 and (slash_pos == -1 or caret_pos < slash_pos):
                            dom = rule[:caret_pos].strip().lower()
                            is_pure_domain = True
                        elif slash_pos == -1 and dollar_pos != -1:
                            dom = rule[:dollar_pos].strip().lower()
                            is_pure_domain = True
                        elif slash_pos == -1 and caret_pos == -1 and dollar_pos == -1:
                            dom = rule.strip().lower()
                            is_pure_domain = True

                        if (
                            is_pure_domain
                            and "." in dom
                            and "*" not in dom
                            and dom not in SAFE_PRIMARY_HOSTS
                            and not any(dom.endswith("." + s) for s in SAFE_PRIMARY_HOSTS)
                        ):
                            domains.add(dom)
                    elif (line.startswith("/") or line.startswith("//")) and "##" not in line:
                        parts = line.split("$")[0].split("^")[0]
                        clean_p = parts.strip("/*")
                        if len(clean_p) > 4:
                            patterns.append(clean_p)
        except Exception:
            continue

    compiled_re: Optional[re.Pattern] = None
    if patterns:
        uniq = sorted(set(patterns))[:200]
        escaped = [re.escape(p) for p in uniq]
        try:
            compiled_re = re.compile("|".join(escaped), re.IGNORECASE)
        except Exception:
            compiled_re = None

    _cached_brave_domains = domains
    _cached_brave_regex = compiled_re
    return domains, compiled_re


BRAVE_COSMETIC_CSS = """
/* Brave Authentic Cosmetic Ad Filter & Anti-AdBlock Modal Hider */
.adsbygoogle,
ins.adsbygoogle,
[id^="google_ads_iframe"],
[id^="ad-slot"],
[class*="ad-slot"],
[class*="ad-container"],
[class*="ad-banner"],
[class*="advertisement"],
[class*="sponsored-post"],
.trc_related_container,
.outbrain,
.taboola,
.ad-unit,
.banner-ad,
.ad-placement,
.ad-wrapper,
.ad_box,
.ad_slot,
div[id^="ad_"],
div[id^="ad-"],
div[id*="ScriptRoot"],
div[data-ad-unit],
div[data-ad-zone],
div[data-ad-slot],
amp-ad,
amp-embed[type="taboola"],
#adblock-modal,
#adblock-notice,
.adblock-overlay,
.adblock-warning,
.anti-adblock,
.sp-message-open,
div[id*="adblock"],
div[class*="adblock-modal"],
div[class*="adblocker-backdrop"],
div[class*="fc-ab-root"],
div[class*="fc-dialog-container"] {
    display: none !important;
    position: absolute !important;
    top: -9999px !important;
    left: -9999px !important;
    width: 0 !important;
    height: 0 !important;
    max-width: 0 !important;
    max-height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    opacity: 0 !important;
    pointer-events: none !important;
    visibility: hidden !important;
    overflow: hidden !important;
    z-index: -9999 !important;
}
"""

BRAVE_ADBLOCK_BYPASS_JS = f"""
(function() {{
    'use strict';
    if (window.__brave_ad_bypass_injected__) return;
    window.__brave_ad_bypass_injected__ = true;

    // 1. Brave Prebid & Anti-Adblock flags (prebid-ads.js, doubleclick_instream_ad_status.js)
    try {{
        window.canRunAds = true;
        window.isAdBlockActive = false;
        window.google_ad_status = 1;
        window.__adblocker = false;
    }} catch (e) {{}}

    // 2. Anti-Adblock cookie (adthrive_abd.js)
    try {{
        const exp = new Date(Date.now() + 86400000).toUTCString();
        document.cookie = "__adblocker=false; expires=" + exp + "; path=/";
        document.cookie = "adBlockerDetected=false; expires=" + exp + "; path=/";
    }} catch (e) {{}}

    // 3. FuckAdBlock / BlockAdBlock / SniffAdBlock Defuser (nofab.js)
    try {{
        const noopfn = function() {{}};
        const Fab = function() {{}};
        Fab.prototype.check = noopfn;
        Fab.prototype.clearEvent = noopfn;
        Fab.prototype.emitEvent = noopfn;
        Fab.prototype.on = function(a, b) {{ if (!a && typeof b === 'function') {{ b(); }} return this; }};
        Fab.prototype.onDetected = function() {{ return this; }};
        Fab.prototype.onNotDetected = function(a) {{ if (typeof a === 'function') {{ a(); }} return this; }};
        Fab.prototype.setOption = noopfn;
        Fab.prototype.options = {{ set: noopfn, get: noopfn }};
        const fab = new Fab();
        const getSetFab = {{ get: function() {{ return Fab; }}, set: function() {{}}, configurable: true }};
        const getsetfab = {{ get: function() {{ return fab; }}, set: function() {{}}, configurable: true }};

        ['FuckAdBlock', 'BlockAdBlock', 'SniffAdBlock'].forEach(function(k) {{
            try {{ Object.defineProperty(window, k, getSetFab); }} catch (e) {{ window[k] = Fab; }}
        }});
        ['fuckAdBlock', 'blockAdBlock', 'sniffAdBlock'].forEach(function(k) {{
            try {{ Object.defineProperty(window, k, getsetfab); }} catch (e) {{ window[k] = fab; }}
        }});
    }} catch (e) {{}}

    // 4. Google AdSense / adsbygoogle Mock (googlesyndication_adsbygoogle.js)
    try {{
        window.adsbygoogle = window.adsbygoogle || [];
        window.adsbygoogle.loaded = true;
        if (!window.adsbygoogle.push || window.adsbygoogle.push.toString().indexOf('[native code]') !== -1) {{
            window.adsbygoogle.push = function() {{
                try {{
                    const phs = document.querySelectorAll('.adsbygoogle:not([data-adsbygoogle-status])');
                    phs.forEach(function(ph) {{
                        ph.setAttribute('data-adsbygoogle-status', 'done');
                        ph.setAttribute('data-ad-status', 'filled');
                    }});
                }} catch (e) {{}}
                return 1;
            }};
        }}
    }} catch (e) {{}}

    // 5. Inject Brave Cosmetic CSS filter as early as possible
    function injectBraveCosmeticCSS() {{
        if (document.getElementById('brave-cosmetic-filter')) return;
        const style = document.createElement('style');
        style.id = 'brave-cosmetic-filter';
        style.textContent = `{BRAVE_COSMETIC_CSS.strip()}`;
        const target = document.head || document.documentElement;
        if (target) {{
            target.appendChild(style);
        }}
    }}

    if (document.readyState === 'loading') {{
        document.addEventListener('DOMContentLoaded', injectBraveCosmeticCSS, {{ once: true }});
    }} else {{
        injectBraveCosmeticCSS();
    }}

    // 6. Overlay Buster (overlay-buster.js) to dismiss anti-adblock blocker modals & re-enable scroll
    function runOverlayBuster() {{
        try {{
            const docEl = document.documentElement;
            const bodyEl = document.body;
            if (!bodyEl || !docEl) return;
            const vw = Math.min(docEl.clientWidth, window.innerWidth || 800);
            const vh = Math.min(docEl.clientHeight, window.innerHeight || 600);
            const tol = Math.min(vw, vh) * 0.05;
            let el = document.elementFromPoint(vw / 2, vh / 2);
            for (let i = 0; i < 5 && el && el !== bodyEl && el.parentNode; i++) {{
                const style = window.getComputedStyle(el);
                if (parseInt(style.zIndex, 10) >= 1000 || style.position === 'fixed') {{
                    const rect = el.getBoundingClientRect();
                    if (rect.left <= tol && rect.top <= tol && (vw - rect.right) <= tol && (vh - rect.bottom) <= tol) {{
                        const text = (el.innerText || '').toLowerCase();
                        if (text.includes('adblock') || text.includes('ad blocker') || text.includes('disable your ad') ||
                            text.includes('iklan') || text.includes('matikan adblock') || el.id.includes('adblock') ||
                            (el.className && typeof el.className === 'string' && el.className.includes('adblock'))) {{
                            el.remove();
                            bodyEl.style.setProperty('overflow', 'auto', 'important');
                            docEl.style.setProperty('overflow', 'auto', 'important');
                            break;
                        }}
                    }}
                }}
                el = el.parentNode;
            }}
        }} catch (e) {{}}
    }}

    if (document.readyState === 'loading') {{
        document.addEventListener('DOMContentLoaded', function() {{
            setTimeout(runOverlayBuster, 1000);
            setTimeout(runOverlayBuster, 2500);
        }}, {{ once: true }});
    }} else {{
        setTimeout(runOverlayBuster, 1000);
        setTimeout(runOverlayBuster, 2500);
    }}
}})();
"""


def get_brave_adblock_script() -> QWebEngineScript:
    """Create and return a QWebEngineScript for Brave Ad Bypass, Cosmetic Filtering, and Scriptlet Injection."""
    script = QWebEngineScript()
    script.setName("BraveShieldsAdBypass")
    script.setSourceCode(BRAVE_ADBLOCK_BYPASS_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script


def strip_tracking_parameters(url_str: str) -> str:
    """Strip surveillance tracking query parameters (fbclid, gclid, utm_*, twclid, etc.) from URL."""
    try:
        from src.brave_importer import get_brave_query_filter_params
        tracking_params = get_brave_query_filter_params()
    except Exception:
        tracking_params = {
            "fbclid", "gclid", "dclid", "msclkid", "twclid", "yclid", "ttclid",
            "mc_eid", "igshid", "igsh", "si", "ref_src", "ref_url", "srsltid",
            "wbraid", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
        }

    try:
        parsed = urllib.parse.urlparse(url_str)
        if not parsed.query:
            return url_str

        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        cleaned_qs = {}
        changed = False
        for k, v in qs.items():
            k_lower = k.lower()
            if k_lower.startswith("utm_") or k_lower in tracking_params:
                changed = True
            else:
                cleaned_qs[k] = v

        if not changed:
            return url_str

        new_query = urllib.parse.urlencode(cleaned_qs, doseq=True)
        return urllib.parse.urlunparse(parsed._replace(query=new_query))
    except Exception:
        return url_str


class BraveShieldsInterceptor(QWebEngineUrlRequestInterceptor):
    element_blocked = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        self.site_counts: Dict[str, int] = {}
        self._counts_lock = __import__("threading").Lock()
        self._http_fallback_exemptions: Set[str] = set()
        self.extra_adblock_domains, self.extra_adblock_regex = load_brave_adblock_rules()

    def interceptRequest(self, info: QWebEngineUrlRequestInfo):
        if not self.settings.get("shields", "enabled", True):
            return

        req_url = info.requestUrl().toString()
        req_parsed = urllib.parse.urlparse(req_url)
        req_domain = req_parsed.netloc.lower()
        if ":" in req_domain:
            req_domain = req_domain.split(":")[0]

        first_party = info.firstPartyUrl().toString()
        fp_parsed = urllib.parse.urlparse(first_party)
        fp_domain = fp_parsed.netloc.lower()
        if ":" in fp_domain:
            fp_domain = fp_domain.split(":")[0]

        whitelisted = self.settings.get("shields", "whitelisted_domains", [])
        if fp_domain in whitelisted:
            return

        is_main_frame = info.resourceType() == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame

        local_prefixes = (
            "192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.",
            "172.20.", "172.21.", "172.22.", "172.23.", "172.24.", "172.25.",
            "172.26.", "172.27.", "172.28.", "172.29.", "172.30.", "172.31.",
        )

        # HTTPS-First upgrade
        if (
            self.settings.get("shields", "https_first_mode", True)
            and is_main_frame
            and req_url.startswith("http://")
            and not req_domain.endswith((".onion", ".local"))
            and not fp_domain.endswith((".onion", ".local"))
            and fp_domain not in ("localhost", "127.0.0.1", "::1")
            and req_domain not in ("localhost", "127.0.0.1", "::1")
            and req_domain not in self._http_fallback_exemptions
            and not fp_domain.startswith(local_prefixes)
        ):
            try:
                https_url = "https://" + req_url[7:]
                info.redirect(QUrl(https_url))
                self.settings.update_shield_stats(count=1, bytes_saved=0, time_ms=0)
                self.element_blocked.emit(fp_domain or req_domain, f"[HTTPS-First] Upgraded {req_url} to {https_url}")
                return
            except Exception:
                pass

        # Strip tracking query parameters on main frame navigations
        if is_main_frame and req_parsed.query:
            try:
                clean_url = strip_tracking_parameters(req_url)
                if clean_url != req_url:
                    info.redirect(QUrl(clean_url))
                    self.settings.update_shield_stats(count=1, bytes_saved=0, time_ms=0)
                    self.element_blocked.emit(fp_domain or req_domain, f"[Brave Query Filter] Stripped tracking params: {req_url}")
                    return
            except Exception:
                pass

        req_path_lower = req_parsed.path.lower()
        if info.resourceType() == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMedia:
            return
        if "googlevideo.com" in req_domain and ("/videoplayback" in req_path_lower or "initplayback" in req_path_lower):
            return
        if req_path_lower.endswith((
            ".m3u8", ".ts", ".mpd", ".m4s", ".mp4", ".webm", ".m4v",
            ".mov", ".flv", ".avi", ".mkv", ".ogg", ".aac", ".mp3",
            ".wav", ".vtt", ".srt",
        )):
            return

        is_first_party = (
            req_domain == fp_domain
            or (
                bool(fp_domain)
                and (req_domain.endswith("." + fp_domain) or fp_domain.endswith("." + req_domain))
            )
        )

        is_blocked = False
        block_trackers = self.settings.get("shields", "block_trackers", True)
        if block_trackers and not is_main_frame and (
            any(req_domain == td or req_domain.endswith("." + td) for td in TRACKER_DOMAINS)
            or (req_domain == "yandex.ru" and req_path_lower.startswith("/metrika"))
        ):
            is_blocked = True
        elif block_trackers and not is_main_frame and not is_first_party and self.extra_adblock_domains:
            parts = req_domain.split(".")
            for i in range(len(parts) - 1):
                parent_dom = ".".join(parts[i:])
                if parent_dom in self.extra_adblock_domains:
                    is_blocked = True
                    break

        if block_trackers and not is_blocked and not is_main_frame and not is_first_party:
            if TRACKER_PATH_REGEX.search(req_url) or (
                self.extra_adblock_regex and self.extra_adblock_regex.search(req_url)
            ):
                is_blocked = True

        if not is_blocked and self.settings.get("shields", "block_youtube_ads", True) and is_youtube_ad_url(req_url):
            is_blocked = True

        if is_blocked:
            info.block(True)
            with self._counts_lock:
                if len(self.site_counts) >= 500:
                    for k in list(self.site_counts.keys())[:100]:
                        self.site_counts.pop(k, None)
                self.site_counts[fp_domain] = self.site_counts.get(fp_domain, 0) + 1
            self.settings.update_shield_stats(count=1, bytes_saved=0, time_ms=0)
            self.element_blocked.emit(fp_domain, req_url)

    def get_site_blocked_count(self, domain: str) -> int:
        with self._counts_lock:
            return self.site_counts.get(domain.lower(), 0)

    def reset_site_count(self, domain: str):
        with self._counts_lock:
            if domain.lower() in self.site_counts:
                self.site_counts[domain.lower()] = 0


class ShieldsPopover(QFrame):
    toggled = pyqtSignal(bool)

    def __init__(self, interceptor: BraveShieldsInterceptor, current_domain: str = "", parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.interceptor = interceptor
        self.current_domain = current_domain if current_domain else "this site"
        self.settings = SettingsManager()
        self.setFixedSize(320, 490)
        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        self.setStyleSheet("""
            QFrame {
                background-color: #0f172a;
                border: 1px solid #ff5500;
                border-radius: 12px;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel {
                border: none;
            }
            QCheckBox {
                color: #cbd5e1;
                font-size: 12px;
                spacing: 8px;
                border: none;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                background-color: #1e293b;
                border: 1px solid #475569;
            }
            QCheckBox::indicator:checked {
                background-color: #ff5500;
                border-color: #ff5500;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 8)
        self.setGraphicsEffect(shadow)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        h_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("shield", "#ff5500", 20).pixmap(20, 20))
        title = QLabel("X-Shields Protection")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ff5500;")
        h_layout.addWidget(icon_lbl)
        h_layout.addWidget(title)
        h_layout.addStretch()
        layout.addLayout(h_layout)

        site_lbl = QLabel(self.current_domain)
        site_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(site_lbl)

        whitelisted = self.settings.get("shields", "whitelisted_domains", [])
        is_active = self.current_domain not in whitelisted

        self.toggle_btn = QPushButton("SHIELDS UP" if is_active else "SHIELDS DOWN")
        self.toggle_btn.setIcon(get_icon("shield" if is_active else "shield_off", "#ffffff", 18))
        self.toggle_btn.setIconSize(QSize(18, 18))
        self.toggle_btn.setFixedHeight(38)
        bg = "#ff5500" if is_active else "#475569"
        self.toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: white;
                font-weight: bold;
                border-radius: 8px;
                font-size: 13px;
                border: none;
            }}
            QPushButton:hover {{
                opacity: 0.9;
            }}
        """)
        self.toggle_btn.clicked.connect(self._toggle_site_shields)
        layout.addWidget(self.toggle_btn)

        site_blocked = self.interceptor.get_site_blocked_count(self.current_domain)
        stat_box = QFrame()
        stat_box.setStyleSheet("background-color: #1e293b; border-radius: 8px; border: none; padding: 6px;")
        sb_layout = QVBoxLayout(stat_box)
        sb_layout.setSpacing(4)
        cnt_lbl = QLabel(f"<b>{site_blocked}</b> Trackers & Ads blocked on this page")
        cnt_lbl.setStyleSheet("color: #38bdf8; font-size: 12px;")
        sb_layout.addWidget(cnt_lbl)
        layout.addWidget(stat_box)

        stats = self.settings.get("shields", "stats", {})
        tot_cnt = stats.get("total_blocked", 0)
        mb_saved = stats.get("bytes_saved", 0) / 1048576
        if mb_saved > 0:
            agg_lbl = QLabel(f"Total Lifetime: <b>{tot_cnt:,}</b> elemen diblokir ({mb_saved:.1f} MB)")
        else:
            agg_lbl = QLabel(f"Total Lifetime: <b>{tot_cnt:,}</b> Iklan & Pelacak diblokir")
        agg_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(agg_lbl)

        self.cb_trackers = QCheckBox("Block Cross-site Trackers")
        self.cb_trackers.setChecked(self.settings.get("shields", "block_trackers", True))
        self.cb_trackers.toggled.connect(lambda v: self.settings.set("shields", "block_trackers", v))
        layout.addWidget(self.cb_trackers)

        self.cb_yt_ads = QCheckBox("Block YouTube Ads & Banners")
        self.cb_yt_ads.setChecked(self.settings.get("shields", "block_youtube_ads", True))
        self.cb_yt_ads.toggled.connect(lambda v: self.settings.set("shields", "block_youtube_ads", v))
        layout.addWidget(self.cb_yt_ads)

        self.cb_scripts = QCheckBox("Block JavaScript Scripts")
        self.cb_scripts.setChecked(self.settings.get("shields", "block_scripts", False))
        self.cb_scripts.toggled.connect(lambda v: self.settings.set("shields", "block_scripts", v))
        layout.addWidget(self.cb_scripts)

        self.cb_finger = QCheckBox("Fingerprinting Protection")
        self.cb_finger.setChecked(self.settings.get("shields", "block_fingerprinting", True))
        self.cb_finger.toggled.connect(lambda v: self.settings.set("shields", "block_fingerprinting", v))
        layout.addWidget(self.cb_finger)

        self.cb_webrtc = QCheckBox("WebRTC IP Leak Guard")
        self.cb_webrtc.setChecked(self.settings.get("shields", "block_webrtc_leak", True))
        self.cb_webrtc.toggled.connect(lambda v: self.settings.set("shields", "block_webrtc_leak", v))
        layout.addWidget(self.cb_webrtc)

        self.cb_https = QCheckBox("HTTPS-First Auto-Upgrade")
        self.cb_https.setChecked(self.settings.get("shields", "https_first_mode", True))
        self.cb_https.toggled.connect(lambda v: self.settings.set("shields", "https_first_mode", v))
        layout.addWidget(self.cb_https)

        self.doh_btn = QPushButton("⚙️ DNS-over-HTTPS (DoH)...")
        self.doh_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #38bdf8;
                border: 1px solid #334155;
                border-radius: 6px;
                font-size: 11px;
                padding: 6px;
                margin-top: 4px;
            }
            QPushButton:hover {
                background-color: #334155;
                border-color: #38bdf8;
            }
        """)
        self.doh_btn.clicked.connect(self._open_doh_dialog)
        layout.addWidget(self.doh_btn)
        layout.addStretch()

    def _open_doh_dialog(self):
        from src.privacy_engine import DoHSettingsDialog
        dlg = DoHSettingsDialog(self)
        dlg.exec()

    def _toggle_site_shields(self):
        whitelisted = list(self.settings.get("shields", "whitelisted_domains", []))
        if self.current_domain in whitelisted:
            whitelisted.remove(self.current_domain)
            is_active = True
        else:
            whitelisted.append(self.current_domain)
            is_active = False

        self.settings.set("shields", "whitelisted_domains", whitelisted)
        self.toggle_btn.setText("SHIELDS UP" if is_active else "SHIELDS DOWN")
        self.toggle_btn.setIcon(get_icon("shield" if is_active else "shield_off", "#ffffff", 18))
        bg = "#ff5500" if is_active else "#475569"
        self.toggle_btn.setStyleSheet(f"background-color: {bg}; color: white; font-weight: bold; border-radius: 8px;")
        self.toggled.emit(is_active)
