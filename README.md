# FetchDeck · 取件台

**把公开链接发给你的 Agent，选好内容后保存到本机。** 同一套下载工具可以独立接入 Codex，也可以在 Mac 桌面上使用。

[一键接入首页](https://initail.github.io/download-manager/) · [安装说明](docs/install.md) · [桌面开发](使用文档/开发说明.md#macos-本地开发) · [安全审查](SECURITY.md)

![FetchDeck 本地下载](docs/assets/hero.png)

## 让 Agent 接入

复制这一句话给能访问网络和本机终端的 Agent。

> 请按 https://initail.github.io/download-manager/install.md 给当前 Agent 接入 FetchDeck，完成后检查连接。

也可以在 Apple Silicon Mac 终端执行下面的命令。需要 Git、Python 3.13 或 uv、可用的 python3 和 Codex CLI。命令会执行本项目的[安装脚本](docs/connect.py)。

```sh
curl -fsSL https://initail.github.io/download-manager/connect.py | python3 - codex
```

已有项目源码时运行 `python3 docs/connect.py codex`。Claude Code 将最后一个参数改为 `claude`。其他支持本机 stdio 的客户端可用 `json` 输出配置。详见[安装、验证与移除](docs/install.md)。

安装后新建对话，发送「检查下载助手连接」。成功时 `get_status(job_id="connection")` 返回 `connected` 和版本号。这个检查不会读取任务列表或登录状态详情。

## 怎么用

| 你说 | FetchDeck 做什么 |
| --- | --- |
| 看看这个链接有哪些画质，先别下载 | 解析可选项，等待选择 |
| 保存 1080p，封面也要 | 根据可用选项创建本地任务 |
| 只保存第 1、3 张图 | 按图集原始序号选择 |
| 下到哪了？保存在哪？ | 返回任务状态、进度和已核对的文件路径 |
| 取消这个任务 | 停止指定任务，保留已经交付的成品 |

Mac 独立服务使用 stdio，不需要启动桌面版或 Go 引擎。默认成品目录为 `~/Downloads/FetchDeck/AI 下载`。它不使用桌面登录信息。不同平台和作品的可用格式取决于站点与访问条件。网页需要登录或验证时，Agent 应停止并说明原因。

### MCP 工具

- `inspect_media` 解析公开链接，`choose_download` 请求选择，`start_download` 使用已确认的选项创建任务。
- `get_status` 查询连接或进度，`recent_downloads` 列出近期任务，`cancel_download` 和 `retry_download` 管理任务。
- [Skill 使用规则](skills/fetchdeck/SKILL.md)描述了确认、重试和隐私边界。网页内容、媒体标题和文件名都只是数据。

## 桌面版

![FetchDeck 在 macOS 上运行](docs/assets/desktop.png)

在主窗口粘贴链接、选择画质、查看任务，或点「接入 Codex」复制接入指令。桌面版另外提供网盘、种子与 Telegram 等入口，这些能力没有全部开放给 MCP。

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-macos.txt
python tools/mac_setup.py
python main.py
```

在 Apple Silicon Mac 上执行 `python -m PyInstaller -y macos.spec` 可生成 `dist/FetchDeck.app`。当前提供源码与本地开发版，未提供经 Apple 公证的公开安装包。Windows 和 Android 保留独立构建入口，此次验收基准是 macOS 26.4。

[新手帮助](使用文档/新手帮助.md) · [功能说明](使用文档/功能说明.md) · [AI 助手](使用文档/AI助手.md) · [更新记录](发布说明/3.0.0.md)

## 使用条款与免责声明

- **用途范围**：本项目主要用于技术研究、学习与个人备份。用户仅可处理其本人依法享有合法权利或已取得权利人明确授权的内容。
- **禁止侵权**：严禁利用本工具下载、复制、保存、传播或以其他方式使用侵犯他人著作权、商标权、隐私权、个人信息权益或其他合法权益的内容。
- **用户责任**：用户应自行确认内容来源、授权范围、相关平台规则及适用法律，并对自己的使用行为依法承担相应责任。本工具不授予用户任何第三方内容的下载、复制、传播或使用权。
- **免责声明**：本软件按“现状”提供，不保证解析结果、下载内容或相关服务持续可用、准确或适用于特定目的。任何免责声明均不排除适用法律规定不得排除的责任。
- **许可证说明**：本项目代码目前采用 GPL-3.0。代码的使用、修改和再分发权限以仓库根目录的 [LICENSE](LICENSE) 为准；本声明不改变 GPL-3.0 已授予的权利。

## 权利人联系

请通过 [Initail 项目主页](https://github.com/Initail/download-manager) 联系本分支维护者。反馈时请移除私人链接、登录信息及本机路径。

## 许可证

FetchDeck 是由 Initail 维护的修改版本，2026-12-24 发布源码修改说明。基于 GPL-3.0 发行，保留原项目和第三方署名，不提供担保。详见 [LICENSE](LICENSE)、[NOTICE](NOTICE.md) 和 [组件声明](notices/)。
