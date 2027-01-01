[English](WINDOWS.md) · [简体中文](WINDOWS.zh-CN.md)

# Lindy 桌面版 · Windows

> 林迪助手桌面版基于 [EllisMorrow](https://github.com/EllisMorrow) 开源的 [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant) 开发，由 [PA5MIN](https://github.com/PA5MIN) 独立维护。 [项目来源与致谢](../README.zh-CN.md#项目来源与致谢)

**1.0.0 · Windows 10/11 x64 便携预览版 · 简体中文界面**

![示例库中的记忆星图、搜索入口与详情](assets/desktop/windows.png)

图中是 Windows 界面代码在 Mac 的 Electron 中运行的画面。Windows 可执行文件、原生菜单、文件对话框和系统剪贴板尚待 Windows 真机验收。

## 第一次启动

1. 将 `Lindy-Windows-x64.zip` **全部解压**到可信、可长期保留的本地文件夹，打开 `Lindy` 文件夹并双击 `Lindy.exe`。保留相邻文件和 `resources` 目录。无需另装 Python、Node.js 或 WebView2。
2. 程序未做 Authenticode 签名。只运行来源可信的副本。可在下载目录用 PowerShell 执行 `Get-FileHash .\Lindy-Windows-x64.zip -Algorithm SHA256` 并与 `Lindy-Windows-x64.sha256` 比对。遇到组织策略限制时请遵守本机策略。
3. 首次启动打开虚构示例「灵感手记」。点「蓝调时刻的曝光」，检查右侧条件、例外和原文。拖动星图平移，滚轮缩放，双击星点聚焦。星图最多显示 160 条，全部记忆和时间线可翻页。
4. 按 **Ctrl+O** 选择「我的记忆」，用 **Ctrl+N** 写第一条手记。示例库和个人库独立保存。上次选择的库会在下次启动时打开。

| 快捷键 | 操作 |
|---|---|
| Ctrl+K、Ctrl+F | 搜索记忆 |
| Ctrl+1 到 Ctrl+6 | 星图、全部记忆、待确认、时间线、笔记来源、Agent 连接 |
| Ctrl+0、Ctrl+R | 居中星图、刷新当前库 |
| Ctrl+Shift+O、Ctrl+Shift+S | 连接笔记库、导出备份 |
| Ctrl+Enter、Ctrl+, | 在支持快捷提交的编辑器中保存、打开设置 |
| Ctrl+B、Ctrl+Alt+I | 切换侧边栏、详情 |
| Alt、F1 | 显示菜单、打开指南 |

## 数据与迁移

- 程序文件可移动。数据默认在 `%LOCALAPPDATA%\Lindy Desktop`，删除程序目录会保留记忆和授权。测试可将 `LINDY_DESKTOP_HOME` 设为仓库外的空目录绝对路径。它必须独立于 CLI 生产库、笔记原目录和应用程序目录。
- 只读连接包含 `pages` 或 `journals` 子目录的 Markdown 笔记库。提前填好排除词。默认只编标题目录，逐页授权阅读或提炼。排除项不会列出。修改原文后，点击「重新扫描」并核对有变化的证据。
- 从 Mac 迁移时，先在原设备导出并验证单库备份，再在 Windows「设置 → 恢复到新库」选择 ZIP。附带外部笔记的库需另行复制原始笔记并核对身份。备份不含原始笔记、附件、Agent 授权或密钥。备份未加密，可能含历史、任务与原目录路径。请只恢复可信归档。跨设备恢复仍需实机验证。
- 更新程序前先备份并关闭窗口。将新版解压到单独目录，确认数据正常后再处理旧版本。若命令路径变化，请重新生成 Agent 连接并撤销旧授权。

## 连接 Agent

在目标库按 **Ctrl+6**，点「添加连接」。先用示例库的默认只读权限。选择通用 JSON 或 Codex TOML，再点「创建并复制配置」。应用会核对两种 MCP 握手及工具列表。

60 秒内粘贴到客户端的私人配置。已有 `mcpServers` 时只合并 JSON 新条目。Codex 用户可以把 TOML 追加到个人 `%USERPROFILE%\.codex\config.toml`，参见 [Codex MCP 配置](https://developers.openai.com/codex/mcp/)。配置包含本机路径和访问密钥，不要发送到聊天或共享仓库。应用请求 Windows [排除此项的系统剪贴板历史及同步](https://learn.microsoft.com/en-us/windows/win32/dataxchg/clipboard-formats)，在剪贴板序号仍匹配时尝试清空。第三方剪贴板工具仍可能保留副本。

重载客户端后，试着说「用 Lindy 搜索蓝调时刻，打开第一条并列出条件和例外」。在「最近活动」核对调用。默认提供 `memory_search`、`memory_get`、`memory_related`。关联原文、提交候选和共享任务分别授权。候选需在窗口采纳才可正式召回。客户端可能将获准内容发送给外部模型。要停止访问，请撤销授权并删除客户端配置。关闭窗口不会自动撤销。

## 构建与验证

开发机需要 Python 3.10+ 和 Node.js 22+。构建会下载固定版本的 Electron、[CPython 嵌入包](https://www.python.org/downloads/release/python-31411/) 和两份 Windows 资源编辑工具，并校验摘要。已缓存输入时可加 `--offline`。图标和版本写入后保留原有执行代码，产物为无签名版本。

```sh
python scripts/build_windows.py
python scripts/test_windows_bundle.py
```

第二条命令在 Windows 会用临时目录启动解压后的程序，核对示例库和真实 stdio 工具。在其它系统上只用宿主 Python 验证包内源码，不执行 Windows 二进制。另给测试脚本传入 `--electron <ELECTRON_EXECUTABLE>` 可运行自动化界面测试。该选项使用单独安装的 Electron 45.8.3 可执行文件、模拟剪贴板和文件选择，不要传入 Lindy.exe。

桌面视图与 [Mac 版](DESKTOP.zh-CN.md#architecture) 共用。Windows 入口为 [main.cjs](../desktop/windows/main.cjs)。[窗口](../desktop/windows/shell.cjs)和[隔离桥](../desktop/windows/preload.cjs)只开放受限请求。[运行时](../desktop/windows/runtime.cjs)通过私有管道调用 `resources/core/bridge.py`。MCP 客户端直接启动包内 `resources/python/python.exe` 并传入 `--mcp`，无需打开窗口或监听网络端口。
