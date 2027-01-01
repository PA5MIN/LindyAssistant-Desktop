Lindy Desktop 1.0.0 | Windows 10/11 x64 | GPL-3.0-only

请先完整解压到可长期保留的目录，再双击 Lindy.exe。不要单独移动 exe。
初次启动进入虚构示例库。按 Ctrl+O 切换到「我的记忆」，Ctrl+N 新建手记。
Ctrl+K 搜索。按 Ctrl+1 至 Ctrl+6 切换视图，按 Alt 显示菜单。
数据保存在 %LOCALAPPDATA%\Lindy Desktop。删除程序目录不会清除数据。
在设置中导出、验证或恢复备份。备份未加密，原始笔记和附件请另行备份。

Agent 使用本地 stdio MCP。先切换到目标库，再在「Agent 连接」添加授权。
选择通用 JSON 或 Codex TOML，在 60 秒内粘贴到受信任客户端的私人配置。
配置含密钥，不要粘贴到聊天、工单或共享仓库。应用移动后需要更新路径。
默认仅允许检索正式记忆，关联原文、提交候选和共享任务需单独授权。
客户端可能把内容发送给远程模型。关闭窗口不会撤销授权。
此构建没有 Windows 代码签名。请核对下载来源与 SHA-256，遵循本机安全设置。

Extract the entire folder before starting Lindy.exe. Keep all files together.
The application is unsigned. Data and grants are stored outside this directory.
Backups are unencrypted. Sharing a generated configuration shares access.

Electron 45.8.3 and Chromium notices are in LICENSE and LICENSES.chromium.html.
CPython 3.14.11 is in resources/python with its own LICENSE.txt.
Lindy source and licenses are in resources. To rebuild from the shipped files,
copy resources/core/lindy_assistant to the project root, core/bridge.py to
desktop/bridge.py, app/ui to desktop/ui and the remaining files from app
to desktop/windows. Copy brand.mjs and this README.txt into desktop/windows,
build_windows.py into scripts, and resources/LICENSE and THIRD_PARTY_NOTICES.md
to the root. Use Python 3.10+ and Node.js 22+ to run scripts/build_windows.py.
It downloads pinned inputs, verifies digests and creates the portable ZIP.
