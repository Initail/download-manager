"""由当前桌面打开文件、网址，或在文件管理器里选中下载结果。"""
import os
import subprocess
import sys


def open_item(path):
    if sys.platform == 'darwin':
        subprocess.Popen(['/usr/bin/open', '--', os.fspath(path)])
    else:
        os.startfile(path)


def reveal(path):
    if sys.platform == 'darwin':
        subprocess.Popen(['/usr/bin/open', '-R', '--', os.path.abspath(path)])
    else:
        subprocess.Popen(['explorer', '/select,', os.path.normpath(path)])
