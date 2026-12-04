import sys
from pathlib import Path


def get_app_dir() -> Path:
    """取得程式執行檔所在的絕對路徑（PyInstaller 打包後為 exe 所在目錄）"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent
