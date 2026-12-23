<div align="center">

  <img src="assets/xbrowser_logo.png" width="120" alt="XBrowser Logo" />

  # XBrowser

  <p>Privacy-hardened desktop browser built with Python, PyQt6, and QtWebEngine (Chromium).</p>

  [![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
  [![GUI](https://img.shields.io/badge/GUI-PyQt6%20%2F%20Qt6-green.svg)](https://riverbankcomputing.com/software/pyqt/)
  [![Engine](https://img.shields.io/badge/Engine-QtWebEngine%20Chromium-orange.svg)](https://wiki.qt.io/QtWebEngine)
  [![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6.svg)](https://www.microsoft.com/windows)
  [![License](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

</div>

---

XBrowser is a lightweight desktop web browser designed for local privacy control, multi-session compartmentalization, and minimal resource usage.

### Core Capabilities

- **Tor Proxy Routing**: Built-in SOCKS5 proxy integration for anonymous browsing and direct `.onion` hidden service resolution with circuit status monitoring.
- **Content Shields**: Local ad blocking, tracker interception, WebRTC IP leak protection, and customizable DNS-over-HTTPS (DoH) providers (Cloudflare, Quad9, AdGuard, Google).
- **Workspace Isolation**: Multi-session containers (Personal, Tor Privacy, Work) with isolated cookie stores, browser caches, and local storage instances.
- **Extension Engine**: Supports loading unpacked Manifest V2 and V3 extensions with `chrome.*` and `browser.*` runtime APIs.
- **Resource Management**: Dynamic Chromium flag optimization, active memory working-set trimming, and background process management for low-RAM systems.

---

## Key Features

| Area | Functionality |
| :--- | :--- |
| **Privacy & Security** | Tor SOCKS5 routing with fail-closed behavior and cookie-authenticated ControlPort (`control_auth_cookie`), WebRTC LAN-IP guard, per-domain cookie cleaner on tab close, IPv4/IPv6/IDN phishing detector, DPAPI password vault (preserves ciphertext on decrypt failure). |
| **Content Shields** | Thread-safe domain-boundary tracker/ad blocker with `block_trackers` enforcement, HTTPS-First upgrades, tracking-parameter stripping, and native YouTube ad blocking. |
| **Safe Browsing Surfaces** | Allowlist `HTMLParser` sanitizer for Reader Mode, escaped Speed Dial rendering with strict bookmark scheme allowlisting, plain-text AI Summarizer labels, and hardened `xbrowser://play-media` / `xbrowser://proceed-dangerous` handlers. |
| **Media & UI/UX** | Honest codec reporting (YouTube plays natively via AV1/VP9 + Opus; H.264/AAC HLS streams offer one-click rescue to the Qt6 FFmpeg PiP player with error/status feedback), in-page Find Bar (`Ctrl+F`), non-blocking toast banner, responsive toolbar, Light/Dark secondary dialogs, and accessible icon labels. |
| **Workspaces & Tabs** | Isolated workspace containers (off-the-record Tor Privacy profile, Personal, Work & Tools), workspace-aware split view, speed dial dashboard, history drawer, and Chrome/Brave importers (`http`/`https` allowlisted). |
| **Extensions** | Unpacked & archive Manifest V2/V3 extension loader with `xbrowser-ext://` scheme registration, manifest path containment, symlink-safe ZIP extraction, and escaped popup fallback UI. |
| **Performance** | Dynamic Chromium flags (Site Isolation always preserved), Win32 64-bit safe working-set trimming, renderer-only ProBalance throttling (never throttles `tor.exe`), and verified HTTP `206` chunked downloads with Windows reserved-name sanitization. |

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl + L` / `Alt + D` | Focus and select address bar |
| `Ctrl + R` / `F5` / `Ctrl + Shift + R` | Reload / hard reload active tab |
| `Alt + Left` / `Alt + Right` | Navigate back / forward |
| `Ctrl + T` | Open new tab |
| `Ctrl + W` | Close current tab |
| `Ctrl + Shift + T` | Reopen last closed tab |
| `Ctrl + Tab` / `Ctrl + Shift + Tab` | Next / previous tab |
| `Ctrl + 1`..`9` | Switch to tab 1–8 (`9` = last tab) |
| `Ctrl + F` / `Esc` | Open / close Find-in-Page bar |
| `Ctrl + D` | Bookmark current page |
| `Ctrl + J` | Open Download Manager |
| `Ctrl + H` | Toggle history drawer |
| `Ctrl + Shift + P` / `Ctrl + K` | Open Command Palette |
| `Ctrl + U` | View page source in new tab |
| `F11` | Toggle fullscreen mode |
| `F12` | Inspect Element / Developer Tools |
| `Ctrl + +` / `Ctrl + -` / `Ctrl + 0` | Zoom in / Zoom out / Reset zoom level |

---

## Installation & Running

### Requirements
- Python 3.10 or later
- Windows 10 / 11

### Setup
```bash
git clone https://github.com/Robertkurniawan00/xbrowser.git
cd xbrowser
pip install -r requirements.txt
python main.py
```

### Command Line Options
```bash
# Open specific URL
python main.py https://duckduckgo.com

# Launch with Tor Network routing enabled
python main.py --tor

# Launch in a specific workspace container
python main.py --workspace="Tor Privacy"
```

---

## Building Executable

To compile a standalone Windows executable (`dist/XBrowser/XBrowser.exe`):

```bash
python build_exe.py
```

The script builds the standalone application with PyInstaller (`upx=False` to reduce AV false positives and DLL corruption risk), bundles the Tor runtime (when placed under `bin/tor/`) and icon assets, and updates Windows shortcut associations. Crash reports for windowed builds are logged to `~/.xbrowser/logs/crash.log`.

---

## License

This project is licensed under the [MIT License](LICENSE).
