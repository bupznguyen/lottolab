# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:/AI/LottoLab/build/installer_source.py'],
    pathex=[],
    binaries=[],
    datas=[('D:/AI/LottoLab/release/v0.5.2/LottoLab-v0.5.2-win-x64.zip', '.'), ('D:/AI/LottoLab/build/uninstaller_dist/uninstall.exe', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='LottoLab-Setup-v0.5.2-x64',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['D:/AI/LottoLab/assets/lottolab.ico'],
)
