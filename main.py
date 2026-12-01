# -*- coding: utf-8 -*-
"""文档百宝箱 DocKit 启动器（PyInstaller 打包入口）"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.main import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())
