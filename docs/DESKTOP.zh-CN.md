[English](DESKTOP.md) · [简体中文](DESKTOP.zh-CN.md)

# Lindy 桌面版 · macOS

> 林迪助手桌面版基于 [EllisMorrow](https://github.com/EllisMorrow) 开源的 [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant) 开发，由 [PA5MIN](https://github.com/PA5MIN) 独立维护。 [项目来源与致谢](../README.zh-CN.md#项目来源与致谢)

另见 [Windows x64 便携预览版](WINDOWS.zh-CN.md)。

**版本 1.0.0 · Apple 芯片 · 最低部署目标 macOS 14 · 简体中文界面**
内置 Python 3.12 运行时和 Lindy Assistant 核心，沿用数据库格式 v11。手记、搜索、来源核对、备份和星图均可离线使用。需要 AI 推理时，可另接一个支持本机 stdio MCP 的客户端。

![示例库中的星图、摄影主题与记忆详情](assets/desktop/atlas.png)

## 第一次打开

1. 打开 `Lindy-macOS-arm64.dmg`，将 **Lindy** 拖入「应用程序」，从那里启动。也可以解压 ZIP，两个包里是同一个应用。先确定应用的最终位置，再创建 Agent 连接。
2. 这份本机构建采用临时签名，未经过 Developer ID 签名或 Apple 公证。跨设备下载时 macOS 可能拦截。只使用来源可信的副本。可按 [Apple 的说明](https://support.apple.com/zh-cn/102445)核对系统提示，或从下文源码构建。无需关闭系统安全保护。
3. **灵感手记**使用虚构的示例笔记。试着点「蓝调时刻的曝光」，查看右侧适用条件、例外和来源。点关联记忆可以沿着同一主题或共用来源继续阅读。
4. 按 **⌘O** 选择「我的记忆」，再按 **⌘N** 写第一条真实手记。也可以新建其它独立库。示例库中的修改也会保存。各库的记忆、权限、任务和连接分别存放。
5. 启动时只打开上一次选择的桌面库。已有 CLI 正式库、试用库、其它笔记应用和 MCP 客户端的配置都不会被自动导入。可通过「设置 → 恢复到新库」导入兼容的单图谱备份。

## 看懂记忆

| 操作 | 结果 |
|---|---|
| 拖动、滚动或双指缩放 | 平移、缩放星图。双击一颗星可聚焦，⌘0 复位 |
| 在星图上用方向键，回车或空格 | 切换记忆，聚焦，打开详情。偏好设置可以减少动态效果 |
| 点主题，或按 ⌘K 搜索 | 筛选主题或查找标题、内容。候选有单独标记 |
| 列表、时间线 | 每页 60 条，可输入页码。时间线展示创建和最近一次更新，展示当前内容 |
| 编辑 | 保留条目 ID，版本递增。发生并发修改时，先刷新核对再编辑 |
| 纠正 | 创建优先展示的人工纠正。旧判断退出检索，权限允许时可从新判断查看原内容 |
| 撤回或略过 | 从日常检索移除，保留审计记录。操作前会要求确认 |
| ⌘1 至 ⌘6，⌘R，⌘, | 切换主视图，刷新当前库，打开设置 |

星图最多画 160 条正式记忆，包含当前选择的条目。颜色标示主题，较大的星是各组的代表节点。连线只用于导航，不能证明两条判断相互独立或互相支持。全部记忆、候选和时间线可翻页，关键词结果上限为 3,000 条，遇到提示时请细化查询。

## 连接自己的笔记

在「笔记来源」选择包含 `pages` 或 `journals` 子目录的 Markdown 笔记库根目录。可事先逐行填写排除关键词。连接会创建独立的桌面库，默认只展示获准的页面名称。后续通过下拉菜单逐页选择权限，一次确认并扫描。

| 权限 | 保留的能力 |
|---|---|
| 排除 | 不在页面列表中出现。拒绝通过引用、拼写变体和派生结果取回。初始排除词在此界面不能取消 |
| 仅目录 | 列出标题，桌面端不展示正文 |
| 仅阅读 | 打开已授权的主文，无法把它作为记忆依据 |
| 可提炼 | 打开主文后可选择「从此页记录」。保存前会再次验证授权和版本 |

Lindy 不改动笔记和附件。受权限约束的笔记读取会跳过符号链接、多硬链接和非普通文件。排除与仅目录规则同时检查 Unicode 规范化名称、URL 编码和 Logseq 的 `___` 层级名。开放正文仍需明确授权。收紧权限可能永久隔离相关记忆，重新授权不会自动恢复被隔离的条目。

原文变更后，点「笔记来源 → 重新扫描」。待核对记忆退出普通检索。点「核对原文」并排检查新原文与原有判断，必要时修改内容。确认会再次核对权限、版本和页面指纹，保留来源、条件与例外。候选更新后仍须单独采纳。未重新扫描的其它变更可能暂时未反映到列表中。

![核对旧记忆、当前主文和保留的条件](assets/desktop/compare.png)

桌面核对只适用于能够完整比较的文本证据。正文预览上限为 36,000 字符。图片未做视觉识别，引用不会自动展开。含图片、块、复杂依赖或超长正文的条目需使用[命令行流程](CLI-REFERENCE.zh-CN.md)逐项核对。目录离线或身份变化时，来源读取、写入和 Agent 访问暂停，仍能管理连接。重新挂载原盘或在「笔记来源」定位原库。只有标题时无法自动证明身份。

<a id="agent"></a>
## 让 Agent 使用 MCP

1. 切换到目标库，打开「Agent 连接 → 添加连接」。先用示例库和默认只读权限试用。每个可信客户端建议单独创建连接。
2. 选择 **通用 JSON** 或 **Codex TOML**。选好权限后点「创建并复制配置」。应用用临时本机进程核对两种握手和各自的工具清单。新版使用 [MCP 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/schema) 的按请求发现，发现结果和工具列表标为私有、立即过期。旧版使用 `2025-11-25` 初始化。自检只做握手和工具发现，不会替客户端提出问题。
3. 在 **60 秒内**粘贴到客户端的私人配置。JSON 已有 `mcpServers` 时只合并其中的新条目。Codex 可将生成的表追加到个人 `~/.codex/config.toml`，参见 [Codex MCP 配置](https://developers.openai.com/codex/mcp/)。密钥只生成一次，切勿贴进对话、共享仓库或工单。
4. 重新加载客户端。在示例库试着说「用 Lindy 查找蓝调时刻，打开第一条并列出适用条件和例外」。到「最近活动」核对实际工具调用。若允许提交候选，可再要求「把这条建议放入待确认」。只有你在窗口确认后，正式检索才能返回这条候选。
5. 要停止访问，请在对应库撤销授权，并删除客户端的旧配置。切换记忆库或关闭窗口不会自动撤销已授予的连接。移动应用后要更新命令路径或重新创建连接。

| 勾选项 | 工具 | 可见范围 |
|---|---|---|
| 默认检索 | `memory_search`、`memory_get`、`memory_related` | 此库当前可见的正式判断、条件、例外、来源名称和关联。搜索默认 12 条，每次最多 50 条。关联从全部可见正式记忆里优先选共同来源，再选同主题，最多 12 条 |
| 查看关联原文 | `memory_evidence` | 凭记忆完整 ID 与从 0 开始的来源序号读取当前主文，最多 12,000 字符，可能包含同页其它段落 |
| 提交候选 | `memory_propose` | 只把建议送入待确认。不能采纳、改写正式记忆、撤回或更改权限 |
| 共享任务 | `task_resume`、`task_checkpoint` | 读取本库共享任务，写入目标和下一步。更新需提供当前版本，其他开启该权限的客户端也能访问 |

下列示意使用占位符。以应用生成的配置为准。`--mcp` 属于应用可执行文件，CLI 的 `run_lindy.py` 没有这个选项。

```json
{
  "mcpServers": {
    "lindy-example": {
      "command": "<APP_DIR>/Lindy.app/Contents/MacOS/Lindy",
      "args": ["--mcp"],
      "env": { "LINDY_DESKTOP_TOKEN": "<ONE_TIME_TOKEN>" }
    }
  }
}
```

客户端按需启动本机子进程，使用[标准输入输出](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)，无需监听网络端口。Lindy 不内置模型。客户端可能把返回结果发送到云端。应用只存储密钥摘要，客户端配置可能保存明文密钥。剪贴板没有变化时，应用在 60 秒后或正常退出时清除它。剪贴板历史及客户端已取得的内容无法收回。撤销会阻止后续请求，并在发送结果前再次核验，已经开始的写入仍可能完成。活动列表最多保留 100 条，记录连接名、工具、时间和成功状态。

## 数据与恢复

- 默认位置为 `~/Library/Application Support/Lindy Desktop`。每个库有独立的 SQLite、规则和派生文件。权限服务约束 Lindy 的调用路径，同一系统账户下可以直接访问文件的程序仍可读取本机数据。「离开时隐藏内容」只遮挡窗口。
- 在「设置」导出 ZIP 并用「验证备份」试恢复。备份**未加密**，包含记忆、任务、权限、原目录路径和可能已隔离的历史数据。只在可信私人目录保存。原始笔记、附件、模型、Agent 授权和密钥不随包导出。
- 恢复总是创建新库。纯手记选择「纯手记」，示例选择「Lindy 示例库」，带笔记的备份选择「外部笔记库」并指定原目录。确认时将按备份中保存的权限读取页面核对身份。请只恢复可信备份。桌面端限制为单图谱、解压后不超过 512 MiB，较大或多图谱归档请用 CLI。
- 窗口恢复或后台检查遇到暂时中断时，只重试读取。若再次失败，应用遮住尚未保存的编辑，点「重新连接」可核对权限并继续。退出后草稿不保留。权限变更时会关闭编辑器。
- 如果引擎在写入途中中断，先刷新核对目标条目的内容和版本，避免重复提交。对旧数据库中早已标记失效、且由第三方 Python 调用方将普通类型另标为候选的记录，旧格式可能已丢失此前状态。人工核对时应按未批准内容处理。

<a id="architecture"></a>
## 给接手开发者

```mermaid
flowchart TB
  UI["星图、列表、待确认"] -->|受限操作| B["AppKit / Bridge.swift"]
  B -->|私有管道| P["bridge.py / dispatch"]
  P --> W["Workspace · 库与原目录身份"]
  Client["本地 Agent"] -->|stdio| M["Lindy --mcp"]
  M --> G["密钥摘要、库绑定、工具权限"]
  G --> W
  W --> R["权限检查与可见性投影"]
  R --> DB[("SQLite · 事实与版本")]
  W -->|写入时再次核验| K["知识事务、任务版本"]
  K --> DB
  R -->|按授权只读| Files["Markdown 笔记"]
  DB --> Views["派生 Markdown、FTS"]
```

```mermaid
sequenceDiagram
  participant A as Agent
  participant M as MCP
  participant DB as 本机库
  participant U as 桌面用户
  A->>M: memory_propose
  M->>M: 检查库、密钥、工具权限
  M->>DB: 新建候选
  M-->>A: 复核权限后返回候选 ID
  U->>DB: 刷新待确认并打开详情
  U->>DB: 提交完整 ID、所见版本和确认内容
  alt 版本一致且授权仍然有效
    DB-->>U: 更新原条目并递增版本
    A->>M: memory_search
    M-->>A: 返回正式记忆
  else 发生修改或授权已失效
    DB-->>U: 拒绝保存并要求重新核对
  end
```

- 从 [main.swift](../desktop/mac/main.swift) 和 [Bridge.swift](../desktop/mac/Bridge.swift) 看窗口、菜单、只读导航和文件选择。[Engine.swift](../desktop/mac/Engine.swift) 串行发起请求。[atlas.js](../desktop/ui/atlas.js) 处理布局、命中、动画和缩放。
- [application.py](../lindy_assistant/desktop/application.py) 将桌面动作和 Agent 工具分开。[workspace.py](../lindy_assistant/desktop/workspace.py) 固定库和图谱。[projection.py](../lindy_assistant/desktop/projection.py) 先过滤再分页。[review.py](../lindy_assistant/desktop/review.py) 绑定显示过的证据和版本。
- [mcp.py](../lindy_assistant/desktop/mcp.py) 处理协议、参数与取消。[agents.py](../lindy_assistant/desktop/agents.py) 在返回结果前复核授权和规则。[knowledge.py](../lindy_assistant/knowledge.py) 与 CLI 共用事实写入逻辑。另见[核心架构](ARCHITECTURE.zh-CN.md)和[设计决策 D-027](../DECISIONS.md#d-027)。

### 构建和验证

在 Apple 芯片 Mac 上准备 Xcode Command Line Tools 和 Python 3.10+。首次构建下载固定版本的运行时和许可证，并验证 SHA-256。已有缓存时可加 `--offline`。运行成品无需系统 Python。

```sh
python3 scripts/build_macos.py
python3 scripts/test_macos_bundle.py
python3 scripts/test_macos_bundle.py --zip dist/Lindy-macOS-arm64.zip --launch
python3 scripts/test_macos_ui.py --offline
python3 scripts/test_macos_ui.py --offline --skip-build --script desktop/tests/visual.js --screenshots build/macos/geometry
```

`dist/` 中生成应用、ZIP 和 DMG。只需应用时使用 `--app-only`。`--zip` 只用于可信构建。`--launch` 会用隔离的空目录启动正式应用并检查示例记忆。装有 Codex CLI 时可给包测试追加 `--codex-config`，使用独立的临时配置目录。UI 测试通过 `--testing` 构建独立目标，使用临时库和专属剪贴板，截图写入 `build/macos/ui/`。开发时如需另存数据，可将 `LINDY_DESKTOP_HOME` 指向仓库外的空临时目录，运行 MCP 的进程也应使用同一目录。不要将其指向 CLI 正式库或真实笔记目录。

装有支持 [App Server 工具调用](https://developers.openai.com/codex/app-server/)的 Codex CLI 和 `sandbox-exec` 时，另跑 `python3 scripts/test_macos_codex.py`。测试禁止客户端使用 IP 网络，使用临时配置和示例库，验证搜索、读取、关联、提交候选、桌面采纳后可见、同一会话撤销后被拒绝。测试不会发起模型对话。
