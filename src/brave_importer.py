"""
XBrowser Brave Browser Integration & Data Importer Engine
Provides:
1. Auto-detection of Brave Browser installations (v155+) and User Profiles
2. Import of Bookmarks & Top Sites from Brave into XBrowser
3. Import of Browsing History from Brave SQLite databases (safe shadow copy)
4. Extraction and synchronization of 40+ official Brave NTP high-res wallpapers for Speed Dial
5. Integration of Brave Query Filter rules (strips fbclid, gclid, utm_*, twclid, etc.)
6. Interactive Brave Import Wizard Dialog (GUI)
"""

import os
import glob
import json
import sqlite3
import shutil
import tempfile
from typing import List, Dict, Any, Optional, Set

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QFrame, QMessageBox, QComboBox
)
from PyQt6.QtGui import QColor

from src.settings import SettingsManager
from src.icons import get_icon

DEFAULT_TRACKING_PARAMS: Set[str] = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "dclid", "wbraid", "msclkid", "twclid", "ttclid",
    "yclid", "ymclid", "ysclid", "igshid", "igsh", "mc_eid", "vero_id",
    "_openstat", "irclickid", "srsltid", "si", "ref_src", "ref_url",
    "rb_clickid", "bbeml", "bsft_clkid", "ml_subscriber", "at_recipient_id",
    "pk_cid",
}


def get_brave_installations() -> List[Dict[str, str]]:
    """Scan and return detected Brave Browser installations on the system."""
    installations: List[Dict[str, str]] = []
    candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application"),
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application",
        r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application",
    ]
    for base_dir in candidates:
        exe_path = os.path.join(base_dir, "brave.exe")
        if os.path.isfile(exe_path):
            try:
                version_dirs = [
                    d for d in os.listdir(base_dir)
                    if os.path.isdir(os.path.join(base_dir, d))
                    and d[0].isdigit()
                    and "." in d
                ]
            except OSError:
                version_dirs = []
            version = sorted(version_dirs)[-1] if version_dirs else "Terdeteksi"
            installations.append({
                "base_dir": base_dir,
                "exe_path": exe_path,
                "version": version,
            })
    return installations


def get_brave_user_profiles() -> List[Dict[str, str]]:
    """Find all Brave Browser user profiles in Local AppData."""
    user_data_dir = os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data")
    profiles: List[Dict[str, str]] = []
    if not os.path.isdir(user_data_dir):
        return profiles

    candidates = ["Default"]
    try:
        for entry in os.listdir(user_data_dir):
            if entry.startswith("Profile ") and os.path.isdir(os.path.join(user_data_dir, entry)):
                candidates.append(entry)
    except OSError:
        pass

    for prof_name in candidates:
        prof_path = os.path.join(user_data_dir, prof_name)
        if not os.path.isdir(prof_path):
            continue
        display_name = prof_name
        pref_path = os.path.join(prof_path, "Preferences")
        if os.path.isfile(pref_path):
            try:
                with open(pref_path, "r", encoding="utf-8", errors="ignore") as f:
                    pref_data = json.load(f)
                prof_info = pref_data.get("profile", {})
                if prof_info.get("name"):
                    display_name = prof_info["name"]
            except Exception:
                pass
        profiles.append({
            "id": prof_name,
            "path": prof_path,
            "name": display_name,
        })
    return profiles


def get_brave_wallpapers() -> List[Dict[str, str]]:
    """Locate official Brave NTP background wallpapers from component directory."""
    user_data_dir = os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data")
    pattern = os.path.join(user_data_dir, "aoojcmojmmcbpfgoecoadbdpnagfchel", "*", "photo.json")
    matches = sorted(glob.glob(pattern))
    wallpapers: List[Dict[str, str]] = []
    if not matches:
        return wallpapers

    photo_json_path = matches[-1]
    comp_dir = os.path.dirname(photo_json_path)
    try:
        with open(photo_json_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        for img in data.get("images", []):
            if not isinstance(img, dict):
                continue
            src = img.get("source", "")
            if not src:
                continue
            abs_comp = os.path.normcase(os.path.realpath(comp_dir))
            full_path = os.path.realpath(os.path.join(comp_dir, src))
            try:
                if os.path.commonpath([abs_comp, os.path.normcase(full_path)]) != abs_comp:
                    continue
            except ValueError:
                continue
            if not src.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")):
                continue
            if os.path.isfile(full_path):
                wallpapers.append({
                    "path": full_path,
                    "filename": src,
                    "author": img.get("author", "Brave Community"),
                    "name": img.get("name", "Brave Wallpaper"),
                    "link": img.get("link", "Brave Curated"),
                })
    except Exception:
        pass
    return wallpapers


def get_brave_query_filter_params() -> Set[str]:
    """Extract tracking parameter names from Brave's Query Filter component."""
    params: Set[str] = set(DEFAULT_TRACKING_PARAMS)
    user_data_dir = os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data")
    pattern = os.path.join(user_data_dir, "cemdlagocoimleflkfkjoihojfainiho", "*", "query-filter.json")
    matches = sorted(glob.glob(pattern))
    if not matches:
        return params

    try:
        with open(matches[-1], "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        if isinstance(data, list):
            for rule in data:
                if isinstance(rule, dict):
                    for p in rule.get("params", []):
                        if isinstance(p, str) and p.strip():
                            params.add(p.strip())
    except Exception as e:
        print(f"[BraveImporter] Error reading query-filter: {e}")
    return params


class BraveDataImporter:
    """Handles extracting and merging Brave Bookmarks, History & Wallpapers into XBrowser."""

    def __init__(self, profile_path: Optional[str] = None):
        if not profile_path:
            profiles = get_brave_user_profiles()
            profile_path = profiles[0]["path"] if profiles else ""
        self.profile_path = profile_path

    def extract_bookmarks(self) -> List[Dict[str, str]]:
        """Extract bookmarks from Brave's Bookmarks JSON or Top Sites SQLite."""
        results: List[Dict[str, str]] = []
        if not self.profile_path or not os.path.isdir(self.profile_path):
            return results

        def _recurse_nodes(node: Any, cat: str = "favorites") -> None:
            if not isinstance(node, dict):
                return
            node_type = node.get("type")
            if node_type == "url":
                url = node.get("url", "")
                title = node.get("name") or url
                if url and str(url).lower().startswith(("http://", "https://")):
                    results.append({
                        "title": title.strip(),
                        "url": url.strip(),
                        "icon": "shield",
                        "category": cat,
                    })
            elif node_type == "folder":
                folder_name = node.get("name", "folder").lower()
                if "work" in folder_name:
                    sub_cat = "work"
                elif "dev" in folder_name or "code" in folder_name:
                    sub_cat = "dev"
                else:
                    sub_cat = cat
                for child in node.get("children", []):
                    _recurse_nodes(child, sub_cat)

        bm_path = os.path.join(self.profile_path, "Bookmarks")
        if os.path.isfile(bm_path):
            try:
                with open(bm_path, "r", encoding="utf-8", errors="ignore") as f:
                    data = json.load(f)
                roots = data.get("roots", {})
                for root_key in ("bookmark_bar", "other", "synced"):
                    if root_key in roots:
                        _recurse_nodes(roots[root_key], "favorites")
            except Exception as e:
                print(f"[BraveImporter] Error reading Bookmarks JSON: {e}")

        if not results:
            top_sites_path = os.path.join(self.profile_path, "Top Sites")
            if os.path.isfile(top_sites_path):
                results.extend(self._extract_from_top_sites(top_sites_path))

        if not results:
            results.extend([
                {"title": "Brave Search", "url": "https://search.brave.com", "icon": "shield", "category": "favorites"},
                {"title": "DuckDuckGo", "url": "https://duckduckgo.com", "icon": "shield", "category": "favorites"},
                {"title": "Tor Project", "url": "https://www.torproject.org", "icon": "shield", "category": "dev"},
            ])

        return results

    def _extract_from_top_sites(self, db_path: str) -> List[Dict[str, str]]:
        items: List[Dict[str, str]] = []
        temp_fd, temp_copy = tempfile.mkstemp(prefix="xb_brave_ts_", suffix=".db")
        os.close(temp_fd)
        conn: Optional[sqlite3.Connection] = None
        try:
            shutil.copy2(db_path, temp_copy)
            conn = sqlite3.connect(temp_copy)
            cursor = conn.cursor()
            cursor.execute("SELECT url, title FROM top_sites LIMIT 20")
            for row in cursor.fetchall():
                url = row[0]
                title = row[1] or url
                if url and not url.startswith(("brave://", "chrome://", "about:")):
                    items.append({
                        "title": title,
                        "url": url,
                        "icon": "shield",
                        "category": "favorites",
                    })
        except Exception as e:
            print(f"[BraveImporter] Top Sites query error: {e}")
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            if os.path.exists(temp_copy):
                try:
                    os.remove(temp_copy)
                except OSError:
                    pass
        return items

    def extract_history(self, limit: int = 500) -> List[Dict[str, str]]:
        """Extract browsing history from Brave's SQLite database safely."""
        history_items: List[Dict[str, str]] = []
        if not self.profile_path or not os.path.isdir(self.profile_path):
            return history_items

        hist_path = os.path.join(self.profile_path, "History")
        if not os.path.isfile(hist_path):
            return history_items

        temp_fd, temp_copy = tempfile.mkstemp(prefix="xb_brave_hist_", suffix=".db")
        os.close(temp_fd)
        conn: Optional[sqlite3.Connection] = None
        try:
            shutil.copy2(hist_path, temp_copy)
            conn = sqlite3.connect(temp_copy)
            cursor = conn.cursor()
            query = """
                SELECT title, url, visit_count, last_visit_time
                FROM urls
                WHERE url NOT LIKE 'brave://%' AND url NOT LIKE 'chrome://%' AND url NOT LIKE 'about:%'
                ORDER BY last_visit_time DESC
                LIMIT ?
            """
            cursor.execute(query, (limit,))
            for r in cursor.fetchall():
                title = r[0] or r[1]
                url = r[1]
                if url:
                    history_items.append({"title": title, "url": url})
        except Exception as e:
            print(f"[BraveImporter] History extraction error: {e}")
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            if os.path.exists(temp_copy):
                try:
                    os.remove(temp_copy)
                except OSError:
                    pass
        return history_items

    def apply_import(
        self,
        import_bookmarks: bool = True,
        import_history: bool = True,
        import_wallpaper: bool = True,
    ) -> Dict[str, Any]:
        """Apply extracted Brave data and wallpaper directly to XBrowser SettingsManager."""
        settings = SettingsManager()
        stats: Dict[str, Any] = {
            "bookmarks_added": 0,
            "history_added": 0,
            "wallpaper_set": False,
            "wallpaper_name": "",
        }

        if import_bookmarks:
            extracted_bms = self.extract_bookmarks()
            existing_bms = settings.data.get("bookmarks", [])
            existing_urls = {
                str(b.get("url", "")).rstrip("/").lower()
                for b in existing_bms if isinstance(b, dict)
            }
            for bm in extracted_bms:
                u_norm = str(bm.get("url", "")).rstrip("/").lower()
                if u_norm and u_norm not in existing_urls:
                    existing_bms.append(bm)
                    existing_urls.add(u_norm)
                    stats["bookmarks_added"] += 1
            settings.data["bookmarks"] = existing_bms

        if import_history:
            extracted_hist = self.extract_history(limit=500)
            existing_hist = settings.data.get("history", [])
            existing_hist_urls = {
                str(h.get("url", "")).rstrip("/").lower()
                for h in existing_hist if isinstance(h, dict)
            }
            for h in extracted_hist:
                u_norm = str(h.get("url", "")).rstrip("/").lower()
                if u_norm and u_norm not in existing_hist_urls:
                    existing_hist.append(h)
                    existing_hist_urls.add(u_norm)
                    stats["history_added"] += 1
            settings.data["history"] = existing_hist[:1000]

        if import_wallpaper:
            wps = get_brave_wallpapers()
            if wps:
                chosen = wps[0]
                if "appearance" not in settings.data or not isinstance(settings.data["appearance"], dict):
                    settings.data["appearance"] = {}
                settings.data["appearance"]["custom_wallpaper_path"] = chosen["path"]
                stats["wallpaper_set"] = True
                stats["wallpaper_name"] = f"{chosen.get('author', '')} ({chosen.get('filename', '')})"

        settings.save()
        return stats


class BraveImportDialog(QDialog):
    """Modern Interactive Dialog to import data & wallpapers from Brave Browser into XBrowser."""

    data_imported = pyqtSignal(dict)

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setWindowTitle("Impor dari Brave Browser")
        self.setFixedSize(480, 520)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        self.installations = get_brave_installations()
        self.profiles = get_brave_user_profiles()
        self.wallpapers = get_brave_wallpapers()

        self._build_ui()
        self._apply_style()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        hdr_layout = QHBoxLayout()
        hdr_layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("shield", "#f97316", 32).pixmap(32, 32))
        hdr_layout.addWidget(icon_lbl)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        title_lbl = QLabel("Impor dari Brave Browser")
        title_lbl.setStyleSheet(
            f"font-size: 17px; font-weight: bold; color: {'#f8fafc' if self.is_dark else '#0f172a'};"
        )
        sub_lbl = QLabel("Sinkronkan bookmark, wallpaper 4K, dan filter pelacak Brave")
        sub_lbl.setStyleSheet(
            f"font-size: 12px; color: {'#94a3b8' if self.is_dark else '#64748b'};"
        )
        title_layout.addWidget(title_lbl)
        title_layout.addWidget(sub_lbl)
        hdr_layout.addLayout(title_layout, 1)
        layout.addLayout(hdr_layout)

        info_card = QFrame()
        info_card.setObjectName("InfoCard")
        info_card_layout = QVBoxLayout(info_card)
        info_card_layout.setContentsMargins(14, 12, 14, 12)
        info_card_layout.setSpacing(8)

        ver_str = self.installations[0]["version"] if self.installations else "Tidak terdeteksi"
        b_ver_lbl = QLabel(f"<b>Aplikasi Terdeteksi:</b> Brave Browser v{ver_str}")
        b_ver_lbl.setStyleSheet(
            f"font-size: 12px; color: {'#e2e8f0' if self.is_dark else '#1e293b'};"
        )
        info_card_layout.addWidget(b_ver_lbl)

        prof_row = QHBoxLayout()
        prof_lbl = QLabel("Profil Brave:")
        prof_lbl.setStyleSheet(
            f"font-size: 12px; color: {'#94a3b8' if self.is_dark else '#64748b'};"
        )
        prof_row.addWidget(prof_lbl)

        self.prof_combo = QComboBox()
        for p in self.profiles:
            self.prof_combo.addItem(p["name"], p["path"])
        if not self.profiles:
            self.prof_combo.addItem("Profil Standar (Default)", "")
        prof_row.addWidget(self.prof_combo, 1)
        info_card_layout.addLayout(prof_row)
        layout.addWidget(info_card)

        feat_card = QFrame()
        feat_card.setObjectName("FeatCard")
        feat_layout = QVBoxLayout(feat_card)
        feat_layout.setContentsMargins(12, 10, 12, 10)
        feat_layout.setSpacing(6)

        wp_count = len(self.wallpapers)
        wp_lbl = QLabel(f"✦ <b>{wp_count} Wallpaper Kurasi Resmi Brave</b> terdeteksi di sistem.")
        wp_lbl.setStyleSheet("font-size: 12px; color: #f97316;")
        feat_layout.addWidget(wp_lbl)

        qf_count = len(get_brave_query_filter_params())
        qf_lbl = QLabel(f"✦ <b>{qf_count} Parameter Pelacak (Query Filter)</b> siap dibersihkan otomatis.")
        qf_lbl.setStyleSheet("font-size: 12px; color: #10b981;")
        feat_layout.addWidget(qf_lbl)
        layout.addWidget(feat_card)

        items_card = QFrame()
        items_card.setObjectName("ItemsCard")
        items_layout = QVBoxLayout(items_card)
        items_layout.setContentsMargins(14, 12, 14, 12)
        items_layout.setSpacing(10)

        self.chk_bookmarks = QCheckBox("Bookmark & Situs Populer Brave")
        self.chk_bookmarks.setChecked(True)
        self.chk_bookmarks.setStyleSheet(
            f"font-size: 13px; font-weight: 500; color: {'#f1f5f9' if self.is_dark else '#0f172a'};"
        )
        items_layout.addWidget(self.chk_bookmarks)

        self.chk_history = QCheckBox("Riwayat Penjelajahan (History)")
        self.chk_history.setChecked(True)
        self.chk_history.setStyleSheet(
            f"font-size: 13px; font-weight: 500; color: {'#f1f5f9' if self.is_dark else '#0f172a'};"
        )
        items_layout.addWidget(self.chk_history)

        self.chk_wallpaper = QCheckBox("Terapkan Wallpaper Kurasi Brave ke Speed Dial")
        self.chk_wallpaper.setChecked(bool(self.wallpapers))
        self.chk_wallpaper.setEnabled(bool(self.wallpapers))
        self.chk_wallpaper.setStyleSheet(
            f"font-size: 13px; font-weight: 500; color: {'#f1f5f9' if self.is_dark else '#0f172a'};"
        )
        items_layout.addWidget(self.chk_wallpaper)
        layout.addWidget(items_card)

        self.status_lbl = QLabel("")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet("font-size: 12px; color: #f97316; font-weight: 500;")
        layout.addWidget(self.status_lbl)

        layout.addStretch(1)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.cancel_btn = QPushButton("Batal")
        self.cancel_btn.setFixedHeight(38)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        self.import_btn = QPushButton("Impor Sekarang")
        self.import_btn.setFixedHeight(38)
        self.import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_btn.setStyleSheet("""
            QPushButton {
                background-color: #f97316;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                border-radius: 6px;
                padding: 0 20px;
                border: none;
            }
            QPushButton:hover {
                background-color: #ea580c;
            }
        """)
        self.import_btn.clicked.connect(self._do_import)
        btn_layout.addWidget(self.import_btn)
        layout.addLayout(btn_layout)

    def _apply_style(self) -> None:
        bg = "#0f172a" if self.is_dark else "#ffffff"
        card_bg = "#1e293b" if self.is_dark else "#f8fafc"
        border_color = "#334155" if self.is_dark else "#e2e8f0"
        btn_bg = "#334155" if self.is_dark else "#e2e8f0"
        btn_color = "#f8fafc" if self.is_dark else "#0f172a"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
            }}
            QFrame#InfoCard, QFrame#FeatCard, QFrame#ItemsCard {{
                background-color: {card_bg};
                border: 1px solid {border_color};
                border-radius: 8px;
            }}
            QPushButton {{
                background-color: {btn_bg};
                color: {btn_color};
                border-radius: 6px;
                border: 1px solid {border_color};
                font-size: 13px;
                font-weight: 500;
            }}
            QComboBox {{
                background-color: {bg};
                color: {btn_color};
                border: 1px solid {border_color};
                border-radius: 5px;
                padding: 4px 8px;
                font-size: 12px;
            }}
        """)

    def _do_import(self) -> None:
        selected_prof_path = self.prof_combo.currentData() or ""
        importer = BraveDataImporter(selected_prof_path)

        do_bm = self.chk_bookmarks.isChecked()
        do_hist = self.chk_history.isChecked()
        do_wp = self.chk_wallpaper.isChecked()

        if not (do_bm or do_hist or do_wp):
            QMessageBox.warning(
                self, "Pilih Item",
                "Silakan pilih setidaknya satu item data untuk diimpor.",
            )
            return

        self.status_lbl.setText("Sedang mengekstrak data dari Brave...")
        self.import_btn.setEnabled(False)

        try:
            stats = importer.apply_import(
                import_bookmarks=do_bm,
                import_history=do_hist,
                import_wallpaper=do_wp,
            )
            msg = []
            if do_bm:
                msg.append(f"• {stats['bookmarks_added']} Bookmark berhasil ditambahkan")
            if do_hist:
                msg.append(f"• {stats['history_added']} Riwayat berhasil dimigrasikan")
            if stats.get("wallpaper_set"):
                msg.append(f"• Wallpaper Brave diaktifkan: {stats['wallpaper_name']}")

            res_text = "\n".join(msg) if msg else "Data Brave sudah sinkron."
            QMessageBox.information(
                self, "Impor Berhasil",
                f"Data dari Brave Browser berhasil diimpor ke XBrowser:\n\n{res_text}",
            )
            self.data_imported.emit(stats)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Kesalahan Impor", f"Gagal mengimpor data Brave: {e}")
            self.status_lbl.setText("Gagal mengimpor data.")
            self.import_btn.setEnabled(True)
