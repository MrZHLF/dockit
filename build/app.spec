# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置。用法（项目根目录执行）：
   pyinstaller build/app.spec --noconfirm --clean
"""
import os

from PyInstaller.utils.hooks import collect_data_files

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, 'main.py')],
    pathex=[ROOT],
    binaries=[],
    datas=[(os.path.join(ROOT, 'assets'), 'assets')] + collect_data_files('zhconv') + collect_data_files('cnlunar') + collect_data_files('rapidocr_onnxruntime'),
    hiddenimports=[
        'win32com.client', 'win32timezone', 'pythoncom',
        'pdf2docx', 'mammoth', 'qrcode', 'PIL._tkinter_finder',
        'docx', 'fitz', 'pymupdf', 'openpyxl', 'markdown', 'requests',
        'sqlparse', 'cnlunar', 'jsbeautifier', 'cssbeautifier', 'bs4', 'zhconv', 'websocket',
        'jsbeautifier._main', 'cssbeautifier._main',
        'PySide6.QtNetwork', 'PySide6.QtTest', 'PySide6.QtMultimedia',
        'pyttsx3', 'pyttsx3.drivers', 'pyttsx3.drivers.sapi5', 'comtypes',
        'pypinyin', 'jieba',
        'rapidocr_onnxruntime', 'onnxruntime', 'pyclipper',
    ] + [
        # 页面全面懒加载后 importlib 动态导入不再被静态分析发现：
        # 显式列出全部页面模块（其传递依赖 pymupdf/PyAV 等会被自动带入）
        f'app.ui.pages.{m}' for m in
        sorted(os.path.splitext(f)[0]
               for f in os.listdir(os.path.join(ROOT, 'app', 'ui', 'pages'))
               if f.endswith('.py') and not f.startswith('_'))
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PyQt5', 'PyQt6', 'IPython', 'jupyter', 'matplotlib',
              'numpy.f2py', 'pymupdf.layout'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DocKit',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(ROOT, 'assets', 'dockit.ico'),
    version=os.path.join(ROOT, 'build', 'version_info.txt'),
    uac_admin=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='DocKit',
)
