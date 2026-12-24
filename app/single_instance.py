"""单实例锁及唤醒通知，进程退出后由系统自动释放。"""
import ctypes
import hashlib
import os
import sys
from ctypes import wintypes


def is_standard(folder):
    """数据目录是不是系统默认的 %APPDATA%/FetchDeck。用环境变量把 APPDATA 指到别处（便携使用、测试）时不是。"""
    if sys.platform == 'darwin':
        return os.path.realpath(folder) == os.path.realpath(os.path.expanduser('~/Library/Application Support/FetchDeck'))
    if sys.platform != 'win32':
        return True
    try:
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x001a, None, 0, buf)       # CSIDL_APPDATA
        standard = os.path.join(buf.value, 'FetchDeck')
    except Exception:  # noqa: BLE001
        return True
    return not buf.value or os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(standard))


def name_for(folder):
    """锁的名字跟着数据目录走：同一份数据只能开一个软件。
    默认位置用固定的名字（和旧版本互相认得出），别的位置是另一份数据，可以和正常那份同时开。"""
    base = 'FetchDeck.App'
    if is_standard(folder):
        return base
    return base + '.' + hashlib.sha1(os.path.normcase(os.path.abspath(folder)).encode('utf-8')).hexdigest()[:12]


def default_name():
    from .config import DATA
    return name_for(DATA)


def ai_event(folder):
    """AI 助手靠这个系统通知看软件开没开（link_agent/desktop.py），开着就请软件接手下载"""
    return 'Local\\' + name_for(folder) + '.AiDownload'


class SingleInstance:
    def __init__(self, name=None):
        name = name or default_name()
        self._mutex = self._event = self._ai = None
        self._file = None
        self.primary = True
        if sys.platform == 'darwin':
            import fcntl
            from .config import DATA
            # 锁文件不能删除，否则另一进程可能在不同 inode 上也拿到锁。
            path = os.path.join(DATA, hashlib.sha256(name.encode()).hexdigest()[:16] + '.lock')
            self._file = open(path, 'a+b', buffering=0)
            try:
                fcntl.flock(self._file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.primary = False
                self._file.write(b'1')
            return
        if sys.platform != 'win32':
            return
        self._kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        for name_, args, result in (
            ('CreateMutexW', [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            ('CreateEventW', [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            ('WaitForSingleObject', [wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
            ('SetEvent', [wintypes.HANDLE], wintypes.BOOL),
            ('ReleaseMutex', [wintypes.HANDLE], wintypes.BOOL),
            ('CloseHandle', [wintypes.HANDLE], wintypes.BOOL),
        ):
            fn = getattr(self._kernel, name_)
            fn.argtypes, fn.restype = args, result
        try:
            # 先创建通知事件，保证主进程尚在初始化时也不会丢失唤醒请求。
            self._event = self._kernel.CreateEventW(None, False, False, 'Local\\' + name + '.Activate')
            if not self._event:
                raise ctypes.WinError(ctypes.get_last_error())
            self._mutex = self._kernel.CreateMutexW(None, False, 'Local\\' + name + '.Mutex')
            if not self._mutex:
                raise ctypes.WinError(ctypes.get_last_error())
            result = self._kernel.WaitForSingleObject(self._mutex, 0)
            if result == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
            self.primary = result in (0, 0x80)  # 获得锁，或上一个进程异常退出
            if self.primary:        # 见 ai_event()。建不了不影响别的功能
                self._ai = self._kernel.CreateEventW(None, False, False, 'Local\\' + name + '.AiDownload')
            else:
                ctypes.windll.user32.AllowSetForegroundWindow(0xFFFFFFFF)
                if not self._kernel.SetEvent(self._event):
                    raise ctypes.WinError(ctypes.get_last_error())
        except Exception:
            self.close()
            raise

    def activation_requested(self):
        if self._file and self.primary and os.fstat(self._file.fileno()).st_size:
            self._file.truncate(0)
            return True
        return bool(self._event and self._kernel.WaitForSingleObject(self._event, 0) == 0)

    def ai_requested(self):
        return bool(self._ai and self._kernel.WaitForSingleObject(self._ai, 0) == 0)

    def close(self):
        if self._file:
            self._file.close()
            self._file = None
        if self._ai:
            self._kernel.CloseHandle(self._ai)
            self._ai = None
        if self._mutex:
            if self.primary:
                self._kernel.ReleaseMutex(self._mutex)
            self._kernel.CloseHandle(self._mutex)
            self._mutex = None
        if self._event:
            self._kernel.CloseHandle(self._event)
            self._event = None
