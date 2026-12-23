"""
XBrowser Robust Extension Engine
Provides:
- Manifest V2 & Manifest V3 unpacked and CRX/ZIP loading
- Chrome Web Store 1-click download & install
- Chrome API runtime polyfill with BroadcastChannel messaging
- Reliable CSS and content script injection on page load
- Extension management and storage persistence
"""

import mimetypes
import os
import sys
import json
import re
import shutil
import hashlib
import zipfile
import tempfile
import urllib.request
import urllib.parse
from typing import Dict, List, Any, Optional

from PyQt6.QtCore import QObject, pyqtSignal, QUrl, QPoint, Qt, QBuffer, QByteArray
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QWidget
from PyQt6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
    QWebEngineUrlSchemeHandler,
    QWebEngineUrlRequestJob,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtGui import QColor

from src.settings import SettingsManager


EXTENSIONS_STORAGE_DIR = os.path.join(os.path.expanduser("~"), ".xbrowser", "extensions")
os.makedirs(EXTENSIONS_STORAGE_DIR, exist_ok=True)


def get_chrome_api_polyfill(
    ext_id: str = "xbrowser-ext-core",
    active_tab: Optional[dict] = None,
    is_background: bool = False,
) -> str:
    """Generates the modern Chrome API Polyfill with full 2-way BroadcastChannel messaging."""
    tab_json = json.dumps(active_tab) if active_tab else "null"
    ext_id_json = json.dumps(ext_id)
    is_bg_json = "true" if is_background else "false"

    return f"""
(function() {{
    'use strict';
    if (!window.chrome) window.chrome = {{}};
    if (!window.browser) window.browser = window.chrome;

    const EXT_ID = {ext_id_json};
    const IS_BACKGROUND = {is_bg_json};
    const ACTIVE_TAB_OVERRIDE = {tab_json};
    const CHANNEL_NAME = "__xb_ext_channel__" + EXT_ID;

    let channel = null;
    try {{
        channel = new BroadcastChannel(CHANNEL_NAME);
    }} catch(e) {{}}

    const messageListeners = [];
    const pendingCallbacks = new Map();

    window.__XB_EXT_STORAGE__ = window.__XB_EXT_STORAGE__ || {{}};
    const _storageCache = window.__XB_EXT_STORAGE__[EXT_ID] = window.__XB_EXT_STORAGE__[EXT_ID] || {{}};
    const storageListeners = [];

    if (channel) {{
        channel.onmessage = function(event) {{
            const data = event.data;
            if (!data || typeof data !== 'object') return;

            // 1. Response to a previous sendMessage
            if (data.__xb_response && data.__xb_msg_id) {{
                if (pendingCallbacks.has(data.__xb_msg_id)) {{
                    const cb = pendingCallbacks.get(data.__xb_msg_id);
                    pendingCallbacks.delete(data.__xb_msg_id);
                    try {{ cb(data.payload); }} catch(err) {{ console.error(err); }}
                }}
                return;
            }}

            // 2. Storage synchronization across contexts
            if (data.__xb_type === 'STORAGE_SET' && data.items) {{
                const changes = {{}};
                for (const [k, v] of Object.entries(data.items)) {{
                    changes[k] = {{ oldValue: _storageCache[k], newValue: v }};
                    _storageCache[k] = v;
                }}
                for (const l of storageListeners) {{
                    try {{ l(changes, 'local'); }} catch(e) {{}}
                }}
                return;
            }}

            // 3. Incoming message for chrome.runtime.onMessage listeners
            if (data.__xb_type === 'MESSAGE' && data.__xb_msg_id) {{
                const sender = data.sender || {{ id: EXT_ID, tab: {{ id: 1, url: window.location.href }} }};
                let replied = false;
                const sendResponse = function(resp) {{
                    if (replied) return;
                    replied = true;
                    try {{
                        channel.postMessage({{
                            __xb_response: true,
                            __xb_msg_id: data.__xb_msg_id,
                            payload: resp
                        }});
                    }} catch(e) {{}}
                }};

                for (const listener of messageListeners) {{
                    try {{
                        const res = listener(data.payload, sender, sendResponse);
                        if (res === true) {{
                            // asynchronous response expected
                        }}
                    }} catch(err) {{
                        console.error("[Extension Error in onMessage listener]", err);
                    }}
                }}
            }}
        }};
    }}

    // chrome.runtime
    window.chrome.runtime = window.chrome.runtime || {{}};
    window.chrome.runtime.id = EXT_ID;
    window.chrome.runtime.lastError = null;

    window.chrome.runtime.onMessage = {{
        addListener: function(fn) {{
            if (typeof fn === 'function' && !messageListeners.includes(fn)) {{
                messageListeners.push(fn);
            }}
        }},
        removeListener: function(fn) {{
            const idx = messageListeners.indexOf(fn);
            if (idx >= 0) messageListeners.splice(idx, 1);
        }},
        hasListener: function(fn) {{
            return messageListeners.includes(fn);
        }}
    }};

    window.chrome.runtime.sendMessage = function(arg1, arg2, arg3, arg4) {{
        let extensionId = EXT_ID;
        let message = arg1;
        let options = null;
        let responseCallback = null;

        if (typeof arg1 === 'string' && typeof arg2 === 'object') {{
            extensionId = arg1;
            message = arg2;
            if (typeof arg3 === 'function') responseCallback = arg3;
            else {{ options = arg3; responseCallback = arg4; }}
        }} else if (typeof arg1 === 'object') {{
            message = arg1;
            if (typeof arg2 === 'function') responseCallback = arg2;
            else if (typeof arg3 === 'function') responseCallback = arg3;
        }}

        const msgId = 'msg_' + Math.random().toString(36).substring(2) + '_' + Date.now();

        return new Promise((resolve) => {{
            const handleResponse = (resp) => {{
                if (responseCallback) {{
                    try {{ responseCallback(resp); }} catch(e) {{}}
                }}
                resolve(resp);
            }};

            pendingCallbacks.set(msgId, handleResponse);
            // Default timeout 3.5s
            setTimeout(() => {{
                if (pendingCallbacks.has(msgId)) {{
                    pendingCallbacks.delete(msgId);
                    handleResponse(undefined);
                }}
            }}, 3500);

            if (channel) {{
                try {{
                    const tabObj = ACTIVE_TAB_OVERRIDE || {{ id: 1, url: window.location.href, title: document.title }};
                    channel.postMessage({{
                        __xb_type: 'MESSAGE',
                        __xb_msg_id: msgId,
                        extensionId: extensionId,
                        sender: {{ id: EXT_ID, tab: tabObj }},
                        payload: message
                    }});
                }} catch(e) {{
                    handleResponse(undefined);
                }}
            }} else {{
                handleResponse(undefined);
            }}
        }});
    }};

    window.chrome.runtime.getURL = function(path) {{
        const cleanPath = (path && path.startsWith('/')) ? path.slice(1) : (path || "");
        return "xbrowser-ext://" + EXT_ID + "/" + cleanPath;
    }};

    window.chrome.runtime.onInstalled = {{
        addListener: function(fn) {{
            if (typeof fn === 'function') setTimeout(() => {{ try {{ fn({{ reason: "install" }}); }} catch(e) {{}} }}, 40);
        }}
    }};

    window.chrome.runtime.onStartup = {{
        addListener: function(fn) {{
            if (typeof fn === 'function') setTimeout(() => {{ try {{ fn(); }} catch(e) {{}} }}, 40);
        }}
    }};

    if (!window.chrome.extension) window.chrome.extension = window.chrome.runtime;

    // chrome.storage
    window.chrome.storage = window.chrome.storage || {{}};
    window.chrome.storage.local = {{
        get: function(keys, callback) {{
            return new Promise((resolve) => {{
                let res = {{}};
                if (keys && typeof keys === 'object' && !Array.isArray(keys)) {{
                    for (const [k, defVal] of Object.entries(keys)) {{
                        res[k] = _storageCache.hasOwnProperty(k) ? _storageCache[k] : defVal;
                    }}
                }} else if (Array.isArray(keys)) {{
                    for (const k of keys) {{
                        if (_storageCache.hasOwnProperty(k)) res[k] = _storageCache[k];
                    }}
                }} else if (typeof keys === 'string') {{
                    if (_storageCache.hasOwnProperty(keys)) res[keys] = _storageCache[keys];
                }} else {{
                    res = Object.assign({{}}, _storageCache);
                }}
                if (callback) setTimeout(() => callback(res), 5);
                resolve(res);
            }});
        }},
        set: function(items, callback) {{
            return new Promise((resolve) => {{
                if (items && typeof items === 'object') {{
                    const changes = {{}};
                    for (const [k, v] of Object.entries(items)) {{
                        changes[k] = {{ oldValue: _storageCache[k], newValue: v }};
                        _storageCache[k] = v;
                    }}
                    if (channel) {{
                        try {{
                            channel.postMessage({{ __xb_type: 'STORAGE_SET', items: items }});
                        }} catch(e) {{}}
                    }}
                    for (const l of storageListeners) {{
                        try {{ l(changes, 'local'); }} catch(e) {{}}
                    }}
                }}
                if (callback) setTimeout(() => callback(), 5);
                resolve();
            }});
        }},
        remove: function(keys, callback) {{
            return new Promise((resolve) => {{
                const kList = Array.isArray(keys) ? keys : [keys];
                const items = {{}};
                kList.forEach(k => {{ delete _storageCache[k]; items[k] = undefined; }});
                if (channel) {{
                    try {{
                        channel.postMessage({{ __xb_type: 'STORAGE_SET', items: items }});
                    }} catch(e) {{}}
                }}
                if (callback) setTimeout(() => callback(), 5);
                resolve();
            }});
        }},
        clear: function(callback) {{
            return new Promise((resolve) => {{
                for (const k in _storageCache) delete _storageCache[k];
                if (callback) setTimeout(() => callback(), 5);
                resolve();
            }});
        }}
    }};
    window.chrome.storage.sync = window.chrome.storage.local;
    window.chrome.storage.onChanged = {{
        addListener: function(fn) {{
            if (typeof fn === 'function' && !storageListeners.includes(fn)) storageListeners.push(fn);
        }},
        removeListener: function(fn) {{
            const idx = storageListeners.indexOf(fn);
            if (idx >= 0) storageListeners.splice(idx, 1);
        }}
    }};

    // chrome.tabs
    window.chrome.tabs = window.chrome.tabs || {{}};
    window.chrome.tabs.query = function(queryInfo, callback) {{
        return new Promise((resolve) => {{
            const tabObj = ACTIVE_TAB_OVERRIDE || {{
                id: 1,
                url: window.location.href,
                title: document.title,
                active: true
            }};
            const result = [tabObj];
            if (callback) callback(result);
            resolve(result);
        }});
    }};
    window.chrome.tabs.sendMessage = function(tabId, message, options, responseCallback) {{
        return window.chrome.runtime.sendMessage(message, options, responseCallback);
    }};
    window.chrome.tabs.create = function(createProperties, callback) {{
        if (createProperties && createProperties.url) {{
            window.open(createProperties.url, '_blank');
        }}
        if (callback) callback({{ id: 2, url: createProperties ? createProperties.url : "" }});
        return Promise.resolve({{ id: 2, url: createProperties ? createProperties.url : "" }});
    }};

    // chrome.cookies
    window.chrome.cookies = window.chrome.cookies || {{
        get: function(details, callback) {{
            return new Promise((resolve) => {{
                let name = details ? String(details.name || "") : "";
                let cookie = null;
                if (name) {{
                    let parts = document.cookie.split(';');
                    for (let i = 0; i < parts.length; i++) {{
                        let idx = parts[i].indexOf('=');
                        if (idx === -1) continue;
                        let k = parts[i].slice(0, idx).trim();
                        if (k === name) {{
                            cookie = {{name: name, value: decodeURIComponent(parts[i].slice(idx + 1).trim())}};
                            break;
                        }}
                    }}
                }}
                if (callback) callback(cookie);
                resolve(cookie);
            }});
        }},
        getAll: function(details, callback) {{
            return new Promise((resolve) => {{
                let cookies = [];
                let parts = document.cookie.split(';');
                for (let part of parts) {{
                    let pair = part.trim().split('=');
                    if (pair.length >= 2) {{
                        cookies.push({{name: pair[0], value: decodeURIComponent(pair.slice(1).join('='))}});
                    }}
                }}
                if (callback) callback(cookies);
                resolve(cookies);
            }});
        }},
        set: function(details, callback) {{
            return new Promise((resolve) => {{
                if (details && details.name) {{
                    document.cookie = details.name + "=" + encodeURIComponent(details.value || "") + "; path=/";
                }}
                if (callback) callback(details);
                resolve(details);
            }});
        }}
    }};

    // chrome.contextMenus
    window.chrome.contextMenus = window.chrome.contextMenus || {{
        create: function(props, callback) {{ if (callback) callback(); }},
        update: function(id, props, callback) {{ if (callback) callback(); }},
        remove: function(id, callback) {{ if (callback) callback(); }},
        removeAll: function(callback) {{ if (callback) callback(); }},
        onClicked: {{ addListener: function() {{}}, removeListener: function() {{}} }}
    }};

    // chrome.downloads
    window.chrome.downloads = window.chrome.downloads || {{
        onCreated: {{ addListener: function() {{}}, removeListener: function() {{}} }},
        onChanged: {{ addListener: function() {{}}, removeListener: function() {{}} }},
        cancel: function(id, callback) {{ if (callback) callback(); }},
        erase: function(id, callback) {{ if (callback) callback(); }},
        search: function(query, callback) {{ if (callback) callback([]); return Promise.resolve([]); }}
    }};

    // chrome.action & chrome.browserAction
    window.chrome.action = window.chrome.action || {{
        setBadgeText: function() {{}},
        setBadgeBackgroundColor: function() {{}},
        setTitle: function() {{}}
    }};
    window.chrome.browserAction = window.chrome.browserAction || window.chrome.action;

    // chrome.webNavigation
    window.chrome.webNavigation = window.chrome.webNavigation || {{
        onCompleted: {{ addListener: function() {{}}, removeListener: function() {{}} }},
        onBeforeNavigate: {{ addListener: function() {{}}, removeListener: function() {{}} }}
    }};

    // chrome.windows
    window.chrome.windows = window.chrome.windows || {{
        getCurrent: function(callback) {{
            let win = {{id: 1, focused: true, top: 0, left: 0, width: window.innerWidth, height: window.innerHeight}};
            if (callback) callback(win);
            return Promise.resolve(win);
        }}
    }};
}})();
"""


CHROME_API_POLYFILL = get_chrome_api_polyfill()


class ExtensionUrlSchemeHandler(QWebEngineUrlSchemeHandler):
    """Serves local unpacked extension assets (images, html, scripts) for xbrowser-ext:// scheme."""

    def __init__(self, parent=None):
        super().__init__(parent)

    def requestStarted(self, job: QWebEngineUrlRequestJob):
        url = job.requestUrl()
        ext_id = url.host()
        path = url.path().lstrip("/")
        ext = ExtensionEngine.get_instance().extensions.get(ext_id)
        if not ext:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return

        abs_root = os.path.abspath(ext.root_dir)
        file_path = os.path.abspath(os.path.join(abs_root, path))
        if not file_path.startswith(abs_root + os.sep) and file_path != abs_root:
            job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
            return

        if not os.path.isfile(file_path):
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return

        try:
            mime_type, _ = mimetypes.guess_type(file_path)
            mime_bytes = (mime_type or "application/octet-stream").encode("ascii")
            with open(file_path, "rb") as f:
                content = f.read()
            buf = QBuffer(job)
            buf.setData(QByteArray(content))
            buf.open(QBuffer.OpenModeFlag.ReadOnly)
            job.reply(mime_bytes, buf)
        except Exception:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)


class ExtensionMetadata:
    def __init__(self, ext_id: str, name: str, version: str, manifest_ver: int, root_dir: str):
        self.id = ext_id
        self.name = name
        self.version = version
        self.manifest_version = manifest_ver
        self.root_dir = root_dir
        self.description = ""
        self.icons: Dict[str, str] = {}
        self.permissions: List[str] = []
        self.content_scripts: List[dict] = []
        self.action_popup = ""
        self.action_icon = ""
        self.action_title = name
        self.background_script = ""
        self.enabled = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "manifest_version": self.manifest_version,
            "description": self.description,
            "root_dir": self.root_dir,
            "action_popup": self.action_popup,
            "action_icon": self.action_icon,
            "action_title": self.action_title,
            "background_script": self.background_script,
            "permissions": self.permissions,
            "enabled": self.enabled,
        }


class ExtensionEngine(QObject):
    """
    Extension Engine supporting Manifest V2 & V3 unpacked and CRX/ZIP loading,
    background script runner, WebStore install, and guaranteed DOM script/CSS injection.
    """

    extension_loaded = pyqtSignal(object)
    extension_toggled = pyqtSignal(str, bool)

    _instance: Optional["ExtensionEngine"] = None
    _shared_extensions: Dict[str, ExtensionMetadata] = {}
    _loaded: bool = False

    @classmethod
    def get_instance(cls) -> "ExtensionEngine":
        if cls._instance is None:
            cls._instance = ExtensionEngine()
        return cls._instance

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = SettingsManager()
        self.extensions = ExtensionEngine._shared_extensions
        self._background_pages: Dict[str, QWebEnginePage] = {}
        self._script_cache: Dict[str, tuple] = {}
        self._pattern_cache: Dict[str, Optional[re.Pattern]] = {}
        self._scheme_handler = ExtensionUrlSchemeHandler(self)
        QWebEngineProfile.defaultProfile().installUrlSchemeHandler(b"xbrowser-ext", self._scheme_handler)

        try:
            if not ExtensionEngine._loaded:
                ExtensionEngine._loaded = True
                self._load_stored_extensions()
        except Exception:
            pass
        ExtensionEngine._instance = self

    def _load_stored_extensions(self):
        try:
            installed = self.settings.get("extensions", "installed", [])
            if not isinstance(installed, list):
                return

            seen_names = set()
            cleaned_installed = []
            for item in installed:
                if not isinstance(item, dict):
                    continue
                name_key = str(item.get("name", "")).strip().lower()
                if not name_key or name_key in seen_names:
                    continue
                seen_names.add(name_key)
                cleaned_installed.append(item)

            for item in cleaned_installed:
                path = item.get("root_dir", "")
                if not os.path.isdir(path):
                    try:
                        from main import get_app_dir
                        sub_name = os.path.basename(path.rstrip("\\/"))
                        candidate = os.path.join(get_app_dir(), "assets", "default_extensions", sub_name)
                        if os.path.isdir(candidate):
                            path = candidate
                    except Exception:
                        pass
                if path and os.path.isdir(path):
                    self.load_unpacked(path, is_init=True, initial_enabled=item.get("enabled", True))

            self._save_state()
        except Exception as e:
            print("[!] Warning: Error reading stored extensions:", e)

    def load_unpacked(
        self, folder_path: str, is_init: bool = False, initial_enabled: bool = True
    ) -> Optional[ExtensionMetadata]:
        manifest_path = os.path.join(folder_path, "manifest.json")
        if not os.path.exists(manifest_path):
            return None

        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)

            name = manifest.get("name", os.path.basename(folder_path))
            version = manifest.get("version", "1.0.0")
            manifest_ver = manifest.get("manifest_version", 2)
            norm_name = name.strip().lower()
            ext_id = hashlib.md5(norm_name.encode("utf-8")).hexdigest()[:16]

            existing_ext = None
            for eid, e in list(self.extensions.items()):
                if eid == ext_id or e.name.strip().lower() == norm_name:
                    existing_ext = e
                    if eid != ext_id and eid in self.extensions:
                        del self.extensions[eid]
                    break

            if existing_ext:
                ext = existing_ext
                ext.id = ext_id
                ext.root_dir = folder_path
                ext.version = version
                ext.manifest_version = manifest_ver
                ext.description = manifest.get("description", existing_ext.description)
                ext.permissions = manifest.get("permissions", existing_ext.permissions)
                ext.content_scripts = manifest.get("content_scripts", existing_ext.content_scripts)
            else:
                ext = ExtensionMetadata(ext_id, name, version, manifest_ver, folder_path)
                ext.description = manifest.get("description", "")
                ext.permissions = manifest.get("permissions", [])
                ext.enabled = initial_enabled
                ext.content_scripts = manifest.get("content_scripts", [])

            bg_data = manifest.get("background", {})
            if isinstance(bg_data, dict):
                if bg_data.get("service_worker"):
                    ext.background_script = bg_data["service_worker"]
                elif isinstance(bg_data.get("scripts"), list) and bg_data["scripts"]:
                    ext.background_script = bg_data["scripts"][0]

            def _safe_ext_join(rel_path: str) -> str:
                if not rel_path or os.path.isabs(rel_path):
                    return ""
                base_r = os.path.normcase(os.path.realpath(folder_path))
                cand_r = os.path.realpath(os.path.join(folder_path, rel_path))
                try:
                    if os.path.commonpath([base_r, os.path.normcase(cand_r)]) == base_r:
                        return cand_r
                except ValueError:
                    pass
                return ""

            action_data = manifest.get("action") or manifest.get("browser_action") or {}
            if action_data:
                pop = action_data.get("default_popup", "")
                if pop:
                    ext.action_popup = _safe_ext_join(pop)
                ext.action_title = action_data.get("default_title", name)
                icon_data = action_data.get("default_icon", "")
                if isinstance(icon_data, str) and icon_data:
                    ext.action_icon = _safe_ext_join(icon_data)
                elif isinstance(icon_data, dict) and icon_data:
                    largest = sorted(icon_data.keys(), key=lambda k: int(k) if str(k).isdigit() else 0)[-1]
                    ext.action_icon = _safe_ext_join(icon_data[largest])

            icons_dict = manifest.get("icons", {})
            if icons_dict:
                for sz, rel_p in icons_dict.items():
                    safe_icon = _safe_ext_join(rel_p)
                    if safe_icon:
                        ext.icons[sz] = safe_icon
                        if not ext.action_icon:
                            ext.action_icon = safe_icon

            self.extensions[ext_id] = ext
            if not is_init:
                self._save_state()
                self.extension_loaded.emit(ext)
                if ext.enabled and ext.background_script:
                    self.start_background_runner(ext)
            return ext
        except Exception as e:
            print("[!] Failed to parse manifest:", e)
            return None

    def start_background_runner(self, ext: ExtensionMetadata, profile: Optional[QWebEngineProfile] = None):
        if not ext.background_script or not ext.enabled:
            return
        if ext.id in self._background_pages:
            return
        bg_path = os.path.join(ext.root_dir, ext.background_script)
        if not os.path.exists(bg_path):
            return

        try:
            with open(bg_path, "r", encoding="utf-8", errors="ignore") as f:
                bg_code = f.read()
        except Exception as e:
            print(f"[!] Error reading background script for {ext.name}: {e}")
            return

        try:
            if profile is None:
                profile = QWebEngineProfile.defaultProfile()
            page = QWebEnginePage(profile, self)
            self._background_pages[ext.id] = page
            polyfill = get_chrome_api_polyfill(ext.id, is_background=True)

            def on_loaded(ok):
                page.runJavaScript(polyfill)
                page.runJavaScript(bg_code)
                print(f"[ExtensionEngine] Background worker running for: {ext.name}")

            page.loadFinished.connect(on_loaded)
            page.setHtml(
                "<!DOCTYPE html><html><head><meta charset='utf-8'></head><body></body></html>",
                QUrl(f"http://127.0.0.1:9666/xbrowser-ext/{ext.id}/background.html"),
            )
        except Exception as e:
            print(f"[!] Failed to launch background runner for {ext.name}: {e}")

    def stop_background_runner(self, ext_id: str):
        page = self._background_pages.pop(ext_id, None)
        if page:
            try:
                page.deleteLater()
            except Exception:
                pass

    def register_profile_scheme(self, profile: QWebEngineProfile):
        try:
            if profile and hasattr(profile, "installUrlSchemeHandler"):
                profile.installUrlSchemeHandler(b"xbrowser-ext", self._scheme_handler)
        except Exception:
            pass

    def start_all_background_runners(self, profile: Optional[QWebEngineProfile] = None):
        if profile:
            self.register_profile_scheme(profile)
        for ext in self.extensions.values():
            if ext.enabled and ext.background_script:
                self.start_background_runner(ext, profile)

    def install_crx_or_zip(self, archive_path: str) -> Optional[ExtensionMetadata]:
        base_name = os.path.splitext(os.path.basename(archive_path))[0]
        target_dir = os.path.join(
            EXTENSIONS_STORAGE_DIR,
            f"{base_name}_{hashlib.md5(archive_path.encode()).hexdigest()[:8]}",
        )
        os.makedirs(target_dir, exist_ok=True)
        try:
            with open(archive_path, "rb") as f:
                header = f.read(16)
            if header.startswith(b"Cr24"):
                with open(archive_path, "rb") as f:
                    content = f.read()
                zip_start = content.find(b"PK\x03\x04")
                if zip_start > 0:
                    import io
                    zip_buf = io.BytesIO(content[zip_start:])
                    with zipfile.ZipFile(zip_buf, "r") as zf:
                        self._safe_extract_archive(zf, target_dir)
                else:
                    with zipfile.ZipFile(archive_path, "r") as zf:
                        self._safe_extract_archive(zf, target_dir)
            else:
                with zipfile.ZipFile(archive_path, "r") as zf:
                    self._safe_extract_archive(zf, target_dir)
            return self.load_unpacked(target_dir)
        except Exception as e:
            print("[!] Install extension archive error:", e)
            return None

    @staticmethod
    def _safe_extract_archive(zf: zipfile.ZipFile, dest_dir: str):
        import stat
        base_dest = os.path.normcase(os.path.realpath(dest_dir))
        for member in zf.infolist():
            mode = (member.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symlink entry disallowed in extension archive: {member.filename}")
            target_path = os.path.normcase(os.path.realpath(os.path.join(dest_dir, member.filename)))
            try:
                if os.path.commonpath([base_dest, target_path]) != base_dest:
                    raise ValueError(f"Zip Slip traversal attempt detected in archive entry: {member.filename}")
            except ValueError:
                raise ValueError(f"Zip Slip traversal attempt detected in archive entry: {member.filename}")
        if sys.version_info >= (3, 12):
            zf.extractall(dest_dir, filter="data")
        else:
            zf.extractall(dest_dir)

    @staticmethod
    def extract_webstore_id(ext_id_or_url: str) -> Optional[str]:
        if not ext_id_or_url:
            return None
        match = re.search(r"([a-p]{32})", ext_id_or_url.strip().lower())
        if match:
            return match.group(1)
        return None

    def download_and_install_from_webstore(self, ext_id_or_url: str) -> Optional[ExtensionMetadata]:
        ext_id = self.extract_webstore_id(ext_id_or_url)
        if not ext_id:
            print(f"[ExtensionEngine] Invalid Chrome Web Store Extension ID or URL: {ext_id_or_url}")
            return None

        crx_url = (
            "https://clients2.google.com/service/update2/crx?response=redirect"
            "&os=win&arch=x86-64&os_arch=x86-64&nacl_arch=x86-64"
            "&prod=chromecrx&prodchannel=&prodversion=140.0.0.0&acceptformat=crx2,crx3"
            f"&x=id%3D{ext_id}%26uc"
        )
        temp_fd, temp_crx = tempfile.mkstemp(prefix=f"xb_crx_{ext_id}_", suffix=".crx")
        os.close(temp_fd)
        try:
            req = urllib.request.Request(
                crx_url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
                    )
                },
            )
            with urllib.request.urlopen(req, timeout=30) as response, open(temp_crx, "wb") as out_file:
                shutil.copyfileobj(response, out_file)

            if os.path.getsize(temp_crx) < 50:
                print(f"[ExtensionEngine] Failed: downloaded CRX is empty or invalid for {ext_id}")
                return None

            return self.install_crx_or_zip(temp_crx)
        except Exception as e:
            print(f"[ExtensionEngine] WebStore download/install error for {ext_id}: {e}")
            return None
        finally:
            try:
                if os.path.exists(temp_crx):
                    os.remove(temp_crx)
            except Exception:
                pass

    def toggle_extension(self, ext_id: str, enable: bool):
        if ext_id in self.extensions:
            self.extensions[ext_id].enabled = enable
            if enable:
                self.start_background_runner(self.extensions[ext_id])
            else:
                self.stop_background_runner(ext_id)
            self._save_state()
            self.extension_toggled.emit(ext_id, enable)

    def remove_extension(self, ext_id: str):
        if ext_id in self.extensions:
            self.stop_background_runner(ext_id)
            ext = self.extensions.pop(ext_id)
            if ext and os.path.isdir(ext.root_dir):
                try:
                    base_ext = os.path.normcase(os.path.realpath(EXTENSIONS_STORAGE_DIR))
                    target_ext = os.path.normcase(os.path.realpath(ext.root_dir))
                    if os.path.commonpath([base_ext, target_ext]) == base_ext and target_ext != base_ext:
                        shutil.rmtree(ext.root_dir, ignore_errors=True)
                except ValueError:
                    pass
            self._save_state()

    def get_all_extensions(self) -> List[ExtensionMetadata]:
        return list(self.extensions.values())

    def _save_state(self):
        seen_names = set()
        saved_list = []
        for ext in self.extensions.values():
            name_key = ext.name.strip().lower()
            if name_key in seen_names:
                continue
            seen_names.add(name_key)
            saved_list.append(ext.to_dict())
        self.settings.set("extensions", "installed", saved_list)

    def _get_cached_file(self, file_path: str) -> str:
        try:
            mtime = os.path.getmtime(file_path)
            cached = self._script_cache.get(file_path)
            if cached and cached[0] == mtime:
                return cached[1]
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            self._script_cache[file_path] = (mtime, content)
            return content
        except Exception:
            return ""

    def _compile_pattern(self, pat: str) -> Optional[re.Pattern]:
        if pat in self._pattern_cache:
            return self._pattern_cache[pat]
        try:
            scheme_part = ""
            rest = pat
            if "://" in pat:
                scheme_part, rest = pat.split("://", 1)
            scheme_re = "https?" if scheme_part == "*" else re.escape(scheme_part)

            host_part = rest
            if "/" in rest:
                host_part, path_part = rest.split("/", 1)
                path_re = "/" + re.escape(path_part).replace(r"\*", ".*")
            else:
                path_re = r"(?:/.*)?"

            if host_part == "*":
                host_re = r"[^/]+"
            elif host_part.startswith("*."):
                domain = re.escape(host_part[2:])
                host_re = f"(?:[a-zA-Z0-9_-]+\\.)*{domain}"
            else:
                host_re = re.escape(host_part).replace(r"\*", "[^/]*")

            full_regex = f"^{scheme_re}://{host_re}{path_re}$"
            compiled = re.compile(full_regex)
            self._pattern_cache[pat] = compiled
            return compiled
        except Exception:
            self._pattern_cache[pat] = None
            return None

    def inject_scripts_for_page(self, page: QWebEnginePage, url: str, is_start: bool = False):
        if not url or url.startswith(("about:", "xbrowser://", "chrome://", "view-source:")):
            return

        for ext in self.extensions.values():
            if not getattr(ext, "enabled", True):
                continue

            for cs in getattr(ext, "content_scripts", []):
                run_at = str(cs.get("run_at", "document_idle")).lower()
                if is_start and run_at != "document_start":
                    continue
                if not is_start and run_at == "document_start":
                    # On loadFinished, also ensure CSS/DOM fallback is intact for document_start extensions
                    pass

                matches = cs.get("matches", [])
                exclude_matches = cs.get("exclude_matches", [])
                if not self._url_matches(url, matches):
                    continue
                if exclude_matches and self._url_matches(url, exclude_matches):
                    continue

                polyfill = get_chrome_api_polyfill(ext.id)
                page.runJavaScript(polyfill)

                for css_file in cs.get("css", []):
                    css_p = os.path.join(ext.root_dir, css_file)
                    if os.path.exists(css_p):
                        css_code = self._get_cached_file(css_p)
                        if css_code:
                            try:
                                css_hash = hashlib.md5(css_file.encode()).hexdigest()[:8]
                                escaped_css = json.dumps(css_code)
                                inject_css_js = f"""
                                (function() {{
                                    const sid = 'xb_ext_css_{ext.id}_{css_hash}';
                                    if (document.getElementById(sid)) return;
                                    const style = document.createElement('style');
                                    style.id = sid;
                                    style.textContent = {escaped_css};
                                    style.dataset.extensionId = '{ext.id}';
                                    (document.head || document.documentElement).appendChild(style);
                                }})();
                                """
                                page.runJavaScript(inject_css_js)
                            except Exception as e:
                                print("[!] CSS inject error:", e)

                for js_file in cs.get("js", []):
                    js_p = os.path.join(ext.root_dir, js_file)
                    if os.path.exists(js_p):
                        js_code = self._get_cached_file(js_p)
                        if js_code:
                            try:
                                page.runJavaScript(js_code)
                            except Exception as e:
                                print("[!] JS inject error:", e)

    def _url_matches(self, url: str, match_patterns: List[str]) -> bool:
        if not url:
            return False
        for p in match_patterns:
            pat = p.strip()
            if pat == "<all_urls>":
                return True
            if pat in ("*://*/*", "http://*/*", "https://*/*") and url.startswith(("http://", "https://")):
                return True
            compiled = self._compile_pattern(pat)
            if compiled and compiled.match(url):
                return True
        return False


class ExtensionPopupDialog(QDialog):
    """Mini WebEngine popup frame rendered when clicking an extension action icon."""

    def __init__(self, extension: ExtensionMetadata, anchor_pos: QPoint, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.extension = extension
        self.setFixedSize(380, 480)
        self.move(anchor_pos.x() - 190, anchor_pos.y() + 8)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        self.setStyleSheet("""
            QDialog {
                background-color: #1e293b;
                border: 1px solid #7c3aed;
                border-radius: 10px;
            }
        """)

        active_tab_id = 1
        active_url = "https://www.google.com"
        active_title = "Web Page"
        if parent and hasattr(parent, "tab_widget"):
            try:
                view = parent.tab_widget.get_current_view()
                if view:
                    active_url = view.url().toString()
                    active_title = view.title()
                active_tab_id = parent.tab_widget.stack.currentIndex() + 1
            except Exception:
                pass

        active_tab_info = {
            "id": active_tab_id,
            "url": active_url,
            "title": active_title,
            "active": True,
        }

        self.web_view = QWebEngineView(self)
        self.web_view.page().setBackgroundColor(QColor(30, 41, 59))
        polyfill = get_chrome_api_polyfill(extension.id, active_tab=active_tab_info)

        def on_popup_loaded(ok):
            self.web_view.page().runJavaScript(polyfill)

        script = QWebEngineScript()
        script.setName("xb_popup_polyfill")
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setSourceCode(polyfill)
        self.web_view.page().scripts().insert(script)
        self.web_view.page().loadFinished.connect(on_popup_loaded)

        if extension.action_popup and os.path.exists(extension.action_popup):
            self.web_view.load(QUrl.fromLocalFile(extension.action_popup))
        else:
            import html as _html
            desc = _html.escape(str(extension.description or "Ekstensi Chrome/Opera aktif."))
            safe_name = _html.escape(str(extension.name))
            safe_ver = _html.escape(str(extension.version))
            self.web_view.setHtml(f"""
                <body style='background:#1e293b; color:#f8fafc; font-family:sans-serif; padding:20px;'>
                    <h3 style='color:#a78bfa;'>{safe_name}</h3>
                    <p style='color:#94a3b8; font-size:12px;'>Versi: {safe_ver}</p>
                    <p>{desc}</p>
                </body>
            """)
        layout.addWidget(self.web_view)
