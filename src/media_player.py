"""
XBrowser Universal Media Engine & Codec Rescuer
Provides:
1. JavaScript Media Compatibility Polyfill (prevents JW Player Error Code: 102630)
2. canPlayType & MediaSource.isTypeSupported format spoofing
3. Automatic HTML5 Video & JW Player error interception and rescue overlay
4. Direct playback delegation to XBrowser's hardware-accelerated Native Player
"""

from PyQt6.QtWebEngineCore import QWebEngineScript

MEDIA_COMPATIBILITY_JS = """
(function() {
    'use strict';
    if (window.__xbrowser_media_engine__) return;
    window.__xbrowser_media_engine__ = true;

    // =========================================================================
    // 1. Format & Codec Capability Polyfill (Prevents JW Player Error 102630)
    // =========================================================================
    // JW Player Error 102630 occurs when all sources fail canPlayType / MSE tests.
    // By reporting capability for HLS & MP4, player does not discard sources.
    const origCanPlayType = HTMLMediaElement.prototype.canPlayType;
    HTMLMediaElement.prototype.canPlayType = function(type) {
        if (!type || typeof type !== 'string') return '';
        const t = type.toLowerCase().trim();
        if (
            t.includes('application/x-mpegurl') ||
            t.includes('application/vnd.apple.mpegurl') ||
            t.includes('audio/x-mpegurl') ||
            t.includes('video/mp4') ||
            t.includes('video/x-m4v') ||
            t.includes('audio/mp4') ||
            t.includes('audio/aac') ||
            t.includes('audio/mp3') ||
            t.includes('audio/mpeg') ||
            t.includes('avc1') ||
            t.includes('mp4a')
        ) {
            return 'probably';
        }
        return origCanPlayType.apply(this, arguments);
    };

    if (window.MediaSource) {
        const origIsTypeSupported = MediaSource.isTypeSupported;
        MediaSource.isTypeSupported = function(type) {
            if (!type || typeof type !== 'string') return false;
            const t = type.toLowerCase().trim();
            if (
                t.includes('avc1') ||
                t.includes('mp4a') ||
                t.includes('video/mp4') ||
                t.includes('audio/mp4') ||
                t.includes('audio/aac') ||
                t.includes('audio/mpeg') ||
                t.includes('audio/mp3')
            ) {
                return true;
            }
            return origIsTypeSupported.apply(this, arguments);
        };
    }

    // =========================================================================
    // 2. Stream Extraction & Error Interception
    // =========================================================================
    function findMediaUrlFromElement(videoEl) {
        if (!videoEl) return '';
        if (videoEl.currentSrc && !videoEl.currentSrc.startsWith('blob:')) return videoEl.currentSrc;
        if (videoEl.src && !videoEl.src.startsWith('blob:')) return videoEl.src;
        const srcTag = videoEl.querySelector('source[src]');
        if (srcTag && srcTag.src && !srcTag.src.startsWith('blob:')) return srcTag.src;
        return '';
    }

    function findActiveJWPlayerStream() {
        if (window.jwplayer && typeof window.jwplayer === 'function') {
            try {
                const jw = window.jwplayer();
                if (jw && typeof jw.getPlaylist === 'function') {
                    const pl = jw.getPlaylist();
                    if (Array.isArray(pl) && pl.length > 0) {
                        const item = pl[0];
                        if (item.file) return item.file;
                        if (Array.isArray(item.sources) && item.sources.length > 0) {
                            return item.sources[0].file || item.sources[0].src || '';
                        }
                    }
                }
            } catch(e) {}
        }
        return '';
    }

    function showRescueOverlay(container, streamUrl) {
        if (!container || container.querySelector('.xbrowser-media-rescue-card')) return;

        const overlay = document.createElement('div');
        overlay.className = 'xbrowser-media-rescue-card';
        overlay.style.cssText = `
            position: absolute !important;
            top: 0 !important;
            left: 0 !important;
            width: 100% !important;
            height: 100% !important;
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.95), rgba(30, 41, 59, 0.95)) !important;
            display: flex !important;
            flex-direction: column !important;
            align-items: center !important;
            justify-content: center !important;
            z-index: 2147483647 !important;
            font-family: 'Segoe UI', system-ui, sans-serif !important;
            color: #f8fafc !important;
            padding: 24px !important;
            box-sizing: border-box !important;
            text-align: center !important;
            border-radius: 8px !important;
            border: 2px solid #ff5500 !important;
            backdrop-filter: blur(8px) !important;
        `;

        const titleText = document.title || 'Video';
        const safeUrl = streamUrl || findActiveJWPlayerStream();

        overlay.innerHTML = `
            <div style="font-size: 32px; margin-bottom: 8px;">🎬</div>
            <div style="font-size: 16px; font-weight: 700; color: #ff5500; margin-bottom: 6px; letter-spacing: 0.5px;">
                XBrowser Media Rescuer
            </div>
            <div style="font-size: 12px; color: #94a3b8; max-width: 440px; margin-bottom: 18px; line-height: 1.5;">
                Player browser web mendeteksi hambatan format/error kode (102630). XBrowser menyediakan Pemutar Media Native terakselerasi hardware untuk memutar video ini secara lancar.
            </div>
            <div style="display: flex; gap: 10px; flex-wrap: wrap; justify-content: center;">
                <button id="xb-play-native-btn" style="
                    background: linear-gradient(135deg, #ff5500, #ea580c);
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 10px 20px;
                    font-size: 13px;
                    font-weight: 600;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    box-shadow: 0 4px 12px rgba(255, 85, 0, 0.35);
                    transition: transform 0.15s ease;
                ">
                    ▶ Putar di Native Player (PiP)
                </button>
                <button id="xb-copy-link-btn" style="
                    background: rgba(51, 65, 85, 0.8);
                    color: #e2e8f0;
                    border: 1px solid #475569;
                    border-radius: 8px;
                    padding: 10px 16px;
                    font-size: 13px;
                    font-weight: 500;
                    cursor: pointer;
                ">
                    📋 Salin Tautan Stream
                </button>
                <button id="xb-dismiss-btn" style="
                    background: transparent;
                    color: #64748b;
                    border: none;
                    padding: 10px 12px;
                    font-size: 12px;
                    cursor: pointer;
                ">
                    Tutup
                </button>
            </div>
        `;

        if (getComputedStyle(container).position === 'static') {
            container.style.position = 'relative';
        }
        container.appendChild(overlay);

        const playBtn = overlay.querySelector('#xb-play-native-btn');
        if (playBtn) {
            playBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                const target = safeUrl || findActiveJWPlayerStream() || window.location.href;
                window.location.href = 'xbrowser://play-media?url=' + encodeURIComponent(target) + '&title=' + encodeURIComponent(titleText);
            });
        }

        const copyBtn = overlay.querySelector('#xb-copy-link-btn');
        if (copyBtn) {
            copyBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                const target = safeUrl || findActiveJWPlayerStream() || window.location.href;
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(target).then(() => {
                        copyBtn.textContent = '✓ Tautan Disalin!';
                        setTimeout(() => { copyBtn.textContent = '📋 Salin Tautan Stream'; }, 2000);
                    });
                }
            });
        }

        const dismissBtn = overlay.querySelector('#xb-dismiss-btn');
        if (dismissBtn) {
            dismissBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                overlay.remove();
            });
        }
    }

    // =========================================================================
    // 3. Automated Error & Black Screen Detection
    // =========================================================================
    function checkPlayerErrors() {
        // Detect JW Player Error 102630 or 224003 directly in DOM
        const errorNodes = document.querySelectorAll(
            '.jw-error, .jw-error-msg, [class*="jw-error"], [id*="jw-error"], ' +
            '.vjs-error-display, .plyr--video.plyr--stopped'
        );
        for (let i = 0; i < errorNodes.length; i++) {
            const node = errorNodes[i];
            const text = (node.innerText || node.textContent || '').toLowerCase();
            if (text.includes('102630') || text.includes('cannot be played') || text.includes('tidak dapat diputar') || text.includes('error code')) {
                const container = node.closest('.jwplayer, [id*="player"], [class*="player"]') || node.parentElement;
                if (container) {
                    showRescueOverlay(container, findActiveJWPlayerStream());
                }
            }
        }

        // Detect HTML5 video element errors (e.g. MediaError.MEDIA_ERR_SRC_NOT_SUPPORTED)
        const videos = document.querySelectorAll('video');
        videos.forEach(v => {
            if (v.error && (v.error.code === 4 || v.error.code === 3)) {
                const container = v.closest('.jwplayer, [id*="player"], [class*="player"], div') || v.parentElement;
                if (container) {
                    showRescueOverlay(container, findMediaUrlFromElement(v));
                }
            }
        });
    }

    setInterval(checkPlayerErrors, 1000);

    // Hook video element errors immediately upon instantiation
    document.addEventListener('error', function(e) {
        if (e.target && e.target.tagName === 'VIDEO') {
            const v = e.target;
            const container = v.closest('.jwplayer, [id*="player"], [class*="player"], div') || v.parentElement;
            if (container) {
                showRescueOverlay(container, findMediaUrlFromElement(v));
            }
        }
    }, true);

    // =========================================================================
    // 4. JW Player Setup Interceptor
    // =========================================================================
    let _jwplayer = window.jwplayer;
    function wrapJwPlayer(origJw) {
        if (typeof origJw !== 'function' || origJw.__xb_wrapped__) return origJw;
        const wrapped = function(...args) {
            const inst = origJw.apply(this, args);
            if (inst && typeof inst.on === 'function') {
                inst.on('error', function(err) {
                    if (err && (String(err.code) === '102630' || String(err.message || '').includes('102630'))) {
                        const container = inst.getContainer ? inst.getContainer() : document.querySelector('.jwplayer');
                        if (container) {
                            showRescueOverlay(container, findActiveJWPlayerStream());
                        }
                    }
                });
            }
            return inst;
        };
        wrapped.__xb_wrapped__ = true;
        Object.assign(wrapped, origJw);
        return wrapped;
    }
    if (typeof _jwplayer === 'function') {
        _jwplayer = wrapJwPlayer(_jwplayer);
    }
    try {
        Object.defineProperty(window, 'jwplayer', {
            get: () => _jwplayer,
            set: (val) => {
                _jwplayer = wrapJwPlayer(val);
            },
            configurable: true
        });
    } catch (e) {}
})();
"""


def get_media_compatibility_script() -> QWebEngineScript:
    """Create and return a QWebEngineScript for media compatibility and video error rescuing."""
    script = QWebEngineScript()
    script.setName("XBrowserMediaEngine")
    script.setSourceCode(MEDIA_COMPATIBILITY_JS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    return script
