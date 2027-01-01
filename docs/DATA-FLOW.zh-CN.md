[English](DATA-FLOW.md) · [简体中文](DATA-FLOW.zh-CN.md)

# 数据结构与业务流程

[开发交接首页](DEVELOPER-HANDOFF.zh-CN.md) · [存储](#storage) · [表结构](#schema) · [读写边界](#effects) · [扫描与读取](#scan) · [事实写入](#write) · [状态与恢复](#state) · [接续与迁移](#handoff)

**先记住三个身份。** `instance_id` 识别数据实例，`graph_id` 隔离同一实例下的不同图谱，`knowledge_id` 标识一条可修订的知识。主题、页名、显示标题和短 ID 都不适合作为更新键。同一条知识换主题后，完整 ID 保持不变。

<a id="storage"></a>
## 01 数据放在哪里

[`resolve_paths`](../lindy_assistant/paths.py#L161) 按显式数据目录、试用环境、启动配置和系统默认位置选择路径。开发时在 `--data-root` 与 `--trial` 中选一个。自定义目录缺省使用其下的 `cache/`，已有 `config.json` 可以指定其他缓存位置。模型另按 `LINDY_MODEL_ROOT`、`model_root`、系统默认值解析。代码拒绝把用户数据、缓存和模型根目录放进源码仓库。

| 位置 | 生产者与消费者 | 丢失或重建的含义 |
|---|---|---|
| `<GRAPH_DIR>/pages/`、`journals/` 和附件 | 原笔记软件维护，林迪助手只读 | 原始证据需单独备份，知识库备份不含这些文件 |
| `<DATA_ROOT>/instance.json`、`graphs.json` | [路径](../lindy_assistant/paths.py)和[图谱注册表](../lindy_assistant/graphs.py) | 记录实例、默认图谱、路径映射、签名与绑定状态。移动已有图谱要保留身份 |
| `<DATA_ROOT>/rules/<graph_id>.json` | `rules-set`、[权限模块](../lindy_assistant/scope.py) | 每图谱的完整持久化权限。曾设置过的规则丢失与从未设置不同 |
| `<DATA_ROOT>/state.db` | [`store.py`](../lindy_assistant/store.py)、[`knowledge.py`](../lindy_assistant/knowledge.py) | SQLite 是知识事实、证据、纠正、线索的权威记录。重扫原文不能恢复这些判断 |
| `<DATA_ROOT>/checkpoints/<task_id>.json` | [`checkpoints.py`](../lindy_assistant/checkpoints.py) | 独立保存任务进度与版本。文件按任务 ID 命名，内容关联图谱 |
| `<DATA_ROOT>/config.json` | 本机工具、模型、索引和准入偏好 | 默认不随备份迁移。换机后复核工具路径及索引授权 |
| `<DATA_ROOT>/knowledge/` | [`render_l2_markdown`](../lindy_assistant/knowledge.py#L1274)、`write_l1_topic_map` | L2 主题视图可重绘，L1 主题地图有独立写入函数。直接改视图不会更新数据库 |
| `<CACHE_ROOT>/page_index_<graph_id>.json`、`read_coverage_<graph_id>.json` | [定位器](../lindy_assistant/locator.py)、[批量阅读](../lindy_assistant/prep.py) | 前者保存路径和目录校验信息，后者保存阅读覆盖、锚点和摘要。两者均不能证明知识已写入 |
| `<CACHE_ROOT>/relations_<graph_id>.sqlite`、`semantic_vectors_<graph_id>.sqlite` | [关系索引](../lindy_assistant/relation_index.py)、[语义检索](../lindy_assistant/semantic.py) | 前者描述笔记的语法关系，后者按知识分块存向量。两者可重建，均须私密保管 |

存储层的 L1 / L2、检索步骤的 L0–L3、知识内容层 `map` / `judgment` / `case` 是三套不同维度。例如一条案例可以存于 SQLite，在 L1 卡片中出现，再经 L2 展开。

<a id="schema"></a>
## 02 SQLite 数据字典

以 [`__schema_version__`](../lindy_assistant/__init__.py) 和 [DDL](../lindy_assistant/store.py#L32) 为准。历史函数名 `_create_v4_tables`、`_migrate_to_v4` 沿用至今，当前结构是 **v11**。下表列出主库业务表，列的组合顺序按主键排列。

| 表名 | 主键 | 维护含义 |
|---|---|---|
| `meta` | `key` | 版本、规则摘要、持久化标记、FTS 构建标志和线索元数据健康状态 |
| `catalog_state` | `graph_id, page` | 页面权限、状态、完整度、mtime_ns、size_bytes、两种指纹和 last_error |
| `block_index` | `graph_id, block_id, page` | 块 UUID 到页面的定位记录。查询时仍需确认页面可读 |
| `dependencies` | `graph_id, src_page, dst_page, dst_block_id, is_embed` | 正文依赖方向为使用方 → 来源。页面嵌入的目标块 ID 为空 |
| `unresolved_refs` | `graph_id, src_page, missing_ref, ref_kind` | 等待目标重现的来源页，供增量扫描重新排队 |
| `knowledge_items` | `knowledge_id` | 事实、主题、kind、status、条件、例外、revision、来源范围、替代指针与追溯字段 |
| `knowledge_sources` | `knowledge_id, graph_id, source_page, source_block_id` | 一个主来源、多条佐证或自动依赖。role 不属于主键 |
| `image_evidence` | `knowledge_id, graph_id, relative_path` | 来源页与块、文件大小、时间、内容哈希、核验时间、证据状态 |
| `knowledge_cues` | `cue_id` | 按 (knowledge_id, cue_kind, cue_norm) 唯一，保存线索状态和对应的 fact_hash |
| `knowledge_cue_meta` | `knowledge_id` | 单调 cue_rev，清空所有线索后也保留 |
| `manual_corrections` | `graph_id, page` | 历史兼容表。当前人工纠正主记录在 knowledge_items 中 |

```mermaid
erDiagram
    knowledge_items ||--|{ knowledge_sources : "has"
    knowledge_items ||--o{ image_evidence : "tracks"
    knowledge_items ||--o{ knowledge_cues : "uses"
    knowledge_items ||--o| knowledge_cue_meta : "versions"
    catalog_state ||--o{ block_index : "locates"
    catalog_state ||--o{ dependencies : "uses"
    catalog_state ||--o{ unresolved_refs : "awaits"
    catalog_state o|--o{ knowledge_sources : "backs"
```

这张图表示业务关联。表间一致性主要由 Python 校验和事务维护，不能假定 SQLite 会级联处理。对话来源 `__dialogue__` 没有对应的 Markdown 页面。普通页面做关联查询时同时匹配图谱与页名，检索结果也要核对图谱，不能仅凭同名来源合并。

**另有三套索引结构。** 主库内的 [`knowledge_fts`、`fts_rowid_map`、`fts_dirty`](../lindy_assistant/search_index.py#L327) 服务关键词检索。关系库的 [`pages`、`aliases`、`alias_groups`、`tags`、`blocks`、`refs`、`attachments` 等](../lindy_assistant/relation_index.py#L214) 服务图谱解析。向量库的 [`semantic_meta`、`semantic_vectors`](../lindy_assistant/semantic.py#L936) 用 `(knowledge_id, chunk_idx)` 区分同一条知识的多个片段。三者用途及更新条件见[核心算法](ALGORITHMS.zh-CN.md)。

### 打开、迁移与锁

- [`open_store`](../lindy_assistant/store.py#L302) 可创建目录和数据库，设置 WAL 与 `busy_timeout=5000` 毫秒，检查版本和必要列。发现更高 schema 时拒绝打开。旧库迁移前用 `Connection.backup()` 生成 `.bak-v<N>`，在事务内修表、回填和更新版本，异常则回滚。不可归属图谱的历史纠正以隔离状态保留。
- 新建库和迁移时，可从已有线索回填每条知识的最大 `cue_rev`。已是 v11 却缺少 `knowledge_cue_meta` 时，程序会报告 `cue_meta_unavailable_restore_from_backup`。空线索可能意味着曾经清空过，不能据此把版本归零。
- JSON 和主题文件使用 [`fsutil.py`](../lindy_assistant/fsutil.py) 中的同目录临时文件、刷新和 `os.replace`。需串行的操作再用排他锁文件协调。文件锁、SQLite 事务和多个文件之间没有统一提交点，失败时要分别检查事实、索引、视图和检查点。

<a id="effects"></a>
## 03 一次调用可能写什么

| 调用 | 行为边界 |
|---|---|
| `status`、`doctor`、`graph-list`、`rules-show`、`task-list`、`task-show` | 不为查询初始化目录或数据库。首次使用先读 `initialized` 和 `env_state` |
| `scan --preview --details` | 建内存目录并返回准入诊断，在保存页索引和打开主库之前返回 |
| `scan`、`discover` | 普通扫描会更新缓存、页面、依赖和知识状态。`discover` 会打开存储，即使本次只要候选页也可能建库 |
| `read`、`read-batch`、`index-query` | 可能写定位缓存、阅读覆盖或刷新已有关系索引。`--read-only` 可关闭相应缓存写入和自动刷新。若要求只查看覆盖，组合 `--coverage-status --read-only` |
| `read` 需要展开跨页引用时 | [展开分支](../lindy_assistant/__main__.py#L2111) 在已有主库时仍可调用 `open_store`，即使关闭缓存写入也不等价于 SQLite `mode=ro`。仅核对主文可用 `--no-expand --read-only` |
| `recall` | 不初始化缺失的主库，不写知识事实。已有库会走 `open_store`，可能做结构检查、迁移或维护 FTS。卡片查询在语义可用时还能增量更新向量 |
| `resume` | 从已有库以 `mode=ro` 生成概览，无笔记重扫或模型推理。`--with-handoff` 可附带检查点与定向压缩召回 |
| `rules-set`、`ingest`、`correct`、`retract`、`cue-set`、`task-save` | 都会改变持久状态。区分规则、事实、线索、任务四类写入，须有相应授权 |

<a id="scan"></a>
## 04 从找到文件到读到证据

**入口顺序。** [`resolve_graph_arg`](../lindy_assistant/graphs.py#L462) 解析默认图谱、注册名、别名或显式路径。恢复后尚未确认的绑定会阻止正常使用。[`_load_effective_rules`](../lindy_assistant/__main__.py#L434) 区分未配置、配置错误和显式收窄。已有持久化标记时，依赖此标记的读取路径还能识别意外丢失。不要以更宽的临时文件替代损坏的规则。

1. [`scan`](../lindy_assistant/__main__.py#L1220) 先构造新的 `PageIndex`。同名冲突、显式排除、暂时缺失分开处理。临时缺失可能来自同步或挂载问题，保留用于复核的状态。
2. 过滤权限与元数据未变的页面，读取需复核的正文。先更新 `block_index`，再用 `find_sources_waiting_for` 唤醒等待新页或新块的旧引用方。这样只修改目标页也能补全原先未解析的引用。
3. [`_load_missing_targets`](../lindy_assistant/__main__.py#L160) 按需要补入获准目标。[`expand_text`](../lindy_assistant/parser.py#L217) 给出展开文本、依赖和警告。扫描保存 `dependencies`、`unresolved_refs`、主文指纹和复合指纹。
4. 按主文修改、仅展开变化、权限收紧、读取故障分别失效，再核对已跟踪图片和可恢复项。查看 `changed_count`、`newly_authorized_count`、`expansion_updated_count`、`warnings`，勿把所有变化解释成原文被改。[算法详解](ALGORITHMS.zh-CN.md#incremental)
5. [`read`](../lindy_assistant/__main__.py#L1885) 先判权限与重名。`auto` 唯一命中走本地 Markdown，本地缺失且符合准入时可尝试 Tine。重名时显式 `tine` 也不得替用户选择。`--outline` 给大纲，`--no-expand` 给主文，默认展开结果要看 `completeness`。
6. [`read-batch`](../lindy_assistant/__main__.py#L2180) 的基础 `raw` 分支逐页返回。模式、别名解析、展开、目标、分页、压缩等选项可切到 `prepare_research_batch`。逐项看 `results`、`coverage`、`has_more` 和 `next_cursor`。整个请求成功并不保证每页都成功。

<a id="write"></a>
## 05 从证据到一次提交

### 5.1 两道校验与一个事务

| 时点 | 负责代码 | 核对内容 |
|---|---|---|
| 调用入口 | [`ingest`](../lindy_assistant/__main__.py#L2530)、[`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332) | 页面或对话二选一。笔记主来源和显式或保留的佐证比对磁盘主文、定位及块 ID。非主文模式还检查记录的依赖 |
| 写入前 | [`normalize_evidence_list`](../lindy_assistant/knowledge.py#L1121)、[`_validate_source`](../lindy_assistant/knowledge.py#L1493) | 同一图谱、允许提炼、有效状态、适当指纹、完整度和未解析依赖。重复证据规范化，冲突拒绝 |
| 事务内 | [`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) | 普通 CLI 写入用 `BEGIN IMMEDIATE`，再读规则，校验修订目标、版本、来源、间接依赖、人工纠正保护和升格授权 |
| 同一事务 | `knowledge_items`、`knowledge_sources`、`image_evidence` | 按需替换事实与来源，更新图片，标记失效线索，尝试同步 FTS。失败回滚数据库写入，派生索引可补建 |
| 事实提交后 | [渲染逻辑](../lindy_assistant/knowledge.py#L1274)、[可选线索写入](../lindy_assistant/__main__.py#L2690) | 锁内再读权限与事实，重绘涉及的主题。传入线索会另走 `set_knowledge_cues`。若 `fact_saved=true`，仅补线索 |

磁盘和 SQLite 之间没有文件系统事务。直接从 Python 调内部函数也不会自动获得 CLI 里的全部磁盘校验。测试业务函数之外，还要用真实启动器验证文件在扫描后发生变化的情况。

### 5.2 来源与去重

- **主来源与佐证。** 恰好一个 `primary`。手工佐证只用 `supporting`、`condition`、`exception`、`case`。同一页可用不同块。相同位置不能有冲突的角色或指纹。`embedded`、`referenced` 由代码按实际展开依赖补充。
- **主文候选。** `--primary-only` 要求 `read --no-expand` 得到的 `primary_fingerprint`，仍检查依赖。只有 `--kind candidate --primary-only --independent-primary-evidence` 对独立、充分的主文证据开放有限例外，记录 `independent_primary_partial_page` 及未核实说明。不得借此引用受限内容、塞入展开标记或把不完整资料升为正式知识。
- **图片。** [`images.py`](../lindy_assistant/images.py) 核对授权页确实引用该图片，拒绝越界、链接和路径歧义。以流式 SHA-256 核对字节，`scan` 默认先看文件统计量，`--recheck-images` 可复核同大小同时间的替换。视觉判断必须另有具备视觉能力的宿主完成。
- **对话。** `--dialogue-source` 使用保留来源 `__dialogue__`，不绑定虚构笔记块或图片。`--dialogue-basis` 标明用户陈述、用户认可、AI 推断或共同结论。CLI 检查疑似凭据。`ai_inference` 默认进候选，`user_principle` 及候选升格须明确批准。
- **新建去重。** 先匹配图谱、主题、标题、正文、种类、状态、条件、例外、主来源页和指纹，再比较规范化的证据与图片签名。相同则返回已有 ID，证据不同提示 `evidence_conflict_use_revise_id`。命中已撤回记录的保护条件时拒绝自动重建。

### 5.3 并发修订与纠正

先经 `recall --id` 取完整的 36 字符 `knowledge_id` 与最新 `revision`。候选还需显式纳入候选分区。更新原知识或原纠正要带 `--revise-id <FULL_ID> --expected-rev <N>`。两人同时读到版本 3，第一人提交后版本变为 4，第二人再交版本 3 会得 `revision_conflict`。重新取回并比较差异，再决定是否修订，切勿只把预期版本加一后重放。

| 省略或显式提供 | 当前行为 |
|---|---|
| 条件、例外、佐证、图片列表 | 修订省略时保留适用旧值并检查。显式传空表示清除，例如 `--evidence-json "[]"`。已有佐证而更换主来源位置时需显式重申 |
| `--supersedes-id` | [`correct`](../lindy_assistant/knowledge.py#L2095) 修订时省略会保留旧指针。[`ingest` 的参数](../lindy_assistant/__main__.py#L677) 缺省为空串，写入该字段与实际改变旧条目状态是两件事 |
| 线索更新 | [`cue-set`](../lindy_assistant/cues.py#L133) 单独维护 `cue_rev`。已有版本大于零时必须带 `--expected-cue-rev`，清空后也要按最新版本继续 |
| 检查点更新 | [`task-save`](../lindy_assistant/checkpoints.py#L46) 用自己的 `revision`。已有任务需要 `--expected-rev`，不可套用知识版本 |

新建**无条件**有效纠正，未指定目标时会替代同图谱、同主题、同标题、同主来源页的有效非纠正项。显式指定目标只处理同图谱中符合条件的 `active` / `candidate` 非纠正项。`--conditional` 不做这次批量替代。仅修订纠正文案也不会重新扫过其他条目。普通 `ingest` 不能覆盖匹配的有效人工纠正。

<a id="state"></a>
## 06 哪些变化会影响可见性

`kind` 表示记录性质，`knowledge_items.status` 表示知识状态，`catalog_state.status` 表示页面状态，`completeness` 描述阅读完整度。一次 `read` 报 `complete` 不能证明有一条 `active` 知识。

| 事件 | 知识状态或可见性 | 后续动作 |
|---|---|---|
| 保存候选或未认可 AI 推断 | `candidate`，与正式条目分区 | 核实后走有授权的修订。旧版未带批准标记的有效 AI 推断读取时也按候选处理 |
| 记录有效经验或人工纠正 | `active`，仍需通过当前可见性检查 | 正式、纠正、候选分别标识，查询时核对条件与例外 |
| 普通知识所需主文变动、图片变更或缺失 | 可转 `stale`。读取失败还会由来源状态阻止使用 | 重新核验。临时丢失后精确恢复与编辑后又改回是不同事件 |
| 只变了被展开的材料 | 依赖复合指纹的条目需复核。仅主文条目在显式证据指纹仍一致且权限有效时可保留 | 查 [`_source_row_fresh_for_item`](../lindy_assistant/knowledge.py#L2490)，不要给旧的 `full` 记录猜测主文范围 |
| 必要来源撤权 | [`sync_rules_revocation`](../lindy_assistant/knowledge.py#L1414) 逐项隔离至 `isolated`，同步 FTS、重绘相关主题 | 放宽授权本身不会恢复。重名冲突解除后，扫描对经全部来源复核的人工纠正有单独的恢复分支 |
| 旧结论被有效纠正替代 | `superseded` | 不再作为当前有效结论。普通陈旧传播不得覆盖这个状态 |
| 用户明确撤回 | [`retract_knowledge_item`](../lindy_assistant/knowledge.py#L2398) 校验完整 ID 与版本，写 `withdrawn` 并提升版本 | 保留审计行，从召回和视图隐藏。撤回不是物理删除，扫描、放宽权限或普通修订都不能复活 |

[扫描恢复逻辑](../lindy_assistant/__main__.py#L1694) 对可恢复的 `stale` 项同时复核所有文字来源与图片。只恢复一张图、另一个证据仍失效时，整条不能恢复。人工纠正可以在仍有授权的来源暂时陈旧或读失败时保留，撤权仍要隔离。

<a id="handoff"></a>
## 07 跨会话接续与换机

1. [检查点](../lindy_assistant/checkpoints.py#L131) 保存目标、已完成页、待办页、知识引用与下一步。`completed` / `pending` 只放真实的授权页名，问题写进 `open_questions`。读取时重新过滤页、知识 ID 和自由文本。遇到 `restricted_free_text` 应按当前权限重新查证。
2. [`resume --with-handoff`](../lindy_assistant/__main__.py#L3266) 优先选 `active`、`in_progress`、`pending` 中更新时间最新的任务，没有才在其他任务里选最近一条。传入查询还附 `key_items`，内部取 `limit=6`、`max_chars=2400`。`state_token` 是可见状态变化提示，不能代替乐观锁。
3. [`backup-export`](../lindy_assistant/backup.py#L128) 在 SQLite 快照前后读取实例、图谱、规则、检查点 JSON，两次不一致就重试，最多 3 次。清单含文件大小、SHA-256、规则摘要和版本。默认省略完整配置、模型、缓存、日志、原笔记和派生 Markdown。备份仍含私密知识，应保存在仓库外。
4. [`backup-verify`](../lindy_assistant/backup.py#L293) 核对格式、版本、路径和文件摘要。[`backup-restore`](../lindy_assistant/backup.py#L370) 仅恢复到新建或空目录，图谱置 `binding_verified=false`，按规则重绘主题。`restore_partial_rebuild_failed` 表示要分别检查已恢复的数据与视图，不能当作全部回滚。
5. 取得授权后才用 [`graph-relocate`](../lindy_assistant/graphs.py#L350) 核对迁移身份。先看[签名和内容判据](ALGORITHMS.zh-CN.md#identity)，再验收图谱、候选、纠正、检查点和附件。遇到 `confirmation_required` 应停下核实，不能自动强制合并。

[回到交接目录](DEVELOPER-HANDOFF.zh-CN.md) · [算法与算例](ALGORITHMS.zh-CN.md) · [故障定位](TESTING.zh-CN.md#triage)
