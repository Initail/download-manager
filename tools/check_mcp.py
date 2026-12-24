"""Check the installed process over MCP stdio, without opening user history or logging in."""
import asyncio
import json
from pathlib import Path
import sys

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {'inspect_media', 'choose_download', 'start_download', 'get_status',
         'cancel_download', 'retry_download', 'recent_downloads'}


async def check(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with Client(params, read_timeout_seconds=30) as client:
        tools = {t.name for t in (await client.list_tools()).tools}
        if tools != TOOLS:
            raise RuntimeError(f'工具不匹配 {tools ^ TOOLS}')
        response = await client.call_tool('get_status', {'job_id': 'connection'})
        data = response.structured_content
        if not data or data.get('status') != 'connected' or data.get('app') != 'FetchDeck':
            raise RuntimeError('FetchDeck MCP 连接检查失败')
        print(json.dumps(dict(data, tools=sorted(tools)), ensure_ascii=False))


if __name__ == '__main__':
    asyncio.run(check(sys.argv[1:] or [sys.executable, '-I', '-B', str(ROOT / 'agent_main.py')]))
