[English](WINDOWS.md) · [简体中文](WINDOWS.zh-CN.md)

# Lindy Desktop for Windows

> Lindy Assistant Desktop is based on [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant), an open-source project by [EllisMorrow](https://github.com/EllisMorrow). [PA5MIN](https://github.com/PA5MIN) maintains this desktop edition independently. [Project origins and acknowledgments](../README.md#project-origins-and-acknowledgments)

**1.0.0 · Portable preview for Windows 10/11 x64 · Simplified Chinese interface**

![Sample memory atlas, search and inspector](assets/desktop/windows.png)

This capture shows the Windows interface running in Electron on a Mac. Native Windows launch, menus, file panels and system clipboard remain unverified on Windows hardware.

## First launch

1. **Extract the entire** `Lindy-Windows-x64.zip` into a trusted, stable folder. Open `Lindy` and double-click `Lindy.exe`. Keep the neighboring files and `resources` directory together. The app includes Python and its rendering engine.
2. This build has no Authenticode signature. Check its provenance. Run `Get-FileHash .\Lindy-Windows-x64.zip -Algorithm SHA256` in PowerShell and compare against `Lindy-Windows-x64.sha256`. Observe local security policy.
3. Start with the fictional sample library. Select 蓝调时刻的曝光 to see conditions, exceptions and evidence. Drag to pan, scroll to zoom and double-click to focus. The atlas draws up to 160 memories. Browse the full collection and timeline by page.
4. Press **Ctrl+O** and select 我的记忆, then press **Ctrl+N** to create a personal memory. The sample and personal libraries persist separately. The last selected library reopens on launch.

| Shortcut | Action |
|---|---|
| Ctrl+K, Ctrl+F | Search |
| Ctrl+1 through Ctrl+6 | Atlas, library, inbox, timeline, note sources and agent connections |
| Ctrl+0, Ctrl+R | Center atlas, refresh |
| Ctrl+Shift+O, Ctrl+Shift+S | Connect notes, export backup |
| Ctrl+Enter, Ctrl+, | Submit in supported editors, open settings |
| Ctrl+B, Ctrl+Alt+I | Toggle sidebar, inspector |
| Alt, F1 | Show menus, open guide |

## Data and migration

- Program files can move. Data and grants persist under `%LOCALAPPDATA%\Lindy Desktop`. Removing the app leaves them in place. For development, use `LINDY_DESKTOP_HOME` with an absolute empty directory outside the repository, production CLI store, original notes and program files.
- Connect read-only Markdown notes containing `pages` or `journals`. Enter exclusions first. New connections start with title-only catalog access. Authorize reading and distillation per page. Excluded pages stay hidden. Rescan after changes and compare updated evidence.
- To migrate from a Mac, export and verify a single-library ZIP on the original device, then restore into a new library from Settings. Copy external originals separately for identity verification. Backups omit original notes, attachments, agent grants and keys. Archives are unencrypted and may include historical records, tasks and original paths. Restore trusted files only. Cross-device recovery still needs a native test.
- Back up first and close the app before upgrading. Extract the new version separately. Verify your data before deleting an older installation. Replace grants if the command path changed.

## Connect an agent

Press **Ctrl+6** in the desired library, then 添加连接. Begin with the default read-only sample. Choose JSON or Codex TOML and click 创建并复制配置. The app probes both MCP handshakes and tool listings before copying.

Paste into a private client configuration within 60 seconds. Merge only the new entry into existing `mcpServers` JSON. For Codex, append TOML to your own `%USERPROFILE%\.codex\config.toml`. See [Codex MCP configuration](https://developers.openai.com/codex/mcp/). The configuration contains a secret and local paths. Keep it out of chats and shared repositories. Lindy asks Windows to [exclude this item from system clipboard history and sync](https://learn.microsoft.com/en-us/windows/win32/dataxchg/clipboard-formats) and attempts to clear an unchanged clipboard. Other clipboard managers may keep copies.

Reload the client and ask it to search for 蓝调时刻 and read the conditions and exceptions of the first result. Verify calls in 最近活动. Default tools are `memory_search`, `memory_get` and `memory_related`. Evidence, suggestions and shared tasks are optional grants. Suggestions need approval in the window before entering confirmed search. Clients may send returned content to external models. To stop access, revoke the grant and remove the client configuration. Closing the window leaves grants active.

## Build and verify

Use Python 3.10+ and Node.js 22+. Builds fetch pinned Electron, [embedded CPython](https://www.python.org/downloads/release/python-31411/) and two build-only resource packages and check their digests. Use `--offline` with cached inputs. Updating the Windows icon and version resources produces an unsigned executable.

```sh
python scripts/build_windows.py
python scripts/test_windows_bundle.py
```

On Windows the second command starts the extracted release in a disposable home and checks the sample plus real stdio tool calls. Elsewhere it tests the packaged sources with host Python without executing Windows binaries. Optionally pass `--electron <ELECTRON_EXECUTABLE>` to the test for UI checks. Use a separate stock Electron 45.8.3 executable. This test substitutes the clipboard and file picker.

The UI and core are shared with the [Mac app](DESKTOP.md#architecture). [main.cjs](../desktop/windows/main.cjs) starts the [window](../desktop/windows/shell.cjs) with a [restricted bridge](../desktop/windows/preload.cjs). The [runtime](../desktop/windows/runtime.cjs) calls `resources/core/bridge.py` through private pipes. MCP clients start `resources/python/python.exe` with the bridge and `--mcp`. No window or listening port is required.
