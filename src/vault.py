"""
XBrowser Secure Password & Credential Vault
Provides encrypted credential storage, domain login lookup, and strong password generation.
"""

import os
import json
import base64
import secrets
import string
from typing import Dict, List
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QApplication, QFrame
)

from src.icons import get_icon

import sys
import ctypes

HAS_DPAPI = False
if sys.platform == "win32":
    try:
        import ctypes.wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        HAS_DPAPI = True
    except Exception:
        HAS_DPAPI = False

VAULT_FILE = os.path.join(os.path.expanduser("~"), ".xbrowser", "vault.json")


def _ctypes_dpapi_encrypt(data_bytes):
    if isinstance(data_bytes, str):
        data_bytes = data_bytes.encode("utf-8")
    if not isinstance(data_bytes, (bytes, bytearray)):
        raise TypeError("Expected bytes or str for DPAPI encryption")
    buf = ctypes.create_string_buffer(bytes(data_bytes))
    in_blob = DATA_BLOB(len(data_bytes), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    crypt32.CryptProtectData.restype = ctypes.wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    if crypt32.CryptProtectData(ctypes.byref(in_blob), "XBrowserVault", None, None, None, 0, ctypes.byref(out_blob)):
        res = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        kernel32.LocalFree(out_blob.pbData)
        return res
    return None


def _ctypes_dpapi_decrypt(cipher_bytes):
    if isinstance(cipher_bytes, str):
        cipher_bytes = cipher_bytes.encode("latin1")
    if not isinstance(cipher_bytes, (bytes, bytearray)):
        raise TypeError("Expected bytes for DPAPI decryption")
    buf = ctypes.create_string_buffer(bytes(cipher_bytes))
    in_blob = DATA_BLOB(len(cipher_bytes), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    crypt32.CryptUnprotectData.restype = ctypes.wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    if crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        res = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        kernel32.LocalFree(out_blob.pbData)
        return res
    return None


def encrypt_vault_secret(plain_text: str) -> str:
    """Encrypts plaintext using native Windows DPAPI (tied to current Windows user account)."""
    if not plain_text:
        return ""
    data_bytes = plain_text.encode("utf-8")
    if HAS_DPAPI:
        try:
            encrypted_bytes = _ctypes_dpapi_encrypt(data_bytes)
            if encrypted_bytes:
                return "dpapi:" + base64.b64encode(encrypted_bytes).decode("ascii")
        except Exception as e:
            print("[!] DPAPI ProtectData error:", e)
    return "b64:" + base64.b64encode(data_bytes).decode("ascii")


def decrypt_vault_secret(enc_str: str) -> str:
    """Decrypts secret stored with DPAPI or legacy base64 format."""
    if not enc_str:
        return ""
    try:
        if enc_str.startswith("dpapi:") and HAS_DPAPI:
            raw_b64 = enc_str[6:]
            enc_bytes = base64.b64decode(raw_b64.encode("ascii"))
            dec_bytes = _ctypes_dpapi_decrypt(enc_bytes)
            if dec_bytes is not None:
                return dec_bytes.decode("utf-8", errors="replace")
        elif enc_str.startswith("b64:"):
            return base64.b64decode(enc_str[4:].encode("ascii")).decode("utf-8", errors="replace")
        else:
            return base64.b64decode(enc_str.encode("ascii")).decode("utf-8", errors="replace")
    except Exception as e:
        print("[!] DPAPI UnprotectData error:", e)
        return ""
    return ""


class PasswordVault:
    def __init__(self):
        self.entries = []
        self._load()

    def _load(self):
        if os.path.exists(VAULT_FILE):
            try:
                with open(VAULT_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                for item in raw:
                    enc_pwd = item.get("enc_pwd", "")
                    dec = decrypt_vault_secret(enc_pwd)
                    item["password"] = dec
                    if enc_pwd and not dec:
                        # Keep original ciphertext so a later save() cannot wipe it
                        item["_preserved_enc_pwd"] = enc_pwd
                    self.entries.append(item)
            except Exception as e:
                print("[!] Vault load error:", e)

    def save(self):
        try:
            os.makedirs(os.path.dirname(VAULT_FILE), exist_ok=True)
            to_save = []
            for item in self.entries:
                cp = dict(item)
                preserved = cp.pop("_preserved_enc_pwd", "")
                raw_pwd = cp.pop("password", "")
                if not raw_pwd and preserved:
                    cp["enc_pwd"] = preserved
                else:
                    cp["enc_pwd"] = encrypt_vault_secret(raw_pwd)
                to_save.append(cp)
            tmp_file = f"{VAULT_FILE}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(to_save, f, indent=2)
            os.replace(tmp_file, VAULT_FILE)
        except Exception as e:
            print("[!] Vault save error:", e)

    def add_entry(self, domain: str, username: str, password: str):
        self.entries.append({
            "domain": domain.strip().lower(),
            "username": username.strip(),
            "password": password,
        })
        self.save()

    def get_entries_for_domain(self, domain: str) -> List[Dict[str, str]]:
        d = domain.strip().lower()
        if not d:
            return []
        matches = []
        for e in self.entries:
            ed = e.get("domain", "").strip().lower()
            if not ed:
                continue
            if d == ed or d.endswith("." + ed):
                matches.append(e)
        return matches

    @staticmethod
    def generate_password(length: int = 16) -> str:
        chars = string.ascii_letters + string.digits + "!@#$%^&*()_+-="
        return "".join(secrets.choice(chars) for _ in range(length))


class PasswordVaultDialog(QDialog):
    def __init__(self, current_domain: str = "", parent=None):
        super().__init__(parent)
        self.vault = PasswordVault()
        self.current_domain = current_domain
        self.setWindowTitle("Brankas Kata Sandi")
        self.resize(600, 480)
        self.setStyleSheet("""
            QDialog {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel {
                color: #cbd5e1;
            }
            QLineEdit {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 10px;
            }
            QPushButton {
                background-color: #7c3aed;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #6d28d9;
            }
            QListWidget {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                color: #f8fafc;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        hdr_layout = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon("vault", "#a78bfa", 22).pixmap(22, 22))
        header = QLabel("Brankas Kredensial & Generator Sandi")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #a78bfa;")
        hdr_layout.addWidget(icon_lbl)
        hdr_layout.addWidget(header)
        hdr_layout.addStretch()
        layout.addLayout(hdr_layout)

        form_box = QFrame()
        form_box.setStyleSheet("background-color: #1e293b; border-radius: 8px; padding: 10px;")
        f_layout = QVBoxLayout(form_box)

        lbl = QLabel("Tambah Akun Baru:")
        lbl.setStyleSheet("font-weight: bold; color: #38bdf8;")
        f_layout.addWidget(lbl)

        row1 = QHBoxLayout()
        self.domain_input = QLineEdit()
        self.domain_input.setPlaceholderText("Domain / Situs (contoh: github.com)")
        if self.current_domain:
            self.domain_input.setText(self.current_domain)
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("Username / Email")
        row1.addWidget(self.domain_input)
        row1.addWidget(self.user_input)
        f_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.pwd_input = QLineEdit()
        self.pwd_input.setPlaceholderText("Kata Sandi")
        self.pwd_input.setEchoMode(QLineEdit.EchoMode.Password)

        gen_btn = QPushButton("Buat Sandi Kuat")
        gen_btn.setIcon(get_icon("vault", "#ffffff", 14))
        gen_btn.setStyleSheet("background-color: #0284c7;")
        gen_btn.clicked.connect(self._generate_pwd)

        save_btn = QPushButton("Simpan Kredensial")
        save_btn.setIcon(get_icon("plus", "#ffffff", 14))
        save_btn.clicked.connect(self._save_entry)

        row2.addWidget(self.pwd_input)
        row2.addWidget(gen_btn)
        row2.addWidget(save_btn)
        f_layout.addLayout(row2)

        layout.addWidget(form_box)

        layout.addWidget(QLabel("Daftar Kredensial Tersimpan:"))
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget, 1)

        self._refresh_list()

        b_layout = QHBoxLayout()
        copy_user_btn = QPushButton("Salin Username")
        copy_user_btn.clicked.connect(self._copy_username)
        copy_pwd_btn = QPushButton("Salin Password")
        copy_pwd_btn.setStyleSheet("background-color: #059669;")
        copy_pwd_btn.clicked.connect(self._copy_password)
        del_btn = QPushButton("Hapus")
        del_btn.setStyleSheet("background-color: #ef4444;")
        del_btn.clicked.connect(self._delete_entry)

        b_layout.addWidget(copy_user_btn)
        b_layout.addWidget(copy_pwd_btn)
        b_layout.addWidget(del_btn)
        b_layout.addStretch()

        close_btn = QPushButton("Tutup")
        close_btn.setStyleSheet("background-color: #334155;")
        close_btn.clicked.connect(self.accept)
        b_layout.addWidget(close_btn)

        layout.addLayout(b_layout)

    def _generate_pwd(self):
        pwd = PasswordVault.generate_password(16)
        self.pwd_input.setText(pwd)
        self.pwd_input.setEchoMode(QLineEdit.EchoMode.Normal)

    def _save_entry(self):
        d = self.domain_input.text().strip()
        u = self.user_input.text().strip()
        p = self.pwd_input.text()
        if not d or not u or not p:
            QMessageBox.warning(self, "Peringatan", "Semua kolom harus diisi.")
            return
        self.vault.add_entry(d, u, p)
        self.domain_input.clear()
        self.user_input.clear()
        self.pwd_input.clear()
        self._refresh_list()

    def _refresh_list(self):
        self.list_widget.clear()
        for idx, item in enumerate(self.vault.entries):
            display = f"[Site] {item['domain']}   |   [User] {item['username']}   |   [Pass] **********"
            li = QListWidgetItem(display)
            li.setData(Qt.ItemDataRole.UserRole, idx)
            self.list_widget.addItem(li)

    def _copy_username(self):
        item = self.list_widget.currentItem()
        if item:
            idx = item.data(Qt.ItemDataRole.UserRole)
            u = self.vault.entries[idx]["username"]
            QApplication.clipboard().setText(u)
            QMessageBox.information(self, "Tersalin", f"Username disalin: {u}")

    def _copy_password(self):
        item = self.list_widget.currentItem()
        if item:
            idx = item.data(Qt.ItemDataRole.UserRole)
            p = self.vault.entries[idx]["password"]
            QApplication.clipboard().setText(p)
            QMessageBox.information(self, "Tersalin", "Kata sandi disalin ke clipboard!")

    def _delete_entry(self):
        item = self.list_widget.currentItem()
        if item:
            idx = item.data(Qt.ItemDataRole.UserRole)
            del self.vault.entries[idx]
            self.vault.save()
            self._refresh_list()
