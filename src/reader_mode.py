"""
XBrowser Distraction-Free Reader Mode
Brave-style article content extractor that strips ads, clutter, and sidebars,
rendering text in an elegant reader layout with custom typography.
"""

import re
import html
from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineWidgets import QWebEngineView

READER_EXTRACTOR_JS = """
(function() {
    let article = document.querySelector('article') || document.querySelector('[role="main"]') || document.querySelector('.post-content') || document.querySelector('.article-content') || document.body;
    let title = document.querySelector('h1')?.innerText || document.title;
    
    // Extract paragraphs and headings
    let elements = article.querySelectorAll('p, h2, h3, img, blockquote');
    let contentHtml = '';
    let wordCount = 0;

    elements.forEach(el => {
        if (el.tagName === 'P') {
            let txt = el.innerText.trim();
            if (txt.length > 25) {
                contentHtml += `<p>${el.innerHTML}</p>`;
                wordCount += txt.split(/\\s+/).length;
            }
        } else if (el.tagName === 'H2' || el.tagName === 'H3') {
            contentHtml += `<${el.tagName.toLowerCase()}>${el.innerText}</${el.tagName.toLowerCase()}>`;
        } else if (el.tagName === 'IMG' && el.src && !el.src.includes('tracker') && el.naturalWidth > 150) {
            contentHtml += `<img src="${el.src}" style="max-width:100%; border-radius:8px; margin:16px 0;">`;
        } else if (el.tagName === 'BLOCKQUOTE') {
            contentHtml += `<blockquote>${el.innerHTML}</blockquote>`;
        }
    });

    let estMinutes = Math.max(1, Math.round(wordCount / 200));

    return {
        title: title,
        content: contentHtml,
        estMinutes: estMinutes,
        wordCount: wordCount
    };
})();
"""

READER_HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{TITLE} - Reader Mode</title>
    <style>
        :root {
            --font-serif: Georgia, Cambria, 'Times New Roman', serif;
            --font-sans: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        body {
            margin: 0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
            font-family: var(--font-serif);
            line-height: 1.8;
            font-size: 19px;
            transition: background 0.2s, color 0.2s;
        }
        body.theme-dark {
            background-color: #0f172a;
            color: #f8fafc;
        }
        body.theme-dark .reader-container h1 { color: #ffffff; }
        body.theme-dark .meta { border-color: #334155; color: #94a3b8; }
        body.theme-dark p { color: #cbd5e1; }
        body.theme-dark blockquote { border-left: 3px solid #7c3aed; color: #a78bfa; }
        body.theme-dark .toolbar { background: rgba(30, 41, 59, 0.85); border: 1px solid #334155; }
        body.theme-dark .tool-btn { color: #e2e8f0; }

        body.theme-light {
            background-color: #ffffff;
            color: #1e293b;
        }
        body.theme-light .reader-container h1 { color: #0f172a; }
        body.theme-light .meta { border-color: #e2e8f0; color: #64748b; }
        body.theme-light p { color: #334155; }
        body.theme-light blockquote { border-left: 3px solid #0284c7; color: #0369a1; }
        body.theme-light .toolbar { background: rgba(241, 245, 249, 0.95); border: 1px solid #cbd5e1; }
        body.theme-light .tool-btn { color: #1e293b; }

        body.theme-sepia {
            background-color: #fbf0d9;
            color: #5f4b32;
        }
        body.theme-sepia .reader-container h1 { color: #3d2f1d; }
        body.theme-sepia .meta { border-color: #e6d3b3; color: #826e54; }
        body.theme-sepia p { color: #53402b; }
        body.theme-sepia blockquote { border-left: 3px solid #b45309; color: #92400e; }
        body.theme-sepia .toolbar { background: rgba(239, 226, 202, 0.95); border: 1px solid #dcc39e; }
        body.theme-sepia .tool-btn { color: #5f4b32; }

        .reader-container {
            max-width: 720px;
            width: 100%;
            position: relative;
        }
        .toolbar {
            position: fixed;
            top: 20px;
            right: 24px;
            display: flex;
            gap: 6px;
            padding: 6px 10px;
            border-radius: 20px;
            backdrop-filter: blur(8px);
            z-index: 1000;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }
        .tool-btn {
            background: transparent;
            border: none;
            cursor: pointer;
            font-family: var(--font-sans);
            font-size: 13px;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 12px;
        }
        .tool-btn:hover {
            opacity: 0.8;
            transform: scale(1.04);
        }
        h1 {
            font-family: var(--font-sans);
            font-size: 32px;
            font-weight: 800;
            line-height: 1.3;
            margin-bottom: 12px;
        }
        .meta {
            font-family: var(--font-sans);
            font-size: 13px;
            margin-bottom: 32px;
            padding-bottom: 16px;
            border-bottom: 1px solid;
            display: flex;
            align-items: center;
            gap: 16px;
        }
        p {
            margin-bottom: 24px;
        }
        blockquote {
            padding-left: 16px;
            margin: 20px 0;
            font-style: italic;
        }
        .badge {
            background: #7c3aed;
            color: white;
            padding: 3px 10px;
            border-radius: 12px;
            font-weight: bold;
            font-size: 11px;
            font-family: var(--font-sans);
        }
        img {
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            margin: 16px 0;
        }
    </style>
</head>
<body class="{INITIAL_THEME}">
    <div class="toolbar">
        <button class="tool-btn" onclick="setTheme('theme-dark')">🌙 Dark</button>
        <button class="tool-btn" onclick="setTheme('theme-sepia')">📜 Sepia</button>
        <button class="tool-btn" onclick="setTheme('theme-light')">☀️ Light</button>
        <button class="tool-btn" onclick="changeFontSize(-1)">A-</button>
        <button class="tool-btn" onclick="changeFontSize(1)">A+</button>
    </div>
    <div class="reader-container">
        <div class="meta">
            <span class="badge">Reader Mode</span>
            <span>{EST_MINUTES} min baca ({WORD_COUNT} kata)</span>
        </div>
        <h1>{TITLE}</h1>
        <div class="article-body">
            {CONTENT}
        </div>
    </div>
    <script>
        let curSize = 19;
        function setTheme(theme) {
            document.body.className = theme;
            try { localStorage.setItem('xbrowser_reader_theme', theme); } catch(e) {}
        }
        function changeFontSize(delta) {
            curSize = Math.max(14, Math.min(28, curSize + delta));
            document.body.style.fontSize = curSize + 'px';
        }
        try {
            const savedTheme = localStorage.getItem('xbrowser_reader_theme');
            if (savedTheme) {
                document.body.className = savedTheme;
            }
        } catch(e) {}
    </script>
</body>
</html>
"""


def sanitize_reader_html(raw_html: str) -> str:
    """Strict allowlist HTML serializer using stdlib HTMLParser (prevents regex-bypass XSS)."""
    if not raw_html:
        return ""
    from html.parser import HTMLParser
    import urllib.parse

    ALLOWED_TAGS = {
        "p", "br", "h1", "h2", "h3", "h4", "h5", "h6",
        "blockquote", "ul", "ol", "li", "b", "strong", "i", "em",
        "u", "code", "pre", "span", "div", "a", "img", "hr", "figure", "figcaption",
    }
    VOID_TAGS = {"br", "img", "hr"}
    DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "noscript"}

    class _SafeReaderParser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.out = []
            self._drop_stack = []

        def handle_startendtag(self, tag, attrs):
            # Self-closing tags never stay open on _drop_stack
            t = tag.lower()
            if t in DROP_CONTENT_TAGS or self._drop_stack or t not in ALLOWED_TAGS:
                return
            self.handle_starttag(tag, attrs)

        def handle_starttag(self, tag, attrs):
            t = tag.lower()
            if t in DROP_CONTENT_TAGS:
                self._drop_stack.append(t)
                return
            if self._drop_stack or t not in ALLOWED_TAGS:
                return
            safe_attrs = []
            for k, v in attrs:
                kl = k.lower()
                val = (v or "").strip()
                if t == "a" and kl == "href":
                    scheme = urllib.parse.urlparse(val).scheme.lower()
                    if scheme in ("http", "https", "mailto"):
                        safe_attrs.append(f'href="{html.escape(val, quote=True)}"')
                        safe_attrs.append('rel="noopener noreferrer"')
                elif t == "img" and kl == "src":
                    scheme = urllib.parse.urlparse(val).scheme.lower()
                    if scheme in ("http", "https"):
                        safe_attrs.append(f'src="{html.escape(val, quote=True)}"')
                elif t == "img" and kl == "alt":
                    safe_attrs.append(f'alt="{html.escape(val, quote=True)}"')
            attr_str = (" " + " ".join(safe_attrs)) if safe_attrs else ""
            self.out.append(f"<{t}{attr_str}>")

        def handle_endtag(self, tag):
            t = tag.lower()
            if t in DROP_CONTENT_TAGS:
                if t in self._drop_stack:
                    # Pop down to matching tag
                    while self._drop_stack and self._drop_stack.pop() != t:
                        pass
                return
            if self._drop_stack or t not in ALLOWED_TAGS or t in VOID_TAGS:
                return
            self.out.append(f"</{t}>")

        def handle_data(self, data):
            if not self._drop_stack:
                self.out.append(html.escape(data))

    parser = _SafeReaderParser()
    parser.feed(raw_html)
    parser.close()
    return "".join(parser.out)


def toggle_reader_mode(view: QWebEngineView):
    """Extracts article content and loads distraction-free reader template."""
    def on_extracted(data):
        if not data or not data.get("content"):
            return

        safe_title = html.escape(str(data.get("title", "Artikel")))
        safe_content = sanitize_reader_html(str(data.get("content", "")))

        init_theme = "theme-dark"
        main_win = view.window()
        if hasattr(main_win, "theme_manager") and not main_win.theme_manager.is_dark:
            init_theme = "theme-light"

        html_out = READER_HTML_TEMPLATE
        html_out = html_out.replace("{INITIAL_THEME}", init_theme)
        html_out = html_out.replace("{TITLE}", safe_title)
        html_out = html_out.replace("{EST_MINUTES}", str(data.get("estMinutes", 2)))
        html_out = html_out.replace("{WORD_COUNT}", str(data.get("wordCount", 300)))
        html_out = html_out.replace("{CONTENT}", safe_content)

        view.setHtml(html_out, QUrl("xbrowser://readermode"))

    view.page().runJavaScript(READER_EXTRACTOR_JS, on_extracted)
