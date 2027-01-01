[English](DEVELOPMENT-HISTORY.md) · [简体中文](DEVELOPMENT-HISTORY.zh-CN.md)

# 开发记录与决策索引

[开发交接首页](DEVELOPER-HANDOFF.zh-CN.md) · [版本时间线](#timeline) · [长期决策](#decisions) · [兼容性](#compatibility) · [本次验收](#snapshot) · [续写模板](#template)

这份记录回答“为什么改、哪一版改、改回去会影响什么”。查当前运行行为，请看[数据流程](DATA-FLOW.zh-CN.md)和[算法](ALGORITHMS.zh-CN.md)。查面向用户的版本说明，请看[变更记录](CHANGELOG.zh-CN.md)。

<a id="timeline"></a>
## 01 能从代码仓库复原的版本时间线

所查本地 Git 历史自 `6eb7caf` 开始，至 `05674d9`。日期取自提交记录，不能据此推算真实研发周期。`v0.3.34` 至 `v0.3.37` 使用源码中的版本号和代表提交，`v0.4.0` 起下表按本地标签取快照。每行“命令 / 套件”分别统计该快照中 `sub.add_parser` 的声明与 `tests/test_*.py` 文件数，不代表逐版重跑过这些测试。

| 提交日期 | 版本与提交 | 命令 / 套件 | 问题与改动 | 对应回归 |
|---|---|---:|---|---|
| 2026-12-25 | `v0.3.34` · `6eb7caf` | 32 / 46 | 首个公开基线已有五档权限、多证据、对话记忆、撤回、FTS5、线索和分层召回。追查旧设计需结合决策记录 | [`final_patch_v0334`](../tests/test_final_patch_v0334.py) |
| 2026-12-25 | `v0.3.35` · `402560e` | 32 / 47 | L1 卡片补 revision，减少相同数量的原地修订被忽略。Stage C 减少长问题中的虚词误命中 | [`phase2_cognitive_inheritance`](../tests/test_phase2_cognitive_inheritance.py) |
| 2026-12-25 | `v0.3.36` · `44498f4` | 43 / 48 | 加入 resume、可见状态指纹、单跳关系和十个语义管理命令。保护否定词并报告失效线索 | [`gen2_wp1_wp4_semantic`](../tests/test_gen2_wp1_wp4_semantic.py) |
| 2026-12-25 | `v0.3.37` · `9d06773` | 43 / 49 | 把向量增量同步移到查询前。下载需授权并校验，模型和运行库留在仓库外 | [`semantic_productization`](../tests/test_semantic_productization.py) |
| 2026-12-25 | `v0.4.0` · `7b7652b` | 43 / 50 | 标准库国际化、平台安装器、英文园艺样本和成对指南落地。机器字段保持稳定 | [`i18n_v040`](../tests/test_i18n_v040.py) |
| 2026-12-25 | `v0.4.1` · `5590788` | 43 / 51 | 修复扩大授权导致的错误失效，把主文修改和展开重算分开，恢复时检查证据范围 | [`knowledge_reliability_v041`](../tests/test_knowledge_reliability_v041.py) |
| 2026-12-26 | `v0.5.0` · `41da09e` | 47 / 52 | 多格式解析和独立关系库上线。新增 index-build、index-status、index-query、index-prefer | [`v050_relation_index`](../tests/test_v050_relation_index.py) |
| 2026-12-26 | `v0.5.1` · `b7dd6f6` | 48 / 53 | 新增 index-auth 分离本地索引与正文许可。复用目录统计、编译规则并引入冷却刷新 | [`v051_decoupled_index`](../tests/test_v051_decoupled_index.py) |
| 2026-12-26 | `v0.6.0` · `9612d41` | 48 / 54 | 批量阅读加入研究准备模式、共享块、覆盖摘要和边界分页。保留基础 raw 路径 | [`v060_research_prep`](../tests/test_v060_research_prep.py) |
| 2026-12-26 | `v0.6.1` · `4152a4c` | 48 / 54 | 同一套测试补充目标改变重读、敏感修改复核、共享块使用语境与清理覆盖缓存。测试文件数未增长 | [`v060_research_prep`](../tests/test_v060_research_prep.py) |
| 2026-12-26 | `v0.7.0` · `2ec947c` | 48 / 55 | 统一定位器和多格式遍历的文件准入策略。增加只读预览、准入摘要和 evidence_pack | [`v070_admission`](../tests/test_v070_admission.py) |
| 2026-12-26 | `v0.7.1` · `bd34692` | 48 / 56 | 采用系统原生目录并兼容旧库，补齐 macOS NFC 回退、POSIX 进程处理和跨平台 CI | [`cross_platform_v071`](../tests/test_cross_platform_v071.py) |

### 同一版本内值得单查的提交

- **`v0.3.36` 至 `v0.3.37`。** `2334fa9` 调整进程认证信息传递和过期向量校验。`8576947` 修正先截断后融合带来的强命中丢失，并收紧每日概览的预算处理。`476196e` 补齐许可证与第三方声明。
- **网站与程序分开发布。** `0699f13` 引入静态站与 Pages 工作流，`041f3f2` 加入发布标签校验，`9e3859c` 更新站点、研究流程与提示说明。改动 [`website/src/`](../website/src/) 时要同时检查两种语言，构建入口为 [`website/build.py`](../website/build.py)。
- **`v0.7.1` 跨平台收尾。** `c66931c` 是主要路径和 CI 改动。`33bd689` 修正文档行内代码扫链误报与语言选择，`c45c6e6`、`7747f67` 调整平台断言和换行夹具。遇到仅在某平台失败的测试，先确认环境路径、Unicode 和 LF 约定。
- **标签之后。** `94b7fb8` 记录 D-026，`05674d9` 同步当时的 [`FILES.md`](../FILES.md)。这些提交没有把运行时升级为新版本。发布清单反映特定快照，当前工作树以 `git status`、`git ls-files` 和实际文件为准。

### 四次改动为什么要一起看实现和测试

1. **v0.4.1，扩大权限后旧结论无故失效。** 新获正文授权、主文编辑、展开结果重算都能改变扫描结果。若一律沿反向依赖传播，下一轮可能反复清空其他页的指纹。[扫描实现](../lindy_assistant/__main__.py#L1620)将三类事件分开，再按证据范围核对。回归时比较授权前后及又一次无改动扫描，分别检查完整证据与独立主文候选。见[可靠性用例](../tests/test_knowledge_reliability_v041.py)。
2. **v0.5.1，少量文件改变也要承担全量维护开销。** [关系索引](../lindy_assistant/relation_index.py#L811)复用文件统计数据，对无变化的路径跳过全局重算。[历史合成基准](CHANGELOG.zh-CN.md)在 Windows 上用 13,000 页测得无变化扫描从 17,630.0 ms 降到 439.8 ms，空闲复测为 298.9 ms。两轮的授权分布不同，不能将倍率直接外推到个人图谱。改动后分别跑[旧版场景](../tests/test_v050_relation_index.py)和[分层授权场景](../tests/test_v051_decoupled_index.py)，并检查撤权后的结果。
3. **v0.6.1，页面不变但研究问题已变。** 新会话可能只继承阅读覆盖，尚无正式知识。[`_goal_hash`](../lindy_assistant/prep.py#L590) 优先取 `goal`，缺省时使用 `query`，归一化后取摘要。新摘要非空且不同会走 `goal_changed_reread`。复核[增量阅读用例](../tests/test_v060_research_prep.py)时还要看 `skip_warning`、共享块的 `usage_contexts` 和图文关系复核提示。
4. **v0.7.1，升级后像是进入空库。** 若只切换到平台新目录，旧库中的知识可能仍在原处。[目录选择](../lindy_assistant/paths.py#L93)在 POSIX 上检查显式 `APPDATA` 下是否已有存储，保留匹配的旧位置。[跨平台用例](../tests/test_cross_platform_v071.py)分别覆盖全新环境和旧路径。先核对选中的根目录，再判断是否需要恢复，避免在另一个目录中重复初始化。

### 本地复核方法

```sh
git log --reverse --date=short --format="%h %ad %s"
git show --stat 5590788
git diff v0.5.0..v0.5.1 -- lindy_assistant/relation_index.py
git log --oneline -- lindy_assistant/prep.py tests/test_v060_research_prep.py
git show v0.7.1:lindy_assistant/__init__.py
```

例如要判断 `v0.6.1` 有没有测试，比较 `git diff v0.6.0..v0.6.1 -- tests/test_v060_research_prep.py`。两版都是 54 套，既有文件增加了断言。只看套件总数容易漏掉这类修复。

<a id="decisions"></a>
## 02 长期决策与回归入口

[`DECISIONS.md`](../DECISIONS.md) 对 D-001 至 D-015 仅保留历史提示，目前能直接核对的正文从 D-016 开始。下表只归纳有记录的取舍。早期 P 编号标识开发阶段，与程序版本号和数据库版本号分开理解。

| 记录 | 继续维护时应保留的约束 | 复核入口 |
|---|---|---|
| [D-016](../DECISIONS.md#d-016) | 只取主文仍须检查正文依赖。试用环境的数据和缓存都要隔离 | [`p2_4_2`](../tests/test_p2_4_2.py) |
| [D-017](../DECISIONS.md#d-017) | 多个 Agent 共享本地库，用短锁、原子替换、WAL 和任务检查点。作者标记只做追溯 | [`p3_1`](../tests/test_p3_1.py) |
| [D-018](../DECISIONS.md#d-018) | 整页不完整与单条独立证据分开，例外只允许受约束的主文候选，定位缓存需能重建 | [`p3_2`](../tests/test_p3_2.py) |
| [D-019](../DECISIONS.md#d-019) | 压缩仅改变表达。区分存储层、内容层和检索层。查询别名与已看 ID 显式传入 | [`p3_3`](../tests/test_p3_3.py) |
| [D-020](../DECISIONS.md#d-020) | 保留单一主来源，按角色补充证据。同页同块不能冲突，任一必要来源撤权整条隔离 | [`p3_3_1`](../tests/test_p3_3_1.py) |
| [D-021](../DECISIONS.md#d-021) | 知识与人工纠正修订必须有完整 ID 和预期版本。改主题重绘新旧视图，替代不得复活隔离项 | [`p3_3_4`](../tests/test_p3_3_4.py) |
| [D-022](../DECISIONS.md#d-022) | 优先复用宿主、Skill 和现有工具。新增基础设施前写清现有方案的具体缺口与长期维护成本 | [`PROJECT_CHARTER.md`](../PROJECT_CHARTER.md) |
| [D-023](../DECISIONS.md#d-023) | 对话经验用保留来源。撤回保留审计行，默认检索不得重新暴露 | [`dialogue_memory`](../tests/test_dialogue_memory.py) |
| [D-024](../DECISIONS.md#d-024) | 优化前缀消歧和批量查询。预算不足时兼顾案例，同时保护高排名结果与纠正 | [`retrieval_p0`](../tests/test_retrieval_p0.py) |
| [D-025](../DECISIONS.md#d-025) | 先保证关键条件和纠正可查。语义增强可替换、可降级，按真正融合顺序裁剪。项目采用 GPL-3.0-only | [`semantic_productization`](../tests/test_semantic_productization.py) |
| [D-026](../DECISIONS.md#d-026) | 特定客户端验证后暂缓正式 MCP 和插件开发。重新评估须有新的平台能力或明确需求 | [`FAQ`](FAQ.zh-CN.md) |

D-026 记录的是 2026-12-26 特定桌面环境的观察。插件可被选中、宿主列出工具、模型实际调用工具是三个不同的验证点。当时的结论不能外推到所有平台或以后的版本。本次整理没有重跑该客户端研究。

<a id="compatibility"></a>
## 03 不同版本号解决什么问题

| 版本线 | 可验证的演进 | 维护动作 |
|---|---|---|
| SQLite schema | [历史说明](CHANGELOG.zh-CN.md) 记载 v8 多证据与修订基础、v9 图片、v10 稀疏线索、v11 单调线索版本。公开首个快照已是 v11，以上程序版本均为 v11 | 改表查 [`open_store`](../lindy_assistant/store.py#L302)、初始化、迁移、备份及旧库恢复。不能把可重建索引的变更当成事实表迁移 |
| `FTS_INDEX_VERSION="4"` | [`search_index.py`](../lindy_assistant/search_index.py) 管理分词、列、BM25 参数和稳定行号映射 | 改这些语义时评估版本递增，验证旧派生表重建、无 FTS5、只读与脏表路径 |
| `REL_INDEX_VERSION=1` | [`relation_index.py`](../lindy_assistant/relation_index.py) 于 `v0.5.0` 引入独立关系库，之后授权与刷新策略继续演变 | 核对结构版本、策略摘要、删除或降权后的清理、实时查询过滤 |
| 目录缓存 v2、结构签名 v2 | [定位器](../lindy_assistant/locator.py) 依据目录和准入条件验缓存。[图谱签名](../lindy_assistant/graphs.py) 用于迁移身份核对 | 两个 v2 互不关联。前者可丢弃重建，后者须兼容旧签名 |
| `CHUNK_SCHEME="struct_v1"` | [`semantic.py`](../lindy_assistant/semantic.py) 保存向量模型、修订、维度和切块方式 | 改分块或向量输入时验证重新编码及旧向量拒用，保留无模型的关键词路径 |

<a id="snapshot"></a>
## 04 2026-12-29 交接核验记录

- **范围。** 以 `05674d9` 的运行时代码为基线，补充交接目录、数据和事务路径、算法、可追溯记录及测试地图。没有更改运行时、测试或数据库格式。
- **本机合成验证。** macOS arm64、Python 3.12.16，独立临时环境。`setup_check.py` 通过，中文和英文演示各 9/9，通过 56/56 套独立回归。没有据此推断其他平台结果或真实客户端行为。
- **文档核验。** 对照所有 48 个子命令的 `--help`、11 张主库业务表的主键及 12 个 Git 快照。运行本手册的算法算例、冲突实验、全套测试脚本和索引校验脚本。中文离线版收录运行时模块中的顶层函数、类和类方法共 421 项，不含函数内部的嵌套定义。
- **额外评测。** `eval_retrieval_quality.py` 完成合成语料回归。分层评测和检索基准用 1,000 条、3 次热运行做冒烟验证。`eval_p1d_acceptance.py` 的确定性部分为 **19/20**，第 17 项比较的长度口径不同。详见[复现与定位](TESTING.zh-CN.md#p1d)。上述脚本独立于 56 套常规测试。
- **尚未验证。** 未下载模型，未测试真实模型品质、私人资料、第三方生产工具或 GUI 宿主。CI 文件定义的操作系统矩阵与本机运行记录分开看。

<a id="template"></a>
## 05 后续开发记录模板

把与一次改动有关的最少信息写全。新增长期约束时在 `DECISIONS.md` 单列决策，发布时同步双语变更记录。示例输入使用合成数据，复现命令省去私人路径、真实图谱标识和原文。

```text
日期 / 版本 / 提交或 PR
问题与最小复现
修改前的预期、实际现象和影响范围
选择的方案、放弃其他方案的理由
命令 → 函数 → 表或文件 → 返回字段
权限、状态、旧库及派生索引兼容性
验证环境、命令、通过项、失败项、未测项
失败后的恢复办法与仍需跟进的问题
同步文档、决策编号和相关测试
```

[开发交接目录](DEVELOPER-HANDOFF.zh-CN.md) · [测试与排障](TESTING.zh-CN.md) · [当前进度](../PROGRESS.md)
