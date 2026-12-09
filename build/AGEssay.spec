from pathlib import Path
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH).resolve().parent

datas = [(str(root / 'icons'), 'icons'), (str(root / 'release.json'), '.'), (str(root / 'assets/ocr'), 'assets/ocr'), (str(root / 'assets/language'), 'assets/language'), (str(root / 'assets/AI-接入教程.html'), 'assets'), (str(root / 'assets/knowledge'), 'assets/knowledge'), (str(root / 'assets/fonts'), 'assets/fonts')]
datas += collect_data_files('rapidocr_onnxruntime')
datas += collect_data_files('spellchecker')


a = Analysis(
    [str(root / 'source/app.py')],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=['rapidocr_onnxruntime', 'docx', 'pymupdf'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtNetwork'],
    noarchive=False,
    optimize=0,
)
# Qt uses the Windows ICU forwarder; bundled Poppler ICU exports incompatible suffixed symbols.
a.binaries = [entry for entry in a.binaries if entry[0].lower() not in {'icuuc.dll', 'icudt78.dll'}]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AGEssay4',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(root / 'icons/AGEssay4.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AGEssay4',
)
