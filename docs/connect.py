"""FetchDeck installer. Python 3.8+ bootstrap, Python 3.13 isolated runtime."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

URL = 'https://github.com/Initail/download-manager.git'
HOME = Path.home()
NAME = 'fetchdeck'
MAC = sys.platform == 'darwin'


def run(*args, **kwargs):
    print('+', *args, file=sys.stderr, flush=True)
    subprocess.run(args, check=True, stdout=sys.stderr, **kwargs)


def source():
    if __file__ != '<stdin>':
        here = Path(__file__).resolve().parents[1]
        if (here / 'agent_main.py').is_file() and (here / 'docs/connect.py').resolve() == Path(__file__).resolve():
            return here
    root = HOME / '.local/share/fetchdeck/source'
    if root.is_symlink():
        raise SystemExit('安装路径是符号链接，已停止。')
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        run('git', 'clone', '--depth', '1', '--branch', 'main', URL, root)
    else:
        origin = subprocess.check_output(['git', '-C', root, 'remote', 'get-url', 'origin'], text=True).strip()
        branch = subprocess.check_output(['git', '-C', root, 'branch', '--show-current'], text=True).strip()
        if origin != URL or branch != 'main' or subprocess.check_output(['git', '-C', root, 'status', '--porcelain']):
            raise SystemExit('安装目录已有其他项目或本地改动，已保留。')
        run('git', '-C', root, 'pull', '--ff-only', 'origin', 'main')
    return root


def environment(root):
    folder = root / '.agent-venv'
    py = folder / ('bin/python' if MAC else 'Scripts/python.exe')
    if folder.is_symlink():
        raise SystemExit('虚拟环境路径是符号链接，已停止。')
    uv = shutil.which('uv')
    if not py.exists():
        managed = HOME / '.local/share/uv/python/cpython-3.13-macos-aarch64-none/bin/python3.13'
        if MAC and managed.is_file():
            run(managed, '-m', 'venv', folder)
        elif sys.version_info[:2] == (3, 13):
            run(sys.executable, '-m', 'venv', folder)
        elif shutil.which('python3.13'):
            run('python3.13', '-m', 'venv', folder)
        elif uv:
            run(uv, 'venv', '--python', 'cpython-3.13-macos-aarch64-none' if MAC else '3.13', folder)
        elif not MAC and shutil.which('py'):
            run('py', '-3.13', '-m', 'venv', folder)
        else:
            raise SystemExit('请安装 Python 3.13 或 uv 后重试。')
    run(py, '-I', '-c', 'import sys,platform; assert sys.version_info[:2] == (3,13); assert sys.platform!="darwin" or platform.machine()=="arm64"')
    install = [uv, 'pip', 'install', '--python', py] if uv else [py, '-I', '-m', 'pip', 'install']
    run(*install, '--only-binary=:all:', '-r', root / 'requirements-agent.txt')
    if MAC:
        run(py, '-I', root / 'tools/mac_setup.py', '--media-only')
    elif not (root / 'ffmpeg').exists():
        run(py, '-I', root / 'tools/ci_ffmpeg.py')
    for binary in ('ffmpeg', 'ffprobe'):
        if not (root / 'ffmpeg' / (binary if MAC else binary + '.exe')).is_file():
            raise SystemExit('媒体工具不完整，请核对 ffmpeg 目录。')
    return str(py)


def register(client, root, command):
    cli = shutil.which(client)
    if not cli:
        raise SystemExit(f'没有找到 {client} CLI。可使用 json 模式。')
    codex = client == 'codex'
    config = Path(os.environ.get('CODEX_HOME' if codex else 'CLAUDE_CONFIG_DIR',
                                 HOME / ('.codex' if codex else '.claude')))
    dest = config / 'skills' / NAME
    src = root / 'skills' / NAME
    if dest.is_symlink() or dest.parent.is_symlink():
        raise SystemExit('Skill 目录是符号链接，未更改配置。')
    if dest.exists():
        for file in src.rglob('*'):
            if file.is_file():
                target = dest / file.relative_to(src)
                if not target.is_file() or target.is_symlink() or target.read_bytes() != file.read_bytes():
                    raise SystemExit('同名 Skill 已存在且内容不同，未覆盖。')
    get = [cli, 'mcp', 'get', NAME] + (['--json'] if codex else [])
    old = subprocess.run(get, text=True, capture_output=True)
    if old.returncode == 0:
        if codex:
            spec = json.loads(old.stdout)['transport']
            same = [spec.get('command'), *spec.get('args', [])] == command
        else:
            same = command[0] in old.stdout and command[-1] in old.stdout
        if not same:
            raise SystemExit('已有其他 fetchdeck 服务，未覆盖。')
    else:
        if not any(t in (old.stderr + old.stdout).lower() for t in ('no mcp server', 'not found', 'does not exist', 'no server')):
            raise SystemExit(f'{client} mcp get 失败（退出码 {old.returncode}），未改动客户端。请检查 CLI 或改用 json 模式。')
        scope = [] if codex else ['--scope', 'user', '--transport', 'stdio']
        run(cli, 'mcp', 'add', *scope, NAME, '--', *command)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest)
    if codex:
        saved = json.loads(subprocess.check_output(get, text=True))['transport']
        if [saved['command'], *saved['args']] != command:
            raise SystemExit('Codex MCP 配置核对失败。')
    print(f'{client} 已接入 fetchdeck。新建会话后，发送「检查下载助手连接」。')


def main():
    parser = argparse.ArgumentParser(description='安装本地 FetchDeck MCP 与 Skill')
    parser.add_argument('client', choices=['codex', 'claude', 'json'], default='codex', nargs='?')
    args = parser.parse_args()
    if not MAC and os.name != 'nt':
        raise SystemExit('支持 Apple Silicon macOS 和 Windows。')
    root = source()
    python = environment(root)
    command = [python, '-I', '-B', '-X', 'utf8', str(root / 'agent_main.py')]
    run(python, '-I', root / 'tools/check_mcp.py', *command, timeout=60)
    if args.client == 'json':
        print(json.dumps({'mcpServers': {NAME: {'command': python, 'args': command[1:]}}}, ensure_ascii=False, indent=2))
    else:
        register(args.client, root, command)


if __name__ == '__main__':
    main()
