"""验证本地 .app 的原生架构、签名、启动和正常退出。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / 'dist/FetchDeck.app'
EXE = BUNDLE / 'Contents/MacOS/FetchDeck'


class BundleTest(unittest.TestCase):
    def test_architecture(self):
        subprocess.run(['codesign', '--verify', '--deep', '--strict', BUNDLE], check=True)
        libs = BUNDLE / 'Contents/Frameworks'
        for exe in (EXE, libs / 'pan-engine', libs / 'ffmpeg/ffmpeg', libs / 'ffmpeg/ffprobe'):
            self.assertIn('arm64', subprocess.check_output(['file', exe], text=True))

    def test_launch(self):
        with tempfile.TemporaryDirectory(prefix='mac-app-') as box:
            env = dict(os.environ, PATH='/usr/bin:/bin:/usr/sbin:/sbin')
            proc = subprocess.Popen([EXE, '--mac-smoke', box], cwd='/', env=env)
            try:
                deadline = time.monotonic() + 25
                while time.monotonic() < deadline and proc.poll() is None:
                    data = next(Path(box).glob('vd-smoke-*/FetchDeck'), None)
                    if data and (data / 'history.db').exists() and (data / 'pan').is_dir():
                        break
                    time.sleep(.2)
                self.assertIsNone(proc.poll())
                self.assertIsNotNone(data)
                self.assertTrue((data / 'history.db').is_file())
                env['APPDATA'] = str(data.parent)
                subprocess.run([EXE], cwd='/', env=env, check=True, timeout=12)
                while time.monotonic() < deadline and proc.poll() is None:
                    child = subprocess.run(['pgrep', '-P', str(proc.pid), '-x', 'pan-engine'], capture_output=True)
                    if child.returncode == 0:
                        break
                    time.sleep(.25)
                else:
                    self.fail('引擎未启动。' + (data / 'logs/app.log').read_text(encoding='utf-8')[-500:])
                engine = int(child.stdout)
                time.sleep(1)
                # 只向本次启动的 PID 发送 macOS 正常退出请求。
                script = f'ObjC.import("AppKit"); $.NSRunningApplication.runningApplicationWithProcessIdentifier({proc.pid}).terminate'
                subprocess.run(['osascript', '-l', 'JavaScript', '-e', script], check=True, timeout=8)
                code = proc.wait(timeout=15)
                crash = data / 'logs/crash.log'
                self.assertEqual(code, 0, crash.read_text(encoding='utf-8')[-3000:] if crash.exists() else '')
                self.assertTrue(json.loads((data / 'config.json').read_text(encoding='utf-8'))['window_geometry'])
                self.assertTrue((data.parent / 'clean').exists(), '临时钥匙串条目未清理')
                with self.assertRaises(ProcessLookupError):
                    os.kill(engine, 0)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=8)


if __name__ == '__main__':
    unittest.main(verbosity=2)
