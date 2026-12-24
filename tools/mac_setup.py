"""为 Apple Silicon 准备本地 FFmpeg 和网盘引擎，源码和 .app 共用。"""
import concurrent.futures
import gzip
import hashlib
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/'
MIRROR = 'https://registry.npmmirror.com/-/binary/ffmpeg-static/b6.1.1/'
ARCHIVES = {
    'ffmpeg': '8923876afa8db5585022d7860ec7e589af192f441c56793971276d450ed3bbfa',
    'ffprobe': 'd986a8ec7b030899fe66a8a288ed809a3543338705a3ce178cfb85869c5d80be',
}
# GitHub Releases 给出的原始可执行文件 SHA-256。传输用同版的 gzip 包。
TOOLS = {
    'ffmpeg': 'a90e3db6a3fd35f6074b013f948b1aa45b31c6375489d39e572bea3f18336584',
    'ffprobe': 'bb2db6f5d8cef919da12fbf592119a987202a8c060a886f3cab091f9cab90b64',
}
TAGS = 'nowebtorrent,purego_utp,nosqlite'


def download(name, archive):
    for base in (BASE, MIRROR):
        url = base + name + '-darwin-arm64.gz'
        print('下载', url, flush=True)
        archive.unlink(missing_ok=True)
        result = subprocess.run(['/usr/bin/curl', '-q', '-fsSL', '--proto', '=https', '--proto-redir', '=https',
                                 '--connect-timeout', '10', '--max-time', '600', '--max-filesize', '25000000',
                                 '--speed-limit', '12288', '--speed-time', '25', url, '-o', archive])
        if result.returncode:
            continue
        if hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVES[name]:
            return
        print(name, '压缩包校验失败，拒绝解压', file=sys.stderr)
    raise RuntimeError(f'{name} 下载失败，检查网络后重试。未安装未验证的程序。')


def media(name):
    dest = ROOT / 'ffmpeg' / name
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            archive = Path(tmp) / (name + '.gz')
            download(name, archive)
            path = Path(tmp) / name
            with gzip.open(archive, 'rb') as inp:
                path.write_bytes(inp.read(64 << 20))
            if hashlib.sha256(path.read_bytes()).hexdigest() != TOOLS[name]:
                raise ValueError(f'{name} 文件校验失败')
            path.chmod(0o755)
            os.link(path, dest)
    elif hashlib.sha256(dest.read_bytes()).hexdigest() != TOOLS[name]:
        raise ValueError(f'已有其他版本，未覆盖 {dest}，请先移走再重新运行')
    print(subprocess.check_output([dest, '-version'], text=True).splitlines()[0], flush=True)


def build_engine():
    subprocess.run(['go', 'build', '-p', '3', '-mod=readonly', '-tags', TAGS, '-trimpath', '-ldflags', '-s -w',
                    '-o', 'bin/pan-engine', './cmd/pan-engine'], cwd=ROOT / 'pan',
                   env=dict(os.environ, GOARCH='arm64', CGO_ENABLED='0'), check=True)


if __name__ == '__main__':
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise SystemExit('请使用 Apple Silicon Mac 和原生 arm64 的 Python 3.13')
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(media, TOOLS))
    if '--media-only' not in sys.argv:
        build_engine()
