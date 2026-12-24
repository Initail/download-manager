"""Apple Silicon 实机回归。用临时数据目录、独立浏览器配置和本机 HTTP 测试片。"""
import os
from pathlib import Path
import platform
import queue
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid

from testkit import sandbox

if sys.platform != 'darwin':
    raise unittest.SkipTest('仅适用于 macOS')

BOX = Path(sandbox())
from offline.support import _Server
from app import bilibili, browser, config, core, desktop_files, ffmpeg_runner, gui, library_ui, mac_store, pan, secure_store
from app.history import History, video_key
from app.single_instance import SingleInstance


class MacTest(unittest.TestCase):
    def test_data(self):
        from app.core.redaction import redact
        self.assertEqual(redact('/Users/example/Downloads/a.mp4'), '~/Downloads/a.mp4')
        with patch.dict(os.environ, APPDATA=''):
            self.assertEqual(Path(config.data_root()), Path.home() / 'Library/Application Support/FetchDeck')
        self.assertEqual(Path(config.DATA), BOX / 'FetchDeck')
        self.assertEqual(config.DATA, bilibili.DATA_DIR)
        self.assertEqual(Path(pan.DATA_DIR).parent, Path(config.DATA))
        self.assertEqual(Path(config.DEFAULT_DOWNLOAD_DIR).parent, Path.home() / 'Downloads')

    def test_finder_runtime(self):
        with patch.dict(os.environ, PATH='/usr/bin:/bin'):
            with patch('app.core.options.shutil.which', side_effect=lambda name, path=None:
                       '/opt/homebrew/bin/node' if (name, path) == ('node', '/opt/homebrew/bin') else None):
                self.assertEqual(core._find_js_runtimes()['node']['path'], '/opt/homebrew/bin/node')

    def test_encryption(self):
        data = b'cookie-for-test'
        encrypted = secure_store.protect(data)
        self.assertTrue(encrypted.startswith(secure_store.MAGIC))
        self.assertNotIn(data, encrypted)
        self.assertEqual(secure_store.unprotect(encrypted), data)
        self.assertNotEqual(secure_store.protect(data), encrypted)
        with self.assertRaises(ValueError):
            secure_store.unprotect(encrypted[:-1] + bytes([encrypted[-1] ^ 1]))
        with patch.object(mac_store, 'key', side_effect=OSError('locked')):
            with self.assertRaises(OSError):
                secure_store.write(str(BOX / 'secret'), data)
            self.assertFalse((BOX / 'secret').exists())
        settings = config.Settings(proxy='http://test:only@127.0.0.1:12345')
        settings.save()
        self.assertNotIn(settings.proxy, Path(config.CONFIG_PATH).read_text(encoding='utf-8'))
        self.assertEqual(config.Settings.load().proxy, settings.proxy)
        config.Settings().save()

    def test_keychain(self):
        # 仅创建和删除本次测试自己的随机条目。
        with patch.object(mac_store, 'SERVICE', 'com.initail.FetchDeck.test.' + uuid.uuid4().hex), \
                patch.object(mac_store, '_keys', {}):
            key = mac_store.key('desktop')
            self.addCleanup(mac_store.Keyring().delete_password, mac_store.SERVICE, 'desktop')
            mac_store._keys.clear()
            self.assertEqual(mac_store.key('desktop'), key)

    def test_single_instance(self):
        one = SingleInstance()
        self.addCleanup(one.close)
        two = SingleInstance()
        self.addCleanup(two.close)
        self.assertTrue(one.primary)
        self.assertFalse(two.primary)
        self.assertTrue(one.activation_requested())
        self.assertFalse(one.activation_requested())
        one.close()
        three = SingleInstance()
        self.addCleanup(three.close)
        self.assertTrue(three.primary)

    def test_finder(self):
        item = BOX / '带 空格 & 中文.mp4'
        item.touch()
        with patch.object(desktop_files.subprocess, 'Popen') as start:
            desktop_files.open_item(item)
            start.assert_called_once_with(['/usr/bin/open', '--', str(item)])
            self.assertTrue(gui.reveal_in_explorer(str(item)))
            start.assert_called_with(['/usr/bin/open', '-R', '--', str(item)])
            self.assertTrue(gui.reveal_in_explorer(str(BOX / '不存在' / '文件')))
            start.assert_called_with(['/usr/bin/open', '--', str(BOX)])

    def test_browser(self):
        if not browser.available():
            self.skipTest('没有 Chromium 浏览器')
        with tempfile.TemporaryDirectory(dir=BOX) as profile:
            child = browser.Browser(headless=True, profile=profile)
            try:
                self.assertTrue(child.pages())
                self.assertIn('--user-data-dir=' + profile, child.proc.args)
            finally:
                child.close()
            self.assertIsNotNone(child.proc.poll())

    def test_download(self):
        ff = Path(config.ffmpeg_dir())
        self.assertEqual(platform.machine(), 'arm64')
        for exe in (ff / 'ffmpeg', ff / 'ffprobe', pan.engine_path()):
            self.assertIn('arm64', subprocess.check_output(['file', exe], text=True))
        sample = BOX / 'sample.mp4'
        ffmpeg_runner.run_ffmpeg([str(ff / 'ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                                  'testsrc2=size=320x180:rate=15:duration=1', '-c:v', 'libx264', str(sample)])
        data = sample.read_bytes()

        def serve(request, _):
            request.send_response(200)
            request.send_header('Content-Type', 'video/mp4')
            request.send_header('Content-Length', str(len(data)))
            request.end_headers()
            request.wfile.write(data)

        server = _Server(serve)
        self.addCleanup(server.close)
        url = f'http://127.0.0.1:{server.port}/sample.mp4'
        folder = BOX / '下载 空格'
        folder.mkdir()
        settings = config.Settings(download_dir=str(folder))
        parsed = queue.Queue()
        logs = []
        parser = core.Parser(lambda: settings, lambda _, msg: logs.append(msg))
        self.addCleanup(parser.pool.shutdown)
        self.addCleanup(parser.slow.shutdown)
        parser.submit(url, lambda _, video: parsed.put(video), lambda _, msg, raw: parsed.put(raw), probe=False)
        video = parsed.get(timeout=40)
        self.assertIsInstance(video, core.ParsedVideo, logs[-3:])
        task = core.DownloadTask(video, next(o for o in video.options if o.kind == 'video'), str(folder))
        manager = core.DownloadManager(lambda: settings, lambda _: None, lambda _, msg: logs.append(msg))
        manager.add(task)
        self.assertTrue(task._settled.wait(45))
        self.assertEqual(task.status, core.DONE, (task.error, logs[-3:]))
        path = Path(task.filepath)
        self.assertTrue(path.is_relative_to(folder))
        self.assertEqual(path.read_bytes(), data)
        meta = library_ui.probe(str(path))
        self.assertEqual((meta['w'], meta['h'], meta['dur']), (320, 180, 1))
        history = History(str(BOX / 'history.db'))
        self.addCleanup(history.conn.close)
        history.add(task)
        self.assertTrue(history.lookup_key(video_key(video.info))[0]['exists'])

    def test_window_and_engine(self):
        config.Settings(tour_shown=True, check_app_update=False, check_core_update=False, close_to_tray=False,
                        auto_parse_clipboard=False, download_dir=str(BOX / '保存')).save()
        self.assertTrue(config.ffmpeg_dir(), '请先运行 tools/mac_setup.py')
        app = gui.setup_app(['mac-test'])
        win = gui.MainWindow()
        try:
            win.show()
            end = time.monotonic() + 15
            while not win.pan.tasks_loaded and time.monotonic() < end:
                app.processEvents()
                time.sleep(.02)
            self.assertTrue(win.pan.tasks_loaded, win.pan.error)
            self.assertEqual(win.pan.call_sync('ping'), win.pan.version)
            result = win.pan.call_sync('detect', {'text': 'https://pan.quark.cn/s/abcdef123456'})
            self.assertTrue(result['shares'])
            self.assertTrue(win.isVisible())
            self.assertFalse(win.grab().isNull())
            win._open_settings('about')
            self.assertNotIn('ai', win.settings_panel.pages)
            self.assertFalse(hasattr(win.settings_panel, 'app_check_btn'))
            win.settings_panel.close_panel()
        finally:
            win._quit()
            app.processEvents()
        self.assertFalse(win.isVisible())
        self.assertIsNotNone(win.pan.proc.poll())


if __name__ == '__main__':
    unittest.main(verbosity=2)
