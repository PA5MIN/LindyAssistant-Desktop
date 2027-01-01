<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

# 林迪助手桌面版 · Lindy Assistant Desktop

> 林迪助手桌面版基于 [EllisMorrow](https://github.com/EllisMorrow) 开源的 [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant) 开发，由 [PA5MIN](https://github.com/PA5MIN) 独立维护。

在本机整理记忆，沿着星图回看原文，把需要确认的内容留在审核列表里。可以按记忆库授权支持 MCP 的 Agent，随时撤销访问。

**[1.0.0 预览版 2 · 下载与校验](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/tag/desktop-v1.0.0-preview.2)**　两端均内置 Python，界面为简体中文。

| 系统 | 下载 | 首次使用 |
|---|---|---|
| macOS 14 及以上 · Apple 芯片 | [DMG](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-macOS-arm64.dmg) · [ZIP](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-macOS-arm64.zip) | [安装与权限](docs/DESKTOP.zh-CN.md) |
| Windows 10 / 11 · x64 | [便携 ZIP](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-Windows-x64.zip) | [解压与启动](docs/WINDOWS.zh-CN.md) |

macOS 采用临时签名，未经 Apple 公证。Windows 版未签名，桌面窗口和系统剪贴板仍待 Windows 真机验收。首次启动会打开虚构示例库。连接 Agent 前请核对授权范围，客户端可能把获准读取的内容发送给外部模型。

![虚构示例库的记忆星图](docs/assets/desktop/atlas.png)

## 项目来源与致谢

感谢 [EllisMorrow](https://github.com/EllisMorrow) 开源 [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant)。桌面版沿用上游 [v0.7.1 的代码（`05674d9`）](https://github.com/EllisMorrow/LindyAssistant/commit/05674d9d0d9b2a302de8c8df0a3c110ba20319bd)，包括 AI Skill、命令行工具，以及负责知识存储、检索和权限管理的 Python 核心。

在此基础上，[PA5MIN](https://github.com/PA5MIN) 为 macOS 和 Windows 增加了桌面界面、交互式记忆星图、候选记忆审核和按库授权的本地 MCP 服务。

桌面版沿用 [GPL-3.0-only](LICENSE) 许可证。原项目版权和资源署名见[版权与第三方声明](THIRD_PARTY_NOTICES.md)。

[图解手册](docs/ILLUSTRATED-MANUAL.zh-CN.md) · [快速开始](#快速开始) · [开发交接](docs/DEVELOPER-HANDOFF.zh-CN.md) · [隐私与安全](docs/PRIVACY-AND-SECURITY.zh-CN.md)

## Windows 桌面版

[Windows 10/11 x64 便携预览版](docs/WINDOWS.zh-CN.md)内置 Python 和 Electron。把 `Lindy-Windows-x64.zip` 全部解压后运行 `Lindy.exe`。支持记忆星图、时间线、证据核对和按库授权的 MCP。构建命令为 `python scripts/build_windows.py`。当前包未签名，尚未通过 Windows 实机验收。

## macOS 桌面版

[桌面版指南](docs/DESKTOP.zh-CN.md)介绍记忆星图、时间线、候选复核和按库授权的 MCP 连接。支持 Apple 芯片，部署目标 macOS 14 起。应用内置 Python，首次打开的是虚构示例库。用源码构建时，在已安装 Xcode Command Line Tools 的 Mac 上运行 `python3 scripts/build_macos.py`。本机构建采用临时签名，未经 Apple 公证。

本仓库的 [Actions 模板](.github/workflow-templates) 默认未启用。

## 快速开始

### 1. 免费试用示例（临时目录，不碰私人笔记）

```bash
git clone https://github.com/PA5MIN/LindyAssistant-Desktop.git
cd LindyAssistant-Desktop
python scripts/demo.py --lang zh-CN
```

*(macOS / Linux 使用 `python3 scripts/demo.py --lang zh-CN`。)* 在自动清理的临时目录中跑通 9 步闭环，不触碰任何私人文件。

### 2. 一条命令安装 Skill

```powershell
# Windows PowerShell
.\install.ps1

# macOS / Linux（Python 3.10+）
python3 scripts/install.py --client auto
```

也可以把仓库地址交给任意能执行本地命令的 AI：

> “请从 `https://github.com/PA5MIN/LindyAssistant-Desktop` 安装并验证林迪助手：阅读 `docs/AGENT-SETUP.zh-CN.md` 和 `docs/INSTALLATION.zh-CN.md`，完整克隆仓库（勿只复制 `SKILL.md`），用 `scripts/install.py` 建立联接，再在临时目录跑通 `python scripts/demo.py --lang zh-CN`。未经我明确许可，不要扫描我的私人笔记、不要下载任何语义模型，也不要扩大权限。”

> **关于 `npx skills add`**：通用 Skill 安装器通常只复制 `LindyAssistant/` 而遗漏 `lindy_assistant/` Python 核心包。请完整克隆或解压仓库并运行 `scripts/install.py`。

### 3. 直接说自然语言

- “使用林迪助手接入这个笔记目录，先只允许读这两篇起始笔记。”
- “用我过去的经验分析这次问题。先列相同点，再找一个足以改变结论的差异并给出原文位置。”
- “记住这个纠正：大光比正午拍摄不要过度提亮高光。”
- “接续上一个 AI 的研究进度。”
- “这次聊天不要保存。” / “这次独立分析，不参考我的历史知识。”

更多可直接复制的研究提示词：[docs/PROMPTS.zh-CN.md](docs/PROMPTS.zh-CN.md)。

---

<a id="当上万篇笔记遇上有限上下文"></a>

## 当上万篇笔记遇上有限上下文

<p align="center">
  <img src="docs/assets/research.webp" alt="从翻找成堆的笔记到和 AI 一起查看三张相关卡片" width="88%">
</p>
<p align="center"><em>AI 生成的概念插画，非产品截图。原始笔记始终只读留在你的设备上。</em></p>

假设你多年积累了**数千甚至上万篇个人笔记**，想让 AI 真正深入研究某个专业问题。相关线索往往分散在**数百篇笔记、引用块、别名、标签、图片和长期研究记录**里。

- **没有林迪助手时**：AI 单次上下文很快装满。你得自己到处翻找、筛选、分批粘贴资料；一旦上下文耗尽、新开窗口或换个 AI，又得从头解释背景。
- **使用林迪助手后**：你只需给出**研究目标**、**少量核心起始笔记**和**允许阅读的范围**。本地程序负责确定性的发现、别名解析、去重与增量检查；宿主 AI 则在授权范围内渐进式探索、选择性精读、提炼证据、保留条件与例外，并在下个窗口或另一个 AI 里继续推进。

---

## 目标驱动的渐进式学习

| 本地 Python 程序（确定性工作） | 宿主 AI 助手（理解与推理） |
|---|---|
| 资料发现、全库关系索引、别名与标签解析 | 理解语境、归纳规律与权衡取舍 |
| 批量材料准备、共享块与多别名去重 | 对比适用条件、例外与反例 |
| 纯哈希增量检查、阅读覆盖跟踪与边界分页 | 提出新问题、产生研究洞察 |
| 长期保存、证据追溯、检索引擎与任务检查点 | 把过去沉淀的经验审慎用于新问题 |

直接复用你已有的 AI 客户端（Codex、Gemini / Antigravity、Claude Code 等支持本地 CLI 的 Agent）与轻量本地 Python 程序即可起步。

---

<a id="效果演示"></a>

## 效果演示

**“同样是叶子打蔫，上次浇水就好了。这次也一样吗？”**

<p align="center">
  <img src="docs/assets/evidence.webp" alt="机器人和用户对照两盆叶子萎蔫但土壤湿度不同的植物" width="82%">
</p>
<p align="center"><em>AI 生成的概念插画，非产品截图。可在<a href="https://ellismorrow.github.io/LindyAssistant/zh-CN/#demo">官方网站</a>体验完整交互流程。</em></p>

<details>
<summary><strong>展开查看三格园艺漫画图解</strong></summary>
<p align="center">
  <img src="docs/assets/case-zh-CN.jpg" alt="案例漫画：同样是叶子打蔫，上次土壤干裂、这次土还湿，林迪助手提醒先核对条件再用过去的经验" width="90%">
</p>
</details>

*虚构园艺案例（`examples/demo_garden/`）。运行上方 `python scripts/demo.py --lang zh-CN` 可亲手演示权限控制、保存经验与独立进程召回。*

---

## 持续成长与跨 AI 继承

一项长期研究可以跨越**数百篇笔记、多次聊天、不同窗口与不同 AI Agent**：

1. **今天的研究变成未来的能力**：提炼出的判断、条件、反例与人工纠正会结构化保留并可随时查证、修订或撤回。
2. **换窗口或换 AI 不用重来**：一条 `resume --mode daily --with-handoff` 即可只读恢复环境状态、知识概览、活跃检查点与相关召回（*保留的是已沉淀成果，聊天全文不会自动搬运*）。
3. **知识归你所有，不锁定平台**：纯 Python 标准库 + 本地 SQLite（WAL）+ 派生 Markdown，随时备份迁移。

---

## 通用 Agent 记忆工具的常见重点 vs. 林迪助手的设计重点

不同工具在功能上有重叠，各自服务于不同场景；下表仅比较**设计重点**，不做绝对化评价或贬低：

| 维度 | 通用 Agent 记忆工具（常见重点） | 林迪助手（设计重点） |
|---|---|---|
| **核心目标** | 跨会话记住对话事实与偏好 | 通过多年笔记培养高度垂直的个人专家助手 |
| **知识起点** | 日常对话与 Agent 运行日志 | 用户自有只读 Markdown 笔记库 + 对话经验沉淀 |
| **学习对象** | 事实片段、偏好、任务信息 | 判断方法、适用条件、例外、反例与人工纠正 |
| **学习方式** | 会话自动捕获或聊天提炼 | 目标驱动、授权范围内的渐进式学习 |
| **原始资料结构** | 扁平记忆条目 / 单库 | 多格式笔记库（`Logseq`/`Tine`/`Obsidian`/`Markdown`）与统一文件准入 |
| **条件与证据** | 常以精简摘要为主 | 一等字段保留条件/例外、多证据块 ID 与图片 SHA-256 |
| **知识继承与复用** | 召回既往事实 | 任务检查点、纯哈希覆盖缓存与紧凑 `evidence_pack` |
| **长期发展方向** | 更稳的通用 Agent 记忆 | 专业研究、矛盾发现与人工主导的长期校准（Level 4–6） |

---

## 核心能力（`v0.7.1`）与适用场景

适用于所有“**换个条件，答案就会变**”的长期实践：专业研究、软件故障复盘、长期项目管理、个人学习、摄影、烘焙与园艺等。

- **统一智能排除与多格式知识库**：支持 **Logseq（文件版）**、**Tine**、**Obsidian（v1.9+ YAML）**、通用 **Markdown** 与 **混合库**（*拒绝纯数据库版 Logseq `db.sqlite`*）。自动跳过软件/备份/回收内部目录且不误删正常归档笔记，并通过只读 `scan --preview --details` 提示疑似备份或嵌套库目录。
- **低开销批量准备与证据汇总**：`read-batch` 自动去重共享块、使用纯哈希覆盖缓存，并附带紧凑 `evidence_pack` 区分人工纠正、已有条目与待复核项，在敏感修改及周边文案变更时提醒复核。
- **主动记忆、召回优先与安全**：L0–L3 分层召回、对话记忆（`--dialogue-source`）、可选离线 `bge-m3` INT8 ONNX 混合检索（*下载前先征得同意，闲置 30 分钟自动释放*）、版本锁修订（`--expected-rev`）、非破坏性 `retract`、图片 SHA-256 追踪及 WAL 安全备份恢复。

<details>
<summary><strong>技术补充：跳过清单、Token 估算、建档边界与外部资料</strong></summary>

- 完整跳过目录列表（`logseq/bak`、`logseq/.tine-trash`、`.obsidian`、`.git`、`.sync`、库根以下点目录/点文件等）、`admission.py` 与全部 CLI 参数见 [docs/CLI-REFERENCE.zh-CN.md](docs/CLI-REFERENCE.zh-CN.md) 与 [docs/PERMISSIONS.zh-CN.md](docs/PERMISSIONS.zh-CN.md)。
- [CHANGELOG.zh-CN.md](docs/CHANGELOG.zh-CN.md) 中的对照表采用透明字符启发式估算，**不能**直接等同于模型服务商的实际账单 Token 节省比例。
- 全库关系建档仅解析结构关系（链接、别名、标签、块范围），**不等于**全文学习或 AI 已经理解，也绝不读取或向量化未授权正文。
- 外部 PDF、论文与网页可借助你接入的可选外部工具（如 MCP/CLI）检索读取，但林迪助手本身**未内置**通用 PDF/网页引擎，且知识存储仍需绑定有效图谱来源页。

</details>

---

## 长期能力路线（Level 1–6）

> **概念区分**：**Level 1–6** 是产品长期能力分级路线，不同于日常召回时的 **L0/L1/L2/L3** 检索与知识层级。**Level 5–6 属于长期核心目标**，并非已完成的全自动功能。

| 级别 | 能力名称 | 一句话理解 | 当前实际状态 |
|---|---|---|---|
| **Level 1** | **保存** | 长期保存知识、经验、纠正与来源证据 | 已有基础（持续验证） |
| **Level 2** | **找回** | 库不断变大时仍能低成本找到相关知识 | 已有基础（持续验证） |
| **Level 3** | **串联** | 跨聊天窗口、跨 AI 继承进度与结构关联 | 已有基础（持续验证） |
| **Level 4** | **应用** | 结合条件、例外、反例与原文辅助解决新问题 | 依赖宿主 AI |
| **Level 5** | **发现盲点** | 在合适时机主动想起相关经验、矛盾与盲区 | 未来愿景（仅提示词规范） |
| **Level 6** | **反馈修正** | 靠真实结果、反馈与纠正持续校准认知 | 未来愿景（人工主导） |

**Level 5–6 的未来长期研究方向**（*规划方向，尚未实现*）：
- 用户目标驱动的知识关联与长期研究问题清单
- 主动发现新旧知识之间的矛盾
- 从过去案例中找出容易忽视的反例
- 基于反馈发现值得进一步验证的规律
- 发现认知盲区和潜在研究机会

完整里程碑与明确不开发范围见 [docs/ROADMAP.zh-CN.md](docs/ROADMAP.zh-CN.md)。

---

## 工作原理与能力边界

```mermaid
flowchart TD
    U["你 · 研究目标与授权范围"]
    A["宿主 AI 助手<br/>Codex · Gemini · Claude Code"]
    S["林迪助手 Skill<br/>学习、召回与接力规范"]
    P["本地 Python 核心（标准库）<br/>权限 · 关系索引 · 准备 · 证据"]
    K[("本地知识库<br/>SQLite WAL + 派生 Markdown")]
    N["原始笔记与图片<br/>（严格只读）"]
    V["可选离线 BGE-M3<br/>（仓库外 · 30 分钟闲置释放）"]

    U --> A
    A --> S
    S --> P
    P <--> K
    P -->|仅限授权范围| N
    P -.->|可选 RRF 混合| V
    K -.->|跨 AI 共享继承| A
    A --> U
```

**诚实声明能力边界**：
- **Skill 与本地 Python 程序配合运行**，仅复制单个 `SKILL.md` 无法独立运行，且宿主 AI 模式需具备本地执行能力（如 Codex 或已验证的本地非即时模式；2026-12-26 Windows 实测中，ChatGPT Instant 未能调用本地 Skill/CLI/MCP，详见 [FAQ](docs/FAQ.zh-CN.md) 与 `DECISIONS.md` `D-026`）。
- **全库关系建档 ≠ 全文学习；本地资料解析 ≠ AI 已经理解；渐进式学习 ≠ 后台自主运行。**
- **跨窗口接续 ≠ 无限上下文或零遗忘。**
- **不**内置大语言模型，**不**训练宿主大模型权重，**不**能完整克隆用户人格，也**不**保证所有场景都能准确召回或正确应用。
- **本地知识存储 ≠ 云端 AI 完全离线**：SQLite、向量与索引留在你本机，但发给云端 AI 客户端的分析内容仍受该客户端隐私政策约束。
- **外部工具能力 ≠ 项目原生能力**：可选外部 MCP/CLI 工具（见 [docs/EXTERNAL-TOOLS.zh-CN.md](docs/EXTERNAL-TOOLS.zh-CN.md)）不属于本项目内置功能；PDF、网页等外部资料的存储仍须绑定有效图谱来源页。
- 五类权限（`core` / `progressive` / `reference` / `catalog_only` / `exclude`）确保排除页面不读、不存、不计数、不回显。

---

## 操作系统支持矩阵

| 平台 | Python CI | 桌面端 Skill 联接 | 可选真实 `bge-m3` 模型 |
|---|---|---|---|
| **Windows 10/11（x64）** | CI 自动验证（`3.10` / `3.13`） | 完整实测（Codex / Antigravity） | 已在维护者本机实测 |
| **Linux（Ubuntu x64）** | CI 自动验证（`3.10` / `3.13`，XDG 路径） | 符号链接脚本已 CI 测试；桌面客户端未实测 | 常规 CI 不下载模型（提供手动验证工作流） |
| **macOS（Apple Silicon `arm64`）** | CI 自动验证（`3.12`，`Library/` 原生路径） | 符号链接脚本已 CI 测试；桌面客户端未实测 | 常规 CI 不下载模型（提供手动验证工作流） |
| **macOS（Intel `x86_64`）** | 理论兼容（尚未实测） | 尚未实测 | 尚未实测 |

> 默认数据目录自动遵循系统规范（Windows 保持 `%APPDATA%` / `%LOCALAPPDATA%`；macOS 使用 `~/Library/Application Support` 与 `~/Library/Caches`；Linux 使用 XDG 目录），且自动兼容保留已有旧 `APPDATA` 数据目录。详见 [docs/INSTALLATION.zh-CN.md](docs/INSTALLATION.zh-CN.md)。

---

## 文档导航

**开发接手**　[源码目录与 48 个命令](docs/DEVELOPER-HANDOFF.zh-CN.md) · [数据与流程](docs/DATA-FLOW.zh-CN.md) · [算法与算例](docs/ALGORITHMS.zh-CN.md) · [开发记录](docs/DEVELOPMENT-HISTORY.zh-CN.md) · [测试与排障](docs/TESTING.zh-CN.md)

想了解权限、证据和存储方式，先读[项目说明书](docs/PROJECT-GUIDE.zh-CN.md)。想跟着做一次从保存到恢复的练习，请读[图解使用手册](docs/ILLUSTRATED-MANUAL.zh-CN.md)。

| 快速上手 | 指南与参考 |
|---|---|
| [快速开始](docs/QUICK-START.zh-CN.md) · [用户指南](docs/USER-GUIDE.zh-CN.md) · [研究提示词](docs/PROMPTS.zh-CN.md) | [CLI 参考](docs/CLI-REFERENCE.zh-CN.md) · [架构设计](docs/ARCHITECTURE.zh-CN.md) · [权限控制](docs/PERMISSIONS.zh-CN.md) |
| [试用指南](docs/TRIAL-GUIDE.zh-CN.md) · [安装说明](docs/INSTALLATION.zh-CN.md) · [AI 部署](docs/AGENT-SETUP.zh-CN.md) | [接入指南](docs/AGENT-ONBOARDING.zh-CN.md) · [语义模型](docs/SEMANTIC-MODELS.zh-CN.md) · [隐私安全](docs/PRIVACY-AND-SECURITY.zh-CN.md) |
| [多 Agent 迁移](docs/MULTI-AGENT-AND-MIGRATION.zh-CN.md) · [常见问题](docs/FAQ.zh-CN.md) · [故障排查](docs/TROUBLESHOOTING.zh-CN.md) | [外部工具](docs/EXTERNAL-TOOLS.zh-CN.md) · [路线图](docs/ROADMAP.zh-CN.md) · [变更记录](docs/CHANGELOG.zh-CN.md) · [参与贡献](CONTRIBUTING.md) · [安全说明](SECURITY.md) |

**许可证**：[GNU GPL v3.0 only（`GPL-3.0-only`）](LICENSE)。第三方说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
