"""
XBrowser Minimalist Modern Speed Dial (Start Page)
Provides:
- High-contrast responsive layout for Dark Mode and Light Mode
- Interactive Speed Dial Tiles with authentic Brand Icons & local bear logo
- Search bar with quick search engine integration
"""

import os
import sys
import base64
import html
import urllib.parse

from src.settings import SettingsManager, SEARCH_ENGINES
from src.brand_assets import BRAND_ICONS_DATA_URI


WALLPAPER_STYLES = {
    "cyberpunk": "linear-gradient(135deg, #090d16 0%, #171026 50%, #1f0b35 100%)",
    "Cyberpunk": "linear-gradient(135deg, #090d16 0%, #171026 50%, #1f0b35 100%)",
    "nord": "linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0b1120 100%)",
    "Nordic Dark": "linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0b1120 100%)",
    "space": "radial-gradient(ellipse at bottom, #1B2735 0%, #090A0F 100%)",
    "Deep Space": "radial-gradient(ellipse at bottom, #1B2735 0%, #090A0F 100%)",
    "sunset": "linear-gradient(135deg, #180d28 0%, #2e1065 40%, #701a75 100%)",
    "Sunset Neon": "linear-gradient(135deg, #180d28 0%, #2e1065 40%, #701a75 100%)",
    "ocean": "linear-gradient(135deg, #0c1829 0%, #0f2b48 50%, #023e8a 100%)",
    "Deep Ocean": "linear-gradient(135deg, #0c1829 0%, #0f2b48 50%, #023e8a 100%)",
}


def categorize_bookmark(title: str, url: str) -> str:
    t = (title or "").lower()
    u = (url or "").lower()
    if any(
        k in t or k in u
        for k in (
            "youtube", "twitch", "netflix", "spotify", "tiktok", "instagram",
            "facebook", "twitter", "reddit", "discord", "whatsapp", "telegram",
        )
    ):
        return "social"
    if any(
        k in t or k in u
        for k in (
            "github", "gitlab", "stackoverflow", "tor", "api", "dev",
            "postman", "chatgpt", "openai", "huggingface", "docker", "code",
        )
    ):
        return "dev"
    if any(
        k in t or k in u
        for k in (
            "wikipedia", "docs", "google", "notion", "trello", "drive",
            "gmail", "office", "slack", "figma", "zoom", "meet",
        )
    ):
        return "work"
    return "favorites"


def _load_logo_b64() -> str:
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, "assets", "xbrowser_logo.png"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), "_internal", "assets", "xbrowser_logo.png"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), "assets", "xbrowser_logo.png"))

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(base_dir, "assets", "xbrowser_logo.png"))

    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    return base64.b64encode(f.read()).decode("utf-8")
            except Exception:
                pass
    return ""


_LOGO_B64 = _load_logo_b64()

SPEED_DIAL_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <title>XBrowser - Start Page</title>
    <style>
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
        }
        body {
            background: {BG_STYLE};
            color: {TEXT_COLOR};
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 40px 20px;
            overflow-x: hidden;
            position: relative;
        }
        .container {
            width: 100%;
            max-width: 980px;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 28px;
            z-index: 2;
        }
        /* Human-Crafted Minimalist Header */
        .brand {
            display: flex;
            align-items: center;
            gap: 14px;
            margin-top: 14px;
        }
        .brand-icon {
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .brand-name {
            font-size: 24px;
            font-weight: 700;
            letter-spacing: -0.3px;
            color: {TEXT_COLOR};
            user-select: none;
        }

        .control-btn {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            background: {CARD_BG};
            backdrop-filter: blur(10px);
            border: 1px solid {CARD_BORDER};
            border-radius: 18px;
            color: {SUB_TEXT_COLOR};
            padding: 6px 14px;
            font-size: 12px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.18s ease;
            white-space: nowrap;
            height: 32px;
            box-sizing: border-box;
        }
        .control-btn:hover {
            background: rgba(2, 132, 199, 0.15);
            color: {TEXT_COLOR};
            border-color: #0284c7;
        }
        .control-btn.control-btn-primary {
            background: rgba(2, 132, 199, 0.2);
            border-color: rgba(2, 132, 199, 0.45);
            color: #38bdf8;
            font-weight: 600;
        }
        .control-btn.control-btn-primary:hover {
            background: #0284c7;
            color: #ffffff;
            border-color: #0284c7;
            box-shadow: 0 2px 10px rgba(2, 132, 199, 0.35);
        }

        /* Search Section */
        .search-box {
            width: 100%;
            max-width: 640px;
            background: {SEARCH_BG};
            backdrop-filter: blur(12px);
            border: 1px solid {SEARCH_BORDER};
            border-radius: 28px;
            padding: 8px 18px;
            display: flex;
            align-items: center;
            gap: 12px;
            box-shadow: 0 6px 24px rgba(0, 0, 0, 0.2);
            transition: all 0.2s ease;
        }
        .search-box:focus-within {
            border-color: #0284c7;
            box-shadow: 0 0 16px rgba(2, 132, 199, 0.3);
        }
        .search-input {
            flex: 1;
            background: transparent;
            border: none;
            outline: none;
            color: {TEXT_COLOR};
            font-size: 14px;
        }
        .search-input::placeholder {
            color: {SUB_TEXT_COLOR};
        }
        .search-btn {
            background: #0284c7;
            color: white;
            border: none;
            border-radius: 20px;
            padding: 7px 18px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            transition: background 0.2s;
        }
        .search-btn:hover {
            background: #0369a1;
        }

        /* Speed Dial Header & Toolbar */
        .speed-dial-section {
            width: 100%;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }
        .section-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
            width: 100%;
        }
        .header-left {
            display: flex;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
        }
        .section-title {
            font-size: 11px;
            font-weight: 700;
            color: {SUB_TEXT_COLOR};
            letter-spacing: 0.8px;
            text-transform: uppercase;
            white-space: nowrap;
            user-select: none;
            opacity: 0.85;
        }
        .header-actions {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-shrink: 0;
        }
        .tiles-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(115px, 1fr));
            gap: 16px;
            width: 100%;
        }
        .tile-wrapper {
            position: relative;
            padding: 4px;
        }
        .tile {
            background: {CARD_BG};
            backdrop-filter: blur(6px);
            border: 1px solid {CARD_BORDER};
            border-radius: 14px;
            padding: 16px 10px;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 10px;
            text-decoration: none;
            color: {TEXT_COLOR};
            transition: all 0.2s ease;
            cursor: pointer;
            height: 100%;
        }
        .tile:hover {
            transform: translateY(-2px);
            border-color: rgba(2, 132, 199, 0.4);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
        }
        .tile-icon {
            width: 48px;
            height: 48px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: {ICON_BG};
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
            overflow: hidden;
        }
        .tile-title {
            font-size: 12px;
            font-weight: 600;
            color: {TEXT_COLOR};
            text-align: center;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 100%;
        }
        .tile-delete-btn {
            position: absolute;
            top: 0px;
            right: 0px;
            width: 20px;
            height: 20px;
            background: #ef4444;
            color: white;
            border-radius: 50%;
            display: none;
            align-items: center;
            justify-content: center;
            font-size: 13px;
            line-height: 1;
            font-weight: bold;
            cursor: pointer;
            border: 2px solid {DELETE_BORDER};
            z-index: 10;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
            transition: all 0.15s ease;
        }
        .tile-wrapper:hover .tile-delete-btn {
            display: flex;
        }
        .tile-delete-btn:hover {
            transform: scale(1.15);
            background: #dc2626;
        }
        .add-tile-btn {
            border: 2px dashed {CARD_BORDER};
            background: rgba(148, 163, 184, 0.08);
        }
        .add-tile-btn:hover {
            border-color: #0284c7;
            background: rgba(2, 132, 199, 0.12);
        }

        /* Modal Form */
        .modal-overlay {
            position: fixed;
            top: 0; left: 0; width: 100vw; height: 100vh;
            background: rgba(0, 0, 0, 0.7);
            backdrop-filter: blur(6px);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 999;
        }
        .modal-card {
            background: {MODAL_BG};
            border: 1px solid #0284c7;
            border-radius: 16px;
            padding: 24px;
            width: 380px;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
            display: flex;
            flex-direction: column;
            gap: 16px;
        }
        .modal-title {
            font-size: 16px;
            font-weight: bold;
            color: {TEXT_COLOR};
        }
        .modal-input {
            background: {INPUT_BG};
            border: 1px solid {INPUT_BORDER};
            border-radius: 8px;
            color: {TEXT_COLOR};
            padding: 10px 14px;
            font-size: 13px;
            outline: none;
        }
        .modal-input:focus {
            border-color: #0284c7;
        }
        .modal-actions {
            display: flex;
            justify-content: flex-end;
            gap: 10px;
        }
        .category-tabs {
            display: inline-flex;
            align-items: center;
            background: {CARD_BG};
            backdrop-filter: blur(12px);
            border: 1px solid {CARD_BORDER};
            border-radius: 20px;
            padding: 3px;
            gap: 2px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        }
        .cat-tab {
            background: transparent;
            border: none;
            border-radius: 16px;
            color: {SUB_TEXT_COLOR};
            padding: 5px 13px;
            font-size: 12px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.18s ease;
            white-space: nowrap;
            outline: none;
            user-select: none;
        }
        .cat-tab:hover {
            color: {TEXT_COLOR};
            background: rgba(2, 132, 199, 0.12);
        }
        .cat-tab.active {
            background: #0284c7;
            color: #ffffff;
            font-weight: 600;
            box-shadow: 0 2px 8px rgba(2, 132, 199, 0.35);
        }
        .wp-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
            gap: 8px;
            margin-top: 6px;
        }
        .wp-choice-btn {
            background: {INPUT_BG};
            border: 1px solid {INPUT_BORDER};
            color: {TEXT_COLOR};
            border-radius: 8px;
            padding: 8px 10px;
            font-size: 11px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s ease;
        }
        .wp-choice-btn:hover {
            background: #0284c7;
            color: #ffffff;
            border-color: #0284c7;
        }
    </style>
</head>
<body>
    {VIDEO_ELEMENT}
    <div class="container">
        <!-- Minimalist Browser Header -->
        <div class="brand">
            <div class="brand-icon">
                {BRAND_ICON_HTML}
            </div>
            <div class="brand-name">XBrowser</div>
        </div>

        <!-- Search Bar -->
        <form class="search-box" id="searchForm" onsubmit="return handleSearch(event)">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="{SUB_TEXT_COLOR}" stroke-width="2" stroke-linecap="round">
                <circle cx="11" cy="11" r="8"/>
                <path d="M21 21l-4.35-4.35"/>
            </svg>
            <input type="text" id="searchInput" class="search-input" placeholder="Cari di web dengan {SEARCH_ENGINE_NAME} atau ketik URL..." autofocus>
            <button type="submit" class="search-btn">Cari</button>
        </form>

        <!-- Speed Dial Section -->
        <div class="speed-dial-section">
            <div class="section-header">
                <div class="header-left">
                    <div class="section-title">SPEED DIAL SHORTCUTS</div>
                    <div class="category-tabs">
                        <button class="cat-tab {ACTIVE_ALL}" data-cat="all" onclick="filterCategory('all')">Semua</button>
                        <button class="cat-tab {ACTIVE_FAVORITES}" data-cat="favorites" onclick="filterCategory('favorites')">Favorit</button>
                        <button class="cat-tab {ACTIVE_SOCIAL}" data-cat="social" onclick="filterCategory('social')">Sosial & Hiburan</button>
                        <button class="cat-tab {ACTIVE_DEV}" data-cat="dev" onclick="filterCategory('dev')">SI/TI & Dev</button>
                        <button class="cat-tab {ACTIVE_WORK}" data-cat="work" onclick="filterCategory('work')">Kerja & Belajar</button>
                    </div>
                </div>
                <div class="header-actions">
                    <button class="control-btn" onclick="openWallpaperModal()" title="Kustomisasi wallpaper dan efek latar">
                        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
                            <circle cx="8.5" cy="8.5" r="1.5"/>
                            <polyline points="21 15 16 10 5 21"/>
                        </svg>
                        <span>Wallpaper & Efek</span>
                    </button>
                    <button class="control-btn control-btn-primary" onclick="openAddModal()" title="Tambah situs ke Speed Dial">
                        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
                            <line x1="12" y1="5" x2="12" y2="19"/>
                            <line x1="5" y1="12" x2="19" y2="12"/>
                        </svg>
                        <span>Tambah Pintasan</span>
                    </button>
                </div>
            </div>

            <div class="tiles-grid">
                {SPEED_DIAL_TILES}
                <!-- Add shortcut tile -->
                <div class="tile-wrapper" data-category="all">
                    <div class="tile add-tile-btn" onclick="openAddModal()">
                        <div class="tile-icon" style="background:transparent; box-shadow:none;">
                            <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round">
                                <line x1="12" y1="5" x2="12" y2="19"/>
                                <line x1="5" y1="12" x2="19" y2="12"/>
                            </svg>
                        </div>
                        <div class="tile-title" style="color:#38bdf8;">Tambah</div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal Wallpaper & Visual Effects -->
    <div class="modal-overlay" id="wallpaperModal" onclick="if (event.target === this) closeWallpaperModal()">
        <div class="modal-card" style="width: 440px;">
            <div class="modal-title">Pilih Wallpaper & Efek Latar</div>

            <div style="font-size: 11px; font-weight: bold; color: {SUB_TEXT_COLOR}; margin-top: 4px;">PRESET GRADIENT SOLID</div>
            <div class="wp-grid">
                <button class="wp-choice-btn" onclick="setWallpaper('cyberpunk')">Cyberpunk</button>
                <button class="wp-choice-btn" onclick="setWallpaper('nord')">Nordic Dark</button>
                <button class="wp-choice-btn" onclick="setWallpaper('space')">Deep Space</button>
                <button class="wp-choice-btn" onclick="setWallpaper('sunset')">Sunset Neon</button>
                <button class="wp-choice-btn" onclick="setWallpaper('ocean')">Deep Ocean</button>
            </div>

            <div style="font-size: 11px; font-weight: bold; color: {SUB_TEXT_COLOR}; margin-top: 10px;">CUSTOM MEDIA LOKAL</div>
            <button class="wp-choice-btn" style="width:100%; text-align:center; padding: 10px;" onclick="chooseCustomMedia()">Pilih Berkas Gambar atau Video Lokal...</button>

            <div class="modal-actions" style="margin-top: 12px;">
                <button class="control-btn" onclick="closeWallpaperModal()">Tutup</button>
            </div>
        </div>
    </div>

    <!-- Modal Add Shortcut -->
    <div class="modal-overlay" id="addModal" onclick="if (event.target === this) closeAddModal()">
        <div class="modal-card">
            <div class="modal-title">Tambah Pintasan Baru</div>
            <div id="modalError" style="color:#ef4444; font-size:12px; margin-bottom:-4px; display:none;">Nama dan URL harus diisi!</div>
            <input type="text" id="modalTitle" class="modal-input" placeholder="Nama Situs (contoh: YouTube)">
            <input type="text" id="modalUrl" class="modal-input" placeholder="URL Situs (contoh: https://youtube.com)">
            <select id="modalCategory" class="modal-input" style="cursor:pointer;">
                <option value="favorites">Kategori: Favorit</option>
                <option value="social">Kategori: Sosial & Hiburan</option>
                <option value="dev">Kategori: SI/TI & Dev</option>
                <option value="work">Kategori: Kerja & Belajar</option>
            </select>
            <div class="modal-actions">
                <button class="control-btn" onclick="closeAddModal()">Batal</button>
                <button class="control-btn" style="background:#0284c7; color:white; border-color:#0284c7;" onclick="saveShortcut()">Simpan</button>
            </div>
        </div>
    </div>

    <!-- Modal Confirm Delete Shortcut -->
    <div class="modal-overlay" id="confirmDeleteModal" onclick="if (event.target === this) closeDeleteModal()">
        <div class="modal-card">
            <div class="modal-title">Hapus Pintasan</div>
            <div id="confirmDeleteMsg" style="color:{SUB_TEXT_COLOR}; font-size:14px; line-height:1.5;">
                Apakah Anda yakin ingin menghapus pintasan ini dari Speed Dial?
            </div>
            <div class="modal-actions" style="margin-top:6px;">
                <button class="control-btn" onclick="closeDeleteModal()">Batal</button>
                <button class="control-btn" style="background:#ef4444; color:white; border-color:#dc2626;" onclick="confirmDeleteShortcut()">Hapus</button>
            </div>
        </div>
    </div>

    <script>
        function handleSearch(e) {
            e.preventDefault();
            const q = document.getElementById('searchInput').value.trim();
            if (!q) return false;
            if (q.startsWith('http://') || q.startsWith('https://') || q.endsWith('.com') || q.endsWith('.org') || q.endsWith('.onion') || q.endsWith('.net') || q.endsWith('.io')) {
                window.location.href = q.startsWith('http') ? q : 'https://' + q;
            } else {
                const searchTemplate = '{SEARCH_QUERY_URL}';
                window.location.href = searchTemplate.replace('{query}', encodeURIComponent(q));
            }
            return false;
        }

        function openAddModal() {
            const err = document.getElementById('modalError');
            if (err) err.style.display = 'none';
            document.getElementById('modalTitle').value = '';
            document.getElementById('modalUrl').value = '';
            document.getElementById('addModal').style.display = 'flex';
            document.getElementById('modalTitle').focus();
        }

        function closeAddModal() {
            document.getElementById('addModal').style.display = 'none';
        }

        function saveShortcut() {
            const title = document.getElementById('modalTitle').value.trim();
            let url = document.getElementById('modalUrl').value.trim();
            const catEl = document.getElementById('modalCategory');
            const cat = catEl ? catEl.value : 'favorites';
            const err = document.getElementById('modalError');
            if (!title || !url) {
                if (err) {
                    err.style.display = 'block';
                    err.innerText = 'Nama dan URL situs harus diisi!';
                }
                return;
            }
            if (err) err.style.display = 'none';
            if (!url.startsWith('http://') && !url.startsWith('https://')) {
                url = 'https://' + url;
            }
            closeAddModal();
            window.location.href = 'xbrowser://add-bookmark?title=' + encodeURIComponent(title) + '&url=' + encodeURIComponent(url) + '&category=' + encodeURIComponent(cat);
        }

        let pendingDeleteIndex = -1;

        function deleteShortcut(idx, event) {
            event.preventDefault();
            event.stopPropagation();
            pendingDeleteIndex = idx;
            const modal = document.getElementById('confirmDeleteModal');
            if (modal) {
                modal.style.display = 'flex';
            } else if (confirm('Hapus pintasan ini dari Speed Dial?')) {
                window.location.href = 'xbrowser://delete-bookmark?index=' + idx;
            }
        }

        function closeDeleteModal() {
            pendingDeleteIndex = -1;
            const modal = document.getElementById('confirmDeleteModal');
            if (modal) modal.style.display = 'none';
        }

        function confirmDeleteShortcut() {
            if (pendingDeleteIndex >= 0) {
                const idx = pendingDeleteIndex;
                closeDeleteModal();
                const wrappers = document.querySelectorAll('.tile-wrapper');
                if (wrappers && wrappers[idx]) {
                    wrappers[idx].style.transition = 'opacity 0.2s ease, transform 0.2s ease';
                    wrappers[idx].style.opacity = '0';
                    wrappers[idx].style.transform = 'scale(0.8)';
                }
                setTimeout(function() {
                    window.location.href = 'xbrowser://delete-bookmark?index=' + idx;
                }, 40);
            }
        }

        window.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                closeAddModal();
                closeDeleteModal();
                closeWallpaperModal();
            }
        });

        function openAppearanceStudio() {
            window.location.href = 'xbrowser://open-appearance';
        }

        function openWallpaperModal() {
            const m = document.getElementById('wallpaperModal');
            if (m) m.style.display = 'flex';
        }

        function closeWallpaperModal() {
            const m = document.getElementById('wallpaperModal');
            if (m) m.style.display = 'none';
        }

        function setWallpaper(mode) {
            closeWallpaperModal();
            window.location.href = 'xbrowser://set-wallpaper?mode=' + encodeURIComponent(mode);
        }

        function chooseCustomMedia() {
            closeWallpaperModal();
            window.location.href = 'xbrowser://choose-wallpaper';
        }

        function filterCategory(cat) {
            document.querySelectorAll('.cat-tab').forEach(t => {
                if (t.getAttribute('data-cat') === cat) {
                    t.classList.add('active');
                } else {
                    t.classList.remove('active');
                }
            });
            document.querySelectorAll('.tile-wrapper').forEach(w => {
                const tileCat = w.getAttribute('data-category') || 'favorites';
                if (cat === 'all' || tileCat === 'all' || tileCat === cat) {
                    w.style.display = '';
                } else {
                    w.style.display = 'none';
                }
            });
            // Persist active category
            fetch('xbrowser://set-speeddial-category?cat=' + encodeURIComponent(cat)).catch(() => {});
        }
    </script>
</body>
</html>
"""

_BRAND_SVG_FALLBACK = """<svg viewBox="0 0 36 36" width="36" height="36" fill="none">
                    <rect width="36" height="36" rx="10" fill="{ICON_BG}" stroke="{CARD_BORDER}" stroke-width="1.2"/>
                    <path d="M11 11l14 14M25 11L11 25" stroke="{TEXT_COLOR}" stroke-width="2.8" stroke-linecap="round"/>
                </svg>"""

TILE_SVGS = {
    "DuckDuckGo": f'<img src="{BRAND_ICONS_DATA_URI["DuckDuckGo"]}" width="32" height="32" alt="DuckDuckGo" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Brave Search": f'<img src="{BRAND_ICONS_DATA_URI["Brave"]}" width="32" height="32" alt="Brave" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Brave": f'<img src="{BRAND_ICONS_DATA_URI["Brave"]}" width="32" height="32" alt="Brave" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Tor Project": f'<img src="{BRAND_ICONS_DATA_URI["Tor"]}" width="32" height="32" alt="Tor" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Tor": f'<img src="{BRAND_ICONS_DATA_URI["Tor"]}" width="32" height="32" alt="Tor" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Wikipedia": f'<img src="{BRAND_ICONS_DATA_URI["Wikipedia"]}" width="32" height="32" alt="Wikipedia" style="object-fit:contain; display:block; pointer-events:none;" />',
    "YouTube": f'<img src="{BRAND_ICONS_DATA_URI["YouTube"]}" width="32" height="32" alt="YouTube" style="object-fit:contain; display:block; pointer-events:none;" />',
    "GitHub": f'<img src="{BRAND_ICONS_DATA_URI["GitHub"]}" width="32" height="32" alt="GitHub" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Reddit": f'<img src="{BRAND_ICONS_DATA_URI["Reddit"]}" width="32" height="32" alt="Reddit" style="object-fit:contain; display:block; pointer-events:none;" />',
    "Google": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#FFFFFF"/><path d="M23.6 16.3c0-.6-.05-1.1-.15-1.7H16v3.2h4.3c-.2 1-.7 1.8-1.6 2.4v2h2.6c1.5-1.4 2.3-3.4 2.3-5.9z" fill="#4285F4"/><path d="M16 24c2.2 0 4-.7 5.3-2l-2.6-2c-.7.5-1.6.8-2.7.8-2.1 0-3.8-1.4-4.5-3.3H8.8v2.1C10.1 22.2 12.8 24 16 24z" fill="#34A853"/><path d="M11.5 17.5c-.2-.5-.3-1.1-.3-1.7s.1-1.2.3-1.7v-2.1H8.8c-.5 1.1-.8 2.3-.8 3.8s.3 2.7.8 3.8l2.7-2.1z" fill="#FBBC05"/><path d="M16 11.2c1.2 0 2.2.4 3.1 1.2l2.3-2.3C20 8.8 18.2 8 16 8 12.8 8 10.1 9.8 8.8 12.4l2.7 2.1c.7-1.9 2.4-3.3 4.5-3.3z" fill="#EA4335"/></svg>',
    "Twitter": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#000000"/><path d="M19.8 9h2.3l-5 5.7 5.9 7.8h-4.6l-3.6-4.7-4.1 4.7H8.4l5.3-6.1L8 9h4.7l3.3 4.3L19.8 9zm-.8 12.2h1.3L12.9 10.3h-1.4l7.5 10.9z" fill="#FFFFFF"/></svg>',
    "X": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#000000"/><path d="M19.8 9h2.3l-5 5.7 5.9 7.8h-4.6l-3.6-4.7-4.1 4.7H8.4l5.3-6.1L8 9h4.7l3.3 4.3L19.8 9zm-.8 12.2h1.3L12.9 10.3h-1.4l7.5 10.9z" fill="#FFFFFF"/></svg>',
    "Discord": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#5865F2"/><path d="M23.5 9.5a14.7 14.7 0 00-3.6-1.1c-.2.3-.3.7-.5 1-1.3-.2-2.7-.2-4-.2-.4-.3-.5-.7-.7-1a14.7 14.7 0 00-3.6 1.1c-2.3 3.4-2.9 6.7-2.6 10 1.5 1.1 3 1.8 4.4 2.2.4-.5.7-1 1-1.6-.5-.2-1-.4-1.5-.7.1-.1.2-.2.4-.3 2.9 1.3 6 1.3 8.9 0 .1.1.2.2.4.3-.5.3-1 .5-1.5.7.3.6.6 1.1 1 1.6 1.5-.4 3-1.1 4.4-2.2.4-3.8-.6-7.1-2.6-10zM13.2 16.5c-.8 0-1.5-.7-1.5-1.6 0-.9.7-1.6 1.5-1.6.9 0 1.6.7 1.5 1.6 0 .9-.7 1.6-1.5 1.6zm5.6 0c-.8 0-1.5-.7-1.5-1.6 0-.9.7-1.6 1.5-1.6.9 0 1.6.7 1.5 1.6 0 .9-.6 1.6-1.5 1.6z" fill="#FFFFFF"/></svg>',
    "Instagram": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><defs><radialGradient id="igG" cx="30%" cy="107%" r="150%"><stop offset="0%" stop-color="#fdf497"/><stop offset="5%" stop-color="#fdf497"/><stop offset="45%" stop-color="#fd5949"/><stop offset="60%" stop-color="#d6249f"/><stop offset="90%" stop-color="#285AEB"/></radialGradient></defs><rect width="32" height="32" rx="8" fill="url(#igG)"/><rect x="6.5" y="6.5" width="19" height="19" rx="5.5" stroke="#FFFFFF" stroke-width="2" fill="none"/><circle cx="16" cy="16" r="4.5" stroke="#FFFFFF" stroke-width="2" fill="none"/><circle cx="21.5" cy="10.5" r="1.2" fill="#FFFFFF"/></svg>',
    "Facebook": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="15" fill="#1877F2"/><path d="M19 16.5h-2.5V26h-4v-9.5H10v-3.5h2.5V10.5c0-2.5 1.5-4 3.8-4 1.1 0 2.3.2 2.3.2v2.5h-1.3c-1.2 0-1.6.8-1.6 1.6V13H19l-.5 3.5z" fill="#FFFFFF"/></svg>',
    "TikTok": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#000000"/><path d="M19.5 8c.7 1.2 1.8 2.1 3.1 2.4V13c-1.2 0-2.3-.4-3.1-1.1V18c0 3.3-2.7 6-6 6s-6-2.7-6-6 2.7-6 6-6c.3 0 .7 0 1 .1v3c-.3-.1-.7-.1-1-.1-1.7 0-3 1.3-3 3s1.3 3 3 3 3-1.3 3-3V6h3.1c0 .7.3 1.4.9 2z" fill="#25F4EE"/><path d="M20 7.5c.7 1.2 1.8 2.1 3.1 2.4V12.5c-1.2 0-2.3-.4-3.1-1.1v6.1c0 3.3-2.7 6-6 6s-6-2.7-6-6 2.7-6 6-6c.3 0 .7 0 1 .1v3c-.3-.1-.7-.1-1-.1-1.7 0-3 1.3-3 3s1.3 3 3 3 3-1.3 3-3V5.5h3.1c0 .7.3 1.4.9 2z" fill="#FE2C55" style="mix-blend-mode:screen;"/></svg>',
    "Twitch": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#9146FF"/><path d="M7 6l2-2h14l3 3v13l-4 4h-3.5l-2.5 2.5H13V24H9L7 22V6zm15 11V8h-2v9h2zm-5 0V8h-2v9h2z" fill="#FFFFFF"/></svg>',
    "Spotify": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="15" fill="#1DB954"/><path d="M22.5 13.8c-3.6-2.1-9.5-2.3-12.9-1.3-.5.2-1.1-.1-1.3-.7-.2-.5.1-1.1.7-1.3 4-1.2 10.5-1 14.6 1.4.5.3.7.9.4 1.4-.3.5-.9.7-1.5.5zm-.4 3.4c-.3.4-.8.6-1.3.3-3-1.8-7.5-2.4-11-1.3-.5.1-1-.2-1.2-.6-.1-.5.2-1 .6-1.2 4.1-1.2 9.1-.6 12.6 1.5.4.3.5.9.3 1.3zm-1.3 3.3c-.2.3-.7.4-1 .2-2.6-1.6-5.9-1.9-9.8-1.1-.4.1-.7-.2-.8-.6-.1-.4.2-.7.6-.8 4.3-.9 7.9-.5 10.8 1.3.4.2.4.7.2 1z" fill="#121212"/></svg>',
    "Netflix": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#141414"/><path d="M10 7h3v18h-3V7zm9 0h3v18h-3V7z" fill="#B81D24"/><path d="M10 7h3.2l5.8 18h-3.2L10 7z" fill="#E50914"/></svg>',
    "ChatGPT": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#10A37F"/><circle cx="16" cy="16" r="8.5" stroke="#FFFFFF" stroke-width="1.8" fill="none"/><path d="M16 10v12M10.8 13l10.4 6M10.8 19l10.4-6" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round"/></svg>',
    "OpenAI": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#10A37F"/><circle cx="16" cy="16" r="8.5" stroke="#FFFFFF" stroke-width="1.8" fill="none"/><path d="M16 10v12M10.8 13l10.4 6M10.8 19l10.4-6" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round"/></svg>',
    "Telegram": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="15" fill="#24A1DE"/><path d="M7 15.5l14-5.5c.6-.2 1.3.2 1.1.9l-2.4 11.2c-.2.8-.9 1-1.5.6l-4.1-3-2 1.9c-.2.2-.4.4-.8.4l.3-4.2 7.7-7c.3-.3 0-.5-.4-.2L10 18.5l-3-.9z" fill="#FFFFFF"/></svg>',
    "WhatsApp": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="15" fill="#25D366"/><path d="M23 16c0 3.9-3.1 7-7 7-1.2 0-2.4-.3-3.4-.9L8 23l1-4.4c-.7-1.1-1-2.3-1-3.6 0-3.9 3.1-7 7-7s7 3.1 7 7zm-3.6 2.1c-.2-.1-1.2-.6-1.4-.7-.2-.1-.3-.1-.4.1-.1.2-.5.7-.6.8-.1.1-.2.2-.4.1-.2-.1-.9-.3-1.7-1.1-.6-.6-1.1-1.3-1.2-1.5-.1-.2 0-.4.1-.5.1-.1.2-.2.3-.4.1-.1.1-.2.2-.3 0-.1 0-.2-.1-.3-.1-.1-.4-1.1-.6-1.5-.2-.4-.4-.3-.5-.3h-.4c-.1 0-.4.1-.6.3-.2.2-.8.8-.8 2 0 1.1.8 2.2.9 2.4.1.2 1.6 2.5 4 3.5.6.2 1 .4 1.4.5.6.2 1.1.2 1.5.1.5-.1 1.4-.6 1.6-1.1.2-.6.2-1.1.1-1.2-.1-.1-.3-.2-.5-.3z" fill="#FFFFFF"/></svg>',
    "Amazon": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#131921"/><path d="M18.8 19c-3.5 2.6-8.6 1.4-11.8-.7-.2-.2 0-.4.3-.3 3.3 1.9 8.2 2.3 11.3-.2.4-.3.6.1.2.5zm1.5-1.1c-.2-.3-1.6-.2-2.4-.1-.2 0-.3-.2-.1-.3 1.1-.8 3-.6 3.1-.4.2.3-.2 2.2-1.3 3-.2.1-.3 0-.3-.2.3-.7.9-1.7 1-2z" fill="#FF9900"/><path d="M14.5 9.5c-2.4 0-4.3 1.1-4.3 3.5 0 1.9 1.4 2.8 2.8 2.8 1.4 0 2.4-.8 2.8-1.5v1.2h2.2v-4.5c0-2-1.3-3.5-3.5-3.5zm-.1 6.5c-1.3 0-2.2-.8-2.2-2 0-1.3.9-2 2.3-2 1.2 0 2 .7 2.2 1.6-.2 1.4-1.2 2.4-2.3 2.4z" fill="#FFFFFF"/></svg>',
    "LinkedIn": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><rect width="32" height="32" rx="7" fill="#0A66C2"/><path d="M9 12h3v11H9V12zm1.5-4.5a1.7 1.7 0 110 3.4 1.7 1.7 0 010-3.4zM14 12h2.9v1.5h.1c.4-.8 1.5-1.7 3.1-1.7 3.3 0 3.9 2.2 3.9 5v6.2h-3v-5.5c0-1.3 0-3-1.8-3s-2.1 1.4-2.1 2.9V23H14V12z" fill="#FFFFFF"/></svg>',
    "Pinterest": '<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="15" fill="#E60023"/><path d="M16 7c-4.4 0-8 3.6-8 8 0 3.4 2.1 6.3 5.1 7.4-.1-.6-.1-1.6 0-2.3l1.4-6s-.4-.7-.4-1.8c0-1.7 1-3 2.2-3 1 0 1.5.8 1.5 1.7 0 1-.7 2.6-1 4-.3 1.2.6 2.2 1.8 2.2 2.2 0 3.9-2.3 3.9-5.6 0-2.9-2.1-5-5.1-5-3.5 0-5.5 2.6-5.5 5.3 0 1.1.4 2.2 1 2.8.1.1.1.2.1.3l-.4 1.5c-.1.2-.2.3-.4.2-1.4-.7-2.3-2.8-2.3-4.5 0-3.7 2.7-7.1 7.7-7.1 4.1 0 7.2 2.9 7.2 6.8 0 4-2.5 7.3-6 7.3-1.2 0-2.3-.6-2.7-1.3l-.7 2.8c-.3 1-1 2.3-1.5 3.1 1 .3 2.1.5 3.2.5 4.4 0 8-3.6 8-8s-3.6-8-8-8z" fill="#FFFFFF"/></svg>',
    "Default": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
}


def generate_speed_dial_html() -> str:
    settings = SettingsManager()
    is_dark = settings.get("general", "dark_mode", True)
    wp_name = settings.get("appearance", "wallpaper", "Cyberpunk")
    custom_path = settings.get("appearance", "custom_wallpaper_path", "")
    selected_category = settings.get("appearance", "selected_category", "all")
    engine_name = settings.get("general", "search_engine", "Google")
    search_url_template = SEARCH_ENGINES.get(engine_name, "https://www.google.com/search?q={query}")

    wp_name_str = str(wp_name).lower()
    if wp_name_str in ("dynamic_stars", "dynamic_matrix", "dynamic_aurora"):
        wp_name = "Cyberpunk"
        wp_name_str = "cyberpunk"

    video_element = ""
    is_light_bg = False

    if custom_path and os.path.exists(custom_path):
        clean_p = html.escape(custom_path.replace("\\", "/"), quote=True)
        css_p = clean_p.replace("'", "%27").replace("(", "%28").replace(")", "%29")
        ext = os.path.splitext(custom_path)[1].lower()
        if ext in (".mp4", ".webm", ".mkv", ".avi"):
            video_element = (
                '<video id="dynamicVideo" autoplay loop muted playsinline '
                'style="position:fixed; top:0; left:0; width:100vw; height:100vh; object-fit:cover; z-index:0; pointer-events:none;">\n'
                f'                <source src="file:///{clean_p}" type="video/mp4">\n'
                '            </video>\n'
                '            <div style="position:fixed; top:0; left:0; width:100vw; height:100vh; background:rgba(15,23,42,0.6); z-index:1; pointer-events:none;"></div>'
            )
            bg_style = "#070b14"
            is_light_bg = False
        else:
            overlay = (
                "rgba(15, 23, 42, 0.75), rgba(15, 23, 42, 0.85)"
                if is_dark
                else "rgba(248, 250, 252, 0.75), rgba(248, 250, 252, 0.85)"
            )
            bg_style = f"linear-gradient({overlay}), url('file:///{css_p}') center/cover no-repeat fixed"
            is_light_bg = not is_dark
    elif not is_dark:
        is_light_bg = True
        bg_style = "linear-gradient(135deg, #f8fafc 0%, #e2e8f0 50%, #cbd5e1 100%)"
    else:
        bg_style = WALLPAPER_STYLES.get(wp_name) or WALLPAPER_STYLES.get(wp_name_str) or WALLPAPER_STYLES["cyberpunk"]
        is_light_bg = False

    if is_light_bg:
        text_color = "#0f172a"
        sub_text_color = "#334155"
        card_bg = "#ffffff"
        card_border = "#e2e8f0"
        icon_bg = "#f8fafc"
        delete_border = "#ffffff"
        search_bg = "#ffffff"
        search_border = "#cbd5e1"
        modal_bg = "#ffffff"
        input_bg = "#f8fafc"
        input_border = "#cbd5e1"
    else:
        text_color = "#f8fafc"
        sub_text_color = "#94a3b8"
        card_bg = "rgba(30, 41, 59, 0.65)"
        card_border = "rgba(255, 255, 255, 0.1)"
        icon_bg = "#1e293b"
        delete_border = "#1e293b"
        search_bg = "rgba(30, 41, 59, 0.7)"
        search_border = "rgba(255, 255, 255, 0.14)"
        modal_bg = "#0f172a"
        input_bg = "#1e293b"
        input_border = "#334155"

    bookmarks = settings.get("bookmarks") or []
    tiles_html = []

    for idx, bm in enumerate(bookmarks):
        title = bm.get("title", "Shortcut")
        raw_url = str(bm.get("url", "#")).strip()
        clean_url_lower = raw_url.lower()
        if clean_url_lower.startswith(("http://", "https://")) or clean_url_lower == "#":
            safe_url = raw_url
        elif clean_url_lower.startswith(("javascript:", "data:", "vbscript:", "file:", "xbrowser:")):
            safe_url = "#"
        else:
            safe_url = "https://" + raw_url.lstrip("/")

        safe_title = html.escape(title)
        safe_url_attr = html.escape(safe_url, quote=True)
        svg_icon = None

        title_lower = title.lower().strip()
        title_words = set(title_lower.replace("-", " ").replace("_", " ").split())
        url_lower = safe_url.lower().strip()
        try:
            parsed_domain = urllib.parse.urlparse(safe_url).netloc.lower()
        except Exception:
            parsed_domain = ""

        for brand_key, brand_svg in TILE_SVGS.items():
            if brand_key == "Default":
                continue
            b_key = brand_key.lower()
            if len(b_key) <= 2:
                if b_key == title_lower or b_key in title_words or (parsed_domain and b_key in parsed_domain.split(".")):
                    svg_icon = brand_svg
                    break
            elif b_key in title_lower or b_key in url_lower:
                svg_icon = brand_svg
                break

        if not svg_icon:
            try:
                parsed_url = urllib.parse.urlparse(safe_url)
                netloc = parsed_url.netloc or parsed_url.path
                if netloc and "." in netloc:
                    domain = netloc.split(":")[0]
                    safe_domain = html.escape(domain, quote=True)
                    default_svg = TILE_SVGS["Default"]
                    svg_icon = (
                        f'<img src="https://www.google.com/s2/favicons?domain={safe_domain}&sz=64" '
                        f'width="28" height="28" style="border-radius:6px; object-fit:contain;" '
                        f'onerror="this.style.display=\'none\'; this.nextElementSibling.style.display=\'block\';">'
                        f'<div style="display:none;">{default_svg}</div>'
                    )
            except Exception:
                pass

        if not svg_icon:
            svg_icon = TILE_SVGS["Default"]

        cat = bm.get("category") or categorize_bookmark(title, safe_url)
        safe_cat = html.escape(str(cat), quote=True)
        disp_style = "" if (selected_category == "all" or cat == selected_category) else "display: none;"
        tiles_html.append(f"""
            <div class="tile-wrapper" data-category="{safe_cat}" style="{disp_style}">
                <div class="tile-delete-btn" onclick="deleteShortcut({idx}, event)" title="Hapus pintasan">&times;</div>
                <a href="{safe_url_attr}" class="tile">
                    <div class="tile-icon">{svg_icon}</div>
                    <div class="tile-title">{safe_title}</div>
                </a>
            </div>
        """)

    tiles_str = "\n".join(tiles_html)

    if _LOGO_B64:
        brand_icon_html = (
            f'<img src="data:image/png;base64,{_LOGO_B64}" width="44" height="44" '
            f'style="border-radius:11px; box-shadow: 0 3px 12px rgba(2,132,199,0.35); object-fit:cover;">'
        )
    else:
        brand_icon_html = _BRAND_SVG_FALLBACK

    html_content = SPEED_DIAL_HTML_TEMPLATE
    html_content = html_content.replace("{BRAND_ICON_HTML}", brand_icon_html)
    html_content = html_content.replace("{BG_STYLE}", bg_style)
    html_content = html_content.replace("{TEXT_COLOR}", text_color)
    html_content = html_content.replace("{SUB_TEXT_COLOR}", sub_text_color)
    html_content = html_content.replace("{CARD_BG}", card_bg)
    html_content = html_content.replace("{CARD_BORDER}", card_border)
    html_content = html_content.replace("{ICON_BG}", icon_bg)
    html_content = html_content.replace("{DELETE_BORDER}", delete_border)
    html_content = html_content.replace("{SEARCH_BG}", search_bg)
    html_content = html_content.replace("{SEARCH_BORDER}", search_border)
    html_content = html_content.replace("{MODAL_BG}", modal_bg)
    html_content = html_content.replace("{INPUT_BG}", input_bg)
    html_content = html_content.replace("{INPUT_BORDER}", input_border)
    html_content = html_content.replace("{SPEED_DIAL_TILES}", tiles_str)
    html_content = html_content.replace("{VIDEO_ELEMENT}", video_element)
    html_content = html_content.replace("{ACTIVE_ALL}", "active" if selected_category == "all" else "")
    html_content = html_content.replace("{ACTIVE_FAVORITES}", "active" if selected_category == "favorites" else "")
    html_content = html_content.replace("{ACTIVE_SOCIAL}", "active" if selected_category == "social" else "")
    html_content = html_content.replace("{ACTIVE_DEV}", "active" if selected_category == "dev" else "")
    html_content = html_content.replace("{ACTIVE_WORK}", "active" if selected_category == "work" else "")
    html_content = html_content.replace("{SEARCH_ENGINE_NAME}", html.escape(str(engine_name)))
    html_content = html_content.replace("{SEARCH_QUERY_URL}", html.escape(str(search_url_template), quote=True))
    return html_content
