[English](DEVELOPER-HANDOFF.md) · [简体中文](DEVELOPER-HANDOFF.zh-CN.md)

# 林迪助手开发交接手册

**维护基线**　[`v0.7.1`](../lindy_assistant/__init__.py) · Python 3.10+ · SQLite schema `11` · [全文索引 `4`](../lindy_assistant/search_index.py) · [关系索引 `1`](../lindy_assistant/relation_index.py) · GPL-3.0-only

第一次接手，先跑[园艺闭环](#first-run)，再从[命令索引](#commands)点进你要改的分支。排查故障时，从返回的字段入手，先确认哪一步改变了记录的可见性，再查排序。

## 交接目录

| 要解决的问题 | 直接打开 | 能查到什么 |
|---|---|---|
| 程序从哪里启动，代码放在哪 | [目录树](#tree)、[模块分工](#modules)、[48 个命令入口](#commands) | 从命令跳到分发分支、负责模块和测试 |
| 一条知识怎样保存、失效、恢复 | [数据结构与业务流程](DATA-FLOW.zh-CN.md) | 持久化文件、表键、事务、状态转换、撤权、检查点和恢复 |
| 为什么漏读、误召回或顺序异常 | [核心算法与算例](ALGORITHMS.zh-CN.md) | 准入、引用、指纹、增量、别名、FTS5、重排、RRF 与预算 |
| 哪些设计决定仍影响当前实现 | [开发记录与决策索引](DEVELOPMENT-HISTORY.zh-CN.md) | 可追溯的提交、设计取舍、兼容边界和续写模板 |
| 改完该跑哪些测试，如何判定通过 | [回归测试与排障](TESTING.zh-CN.md) | 56 套测试按问题分组、复现实验、错误码和发布前检查 |

<a id="first-run"></a>
## 01 从一条候选知识开始

在仓库根目录执行。下文 `python` 指向 Python 3.10 或更新版本，macOS / Linux 可替换为符合要求的 `python3`。核心只需要标准库和 SQLite，不需要安装 Skill、客户端或模型。

```sh
python --version
python scripts/setup_check.py
python LindyAssistant/run_lindy.py --help
python scripts/demo.py --lang zh-CN --json
```

`setup_check.py` 的 `ok` 检查 Python、Skill 文件和启动器。客户端链接单看 `client_links`，未安装客户端也能运行 CLI。演示的验收值是 `ok=true`、`passed_steps=9`、`recalled_candidates=1`、`temp_dir_cleaned=true`。示例使用虚构园艺资料和临时 `--data-root`，每次调用都启动新进程，结束时清理临时库。`--trial` 会在仓库外保留试用数据，和这个演示的生命周期不同。

跟读 [`scripts/demo.py`](../scripts/demo.py) 的 `_run_cli` 与 `main`。下表把 9 项验收合成 5 个断点，最后一项包含两次独立的 CLI 调用。

| 演示步骤 | 从这里下断点 | 应观察到的变化 |
|---|---|---|
| 1–3 环境、图谱、规则 | [`inspect_env_state`](../lindy_assistant/paths.py#L263) → [`register_graph`](../lindy_assistant/graphs.py#L161) → [`rules-set`](../lindy_assistant/__main__.py#L2322) | `doctor` 不初始化空库。登记和保存授权后，图谱身份与规则可跨进程取回 |
| 4–6 扫描、读主文、拒绝越权 | [`scan`](../lindy_assistant/__main__.py#L1220) → [`read`](../lindy_assistant/__main__.py#L1885) | 已授权页的 `primary_fingerprint` 供后续写入使用。拒绝路径不能把受限内容交给调用方 |
| 7 保存“黄叶先查排水” | [`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332) → [`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) | 演示明确使用独立主文候选，主来源落在支持该判断的块上。事务提交后才能跨进程查回 |
| 8 重新查回 | [`_recall_compact_or_cards`](../lindy_assistant/knowledge.py#L3766) | `--candidates-only --compact` 在 `candidates` 中得到一条。普通 `recall` 默认只返回正式分区 |
| 9 保存后接续 | [`save_checkpoint`](../lindy_assistant/checkpoints.py#L46) → [`show_checkpoint`](../lindy_assistant/checkpoints.py#L277) | 检查点指向知识 ID，初始 `revision=1`。显示时按当前权限重新过滤 |

> 想复现失败时，优先运行对应的[合成测试](TESTING.zh-CN.md#suites)。保留原始笔记、附件和外部工具只读。需要自建数据时，用全新的仓库外临时目录，给每个涉及数据的命令传同一个 `--data-root`。不带环境参数可能选中正式库。

<a id="tree"></a>
## 02 源码目录

```text
<PROJECT_ROOT>/
├── LindyAssistant/                    宿主 AI 工作规范和统一启动器
│   ├── SKILL.md                       单份规范，含中英文触发说明
│   ├── LEARNING_GUIDE{,.zh-CN}.md     学习方法，每次只加载一种语言
│   └── run_lindy.py                    解析实际仓库位置，加载 Python 包
├── lindy_assistant/                   可独立使用的本地运行时
│   ├── __init__.py · __main__.py       版本、参数声明和命令分发
│   ├── paths.py · fsutil.py · i18n.py  路径、文件锁和本地化
│   ├── graphs.py · scope.py            图谱身份和权限
│   ├── admission.py · locator.py       文件准入和页面定位
│   ├── parser.py · fingerprint.py      大纲、展开依赖与指纹
│   ├── md_parse.py · relation_index.py 多格式语法和关系索引
│   ├── discovery.py · prep.py          相关页发现与批量阅读
│   ├── store.py · knowledge.py         SQLite 结构和知识业务逻辑
│   ├── images.py · cues.py             图片证据和稀疏检索线索
│   ├── search_index.py · resume.py     全文索引、概览和单跳关系
│   ├── semantic.py · semantic_worker.py 可选离线语义检索
│   ├── checkpoints.py · backup.py      任务接续和迁移
│   └── tools.py · adapters/            可选工具和只读适配器
├── scripts/                           安装、自检、演示、隐私检查和检索评测
├── examples/                          中英文虚构图谱、规则和个人工具模板
├── tests/                             可直接运行的 test_*.py 与合成样本
├── docs/                              双语指南、变更记录和插图
├── website/                           独立静态站点，源码在 src/，输出在 dist/
├── .github/workflow-templates/ · .githooks/    CI、网站发布、手动语义验证和提交检查
└── install.sh · install.ps1            跨平台安装入口，委托 scripts/install.py
```

两个名字相近的目录不能互换。[`run_lindy.py`](../LindyAssistant/run_lindy.py) 从真实文件位置找到父目录，加入 `sys.path` 后调用 [`__main__.main`](../lindy_assistant/__main__.py#L499)。客户端可以链接到大写目录，实际运行仍需旁边的小写包。命令行参数定义从 [`_main_impl`](../lindy_assistant/__main__.py#L516) 开始，先提取 `--lang`，再创建子解析器。修改人类可读文案查 [`i18n.py`](../lindy_assistant/i18n.py)，保留 JSON 键、枚举和错误码。

<a id="modules"></a>
## 03 模块分工与数据方向

```mermaid
flowchart TD
    Host["宿主 AI 按 Skill 工作 / 直接使用终端"] --> CLI["run_lindy.py → __main__.py"]
    CLI --> Guard["路径、图谱绑定、权限"]
    Guard --> Read["准入、定位、读取与展开"]
    Notes["原始笔记和附件 · 只读"] --> Read
    Read --> Scan["扫描状态、依赖与指纹"]
    Scan --> DB[("state.db")]
    Guard --> Write["知识写入、修订、纠正与撤回"]
    Write --> DB
    DB --> Views["主题 Markdown"]
    DB --> Index["派生检索索引"]
    Guard --> Query["召回 / 动态概览"]
    DB --> Query
    Index --> Query
    Guard --> Task["任务检查点 JSON"]
    Task --> Query
    Query --> Out["按当前权限筛选的结果"]
```

图中箭头表示数据或控制流。`scan` 更新页面状态并可能使旧知识失效。提炼什么内容由宿主或调用者决定，再通过写入命令提交。召回不把主题 Markdown 当作事实来源。

| 准备改动 | 先读的代码 | 连带检查 |
|---|---|---|
| 更换系统目录、隔离方式或注册逻辑 | [`paths.py`](../lindy_assistant/paths.py) 的 `resolve_paths`、[`graphs.py`](../lindy_assistant/graphs.py) 的 `resolve_graph_arg` | `instance_id`、`graph_id`、迁移后绑定状态、[`fsutil.py`](../lindy_assistant/fsutil.py) 的原子替换与短锁 |
| 修改某页能否被发现、读正文或提炼 | [`admission.py`](../lindy_assistant/admission.py) → [`locator.py`](../lindy_assistant/locator.py) → [`scope.py`](../lindy_assistant/scope.py) | 规则合并、同名冲突、关系元数据、检查点、图片、派生文件和统计都要检查 |
| 增加 Markdown 语法 | [`parser.py`](../lindy_assistant/parser.py) 的 `parse_markdown_outline` / `expand_text`，另看 [`md_parse.py`](../lindy_assistant/md_parse.py) 的 `parse_document` | 前者服务内容展开，后者服务多格式关系。若新语法引入了正文依赖，还要改 [`fingerprint.py`](../lindy_assistant/fingerprint.py) 和 [`store.py`](../lindy_assistant/store.py) |
| 改进相关页发现和批量阅读 | [`discovery.py`](../lindy_assistant/discovery.py)、[`prep.py`](../lindy_assistant/prep.py)、[`relation_index.py`](../lindy_assistant/relation_index.py) | 别名歧义、跨页块复用、分页边界、覆盖缓存和 `evidence_pack` |
| 修改证据、修订或撤回 | [`knowledge.py`](../lindy_assistant/knowledge.py) → [`images.py`](../lindy_assistant/images.py) / [`cues.py`](../lindy_assistant/cues.py) | CLI 磁盘校验、数据库事务、旧主题重绘、检索索引和可见性 |
| 修改召回结果 | [`search_index.py`](../lindy_assistant/search_index.py) → [`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871) → [`resume.py`](../lindy_assistant/resume.py) | 按 ID、浏览和 FTS 降级路径，正式与候选分区，L0 目录及单跳关系 |
| 修改离线语义能力 | [`semantic.py`](../lindy_assistant/semantic.py) 与 [`semantic_worker.py`](../lindy_assistant/semantic_worker.py) | 模型缺失、切换、超时释放、权限预过滤、过期向量、关键词回退。核心导入不得依赖 ML 包 |
| 修改任务或备份 | [`checkpoints.py`](../lindy_assistant/checkpoints.py) 与 [`backup.py`](../lindy_assistant/backup.py) | 自由文本隐藏、并发版本、快照一致性、空目录恢复和重新绑定 |
| 接外部工具 | [`tools.py`](../lindy_assistant/tools.py)、[`tine.py`](../lindy_assistant/adapters/tine.py)、[`quickkv.py`](../lindy_assistant/adapters/quickkv.py) | 区分已配置、路径存在、可执行、功能验证。参见[工具扩展](EXTENDING-TOOLS.zh-CN.md) |
| 修改发布与安装 | [安装脚本](../scripts/install.py)、[CI](../.github/workflow-templates/ci.yml)、[网站构建](../website/build.py) | [站点说明](../website/README.md)、中英文内容、稳定标签与 [`config.example.json`](../config.example.json) 的占位值 |

<a id="commands"></a>
## 04 CLI 命令索引

点命令名直接到 [`__main__.py`](../lindy_assistant/__main__.py) 中执行它的 `if args.cmd == …` 分支。行号按 `v0.7.1` 标注，后续如有移动，用命令名查分发、用 `sub.add_parser` 查参数，再对照 [CLI 参考](CLI-REFERENCE.zh-CN.md) 和 `<命令> --help`。

| 领域 | 运行分支 | 继续追踪 |
|---|---|---|
| 环境 | [`status`](../lindy_assistant/__main__.py#L982) · [`doctor`](../lindy_assistant/__main__.py#L1051) | `paths.inspect_env_state` · `tools.probe_tools` |
| 图谱 | [`graph-list`](../lindy_assistant/__main__.py#L1119) · [`graph-add`](../lindy_assistant/__main__.py#L1135) · [`graph-default`](../lindy_assistant/__main__.py#L1147) · [`graph-remove`](../lindy_assistant/__main__.py#L1157) · [`graph-relocate`](../lindy_assistant/__main__.py#L1167) | `graphs.resolve_graph_arg` · `graphs.relocate_graph` |
| 外部工具 | [`tool-status`](../lindy_assistant/__main__.py#L1178) · [`tool-set`](../lindy_assistant/__main__.py#L1192) · [`tool-locate`](../lindy_assistant/__main__.py#L1199) · [`tine-doctor`](../lindy_assistant/__main__.py#L2296) · [`qkv-search`](../lindy_assistant/__main__.py#L1204) | `tools.probe_tools` · `adapters/` |
| 授权 | [`rules-set`](../lindy_assistant/__main__.py#L2322) · [`rules-show`](../lindy_assistant/__main__.py#L2359) | `scope.merge_rules` · `knowledge.sync_rules_revocation` |
| 文件与页面 | [`scan`](../lindy_assistant/__main__.py#L1220) · [`discover`](../lindy_assistant/__main__.py#L2307) · [`read`](../lindy_assistant/__main__.py#L1885) · [`read-batch`](../lindy_assistant/__main__.py#L2180) · [`image-hash`](../lindy_assistant/__main__.py#L1853) | `locator.build_page_index` · `prep.prepare_research_batch` |
| 知识 | [`ingest`](../lindy_assistant/__main__.py#L2530) · [`correct`](../lindy_assistant/__main__.py#L2721) · [`retract`](../lindy_assistant/__main__.py#L2821) | `knowledge.ingest_l2_item` · `knowledge.record_manual_correction` |
| 检索 | [`recall`](../lindy_assistant/__main__.py#L3425) · [`resume`](../lindy_assistant/__main__.py#L3199) · [`cue-set`](../lindy_assistant/__main__.py#L3117) · [`cue-list`](../lindy_assistant/__main__.py#L3151) · [`index-rebuild`](../lindy_assistant/__main__.py#L2850) | `knowledge._collect_allowed_knowledge` · `search_index.ensure_fts_synced` |
| 关系 | [`index-auth`](../lindy_assistant/__main__.py#L2873) · [`index-build`](../lindy_assistant/__main__.py#L2948) · [`index-status`](../lindy_assistant/__main__.py#L2974) · [`index-query`](../lindy_assistant/__main__.py#L2985) · [`index-prefer`](../lindy_assistant/__main__.py#L3073) | `relation_index.build_or_update_relation_index` · `relation_index.resolve_target_in_index` |
| 语义模型 | [`semantic-status`](../lindy_assistant/__main__.py#L3323) · [`semantic-decline`](../lindy_assistant/__main__.py#L3333) · [`semantic-install`](../lindy_assistant/__main__.py#L3340) · [`semantic-import`](../lindy_assistant/__main__.py#L3351) · [`semantic-verify`](../lindy_assistant/__main__.py#L3357) · [`semantic-switch`](../lindy_assistant/__main__.py#L3363) · [`semantic-remove`](../lindy_assistant/__main__.py#L3404) | `semantic.get_semantic_status` · `semantic.install_model` |
| 向量与进程 | [`semantic-rebuild`](../lindy_assistant/__main__.py#L3370) · [`semantic-idle`](../lindy_assistant/__main__.py#L3410) · [`semantic-unload`](../lindy_assistant/__main__.py#L3417) | `semantic.sync_semantic_index` · `semantic_worker.unload_worker` |
| 检查点 | [`task-save`](../lindy_assistant/__main__.py#L2402) · [`task-list`](../lindy_assistant/__main__.py#L2441) · [`task-show`](../lindy_assistant/__main__.py#L2470) | `checkpoints.save_checkpoint` · `checkpoints._apply_checkpoint_visibility` |
| 迁移 | [`backup-export`](../lindy_assistant/__main__.py#L2504) · [`backup-verify`](../lindy_assistant/__main__.py#L2520) · [`backup-restore`](../lindy_assistant/__main__.py#L2525) | `backup.export_backup` · `backup.restore_backup` |

三个易混入口分别操作不同数据。`index-rebuild` 重建知识全文索引，`index-build` 构建图谱页面关系库，`semantic-rebuild` 同步知识向量。它们都不能替代 `scan` 对笔记证据的新鲜度检查。

<a id="change"></a>
## 05 接手后的第一次变更

1. **先复现。** 从[测试索引](TESTING.zh-CN.md#suites)选一条最接近的路径。记下输入、退出码、关键字段和哪些文件发生了变化。只用虚构资料。
2. **定位责任层。** 若一条候选没有出现，先核对图谱和授权，再查状态及候选分区，接着用 ID 确认可见性，最后才比较分词、排序与预算。[漏召回排查步骤](TESTING.zh-CN.md#triage)给出了判断顺序。
3. **给修改配对照用例。** 例如新增一种可展开语法，同时覆盖授权目标、受限目标、目标变更和循环引用。只验证正常返回会漏掉反向失效与越权路径。
4. **同步契约。** CLI 选项、配置或行为边界变化时，更新两种语言的指南、示例和测试，核对 [Skill](../LindyAssistant/SKILL.md) 与[术语表](GLOSSARY-AND-I18N.md)。数据库和派生索引各自有独立版本。
5. **留下可追溯记录。** [`PROGRESS.md`](../PROGRESS.md) 记录当前状态，[开发记录](DEVELOPMENT-HISTORY.zh-CN.md#template) 说明动机、改法和验证，[`DECISIONS.md`](../DECISIONS.md) 保留长期取舍，[变更记录](CHANGELOG.zh-CN.md) 面向版本使用者。发布前走[验收清单](TESTING.zh-CN.md#checks)。

**维护入口**　[仓库约束](../AGENTS.md) · [项目章程](../PROJECT_CHARTER.md) · [架构](ARCHITECTURE.zh-CN.md) · [权限](PERMISSIONS.zh-CN.md) · [知识模型](KNOWLEDGE.zh-CN.md) · [迁移](MULTI-AGENT-AND-MIGRATION.zh-CN.md) · [参与贡献](../CONTRIBUTING.md) · [安全说明](../SECURITY.md)
