"""自動下載相依程式（ffmpeg、deno）。

只支援 Windows x64：從官方來源下載 zip，驗證 SHA-256 後，只把需要的執行檔解壓到程式目錄。
"""
import hashlib
import os
import re
import ssl
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from PySide6.QtCore import QObject, Signal

try:
    import certifi
except ImportError:  # pragma: no cover - certifi 是 yt-dlp 的相依套件，通常都有
    certifi = None

# 每個工具的下載來源：zip 本體、檢查碼檔案、要從 zip 裡取出的檔名
SOURCES = {
    "ffmpeg": {
        "url": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
        "sha256_url": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip.sha256",
        "files": ["ffmpeg.exe", "ffprobe.exe"],
    },
    "deno": {
        "url": "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip",
        "sha256_url": "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip.sha256sum",
        "files": ["deno.exe"],
    },
}

CHUNK_SIZE = 256 * 1024
TIMEOUT = 30
SHA256_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")


def is_supported() -> bool:
    """自動下載只提供 Windows 版的執行檔"""
    return sys.platform == "win32"


def parse_sha256(text: str) -> str:
    """檢查碼檔案可能只有雜湊值（gyan.dev），也可能是 PowerShell Get-FileHash 的格式（deno）"""
    match = SHA256_RE.search(text)
    if match is None:
        raise ValueError("無法從檢查碼檔案讀出 SHA-256")
    return match.group(0).lower()


class DownloadCancelled(Exception):
    pass


class DependencyDownloader(QObject):
    """在背景執行緒下載並安裝相依程式，進度與結果以 signal 回報"""

    progress = Signal(str, int, int)  # 工具名稱、已下載位元組、總位元組（未知為 -1）
    message = Signal(str)
    finished = Signal(list)  # 安裝失敗（或被取消）的工具

    def __init__(self, target_dir: Path, sources: dict = SOURCES, parent=None):
        super(DependencyDownloader, self).__init__(parent)
        self.target_dir = Path(target_dir)
        self.sources = sources
        self._cancelled = False
        context = ssl.create_default_context(cafile=certifi.where() if certifi else None)
        self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
        self._opener.addheaders = [("User-Agent", "YT_DLP_QT")]

    def cancel(self):
        self._cancelled = True

    def run(self, tools: list):
        failed = []
        for i, tool in enumerate(tools):
            if self._cancelled:
                failed.extend(tools[i:])
                break
            try:
                self._install(tool)
                self.message.emit(f"{tool} 已安裝到 {self.target_dir}")
            except DownloadCancelled:
                self.message.emit("已取消下載")
                failed.extend(tools[i:])
                break
            except Exception as e:
                self.message.emit(f"{tool} 下載失敗：{e}")
                failed.append(tool)
        self.finished.emit(failed)

    def _install(self, tool: str):
        source = self.sources[tool]
        self.message.emit(f"正在下載 {tool}…")
        with self._opener.open(source["sha256_url"], timeout=TIMEOUT) as resp:
            expected = parse_sha256(resp.read().decode("utf-8", errors="replace"))

        self.target_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{tool}-", suffix=".zip.part", dir=self.target_dir)
        tmp_path = Path(tmp_name)
        try:
            digest = hashlib.sha256()
            with os.fdopen(fd, "wb") as out, self._opener.open(source["url"], timeout=TIMEOUT) as resp:
                total = int(resp.headers.get("Content-Length") or -1)
                received = 0
                while True:
                    if self._cancelled:
                        raise DownloadCancelled()
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    out.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    self.progress.emit(tool, received, total)

            if digest.hexdigest() != expected:
                raise ValueError("檔案的 SHA-256 檢查碼不符，可能下載不完整，請重試")
            self.message.emit(f"{tool} 檢查碼驗證成功，正在解壓縮…")
            self._extract(tmp_path, source["files"])
        finally:
            tmp_path.unlink(missing_ok=True)

    def _extract(self, zip_path: Path, wanted: list):
        wanted_lower = {name.lower(): name for name in wanted}
        found = {}
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                # 只取檔名比對，不使用 zip 內的路徑，避免寫到程式目錄以外的地方
                name = PurePosixPath(info.filename.replace("\\", "/")).name.lower()
                if name in wanted_lower and not info.is_dir() and name not in found:
                    found[name] = info
            missing = [wanted_lower[n] for n in wanted_lower if n not in found]
            if missing:
                raise ValueError(f"壓縮檔裡找不到 {', '.join(missing)}")
            for name, info in found.items():
                dest = self.target_dir / wanted_lower[name]
                tmp_dest = dest.with_name(dest.name + ".part")
                try:
                    with zf.open(info) as src, open(tmp_dest, "wb") as out:
                        while chunk := src.read(CHUNK_SIZE):
                            out.write(chunk)
                    os.replace(tmp_dest, dest)
                finally:
                    tmp_dest.unlink(missing_ok=True)
