// XBrowser Real High-Performance Universal Dark Mode Engine v1.4.0
(function() {
    'use strict';
    function applyDarkMode() {
        if (!document.documentElement) return;
        document.documentElement.setAttribute('data-theme', 'dark');
        document.documentElement.setAttribute('data-color-mode', 'dark');
        document.documentElement.style.colorScheme = 'dark';

        if (document.body) {
            const bodyBg = window.getComputedStyle(document.body).backgroundColor;
            if (bodyBg === 'rgba(0, 0, 0, 0)' || bodyBg === 'rgb(255, 255, 255)' || bodyBg === 'white') {
                document.body.style.backgroundColor = '#12161f';
                document.body.style.color = '#e2e8f0';
            }
        }

        const nodes = document.querySelectorAll('div, section, article, header, nav, footer, main');
        const limit = Math.min(nodes.length, 300);
        for (let i = 0; i < limit; i++) {
            const el = nodes[i];
            if (el.closest('video, canvas, svg')) continue;
            const bg = el.style && el.style.backgroundColor;
            if (bg && (bg === 'white' || bg === '#fff' || bg === '#ffffff' || bg.indexOf('255, 255, 255') !== -1)) {
                el.style.backgroundColor = '#182030';
                el.style.color = '#f1f5f9';
            }
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', applyDarkMode);
    } else {
        applyDarkMode();
    }

    let darkTimer = null;
    try {
        const observer = new MutationObserver(() => {
            if (darkTimer) return;
            darkTimer = setTimeout(() => {
                darkTimer = null;
                applyDarkMode();
            }, 800);
        });
        if (document.body) {
            observer.observe(document.body, { childList: true, subtree: true });
        }
    } catch (e) {}
})();
