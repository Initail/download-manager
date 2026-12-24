"""用 Codex app-server 检查已安装的 Skill、工具发现和连接，无模型对话或下载。"""
import asyncio
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.agent_tests.clients import Codex, TOOLS, process


async def verify():
    with tempfile.TemporaryDirectory(prefix='fetchdeck-qa-') as temp:
        cwd = Path(temp).resolve()
        async with process(os.environ.copy(), cwd, shutil.which('codex'), 'app-server', '--stdio') as proc:
            client = Codex(proc)
            actual = await client.discover(cwd)
            if actual != TOOLS:
                raise RuntimeError(f'工具差异 {actual ^ TOOLS}')
            result = await client.call('get_status', job_id='connection')
            if result.get('status') != 'connected' or result.get('app') != 'FetchDeck':
                raise RuntimeError('连接检查未通过')
            print('Codex · FetchDeck', result['version'], result['status'], sorted(actual))


if __name__ == '__main__':
    asyncio.run(verify())
