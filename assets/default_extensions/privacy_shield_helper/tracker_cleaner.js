// XBrowser Privacy Shield Helper v2.1.0 - Real-Time Tracker Sanitizer
(function() {
    'use strict';
    const trackingParams = [
        'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'utm_id',
        'fbclid', 'gclid', 'gclsrc', 'dclid', 'wbraid', 'msclkid', 'twclid', 'ttclid', 'zanpid',
        'igshid', 'igsh', 'srsltid', 'si', 'ref_src', 'ref_url', 'irclickid', 'rb_clickid',
        '_hsenc', '_hsmi', '_openstat', 'mc_cid', 'mc_eid', 'vero_id', 'yclid', 'ymclid', 'ysclid',
        'bbeml', 'bsft_clkid', 'ml_subscriber', 'at_recipient_id', 'pk_cid'
    ];

    let strippedCount = 0;

    function sanitizeUrl() {
        try {
            const url = new URL(window.location.href);
            let modified = false;
            trackingParams.forEach(p => {
                if (url.searchParams.has(p)) {
                    url.searchParams.delete(p);
                    modified = true;
                    strippedCount++;
                }
            });
            if (modified) {
                window.history.replaceState({}, document.title, url.toString());
            }
        } catch (e) {}
    }

    function removeTrackingElements() {
        const selectors = [
            'iframe[src*="doubleclick.net"]',
            'iframe[src*="googletagmanager.com"]',
            'iframe[src*="adnxs.com"]',
            'iframe[src*="facebook.com/tr"]',
            'img[width="1"][height="1"]',
            'img[width="0"][height="0"]'
        ];
        try {
            selectors.forEach(sel => {
                document.querySelectorAll(sel).forEach(el => {
                    el.remove();
                    strippedCount++;
                });
            });
        } catch (e) {}
    }

    sanitizeUrl();
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', removeTrackingElements);
    } else {
        removeTrackingElements();
    }

    let cleanTimer = null;
    try {
        const target = document.documentElement || document;
        const observer = new MutationObserver(() => {
            if (cleanTimer) return;
            cleanTimer = setTimeout(() => {
                cleanTimer = null;
                removeTrackingElements();
            }, 600);
        });
        observer.observe(target, { childList: true, subtree: true });
    } catch (e) {}
})();
