"""只供自动化测试。例外仅限本轮自制站点，正式入口和构建不带这个参数。"""
import sys
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from link_agent.entry import dispatch
    from tools.agent_tests.fixture import sandbox_runtime
    from tools.agent_tests.mock_sites import install

    port, sandbox = sys.argv[1:3]
    base = Path(sandbox).resolve()
    if sys.platform == 'darwin':
        import os
        import tempfile
        from app import mac_store
        test_key = base / 'fixture.key'
        if not test_key.exists():
            # 两个 MCP 客户端可能同时发现工具，只发布完整的本轮测试密钥。
            with tempfile.NamedTemporaryFile(dir=base) as f:
                f.write(os.urandom(32))
                f.flush()
                try:
                    os.link(f.name, test_key)
                except FileExistsError:
                    pass
        mac_store._keys['desktop'] = test_key.read_bytes()
    runtime = sandbox_runtime(base, int(port))
    install(runtime.sample_origin)
    if sys.argv[3:] in (['drain'], ['app-drain'], ['app-resume']):
        from tools.agent_tests import faults
        faults.install(base)
    raise SystemExit(dispatch(runtime, sys.argv[3:]))
