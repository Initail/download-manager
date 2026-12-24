"""Apple Silicon 本地开发包。用 .venv/bin/python -m PyInstaller -y macos.spec 构建。"""
from importlib import metadata
import json
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH)
sys.path.insert(0, SPECPATH)
from app import APP_NAME, APP_VERSION

assets = root / 'build' / 'mac-assets'
assets.mkdir(parents=True, exist_ok=True)
deps = {name: metadata.version(name) for name in
        ('curl-cffi', 'websockets', 'requests', 'urllib3', 'certifi', 'brotli', 'mutagen', 'pycryptodomex')}
(assets / 'bundled_deps.json').write_text(json.dumps(deps), encoding='utf-8')
(assets / 'ytdlp_version.txt').write_text(metadata.version('yt-dlp'), encoding='utf-8')
datas = [(str(assets / name), '.') for name in ('ytdlp_version.txt', 'bundled_deps.json')]
datas += [('app/icon.ico', 'app'), ('app/fonts', 'app/fonts'), ('LICENSE', '.'), ('notices/common.txt', 'notices')]
datas += collect_data_files('yt_dlp_ejs')
binaries = [('pan/bin/pan-engine', '.'), ('ffmpeg/ffmpeg', 'ffmpeg'), ('ffmpeg/ffprobe', 'ffmpeg')]
analysis = Analysis(
    ['main.py'], pathex=[SPECPATH], datas=datas, binaries=binaries,
    hiddenimports=collect_submodules('yt_dlp_ejs') + ['curl_cffi', 'zxingcpp', 'keyring.backends.macOS'],
    excludes=['tkinter', 'mcp', 'pydantic', 'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtTest'],
)
exe = EXE(PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True, name='FetchDeck',
          console=False, target_arch='arm64', upx=False)
coll = COLLECT(exe, analysis.binaries, analysis.datas, name='FetchDeck', upx=False)
app = BUNDLE(coll, name=APP_NAME + '.app', icon='app/icon.ico', bundle_identifier='com.initail.FetchDeck',
             info_plist={'CFBundleDisplayName': APP_NAME, 'CFBundleShortVersionString': APP_VERSION,
                         'CFBundleVersion': APP_VERSION, 'LSMinimumSystemVersion': '14.0',
                         'NSHighResolutionCapable': True, 'NSDownloadsFolderUsageDescription': '保存和管理你选择下载的文件。'})
