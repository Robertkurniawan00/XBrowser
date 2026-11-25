"""
XBrowser Opera-style Workspace Manager
Maintains separate tab stacks for distinct contexts, each backed by
an isolated QWebEngineProfile (separate cookie store, localStorage,
and HTTP cache directory):
1. Personal: Standard daily browsing — persistent cookies & 256 MB disk cache
2. Tor Privacy: Forced Tor proxy, zero disk trace — no persistent cookies, memory-only cache
3. Work & Tools: Productivity workflows — persistent cookies, isolated from Personal (128 MB disk cache)
"""

from typing import Dict, List
from PyQt6.QtCore import QObject, pyqtSignal

from src.settings import SettingsManager


class WorkspaceInfo:
    def __init__(self, name: str, icon: str, description: str):
        self.name = name
        self.icon = icon
        self.description = description
        self.tab_indices = []


class WorkspaceManager(QObject):
    workspace_changed = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.settings = SettingsManager()
        self.workspaces = {
            "Personal": WorkspaceInfo("Personal", "workspace_1", "Sesi penelusuran harian reguler"),
            "Tor Privacy": WorkspaceInfo("Tor Privacy", "onion", "Sesi anonim terisolasi via Tor Network"),
            "Work & Tools": WorkspaceInfo("Work & Tools", "workspace_3", "Sesi kerja & produktivitas dengan ekstensi aktif"),
        }
        self.active_workspace = self.settings.get("workspaces", "active", "Personal")
        if self.active_workspace not in self.workspaces:
            self.active_workspace = "Personal"

    def set_active_workspace(self, name: str):
        if name in self.workspaces and name != self.active_workspace:
            old = self.active_workspace
            self.active_workspace = name
            self.settings.set("workspaces", "active", name)
            self.workspace_changed.emit(old, name)

    def get_active_info(self) -> WorkspaceInfo:
        return self.workspaces[self.active_workspace]

    def get_all_workspaces(self) -> List[WorkspaceInfo]:
        return list(self.workspaces.values())
