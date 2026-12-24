"""Mac 钥匙串只保管随机密钥，账户密文仍放在各自的数据目录。"""
import hashlib
import os
import threading

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from keyring.backends.macOS import Keyring
from keyring.errors import KeyringError


def service_name(folder):
    # 独立数据目录（如自动化测试）不能复用日常账号的密钥。
    identity = hashlib.sha256(os.fsencode(os.path.realpath(folder))).hexdigest()[:24]
    return 'com.initail.FetchDeck.' + identity


SERVICE = service_name(os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~/Library/Application Support'),
                                    'FetchDeck'))
_lock = threading.Lock()
_keys = {}


def key(purpose):
    # UI 和 Go 引擎各用自己的密钥。显式指定 macOS 后端，禁止回退到明文文件。
    with _lock:
        if purpose not in _keys:
            try:
                store = Keyring()
                value = store.get_password(SERVICE, purpose)
                if value is None:
                    value = os.urandom(32).hex()
                    store.set_password(SERVICE, purpose, value)
                raw = bytes.fromhex(value)
                if len(raw) != 32:
                    raise ValueError
            except (KeyringError, ValueError, RuntimeError) as exc:
                raise OSError('无法使用 macOS 钥匙串，请解锁登录钥匙串并允许访问') from exc
            _keys[purpose] = raw
        return _keys[purpose]


def protect(data):
    nonce = os.urandom(12)
    return nonce + AESGCM(key('desktop')).encrypt(nonce, data, b'VDS1')


def unprotect(blob):
    try:
        return AESGCM(key('desktop')).decrypt(blob[:12], blob[12:], b'VDS1')
    except InvalidTag as exc:
        raise ValueError('登录信息无法验证') from exc
