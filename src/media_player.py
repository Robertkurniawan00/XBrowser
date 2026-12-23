"""
XBrowser Universal Media Engine & Codec Rescuer
Provides:
1. Honest codec reporting (never spoofs unsupported H.264/AAC/HLS so YouTube negotiates VP9/AV1+Opus and HLS players do not break)
2. Accurate stream URL tracking via <video>, JW Player, HLS.js, and PerformanceObserver (.m3u8/.mpd/.mp4)
3. Automatic HTML5 Video, HLS.js, and JW Player fatal codec error interception with XSS-safe rescue overlay
4. Direct playback delegation to XBrowser's Native Player (QMediaPlayer + bundled FFmpeg backend)
"""

from PyQt6.QtWebEngineCore import QWebEngineScript

MEDIA_COMPATIBILITY_JS = r"""
(function() {
    'use strict';
    if (window.__xbrowser_media_engine__) return;
    window.__xbrowser_media_engine__ = true;

    const host = (window.location.hostname || '').toLowerCase();
    const isYouTube = host === 'youtube.com' || host.endsWith('.youtube.com');

    // =========================================================================
    // 1. Track Real Stream URLs (HLS .m3u8, DASH .mpd, MP4/WebM)
    // =========================================================================
    const MEDIA_URL_RE = /\.(?:m3u8|mpd|mp4|m4v|webm|mkv)(?:[?#]|$)/i;
    const IGNORED_URL_RE = /(?:googlevideo\.com|doubleclick\.net|googlesyndication\.com|\/(?:ads?|tracking|analytics|ping|pixel|beacon)\b|\.(?:ts|m4s|vtt|srt|jpg|jpeg|png|webp|gif|svg|css|js)(?:[?#]|$))/i;
    let lastDetectedStreamUrl = '';

    function recordStreamUrl(url) {
        if (!url || typeof url !== 'string') return;
        const u = url.trim();
        if (!/^https?:\/\//i.test(u)) return;
        if (IGNORED_URL_RE.test(u)) return;
        if (MEDIA_URL_RE.test(u)) {
            lastDetectedStreamUrl = u;
        }
    }

    // Observe resource requests (fetch/XHR/media) without altering network behavior
    if (!isYouTube && typeof PerformanceObserver === 'function') {
        try {
            const perfObs = new PerformanceObserver((list) => {
                const entries = list.getEntries();
                for (let i = 0; i < entries.length; i++) {
                    if (entries[i] && entries[i].name) {
                        recordStreamUrl(entries[i].name);
                    }
                }
            });
            perfObs.observe({ type: 'resource', buffered: true });
        } catch (e) {}
    }

    function findRecentPerformanceStream() {
        try {
            if (!window.performance || typeof performance.getEntriesByType !== 'function') return '';
            const entries = performance.getEntriesByType('resource');
            for (let i = entries.length - 1; i >= 0; i--) {
                const name = entries[i] && entries[i].name;
                if (!name || !/^https?:\/\//i.test(name)) continue;
                if (IGNORED_URL_RE.test(name)) continue;
                if (/\.(?:m3u8|mpd)(?:[?#]|$)/i.test(name)) return name;
            }
            for (let i = entries.length - 1; i >= 0; i--) {
                const name = entries[i] && entries[i].name;
                if (!name || !/^https?:\/\//i.test(name)) continue;
                if (IGNORED_URL_RE.test(name)) continue;
                if (MEDIA_URL_RE.test(name)) return name;
            }
        } catch (e) {}
        return '';
    }

    function findMediaUrlFromElement(videoEl) {
        if (!videoEl) return '';
        if (videoEl.currentSrc && /^https?:\/\//i.test(videoEl.currentSrc)) return videoEl.currentSrc;
        if (videoEl.src && /^https?:\/\//i.test(videoEl.src)) return videoEl.src;
        const srcTag = videoEl.querySelector('source[src]');
        if (srcTag && srcTag.src && /^https?:\/\//i.test(srcTag.src)) return srcTag.src;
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
                        if (item.file && /^https?:\/\//i.test(item.file)) return item.file;
                        if (Array.isArray(item.sources) && item.sources.length > 0) {
                            const s = item.sources[0].file || item.sources[0].src || '';
                            if (/^https?:\/\//i.test(s)) return s;
                        }
                    }
                }
            } catch (e) {}
        }
        return '';
    }

    function resolveBestStreamUrl(explicitUrl, videoEl) {
        if (explicitUrl && /^https?:\/\//i.test(explicitUrl)) return explicitUrl;
        const fromEl = findMediaUrlFromElement(videoEl);
        if (fromEl) return fromEl;
        const fromJw = findActiveJWPlayerStream();
        if (fromJw) return fromJw;
        const fromPerf = findRecentPerformanceStream();
        if (fromPerf) return fromPerf;
        if (lastDetectedStreamUrl) return lastDetectedStreamUrl;
        return '';
    }

    // =========================================================================
    // 2. Rescue Overlay (XSS-safe, sends real stream URL to Native PiP Player)
    // =========================================================================
    function showRescueOverlay(container, explicitUrl, reasonText, videoEl) {
        if (!container || container.querySelector('.xbrowser-media-rescue-card')) return;
        const safeUrl = resolveBestStreamUrl(explicitUrl, videoEl);

        const overlay = document.createElement('div');
        overlay.className = 'xbrowser-media-rescue-card';
        overlay.style.cssText = [
            'position: absolute !important',
            'top: 0 !important',
            'left: 0 !important',
            'width: 100% !important',
            'height: 100% !important',
            'min-height: 180px !important',
            'background: linear-gradient(135deg, rgba(15, 23, 42, 0.96), rgba(30, 41, 59, 0.96)) !important',
            'display: flex !important',
            'flex-direction: column !important',
            'align-items: center !important',
            'justify-content: center !important',
            'z-index: 2147483647 !important',
            "font-family: 'Segoe UI', system-ui, sans-serif !important",
            'color: #f8fafc !important',
            'padding: 20px !important',
            'box-sizing: border-box !important',
            'text-align: center !important',
            'border-radius: 8px !important',
            'border: 2px solid #ff5500 !important',
            'backdrop-filter: blur(8px) !important'
        ].join(';');

        const titleEl = document.createElement('div');
        titleEl.style.cssText = 'font-size: 15px; font-weight: 700; color: #ff5500; margin-bottom: 6px; letter-spacing: 0.4px;';
        titleEl.textContent = 'XBrowser Native Media Player';
        overlay.appendChild(titleEl);

        const descEl = document.createElement('div');
        descEl.style.cssText = 'font-size: 12px; color: #cbd5e1; max-width: 460px; margin-bottom: 10px; line-height: 1.5;';
        descEl.textContent = reasonText || 'Stream menggunakan codec H.264/AAC atau HLS yang tidak didukung langsung oleh mesin web bawaan. Buka di Native Player (FFmpeg) untuk memutar.';
        overlay.appendChild(descEl);

        if (safeUrl) {
            const urlEl = document.createElement('div');
            urlEl.style.cssText = 'font-size: 10px; color: #64748b; max-width: 440px; margin-bottom: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;';
            urlEl.textContent = safeUrl;
            urlEl.title = safeUrl;
            overlay.appendChild(urlEl);
        }

        const btnRow = document.createElement('div');
        btnRow.style.cssText = 'display: flex; gap: 10px; flex-wrap: wrap; justify-content: center;';

        const playBtn = document.createElement('button');
        playBtn.type = 'button';
        playBtn.style.cssText = 'background: linear-gradient(135deg, #ff5500, #ea580c); color: white; border: none; border-radius: 8px; padding: 9px 18px; font-size: 13px; font-weight: 600; cursor: pointer; box-shadow: 0 4px 12px rgba(255, 85, 0, 0.35);';
        playBtn.textContent = safeUrl ? 'Putar di Native Player (PiP)' : 'URL Stream Belum Terdeteksi';
        if (!safeUrl) {
            playBtn.disabled = true;
            playBtn.style.opacity = '0.55';
            playBtn.style.cursor = 'not-allowed';
        }
        playBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            const target = resolveBestStreamUrl(safeUrl, videoEl);
            if (!target) return;
            const titleText = document.title || 'Video';
            window.location.href = 'xbrowser://play-media?url=' + encodeURIComponent(target) + '&title=' + encodeURIComponent(titleText);
        });
        btnRow.appendChild(playBtn);

        if (safeUrl) {
            const copyBtn = document.createElement('button');
            copyBtn.type = 'button';
            copyBtn.style.cssText = 'background: rgba(51, 65, 85, 0.85); color: #e2e8f0; border: 1px solid #475569; border-radius: 8px; padding: 9px 14px; font-size: 13px; font-weight: 500; cursor: pointer;';
            copyBtn.textContent = 'Salin Tautan Stream';
            copyBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                const target = resolveBestStreamUrl(safeUrl, videoEl);
                if (target && navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(target).then(() => {
                        copyBtn.textContent = 'Tautan Disalin!';
                        setTimeout(() => { copyBtn.textContent = 'Salin Tautan Stream'; }, 2000);
                    }).catch(() => {});
                }
            });
            btnRow.appendChild(copyBtn);
        }

        const dismissBtn = document.createElement('button');
        dismissBtn.type = 'button';
        dismissBtn.style.cssText = 'background: transparent; color: #94a3b8; border: none; padding: 9px 12px; font-size: 12px; cursor: pointer;';
        dismissBtn.textContent = 'Tutup';
        dismissBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            overlay.remove();
        });
        btnRow.appendChild(dismissBtn);

        overlay.appendChild(btnRow);

        if (getComputedStyle(container).position === 'static') {
            container.style.position = 'relative';
        }
        container.appendChild(overlay);
    }

    function getContainerForVideo(v) {
        if (!v) return document.body;
        return v.closest('.jwplayer, .video-js, .plyr, [id*="player"], [class*="player"]') || v.parentElement || document.body;
    }

    // =========================================================================
    // 3. Wrap HLS.js so fatal H.264/AAC codec errors launch Native Player rescue
    // =========================================================================
    if (!isYouTube) {
        let _Hls = window.Hls;
        function wrapHls(OrigHls) {
            if (typeof OrigHls !== 'function' || OrigHls.__xb_wrapped__) return OrigHls;
            const WrappedHls = function(...args) {
                const inst = new OrigHls(...args);
                if (inst && typeof inst.on === 'function') {
                    inst.on('hlsError', function(_ev, data) {
                        if (!data || !data.fatal) return;
                        const detail = String(data.details || '');
                        if (
                            detail === 'manifestIncompatibleCodecsError' ||
                            detail === 'bufferIncompatibleCodecsError' ||
                            detail === 'bufferAddCodecError' ||
                            detail === 'fragParsingError'
                        ) {
                            const streamUrl = data.url || inst.url || '';
                            recordStreamUrl(streamUrl);
                            const media = inst.media || document.querySelector('video');
                            const container = getContainerForVideo(media);
                            showRescueOverlay(
                                container,
                                streamUrl,
                                'Stream HLS menggunakan codec yang tidak didukung mesin web bawaan (' + detail + '). Putar lewat Native Player (FFmpeg).',
                                media
                            );
                        }
                    });
                    if (typeof inst.loadSource === 'function') {
                        const origLoad = inst.loadSource;
                        inst.loadSource = function(src) {
                            recordStreamUrl(src);
                            return origLoad.apply(this, arguments);
                        };
                    }
                }
                return inst;
            };
            WrappedHls.prototype = OrigHls.prototype;
            Object.setPrototypeOf(WrappedHls, OrigHls);
            Object.assign(WrappedHls, OrigHls);
            WrappedHls.__xb_wrapped__ = true;
            return WrappedHls;
        }
        if (typeof _Hls === 'function') {
            _Hls = wrapHls(_Hls);
        }
        try {
            Object.defineProperty(window, 'Hls', {
                get: () => _Hls,
                set: (val) => { _Hls = wrapHls(val); },
                configurable: true
            });
        } catch (e) {}
    }

    // =========================================================================
    // 4. Automated Error Detection (DOM & HTML5 <video>)
    // =========================================================================
    function checkPlayerErrors() {
        if (isYouTube) return;

        const errorNodes = document.querySelectorAll(
            '.jw-error, .jw-error-msg, [class*="jw-error"], [id*="jw-error"], ' +
            '.vjs-error-display, .plyr--video.plyr--stopped'
        );
        for (let i = 0; i < errorNodes.length; i++) {
            const node = errorNodes[i];
            const text = (node.innerText || node.textContent || '').toLowerCase();
            if (
                text.includes('102630') ||
                text.includes('224003') ||
                text.includes('cannot be played') ||
                text.includes('tidak dapat diputar') ||
                text.includes('no compatible source') ||
                text.includes('not supported') ||
                text.includes('error code')
            ) {
                const container = node.closest('.jwplayer, .video-js, .plyr, [id*="player"], [class*="player"]') || node.parentElement;
                if (container) {
                    showRescueOverlay(container, '', '', container.querySelector('video'));
                }
            }
        }

        const videos = document.querySelectorAll('video');
        videos.forEach(v => {
            if (v.error && (v.error.code === 4 || v.error.code === 3)) {
                const container = getContainerForVideo(v);
                showRescueOverlay(container, findMediaUrlFromElement(v), '', v);
            }
        });
    }

    if (!isYouTube) {
        setInterval(checkPlayerErrors, 1500);

        document.addEventListener('error', function(e) {
            if (e.target && e.target.tagName === 'VIDEO') {
                const v = e.target;
                if (v.error && (v.error.code === 3 || v.error.code === 4)) {
                    const container = getContainerForVideo(v);
                    showRescueOverlay(container, findMediaUrlFromElement(v), '', v);
                }
            }
        }, true);
    }

    // =========================================================================
    // 5. JW Player Setup Interceptor
    // =========================================================================
    if (!isYouTube) {
        let _jwplayer = window.jwplayer;
        function wrapJwPlayer(origJw) {
            if (typeof origJw !== 'function' || origJw.__xb_wrapped__) return origJw;
            const wrapped = function(...args) {
                const inst = origJw.apply(this, args);
                if (inst && typeof inst.on === 'function') {
                    inst.on('error', function(err) {
                        const code = err && String(err.code || '');
                        if (code === '102630' || code === '224003' || String((err && err.message) || '').includes('102630')) {
                            const container = inst.getContainer ? inst.getContainer() : document.querySelector('.jwplayer');
                            if (container) {
                                showRescueOverlay(container, findActiveJWPlayerStream(), '', container.querySelector('video'));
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
                set: (val) => { _jwplayer = wrapJwPlayer(val); },
                configurable: true
            });
        } catch (e) {}
    }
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
