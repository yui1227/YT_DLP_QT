import html
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)
from yt_dlp.utils import format_bytes

from DependencyDownloader import DependencyDownloader, SOURCES, is_supported


class DependencyDialog(QDialog):
    """缺少相依程式時的提示。非 modal，不會擋住主視窗；Windows 上可以直接自動下載"""

    startDownload = Signal(list)
    log = Signal(str)  # 轉給主視窗的輸出區

    def __init__(
        self,
        missing: list,
        manual_urls: dict,
        target_dir: Path,
        is_available: Callable[[str], bool],
        parent=None,
        sources: dict = SOURCES,
        supported: bool | None = None,
    ):
        super(DependencyDialog, self).__init__(parent)
        self.setObjectName("DependencyDialog")
        self.setWindowTitle("缺少的相依程式")
        self.setModal(False)
        self.missing = list(missing)
        self.manual_urls = manual_urls
        self.target_dir = Path(target_dir)
        self.is_available = is_available
        self.sources = sources
        self.supported = is_supported() if supported is None else supported
        self.thread = None
        self.downloader = None
        self.closeWhenFinished = False

        self.lblMessage = QLabel(self)
        self.lblMessage.setWordWrap(True)
        self.lblMessage.setOpenExternalLinks(True)
        self.lblStatus = QLabel(self)
        self.lblStatus.setWordWrap(True)
        self.lblStatus.setTextFormat(Qt.TextFormat.PlainText)
        self.progressBar = QProgressBar(self)
        self.progressBar.hide()

        self.btnDownload = QPushButton("自動下載", self)
        self.btnDownload.clicked.connect(self.onDownload)
        self.btnClose = QPushButton("關閉", self)
        self.btnClose.clicked.connect(self.close)
        self.btnDownload.setVisible(self.supported)

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(self.btnDownload)
        buttons.addWidget(self.btnClose)

        layout = QVBoxLayout(self)
        layout.addWidget(self.lblMessage)
        layout.addWidget(self.progressBar)
        layout.addWidget(self.lblStatus)
        layout.addLayout(buttons)

        self.updateMessage()
        self.resize(720, self.sizeHint().height())

    def updateMessage(self):
        items = "".join(
            f"<li><b>{tool.upper()}</b>：<a href='{html.escape(self.manual_urls.get(tool, ''))}'>"
            f"{html.escape(self.manual_urls.get(tool, '請搜尋官網下載'))}</a></li>"
            for tool in self.missing
        )
        hint = (
            "按「自動下載」會從官方來源下載並放到程式目錄，也可以自行下載後放到："
            if self.supported
            else "請自行下載後放到程式目錄或加入 PATH："
        )
        self.lblMessage.setText(
            "偵測到系統缺少必要的執行檔，部分功能將受限："
            f"<ul>{items}</ul>{hint}<br><code>{html.escape(str(self.target_dir))}</code>"
        )

    def setStatus(self, text: str):
        self.lblStatus.setText(text)
        self.log.emit(text)

    def onDownload(self):
        self.btnDownload.setEnabled(False)
        self.btnClose.setText("取消")
        self.progressBar.setRange(0, 0)
        self.progressBar.show()

        if self.downloader is not None:
            # 重試時不要讓上一次的 downloader 也收到開始訊號
            self.startDownload.disconnect(self.downloader.run)
        self.thread = QThread(self)
        self.downloader = DependencyDownloader(self.target_dir, self.sources)
        self.downloader.moveToThread(self.thread)
        self.startDownload.connect(self.downloader.run)
        self.downloader.progress.connect(self.onProgress)
        self.downloader.message.connect(self.setStatus)
        self.downloader.finished.connect(self.onFinished)
        self.thread.finished.connect(self.downloader.deleteLater)
        self.thread.start()
        self.startDownload.emit(list(self.missing))

    def onProgress(self, tool: str, received: int, total: int):
        if total > 0:
            self.progressBar.setRange(0, total)
            self.progressBar.setValue(received)
            self.progressBar.setFormat(f"{tool}：{format_bytes(received)} / {format_bytes(total)}")
        else:
            self.progressBar.setRange(0, 0)

    def onFinished(self, failed: list):
        self.stopThread()
        self.progressBar.hide()
        self.btnClose.setText("關閉")
        self.btnClose.setEnabled(True)
        # 以實際檢查結果為準
        self.missing = [tool for tool in self.missing if not self.is_available(tool)]
        if not self.missing:
            self.lblMessage.setText(
                f"相依程式都已安裝到程式目錄：<br><code>{html.escape(str(self.target_dir))}</code>")
            self.setStatus("相依程式都已安裝完成，可以關閉這個視窗。")
            self.btnDownload.hide()
        else:
            self.updateMessage()
            self.setStatus(f"{self.lblStatus.text()}\n仍缺少：{', '.join(self.missing)}，可以再按「自動下載」重試，或自行下載。")
            self.btnDownload.setText("重試")
            self.btnDownload.setEnabled(True)
        if self.closeWhenFinished:
            self.closeWhenFinished = False
            self.close()

    def stopThread(self):
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait()
            self.thread = None

    def isDownloading(self) -> bool:
        return self.thread is not None

    def closeEvent(self, event):
        if self.isDownloading():
            # 下載中按「取消」或關閉視窗：先停止下載，等背景執行緒結束後再關閉
            self.downloader.cancel()
            self.btnClose.setEnabled(False)
            self.setStatus("正在取消下載…")
            # 由主執行緒的 onFinished 在背景執行緒結束後關閉視窗
            self.closeWhenFinished = True
            event.ignore()
            return
        super().closeEvent(event)
