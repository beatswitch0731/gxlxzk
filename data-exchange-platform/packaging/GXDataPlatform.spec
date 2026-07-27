# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


project_root = Path(SPECPATH).resolve().parent

datas = [
    (str(project_root / "server" / "static"), "server/static"),
    (str(project_root / "agent" / "static" / "index.html"), "agent/static"),
    (str(project_root / "agent" / "static" / "app.js"), "agent/static"),
    (str(project_root / "agent" / "static" / "style.css"), "agent/static"),
    (
        str(project_root / "agent" / "static" / "vendor" / "node_modules" / "markdown-it" / "dist" / "markdown-it.min.js"),
        "agent/static/vendor/node_modules/markdown-it/dist",
    ),
    (
        str(project_root / "agent" / "static" / "vendor" / "node_modules" / "echarts" / "dist" / "echarts.min.js"),
        "agent/static/vendor/node_modules/echarts/dist",
    ),
    (
        str(project_root / "agent" / "static" / "vendor" / "node_modules" / "lucide" / "dist" / "umd" / "lucide.min.js"),
        "agent/static/vendor/node_modules/lucide/dist/umd",
    ),
    (str(project_root / "intelligence" / "schema.sql"), "intelligence"),
    (str(project_root / "pricing" / "intelligence_schema.sql"), "pricing"),
    (str(project_root / "storage" / "schema.sql"), "storage"),
    (str(project_root / "legacy" / "scraper-bytecode"), "legacy/scraper-bytecode"),
    (str(project_root / "build" / "desktop-seed" / "storage"), "seed/storage"),
]
binaries = []
hiddenimports = []

for package in ("playwright", "curl_cffi", "apscheduler", "tzdata", "pystray", "PIL"):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

for package in (
    "agent",
    "intelligence",
    "pricing",
    "scheduler",
    "scraper",
    "storage",
):
    hiddenimports += collect_submodules(package)

a = Analysis(
    [str(project_root / "desktop_launcher.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "unittest.mock"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GXDataPlatform",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="GXDataPlatform",
)
