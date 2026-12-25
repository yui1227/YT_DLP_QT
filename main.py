from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
import os
import sys
from os import path
from MainUi_func import Ui_MainFunc
from AppPath import get_app_dir

def load_stylesheet(stylesheet_path: str) -> str:
    if not path.exists(stylesheet_path):
        return ""
    with open(stylesheet_path, "r", encoding='utf-8') as f:
        return f.read()

def main():
    # 讓放在程式目錄的 ffmpeg、deno 不論從哪裡啟動都找得到（從原始碼執行時 yt-dlp 不會找程式目錄）
    os.environ["PATH"] = str(get_app_dir()) + os.pathsep + os.environ.get("PATH", "")
    app = QApplication(sys.argv)
    QFontDatabase.addApplicationFont(":/Cubic_11.ttf")
    ui = Ui_MainFunc()
    ui.show()
    app.setStyleSheet(load_stylesheet(str(get_app_dir() / "styles.qss")))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
