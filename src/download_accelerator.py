"""
XBrowser Multi-Thread Download Accelerator Engine (IDM-Style)
Provides:
- High-speed multipart chunked downloads via HTTP Range headers (4-8 concurrent threads)
- Real-time download speed (MB/s / KB/s), progress, and ETA calculation
- Instant Pause and Resume capability with byte-offset tracking
- Seamless concatenation of downloaded chunk parts into final file
- Graceful single-stream fallback when server does not support byte ranges
"""

import os
import re
import time
import threading
import urllib.request
import urllib.parse
from typing import List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QObject, pyqtSignal


def sanitize_filename(name: str) -> str:
    """Sanitizes filename against path traversal, reserved DOS names, and illegal OS characters."""
    if not name:
        return ""
    clean = os.path.basename(name.replace("\\", "/"))
    clean = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", clean).strip(". ")
    stem = os.path.splitext(clean)[0].upper()
    if stem in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}:
        clean = f"_{clean}"
    return clean


class ChunkWorker:
    """Worker responsible for downloading a specific byte slice into a .part file."""

    def __init__(
        self,
        url: str,
        part_file: str,
        start_byte: int,
        end_byte: int,
        headers: Optional[Dict[str, str]] = None,
        speed_limit_kbps: int = 0,
    ):
        self.url = url
        self.part_file = part_file
        self.start_byte = start_byte
        self.end_byte = end_byte
        self.headers = headers or {}
        self.speed_limit_kbps = speed_limit_kbps
        self.downloaded_bytes = 0
        self.is_done = False
        self.error: Optional[str] = None

    def run(self, pause_event: threading.Event, cancel_event: threading.Event, progress_callback):
        try:
            existing_size = 0
            if os.path.exists(self.part_file):
                existing_size = os.path.getsize(self.part_file)

            current_start = self.start_byte + existing_size
            if current_start > self.end_byte:
                self.downloaded_bytes = (self.end_byte - self.start_byte) + 1
                self.is_done = True
                return

            self.downloaded_bytes = existing_size
            req_headers = dict(self.headers)
            req_headers["Range"] = f"bytes={current_start}-{self.end_byte}"
            req_headers["User-Agent"] = (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 XBrowser/2.5"
            )
            req = urllib.request.Request(self.url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                status_code = getattr(resp, "status", resp.getcode() if hasattr(resp, "getcode") else 200)
                if self.start_byte > 0 and status_code != 206:
                    raise RuntimeError(f"Server ignored Range header (HTTP {status_code}); cannot resume chunk safely.")
                if status_code == 200 and existing_size > 0:
                    existing_size = 0
                mode = "ab" if (existing_size > 0 and status_code == 206) else "wb"
                with open(self.part_file, mode) as fp:
                    chunk_size = 32768 if self.speed_limit_kbps > 0 else 65536
                    while not cancel_event.is_set():
                        while pause_event.is_set():
                            time.sleep(0.2)
                            if cancel_event.is_set():
                                return

                        t0 = time.time()
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        fp.write(chunk)
                        chunk_len = len(chunk)
                        self.downloaded_bytes += chunk_len
                        progress_callback(chunk_len)

                        if self.speed_limit_kbps > 0:
                            expected_time = chunk_len / (self.speed_limit_kbps * 1024)
                            elapsed = time.time() - t0
                            if elapsed < expected_time:
                                time.sleep(expected_time - elapsed)

            self.is_done = True
        except Exception as e:
            self.error = str(e)


class AcceleratedDownloadTask(QObject):
    """Represents a single accelerated download task with progress tracking and signals."""

    progress_updated = pyqtSignal(int, float, int, int, str)
    status_changed = pyqtSignal(str)
    finished = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        url: str,
        dest_dir: str,
        file_name: Optional[str] = None,
        num_threads: int = 8,
        headers: Optional[Dict[str, str]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.url = url
        self.dest_dir = dest_dir
        self.num_threads = max(1, min(num_threads, 16))
        self.headers = headers or {}

        if not file_name:
            parsed = urllib.parse.urlparse(url)
            base = os.path.basename(parsed.path)
            file_name = base if base else f"download_{int(time.time())}"
            if "." not in file_name:
                file_name += ".bin"

        self.file_name = sanitize_filename(file_name) or f"download_{int(time.time())}.bin"
        self.final_path = os.path.join(self.dest_dir, self.file_name)
        self.total_bytes = 0
        self.downloaded_bytes = 0
        self.supports_range = False
        self.status = "Menunggu"
        self.speed_mbps = 0.0
        self.eta_str = "--:--"
        self.speed_limit_kbps = 0

        self._bytes_lock = threading.Lock()
        self._pause_event = threading.Event()
        self._cancel_event = threading.Event()
        self._executor: Optional[ThreadPoolExecutor] = None
        self._workers: List[ChunkWorker] = []
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self.status == "Downloading":
            return
        if self.status == "Paused":
            self.resume()
            return
        self.status = "Menyiapkan"
        self.status_changed.emit(self.status)
        self._cancel_event.clear()
        self._pause_event.clear()
        self._thread = threading.Thread(target=self._run_download, daemon=True)
        self._thread.start()

    @staticmethod
    def format_speed(speed_bytes_per_sec: float) -> str:
        mb = speed_bytes_per_sec / 1048576
        if mb >= 1.0:
            return f"{mb:.2f} MB/s"
        kb = speed_bytes_per_sec / 1024
        return f"{kb:.1f} KB/s"

    def pause(self):
        if self.status in ("Downloading", "Menyiapkan"):
            self._pause_event.set()
            self.status = "Paused"
            self.status_changed.emit("Dijeda (Paused)")

    def resume(self):
        if self.status == "Paused":
            self._pause_event.clear()
            self.status = "Downloading"
            self.status_changed.emit("Mengunduh (Multi-Thread)")

    def cancel(self):
        self._cancel_event.set()
        self._pause_event.clear()
        self.status = "Dibatalkan"
        self.status_changed.emit("Dibatalkan")
        if self._executor:
            try:
                self._executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
        self._cleanup_parts()

    def set_speed_limit(self, limit_kbps: int):
        """Sets real-time QoS bandwidth cap (in KB/s). 0 means unlimited."""
        self.speed_limit_kbps = max(0, limit_kbps)
        per_worker = max(1, self.speed_limit_kbps // self.num_threads) if self.speed_limit_kbps > 0 else 0
        for w in self._workers:
            w.speed_limit_kbps = per_worker

    def _cleanup_parts(self):
        try:
            for i in range(self.num_threads):
                p = f"{self.final_path}.part{i}"
                if os.path.exists(p):
                    os.remove(p)
        except Exception:
            pass

    def _on_chunk_bytes(self, num_bytes: int):
        with self._bytes_lock:
            self.downloaded_bytes += num_bytes

    def _run_download(self):
        try:
            if not self.url.lower().startswith(("http://", "https://")):
                raise ValueError(f"Protokol download tidak diizinkan: {self.url}")

            os.makedirs(self.dest_dir, exist_ok=True)
            req_headers = dict(self.headers)
            req_headers["User-Agent"] = (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 XBrowser/2.5"
            )

            self.supports_range = False
            self.total_bytes = 0

            try:
                probe_req = urllib.request.Request(self.url, headers=req_headers, method="HEAD")
                with urllib.request.urlopen(probe_req, timeout=15) as resp:
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        self.total_bytes = int(cl)
                    accept_ranges = resp.headers.get("Accept-Ranges", "")
                    if "bytes" in accept_ranges.lower() and self.total_bytes > 1048576:
                        self.supports_range = True
                    cd = resp.headers.get("Content-Disposition", "")
                    if "filename=" in cd:
                        m = re.search(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';]+)["\']?', cd, re.IGNORECASE)
                        if m:
                            clean_fn = sanitize_filename(urllib.parse.unquote(m.group(1).strip()))
                            if clean_fn:
                                self.file_name = clean_fn
                                self.final_path = os.path.join(self.dest_dir, self.file_name)
            except Exception:
                try:
                    r_headers = dict(req_headers)
                    r_headers["Range"] = "bytes=0-0"
                    r_req = urllib.request.Request(self.url, headers=r_headers)
                    with urllib.request.urlopen(r_req, timeout=15) as resp:
                        cr = resp.headers.get("Content-Range", "")
                        if "/" in cr:
                            tot = cr.split("/")[-1]
                            if tot.isdigit():
                                self.total_bytes = int(tot)
                                if self.total_bytes > 1048576:
                                    self.supports_range = True
                except Exception:
                    pass

            self.status = "Downloading"
            self.status_changed.emit(
                f"Mengunduh ({self.num_threads} Koneksi Multi-Thread)"
                if self.supports_range
                else "Mengunduh (Koneksi Tunggal)"
            )

            start_time = time.time()
            last_time = start_time
            last_bytes = 0

            def monitor_progress():
                nonlocal last_time, last_bytes
                while self.status in ("Downloading", "Paused") and not self._cancel_event.is_set():
                    time.sleep(0.5)
                    now = time.time()
                    elapsed = now - last_time
                    if elapsed >= 0.5:
                        with self._bytes_lock:
                            cur_dl = self.downloaded_bytes
                        bytes_diff = cur_dl - last_bytes
                        speed = (bytes_diff / 1048576) / elapsed if elapsed > 0 else 0.0
                        self.speed_mbps = speed
                        last_time = now
                        last_bytes = cur_dl

                        pct = 0
                        if self.total_bytes > 0:
                            pct = min(100, int((cur_dl / self.total_bytes) * 100))
                            rem_bytes = max(0, self.total_bytes - cur_dl)
                            if speed > 0:
                                rem_sec = int(rem_bytes / (speed * 1024 * 1024))
                                mins, secs = divmod(rem_sec, 60)
                                self.eta_str = f"{mins:02d}:{secs:02d}"
                            else:
                                self.eta_str = "--:--"
                        self.progress_updated.emit(pct, self.speed_mbps, cur_dl, self.total_bytes, self.eta_str)

            monitor_th = threading.Thread(target=monitor_progress, daemon=True)
            monitor_th.start()

            if self.supports_range and self.total_bytes > 0:
                existing_bytes = 0
                for i in range(self.num_threads):
                    part_f = f"{self.final_path}.part{i}"
                    if os.path.exists(part_f):
                        try:
                            existing_bytes += os.path.getsize(part_f)
                        except Exception:
                            pass
                with self._bytes_lock:
                    self.downloaded_bytes = min(existing_bytes, self.total_bytes)

                chunk_len = self.total_bytes // self.num_threads
                self._workers = []
                for i in range(self.num_threads):
                    s = i * chunk_len
                    e = self.total_bytes - 1 if i == self.num_threads - 1 else (s + chunk_len - 1)
                    part_f = f"{self.final_path}.part{i}"
                    per_worker_limit = max(1, self.speed_limit_kbps // self.num_threads) if self.speed_limit_kbps > 0 else 0
                    w = ChunkWorker(self.url, part_f, s, e, headers=req_headers, speed_limit_kbps=per_worker_limit)
                    self._workers.append(w)

                self._executor = ThreadPoolExecutor(max_workers=self.num_threads)
                futures = [
                    self._executor.submit(w.run, self._pause_event, self._cancel_event, self._on_chunk_bytes)
                    for w in self._workers
                ]
                for f in futures:
                    f.result()

                if self._cancel_event.is_set():
                    return

                for w in self._workers:
                    if w.error:
                        raise Exception(f"Chunk error: {w.error}")

                self.status = "Menggabungkan File..."
                self.status_changed.emit(self.status)
                with open(self.final_path, "wb") as outfile:
                    for i in range(self.num_threads):
                        part_f = f"{self.final_path}.part{i}"
                        if os.path.exists(part_f):
                            with open(part_f, "rb") as infile:
                                while True:
                                    blk = infile.read(1048576)
                                    if not blk:
                                        break
                                    outfile.write(blk)
                            os.remove(part_f)
            else:
                with urllib.request.urlopen(urllib.request.Request(self.url, headers=req_headers), timeout=30) as resp:
                    with open(self.final_path, "wb") as outfile:
                        while not self._cancel_event.is_set():
                            while self._pause_event.is_set():
                                time.sleep(0.2)
                                if self._cancel_event.is_set():
                                    return
                            blk = resp.read(65536)
                            if not blk:
                                break
                            outfile.write(blk)
                            self._on_chunk_bytes(len(blk))

            if not self._cancel_event.is_set():
                self.status = "Finished"
                dl = self.total_bytes if self.total_bytes else self.downloaded_bytes
                tot = self.total_bytes if self.total_bytes else self.downloaded_bytes
                self.progress_updated.emit(100, 0.0, dl, tot, "00:00")
                self.status_changed.emit("Selesai")
                self.finished.emit(self.final_path)
        except Exception as e:
            if not self._cancel_event.is_set():
                self.status = "Error"
                self.status_changed.emit(f"Error: {str(e)[:40]}")
                self.error_occurred.emit(str(e))
                self._cleanup_parts()
        finally:
            if self._executor:
                try:
                    self._executor.shutdown(wait=False, cancel_futures=True)
                except TypeError:
                    self._executor.shutdown(wait=False)
                except Exception:
                    pass
                self._executor = None


class DownloadAcceleratorManager(QObject):
    """Central manager for active and historical accelerated download tasks."""

    _instance: Optional["DownloadAcceleratorManager"] = None

    @classmethod
    def get_instance(cls) -> "DownloadAcceleratorManager":
        if cls._instance is None:
            cls._instance = DownloadAcceleratorManager()
        return cls._instance

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tasks: List[AcceleratedDownloadTask] = []
        self.default_dir = os.path.join(os.path.expanduser("~"), "Downloads")

    def add_download(
        self,
        url: str,
        dest_dir: Optional[str] = None,
        file_name: Optional[str] = None,
        num_threads: int = 6,
        headers: Optional[Dict[str, str]] = None,
        save_dir: Optional[str] = None,
    ) -> AcceleratedDownloadTask:
        target_dir = dest_dir or save_dir or self.default_dir
        task = AcceleratedDownloadTask(url, target_dir, file_name, num_threads, headers, self)
        self.tasks.append(task)
        task.start()
        return task

    def get_all_tasks(self) -> List[AcceleratedDownloadTask]:
        return list(self.tasks)
