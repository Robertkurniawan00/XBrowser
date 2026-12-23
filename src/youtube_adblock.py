"""
XBrowser High-Performance YouTube AdBlock & YouTube Premium Engine
Provides:
1. Zero-delay network-level YouTube ad request blocker (URLs for pagead, stats/ads, midroll, ad_break, doubleclick).
2. Clean JSON & fetch response sanitization (removes adPlacements, playerAds, adSlots, adBreakHeartbeatParams).
3. Millisecond-precision video ad skipper with auto-mute, auto-click, and zero-latency restoration.
4. Comprehensive CSS hiding for banners, overlays, promos, premium mealbars, and anti-adblock enforcement dialogs.
5. High quality 1080p stream preference via YouTube experiment flags and player quality ranges.
6. True YouTube Premium Background Play (spoofs Page Visibility API so audio/video plays uninterrupted when tab is hidden or minimized).
7. Continuous Background Listening: Auto-confirms "Video paused. Continue watching?" idle prompts.
8. Return YouTube Dislike (RYD) API integration restoring real dislike counters.
9. SponsorBlock integration auto-skipping baked sponsor segments, intros, and self-promos.
10. Integrated Picture-in-Picture (PiP) and native XBrowser Download (MP4 1080p / MP3) action buttons.
11. Extended playback speed controls (up to 4.0x) with real-time HUD notification.
"""

import re
from PyQt6.QtWebEngineCore import QWebEngineScript

YOUTUBE_AD_URL_REGEX = re.compile(
    r"(?:googleads\.g\.doubleclick\.net|pagead2\.googlesyndication\.com|static\.doubleclick\.net|adservice\.google\.com|youtube\.com/(?:pagead|api/stats/ads|youtubei/v1/player/ad_break|get_midroll_info))",
    re.IGNORECASE,
)

YOUTUBE_AD_CSS = """
/* XBrowser YouTube High-Performance AdBlock & Premium UI Stylesheet */
/* 1. Hide ad banners, sponsored sections, promo shelves, surveys, and anti-adblock modals */
ytd-ad-slot-renderer,
ytd-in-feed-ad-layout-renderer,
ytd-banner-promo-renderer,
ytd-promoted-sparkles-web-renderer,
ytd-promoted-video-renderer,
ytd-display-ad-renderer,
ytd-statement-banner-renderer,
ytd-rich-item-renderer:has(ytd-ad-slot-renderer),
ytd-reel-video-renderer:has(ytd-ad-slot-renderer),
ytd-search-pyv-renderer,
ytd-companion-slot-renderer,
ytd-action-companion-ad-renderer,
#masthead-ad,
#player-ads,
#panels:has(#panel-container:empty),
tp-yt-paper-dialog:has(#feedback),
ytd-enforcement-message-view-model,
ytd-popup-container:has(ytd-enforcement-message-view-model),
tp-yt-iron-overlay-backdrop:has(+ tp-yt-paper-dialog:has(#feedback)),
ytd-engagement-panel-section-list-renderer[target-id="engagement-panel-ads"],
ytd-merch-shelf-renderer,
.ytp-ad-action-interstitial,
.ytp-ad-image-overlay,
.ytp-ad-survey,
.ytp-ad-feedback-dialog-container,
.ytp-ad-preview-container,
.ytp-ad-preview-slot,
.ytp-ad-message-container,
.ytp-ad-text,
.ytp-ad-button-icon,
.ytp-ad-player-overlay-skip-or-preview,
.ytp-ad-hover-text-button,
/* Hide YouTube Premium upsell nagging banners & mealbars */
ytd-mealbar-promo-renderer,
ytd-popup-container:has(ytd-mealbar-promo-renderer),
ytd-banner-promo-renderer-background,
ytd-primetime-promo-renderer,
tp-yt-paper-dialog:has(.ytd-mealbar-promo-renderer),
ytd-compact-promoted-video-renderer,
.ytp-premium-upsell,
#offer-module,
ytd-statement-banner-renderer:has(a[href*="/premium"]) {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    min-height: 0 !important;
    width: 0 !important;
    max-height: 0 !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* 2. Ensure video is always visible with zero black screen / opacity flicker */
.html5-video-player video {
    opacity: 1 !important;
}

/* 3. Keep .ytp-ad-module and .ytp-ad-player-overlay active for skip button interaction */
.ytp-ad-module,
.ytp-ad-player-overlay {
    pointer-events: auto !important;
}

/* 4. Ensure skip button is 100% accessible, visible, and clickable without interference */
.ytp-ad-skip-button-container,
.ytp-ad-skip-button-slot,
.ytp-ad-skip-button,
.ytp-skip-ad-button,
.ytp-ad-skip-button-modern,
button.ytp-ad-skip-button-modern {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
    cursor: pointer !important;
    z-index: 2147483647 !important;
}

/* 5. Disable YouTube ambient cinematic lighting canvas to prevent dark artifacts & lag */
#cinematic,
#cinematic-container,
.ytp-ambient-canvas,
canvas.ytp-ambient-canvas {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    height: 0 !important;
    width: 0 !important;
}

/* 6. Ensure high-contrast readable watch metadata & description */
ytd-watch-metadata {
    background: transparent !important;
}
ytd-watch-metadata #description {
    border-radius: 12px !important;
}
html[dark] ytd-watch-metadata #description,
[dark] ytd-watch-metadata #description {
    background-color: #272727 !important;
    color: #f1f1f1 !important;
}
html:not([dark]) ytd-watch-metadata #description {
    background-color: rgba(0, 0, 0, 0.05) !important;
    color: #0f0f0f !important;
}

/* 7. Dislike badge styling */
.xb-dislike-badge {
    color: inherit;
    font-size: 13px;
    font-weight: 500;
    margin-left: 6px;
    vertical-align: middle;
}
"""

YOUTUBE_ADBLOCK_JS = (
    """
(function() {
    'use strict';
    if (!window.location.hostname.includes('youtube.com')) return;
    if (window.__xbrowser_yt_enhanced__) return;
    window.__xbrowser_yt_enhanced__ = true;

    // =========================================================================
    // 1. YouTube Premium Background Play (No Pause on Tab Switch / Minimize)
    // =========================================================================
    try {
        Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
        Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
        Object.defineProperty(document, 'webkitVisibilityState', { get: () => 'visible', configurable: true });
        document.hasFocus = () => true;

        const origDocAddEventListener = document.addEventListener;
        document.addEventListener = function(type, listener, options) {
            if (type === 'visibilitychange' || type === 'webkitvisibilitychange') {
                return;
            }
            return origDocAddEventListener.call(this, type, listener, options);
        };

        const origWinAddEventListener = window.addEventListener;
        window.addEventListener = function(type, listener, options) {
            if (type === 'blur' || type === 'focusout') {
                return;
            }
            return origWinAddEventListener.call(this, type, listener, options);
        };

        Object.defineProperty(document, 'onvisibilitychange', { get: () => null, set: () => {}, configurable: true });
        Object.defineProperty(window, 'onblur', { get: () => null, set: () => {}, configurable: true });
    } catch(e) {}

    // =========================================================================
    // 2. YouTube 1080p Premium High-Bitrate Feature Flags
    // =========================================================================
    const PREMIUM_BITRATE_FLAGS = {
        html5_enable_high_bitrate_1080p: true,
        html5_high_bitrate_1080p_for_all: true,
        web_enable_high_bitrate_1080p: true,
        web_player_enable_high_bitrate_1080p: true,
        html5_prefer_vp9: true,
        html5_default_hd_playback: true
    };

    function injectExperimentFlags(flags) {
        if (!flags || typeof flags !== 'object') return;
        Object.assign(flags, PREMIUM_BITRATE_FLAGS);
    }

    if (window.ytcfg) {
        if (window.ytcfg.get) {
            const origGet = window.ytcfg.get;
            window.ytcfg.get = function(key) {
                if (key === 'EXPERIMENT_FLAGS') {
                    const exp = origGet.apply(this, arguments) || {};
                    injectExperimentFlags(exp);
                    return exp;
                }
                return origGet.apply(this, arguments);
            };
        }
        if (window.ytcfg.data_ && window.ytcfg.data_.EXPERIMENT_FLAGS) {
            injectExperimentFlags(window.ytcfg.data_.EXPERIMENT_FLAGS);
        }
    } else {
        let _ytcfg = window.ytcfg;
        Object.defineProperty(window, 'ytcfg', {
            get: () => _ytcfg,
            set: (val) => {
                _ytcfg = val;
                if (_ytcfg && _ytcfg.set) {
                    const origSet = _ytcfg.set;
                    _ytcfg.set = function(...args) {
                        if (args[0] && typeof args[0] === 'object' && args[0].EXPERIMENT_FLAGS) {
                            injectExperimentFlags(args[0].EXPERIMENT_FLAGS);
                        }
                        return origSet.apply(this, args);
                    };
                }
            },
            configurable: true
        });
    }

    // =========================================================================
    // 3. High-Performance AdBlock Stylesheet Injection
    // =========================================================================
    const cssContent = `"""
    + YOUTUBE_AD_CSS.replace("`", "\\`")
    + """`;

    function injectAdblockStyle() {
        if (document.getElementById('xbrowser-yt-adblock-css')) return;
        const style = document.createElement('style');
        style.id = 'xbrowser-yt-adblock-css';
        style.textContent = cssContent;
        const target = document.head || document.documentElement;
        if (target) {
            target.appendChild(style);
        }
    }
    injectAdblockStyle();
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', injectAdblockStyle);
    }

    // =========================================================================
    // 4. Data Sanitization (Strip Ad Placements from Initial Payloads)
    // =========================================================================
    function sanitizeData(obj) {
        if (!obj || typeof obj !== 'object') return obj;
        try {
            if (obj.adPlacements) delete obj.adPlacements;
            if (obj.playerAds) delete obj.playerAds;
            if (obj.adSlots) delete obj.adSlots;
            if (obj.adBreakHeartbeatParams) delete obj.adBreakHeartbeatParams;
        } catch(e) {}
        return obj;
    }

    let _ytInitialPlayerResponse = window.ytInitialPlayerResponse;
    try {
        Object.defineProperty(window, 'ytInitialPlayerResponse', {
            get: () => _ytInitialPlayerResponse,
            set: (val) => { _ytInitialPlayerResponse = sanitizeData(val); },
            configurable: true
        });
    } catch(e) {}

    const origJSONParse = JSON.parse;
    JSON.parse = function(...args) {
        const res = origJSONParse.apply(this, args);
        if (res && typeof res === 'object') {
            if (res.adPlacements || res.playerAds || res.adSlots) {
                sanitizeData(res);
            }
        }
        return res;
    };

    // =========================================================================
    // 5. Hook Fetch & XMLHttpRequest to Neutralize Ad Endpoints
    // =========================================================================
    if (window.fetch) {
        const origFetch = window.fetch;
        window.fetch = async function(resource, init) {
            const url = (typeof resource === 'string') ? resource : (resource && resource.url) || '';
            if (typeof url === 'string') {
                if (url.includes('/pagead/') || url.includes('/api/stats/ads') || 
                    url.includes('/get_midroll_info') || url.includes('googleads') || 
                    url.includes('/youtubei/v1/player/ad_break')) {
                    return new Response(JSON.stringify({}), { status: 200, headers: { 'Content-Type': 'application/json' } });
                }
            }
            return origFetch.apply(this, arguments);
        };
    }

    if (window.XMLHttpRequest) {
        const origOpen = XMLHttpRequest.prototype.open;
        XMLHttpRequest.prototype.open = function(method, url, ...rest) {
            if (typeof url === 'string') {
                if (url.includes('/pagead/') || url.includes('/api/stats/ads') || 
                    url.includes('/get_midroll_info') || url.includes('googleads') || 
                    url.includes('/youtubei/v1/player/ad_break')) {
                    url = 'data:application/json,{}';
                }
            }
            return origOpen.call(this, method, url, ...rest);
        };
    }

    // =========================================================================
    // 6. Zero-Latency Native Video Ad Skipper & Instant Playback Restorer
    // =========================================================================
    let isAdActive = false;
    let savedVolume = 1.0;
    let savedMuted = false;
    let lastQualityVideoId = '';

    function checkIsAd(player) {
        if (!player) return false;
        return player.classList.contains('ad-showing') ||
               player.classList.contains('ad-interrupting');
    }

    function triggerSkipButtons(player) {
        const selectors = [
            'button.ytp-ad-skip-button-modern',
            'button.ytp-skip-ad-button',
            '.ytp-ad-skip-button-modern',
            '.ytp-ad-skip-button',
            '.ytp-skip-ad-button',
            '.ytp-ad-skip-button-slot > button'
        ];
        const root = player || document;
        for (let i = 0; i < selectors.length; i++) {
            const btns = root.querySelectorAll(selectors[i]);
            for (let j = 0; j < btns.length; j++) {
                const btn = btns[j];
                if (!btn) continue;
                if (btn.tagName === 'A' || btn.closest('a') || btn.hasAttribute('href')) continue;
                const txt = (btn.innerText || btn.textContent || '').toLowerCase();
                const aria = (btn.getAttribute('aria-label') || '').toLowerCase();
                if (
                    txt.includes('premium') || txt.includes('subscribe') || txt.includes('langganan') ||
                    txt.includes('coba') || txt.includes('try') || txt.includes('dapatkan') ||
                    aria.includes('premium') || aria.includes('subscribe')
                ) continue;
                try { btn.click(); } catch(e) {}
            }
        }
    }

    function quickSkip(player, video) {
        if (!player || !video) return;

        if (!isAdActive) {
            isAdActive = true;
            savedVolume = (video.volume !== undefined) ? video.volume : 1.0;
            savedMuted = !!video.muted;
        }

        video.muted = true;

        if (typeof player.skipAd === 'function') {
            try { player.skipAd(); } catch(e) {}
        }

        if (Number.isFinite(video.duration) && video.duration > 0 && checkIsAd(player)) {
            video.currentTime = video.duration;
        }

        triggerSkipButtons(player);
    }

    function restoreNormalPlayback(player, video) {
        if (!isAdActive) return;
        isAdActive = false;

        if (video) {
            video.playbackRate = 1.0;
            if (!savedMuted) {
                video.muted = false;
                video.volume = savedVolume;
            }
            if (video.paused && !video.ended) {
                video.play().catch(() => {});
            }
        }
    }

    // =========================================================================
    // 7. Auto-Confirm "Video paused. Continue watching?" Dialogs
    // =========================================================================
    function autoConfirmIdlePrompt() {
        const confirmBtn = document.querySelector(
            'yt-confirm-dialog-renderer #confirm-button button, ' +
            'tp-yt-paper-dialog #confirm-button button, ' +
            '#confirm-button button, ' +
            'ytd-popup-container yt-button-renderer#confirm-button, ' +
            'yt-button-renderer#confirm-button button'
        );
        if (confirmBtn) {
            try {
                confirmBtn.click();
                const video = document.querySelector('video');
                if (video && video.paused) {
                    video.play().catch(() => {});
                }
            } catch(e) {}
        }
    }

    // =========================================================================
    // 8. Return YouTube Dislike (RYD) API Integration
    // =========================================================================
    let lastDislikeVideoId = '';
    function formatDislikeCount(num) {
        if (!num || num < 0) return '0';
        if (num >= 1000000) return (num / 1000000).toFixed(1).replace('.0', '') + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1).replace('.0', '') + 'K';
        return num.toString();
    }

    async function fetchDislikeCount(videoId) {
        if (!videoId || videoId === lastDislikeVideoId) return;
        lastDislikeVideoId = videoId;
        try {
            const resp = await fetch('https://returnyoutubedislikeapi.com/votes?videoId=' + encodeURIComponent(videoId));
            if (!resp.ok) return;
            const data = await resp.json();
            if (data && typeof data.dislikes === 'number') {
                updateDislikeUI(data.dislikes);
            }
        } catch(e) {}
    }

    function updateDislikeUI(dislikes) {
        const dislikeBtn = document.querySelector(
            'dislike-button-view-model button, ' +
            '#dislike-button button, ' +
            'ytd-segmented-like-dislike-button-renderer dislike-button-view-model button, ' +
            'button[aria-label*="Dislike" i], button[aria-label*="tidak suka" i]'
        );
        if (!dislikeBtn) return;

        let badge = dislikeBtn.querySelector('.xb-dislike-badge');
        if (!badge) {
            badge = document.createElement('span');
            badge.className = 'xb-dislike-badge';
            dislikeBtn.appendChild(badge);
        }
        badge.textContent = formatDislikeCount(dislikes);
        dislikeBtn.setAttribute('title', `Dislikes: ${dislikes.toLocaleString()}`);
    }

    // =========================================================================
    // 9. SponsorBlock (Auto-Skip In-Video Sponsorships & Intros)
    // =========================================================================
    let currentSponsorSegments = [];
    let lastSponsorVideoId = '';

    async function fetchSponsorSegments(videoId) {
        if (!videoId || videoId === lastSponsorVideoId) return;
        lastSponsorVideoId = videoId;
        currentSponsorSegments = [];
        try {
            const categories = JSON.stringify(['sponsor', 'selfpromo', 'interaction', 'intro', 'outro']);
            const url = `https://sponsor.ajay.app/api/skipSegments?videoID=${encodeURIComponent(videoId)}&categories=${encodeURIComponent(categories)}`;
            const resp = await fetch(url);
            if (!resp.ok) return;
            const data = await resp.json();
            if (Array.isArray(data)) {
                currentSponsorSegments = data.filter(s => s && Array.isArray(s.segment) && s.segment.length === 2);
            }
        } catch(e) {}
    }

    function checkSponsorSkip(video) {
        if (!video || !currentSponsorSegments.length) return;
        const ct = video.currentTime;
        for (let i = 0; i < currentSponsorSegments.length; i++) {
            const seg = currentSponsorSegments[i];
            const start = seg.segment[0];
            const end = seg.segment[1];
            if (ct >= start && ct < (end - 0.4)) {
                video.currentTime = end;
                const catName = seg.category === 'sponsor' ? 'Sponsor' :
                                seg.category === 'selfpromo' ? 'Promosi Diri' :
                                seg.category === 'interaction' ? 'Pengingat' :
                                seg.category === 'intro' ? 'Intro' : 'Outro';
                showPremiumToast(`⏩ Dilewati: Segmen ${catName} (SponsorBlock)`);
                break;
            }
        }
    }

    // =========================================================================
    // 10. Native Picture-in-Picture (PiP) and Downloader Action Buttons
    // =========================================================================
    function injectPipButton() {
        const rightControls = document.querySelector('.ytp-right-controls');
        if (!rightControls || rightControls.querySelector('.xb-ytp-pip-btn')) return;

        const pipBtn = document.createElement('button');
        pipBtn.className = 'ytp-button xb-ytp-pip-btn';
        pipBtn.title = 'Picture-in-Picture (PiP Layar Mengambang)';
        pipBtn.style.cssText = 'width: 48px; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; vertical-align: top;';
        const svgNS = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(svgNS, 'svg');
        svg.setAttribute('width', '20');
        svg.setAttribute('height', '20');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '2');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.style.cssText = 'color: white; pointer-events: none;';
        const r1 = document.createElementNS(svgNS, 'rect');
        r1.setAttribute('x', '2'); r1.setAttribute('y', '3');
        r1.setAttribute('width', '20'); r1.setAttribute('height', '14');
        r1.setAttribute('rx', '2'); r1.setAttribute('ry', '2');
        const r2 = document.createElementNS(svgNS, 'rect');
        r2.setAttribute('x', '12'); r2.setAttribute('y', '9');
        r2.setAttribute('width', '8'); r2.setAttribute('height', '6');
        r2.setAttribute('rx', '1'); r2.setAttribute('ry', '1');
        r2.setAttribute('fill', 'currentColor');
        svg.appendChild(r1);
        svg.appendChild(r2);
        pipBtn.appendChild(svg);
        pipBtn.onclick = (e) => {
            e.stopPropagation();
            const video = document.querySelector('video');
            if (video) {
                if (document.pictureInPictureElement) {
                    document.exitPictureInPicture().catch(() => {});
                } else if (video.requestPictureInPicture) {
                    video.requestPictureInPicture().catch(() => {});
                }
            }
        };

        const fsBtn = rightControls.querySelector('.ytp-fullscreen-button');
        if (fsBtn && fsBtn.parentNode) {
            fsBtn.parentNode.insertBefore(pipBtn, fsBtn);
        } else {
            rightControls.appendChild(pipBtn);
        }
    }

    function injectDownloadButton() {
        if (!window.location.pathname.startsWith('/watch')) return;
        const targetContainer = document.querySelector(
            '#top-level-buttons-computed, ' +
            'ytd-menu-renderer.ytd-watch-metadata #top-level-buttons-computed, ' +
            '#actions-inner #top-level-buttons-computed'
        );
        if (!targetContainer || targetContainer.querySelector('#xb-yt-download-action-btn')) return;

        const btn = document.createElement('button');
        btn.id = 'xb-yt-download-action-btn';
        btn.setAttribute('type', 'button');
        btn.className = 'yt-spec-button-shape-next yt-spec-button-shape-next--tonal yt-spec-button-shape-next--mono yt-spec-button-shape-next--size-m yt-spec-button-shape-next--icon-leading';
        btn.style.cssText = `
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: linear-gradient(135deg, #0284c7, #2563eb);
            color: #ffffff;
            border: none;
            border-radius: 18px;
            padding: 0 16px;
            height: 36px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            margin-right: 8px;
            box-shadow: 0 2px 8px rgba(2, 132, 199, 0.35);
            transition: all 0.2s ease;
            vertical-align: middle;
        `;
        const svgNS = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(svgNS, 'svg');
        svg.setAttribute('width', '18');
        svg.setAttribute('height', '18');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '2.5');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.style.pointerEvents = 'none';
        const path = document.createElementNS(svgNS, 'path');
        path.setAttribute('d', 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4');
        const poly = document.createElementNS(svgNS, 'polyline');
        poly.setAttribute('points', '7 10 12 15 17 10');
        const line = document.createElementNS(svgNS, 'line');
        line.setAttribute('x1', '12'); line.setAttribute('y1', '15');
        line.setAttribute('x2', '12'); line.setAttribute('y2', '3');
        svg.appendChild(path);
        svg.appendChild(poly);
        svg.appendChild(line);
        const label = document.createElement('span');
        label.style.pointerEvents = 'none';
        label.textContent = 'Unduh (MP4/MP3)';
        btn.appendChild(svg);
        btn.appendChild(label);
        btn.onmouseover = () => { btn.style.transform = 'scale(1.04)'; btn.style.boxShadow = '0 4px 14px rgba(2, 132, 199, 0.55)'; };
        btn.onmouseout = () => { btn.style.transform = 'scale(1)'; btn.style.boxShadow = '0 2px 8px rgba(2, 132, 199, 0.35)'; };
        btn.onclick = (e) => {
            e.stopPropagation();
            window.location.href = 'xbrowser://download-youtube?url=' + encodeURIComponent(window.location.href);
        };

        targetContainer.prepend(btn);
    }

    // =========================================================================
    // 11. Subtle On-Screen Premium HUD Notification
    // =========================================================================
    function showPremiumToast(text) {
        let toast = document.getElementById('xb-premium-toast');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'xb-premium-toast';
            toast.style.cssText = `
                position: fixed;
                bottom: 84px;
                right: 28px;
                background: rgba(15, 23, 42, 0.92);
                color: #38bdf8;
                padding: 10px 18px;
                border-radius: 10px;
                border: 1px solid rgba(56, 189, 248, 0.35);
                font-family: 'Segoe UI', system-ui, sans-serif;
                font-size: 13px;
                font-weight: 600;
                display: flex;
                align-items: center;
                gap: 8px;
                z-index: 2147483647;
                box-shadow: 0 10px 25px rgba(0,0,0,0.4);
                backdrop-filter: blur(8px);
                transition: opacity 0.3s ease, transform 0.3s ease;
                pointer-events: none;
            `;
            document.body.appendChild(toast);
        }
        toast.textContent = String(text || '').replace(/<[^>]*>/g, '');
        toast.style.opacity = '1';
        toast.style.transform = 'translateY(0)';
        clearTimeout(toast.__timer);
        toast.__timer = setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(10px)';
        }, 3000);
    }

    // =========================================================================
    // 12. Extended Playback Speed Controls (Hotkey: [ for -0.25x, ] for +0.25x)
    // =========================================================================
    window.addEventListener('keydown', (e) => {
        if (['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName) || document.activeElement?.isContentEditable) return;
        const video = document.querySelector('video');
        if (!video) return;

        if (e.key === ']') {
            e.preventDefault();
            const newRate = Math.min(4.0, +(video.playbackRate + 0.25).toFixed(2));
            video.playbackRate = newRate;
            showPremiumToast(`⚡ Kecepatan Putar: <b>${newRate}x</b>`);
        } else if (e.key === '[') {
            e.preventDefault();
            const newRate = Math.max(0.25, +(video.playbackRate - 0.25).toFixed(2));
            video.playbackRate = newRate;
            showPremiumToast(`⚡ Kecepatan Putar: <b>${newRate}x</b>`);
        } else if (e.key === '\\\\') {
            e.preventDefault();
            video.playbackRate = 1.0;
            showPremiumToast(`⚡ Kecepatan Putar: <b>1.0x</b> (Normal)`);
        }
    });

    // =========================================================================
    // 13. Master Player State Monitor & Event Loop
    // =========================================================================
    function getVideoIdFromUrl() {
        try {
            const url = new URL(window.location.href);
            return url.searchParams.get('v') || '';
        } catch(e) {
            return '';
        }
    }

    function handlePlayerState() {
        const player = document.getElementById('movie_player') || document.querySelector('.html5-video-player');
        if (!player) return;
        const video = player.querySelector('video') || document.querySelector('video');
        if (!video) return;

        // Auto-skip ad video
        if (checkIsAd(player)) {
            quickSkip(player, video);
        } else if (isAdActive) {
            restoreNormalPlayback(player, video);
        }

        // Auto-dismiss anti-adblock modals
        const antiAdblock = document.querySelector('ytd-enforcement-message-view-model, ytd-popup-container:has(ytd-enforcement-message-view-model)');
        if (antiAdblock) {
            try { antiAdblock.remove(); } catch(e) {}
            document.querySelectorAll('tp-yt-iron-overlay-backdrop').forEach(b => {
                try { b.remove(); } catch(e) {}
            });
            if (video && video.paused) {
                video.play().catch(() => {});
            }
        }

        // Auto confirm idle prompt
        autoConfirmIdlePrompt();

        // Check SponsorBlock skipping
        if (!checkIsAd(player)) {
            checkSponsorSkip(video);
        }

        // UI injections
        injectPipButton();
        injectDownloadButton();

        // Safe 1080p quality hint & metadata updates (once per video ID)
        try {
            const currentVideoId = (player.getVideoData && player.getVideoData().video_id) || getVideoIdFromUrl();
            if (currentVideoId && currentVideoId !== lastQualityVideoId) {
                lastQualityVideoId = currentVideoId;
                fetchDislikeCount(currentVideoId);
                fetchSponsorSegments(currentVideoId);

                setTimeout(() => {
                    if (typeof player.setPlaybackQualityRange === 'function') {
                        player.setPlaybackQualityRange('hd1080', 'highres');
                    }
                    if (typeof player.setSuggestedQuality === 'function') {
                        player.setSuggestedQuality('hd1080');
                    }
                }, 1000);
            }
        } catch(e) {}
    }

    function hookVideoEvents(video, player) {
        if (!video || video.__xb_hooked__) return;
        video.__xb_hooked__ = true;

        const onEvent = () => {
            if (checkIsAd(player)) {
                quickSkip(player, video);
            } else if (isAdActive) {
                restoreNormalPlayback(player, video);
            }
            if (!checkIsAd(player)) {
                checkSponsorSkip(video);
            }
        };

        ['timeupdate', 'playing', 'play', 'ratechange', 'canplay', 'loadstart', 'loadedmetadata'].forEach(evt => {
            video.addEventListener(evt, onEvent, { passive: true });
        });
    }

    function attachPlayerObserver() {
        const player = document.getElementById('movie_player') || document.querySelector('.html5-video-player');
        if (player) {
            const video = player.querySelector('video') || document.querySelector('video');
            if (video) hookVideoEvents(video, player);

            if (!player.__xb_observed__) {
                player.__xb_observed__ = true;
                try {
                    const obs = new MutationObserver(() => {
                        handlePlayerState();
                    });
                    obs.observe(player, { attributes: true, attributeFilter: ['class'] });
                } catch(e) {}
            }
        }
    }

    function skipVideoAd() {
        handlePlayerState();
    }

    // Relaxed safety ticker to save CPU and battery
    setInterval(skipVideoAd, 500);

    // Initial attach
    attachPlayerObserver();

    // YouTube SPA Navigation Hooks
    window.addEventListener('yt-navigate-finish', () => {
        injectAdblockStyle();
        attachPlayerObserver();
        skipVideoAd();
        const vid = getVideoIdFromUrl();
        if (vid) {
            fetchDislikeCount(vid);
            fetchSponsorSegments(vid);
        }
    });

    window.addEventListener('yt-page-data-updated', () => {
        attachPlayerObserver();
        skipVideoAd();
    });
})();
"""
)


def is_youtube_ad_url(url: str) -> bool:
    """Check if the given request URL is a known YouTube ad or telemetry tracking endpoint."""
    if not url:
        return False
    return bool(YOUTUBE_AD_URL_REGEX.search(url))


def get_youtube_adblock_script() -> QWebEngineScript:
    """Create and return a QWebEngineScript for YouTube AdBlock & 1080p Premium injection at DocumentCreation."""
    script = QWebEngineScript()
    script.setName("XBrowserYouTubeAdBlock")
    script.setSourceCode(YOUTUBE_ADBLOCK_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script
