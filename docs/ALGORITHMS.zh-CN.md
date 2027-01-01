[English](ALGORITHMS.md) · [简体中文](ALGORITHMS.zh-CN.md)

# 核心算法与算例

[开发交接首页](DEVELOPER-HANDOFF.zh-CN.md) · [权限](#scope) · [定位与展开](#expand) · [增量失效](#incremental) · [批量阅读](#prep) · [关系](#relations) · [检索](#search) · [打分](#score) · [混合排序](#hybrid) · [预算](#budget) · [身份](#identity) · [运行算例](#exercise)

这是 `v0.7.1` 的代码导读。常量、阈值和排序顺序按本版实现说明，算例使用虚构输入。复杂度描述用于定位成本，没有把它换算成本机延迟或模型费用。

<a id="scope"></a>
## 01 权限判定分两步

[`classify_page`](../lindy_assistant/scope.py#L59) 判断一份规则中的逻辑页名。先查 `exclude_pages` 的相等或子串匹配，再查 `exclude_prefixes` 的前缀，接着依次匹配显式 `catalog_only`、`core`、`progressive`、`reference`，其余默认 `catalog_only`。不要在单份规则中把同一页重复列入不同授权档。

| 结果 | 可列入目录 | 可供 AI 阅读正文 | 可作为提炼来源 |
|---|:---:|:---:|:---:|
| `core`、`progressive` | 是 | 是 | 是 |
| `reference` | 是 | 是 | 否 |
| `catalog_only` | 是 | 否 | 否 |
| `exclude` | 否 | 否 | 否 |

[`merge_rules`](../lindy_assistant/scope.py#L91) 处理持久化规则与本次规则的组合。限制名单合并，并从可提炼名单剔除受限项。若本次明确给了 `core_pages` 或 `progressive_pages`，可提炼集合做交集，只有两边均为 `core` 的页保留 `core`。若只给限制，就保留其余原有授权。

例子中，持久化 `core_pages` 为 A、B，`progressive_pages` 为 C。以下三次调用相互独立。

| 本次规则 | A | B | C | 原因 |
|---|---|---|---|---|
| `{"reference_pages":["A"]}` | `reference` | `core` | `progressive` | 仅收窄 A |
| `{"core_pages":["A","C"]}` | `core` | `catalog_only` | `progressive` | B 落出交集，C 不能提级 |
| `{"core_pages":[]}` | `catalog_only` | `catalog_only` | `catalog_only` | 显式空集合和省略字段不同 |

`ScopeRules.from_dict` 的 `_has_explicit_allow` 保留了最后一种差别。权限判断必须覆盖直接读取、间接展开、别名、统计、缓存和派生视图。`exclude` 永远优先。文件被发现、获准在本地建索引、允许送给 AI、允许写知识是四个分别判断的问题。

<a id="expand"></a>
## 02 从文件定位到引用展开

**目录准入。** [`classify_dir_admission`](../lindy_assistant/admission.py#L224) 在进入子目录前排除链接、不可覆盖的系统目录、适用的内部目录和用户排除项。`keep_dirs` 按相对路径精确匹配，不能越过前述限制。疑似备份、嵌套库或 AI 导出可标记待查。文件另查后缀、隐藏项、云占位、链接和重复硬链接等。二进制伪装的 Markdown 在读取阶段另有检查。

**定位。** [`build_page_index`](../lindy_assistant/locator.py#L92) 递归遍历 `pages/`、`journals/` 和配置的附加目录。普通页面逻辑键取文件名去扩展名，日记加 `journals/` 前缀。`pages/春/记录.md` 和 `pages/秋/记录.md` 因而冲突。精确命中先查字典，未命中时 [`PageIndex.resolve`](../lindy_assistant/locator.py#L65) 做 NFC 回退，遇到多个候选返回 `ambiguous`。目录缓存 v2 要匹配图谱、根路径、准入摘要和目录修改时间。它只能加速定位，不能证明文件正文未变。

**展开。** [`expand_text`](../lindy_assistant/parser.py#L217) 递归处理页面嵌入、块嵌入和普通块引用。当前路径的 `seen` 防环，各分支共用展开次数预算。默认最大深度 4、次数 64、每次展开的文本截断阈值 8,000 字符。[`_load_missing_targets`](../lindy_assistant/__main__.py#L160) 默认最多另载 128 页，这和展开次数是两个限制。

| 输入类型 | 展开给调用方的内容 | 复合指纹对应材料 |
|---|---|---|
| 普通 `[[页面]]` | 保留链接 | 链接文本已在主文中，未引入目标页正文 |
| 块引用 `((<BLOCK_ID>))` | 目标块文本，可递归 | 块所在页、父链、块文本 |
| 块嵌入 | 目标块及其子树，可递归 | 再加入子树 |
| 页面嵌入 | 目标页内容，可递归 | 目标页全篇文本 |

有截断警告优先报 `truncated`。未解析、受限、超深、超次数、环或冲突等可报 `partial`。没有相应警告才是 `complete`。`--no-expand` 的 `primary_only` 与 `--outline` 的 `outline_only` 是不同读取方式。

<a id="incremental"></a>
## 03 指纹、增量扫描与反向失效

[`compute_page_fingerprint`](../lindy_assistant/fingerprint.py#L10) 从主文开始累积 SHA-256。相同块 ID 去重，嵌入覆盖普通引用，按块 ID 排序后加入上表中的材料。页面嵌入去重后按页名排序，缺少目标时用缺失标记。结果取前 16 个十六进制字符。`primary_fingerprint` 只取换行归一化的主文 UTF-8 摘要前 16 位。无内容依赖时二者可能相等，不代表可以任意交换。

[扫描分支](../lindy_assistant/__main__.py#L1490) 先比较权限、`mtime_ns` 和 `size_bytes`。元数据相同且原状态允许时跳过。`--force-recheck` 让正文重新核对，图片复核另用 `--recheck-images`。这个快速判断对同大小、同时间戳的替换有局限。

```text
A 使用 B 的一个块，B 嵌入 C
正向校验     A → B → C      写入前检查正文来源
反向传播     C → B → A      C 主文修改后找受影响的使用方
普通双链     D → [[C]]      D 没有使用 C 的正文，仅保留导航
```

[正向与反向遍历](../lindy_assistant/store.py#L431) 都维护已访问集合。正向合并同页最强依赖角色，反向找出传递使用方并排除根页自己。按邻接表看，遍历成本取决于可达顶点和边。当前实现每处理一页会查询 SQLite，实际耗时还受索引与 SQL 次数影响。

| [比较结果](../lindy_assistant/__main__.py#L1568) | 扫描处理 |
|---|---|
| 先前仅编目，现在获得正文授权 | 记入 `newly_authorized_pages`，不当作改动旧主文 |
| 已有页主文指纹变化，或进入变更分支且旧主文指纹不可用 | 归入 `primary_changed`，按反向依赖传播 |
| 主文相同，只有复合指纹变化或原值为空 | 归入 `expanded_only_changed`，按条目的证据范围复核，避免下一轮再次级联 |
| 磁盘暂时缺页 | 走单独的缺失和反向暂停逻辑。被跟踪的正文页总数至少 5 且缺失比例至少 50% 时持续报告 `mass_missing_detected`，`scan` 返回 3 |

例如 C 的正文变化使 B、A 的复合指纹待复核。若 A 的某条知识只依赖 A 的独立主文，显式来源的主文指纹仍全部吻合，且权限、图片均有效，可以继续使用。依赖 C 内容的完整证据条目则需重验。撤权走[隔离路径](DATA-FLOW.zh-CN.md#state)，不套用指纹相同的例外。

<a id="prep"></a>
## 04 批量阅读怎样减少重复材料

[`prepare_research_batch`](../lindy_assistant/prep.py#L595) 先解析可用的唯一别名并按规范页去重，再按需做一跳发现、读取已有知识摘要和图片状态。`overview` 提取大纲，`focused` 用长度至少为 2 的查询词在标题路径和块正文中做不区分大小写的包含匹配，`deep` 返回正文，`incremental` 用覆盖历史判定差异。

1. [切块](../lindy_assistant/prep.py#L76) 保护围栏、表格、标题和带缩进子项的列表。锚点优先用显式块 ID，否则用“标题路径摘要 + 同标题下序号”。缓存保存块摘要、锚点和覆盖状态，无原文副本。
2. 主文指纹相同、上次读取完整、当前所需的引用已覆盖、未换新目标时，可以 `unchanged_skip`。若尚无提炼知识会提示 `skip_warning`。新目标摘要变更会触发 `goal_changed_reread`。
3. [差异算法](../lindy_assistant/prep.py#L467) 初次无块历史返回 `first_read`。任一侧少于 3 块、匹配锚点数不到旧锚点数一半，或变化块数超过当前块数 40%，回退全文。删除数单独计算。完整匹配可跳过，其余返回新增或修改块及标题上下文。5 块中改 2 块刚好 40%，改 3 块就回退。
4. 变化片段内的否定或纠正、条件或例外、数字单位或日期会触发复核提示。图片字节未变也要留意图文对应关系变化。[分页函数](../lindy_assistant/prep.py#L220) 尽量在安全边界切，超大单块找不到边界时按换行或字符推进并标记块中切分。续读应传回 `next_cursor`，不能按返回字符串长度猜位置。
5. `--expand` 将同一 UUID 的共享块放入 `shared_blocks` 并保留使用上下文。要检查未展开引用和预算截断。`evidence_pack` 仅汇总本次返回页涉及的纠正、现有条目和待复查项，普通现有条目摘要最多 20 条。

<a id="relations"></a>
## 05 相关页、别名与独立关系库

[`discover_candidates`](../lindy_assistant/discovery.py#L27) 从所有获准起点汇总普通页链、页嵌入、块引用、块嵌入及反向依赖。先按命中的不同起点数降序，再按不同链接类型数降序，最后按页名升序，排完才截取 `max_candidates`。同一页反复出现同一种链接不会刷高前两项。

[`build_or_update_relation_index`](../lindy_assistant/relation_index.py#L811) 走多格式 Markdown 解析路径。`catalog` 只编目，`metadata` 取头部元数据，`structure` 解析结构。额外本地索引许可只作用于符合条件的默认未列明页，显式仅编目页不能因此升级。能否展示发现级元数据另查 `expose_indexed_metadata`。没有正文权限时不得返回片段，任何索引授权都不能覆盖 `exclude`。

- **增量维护。** 比较缓存的文件状态、索引级别、权限和策略摘要。无变化时可只更新时间，跳过全局关系重算。变化文件默认每 500 个一批提交，必要时重建别名组与引用解析。自动刷新默认冷却 10 秒，重新加载持久化策略。只读、未建索引、锁忙等情况有独立跳过原因。
- **实时解析。** [`resolve_target_in_index`](../lindy_assistant/relation_index.py#L1449) 先找路径、页名等直接命中及别名声明，再在当前可展示的页面和别名之间做带去重的广度优先遍历。权限变化后不能借隐藏中间页连通两个组。直接页和别名共存、空壳页、多个别名归属分别报告，`index-prefer` 只是偏好标记。
- **三种“别名”。** 笔记别名定位页面。`query_aliases` 在全局或指定主题中给一次查询做单跳改写。`knowledge_cues.alias` 给某条知识增加检索入口。修改其中一个不会自动同步另外两个。

<a id="search"></a>
## 06 召回分流与 FTS5

[`recall`](../lindy_assistant/__main__.py#L3425) 先校验组合参数、环境和图谱。`--catalog` 单独走 [SQL 目录聚合](../lindy_assistant/knowledge.py#L4083)，不取正文，默认让候选参与感知。普通查询、卡片和精简结果默认只看正式分区。`--topic` 是精确过滤条件。

```mermaid
flowchart TD
    Input["recall"] --> L0["--catalog · 聚合主题和计数"]
    Input --> Collect["_collect_allowed_knowledge"]
    Collect --> ID["指定 ID · 主键或前缀区间"]
    Collect --> FTS["有检索词 · FTS5 / BM25"]
    Collect --> Browse["无检索词 · 分类浏览"]
    Collect --> Scan["FTS 不可用 · 批量扫描事实表"]
    ID --> Filter["状态、所有来源、图片和当前权限"]
    FTS --> Filter
    Browse --> Filter
    Scan --> Filter
    Filter --> Rank["分区、字段打分、排序"]
    Rank --> Payload["完整、精简或卡片"]
    Payload --> Fusion["有查询的非 ID 卡片可选语义融合"]
```

[`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871) 按批次预取来源、图片、线索和页面状态。仅有 FTS 命中还不足以返回。任何必要来源不合规就排除整条，随后应用排除 ID、正式或候选分区、内容层和匹配条件。无查询浏览优先取纠正、用户原则，再取其余。层标签先看显式 `layer:` 注释，再看类型、主题与标题提示，允许未分类。

### 6.1 分词与候选生成

[`tokenize_for_fts`](../lindy_assistant/search_index.py#L93) 保留一字、二字中文段，长段生成相邻重叠二元组。“盆土排水”生成“盆土、土排、排水”，精确中文长词按相邻短语匹配。含符号的英文词转为 `x_` 加小写 UTF-8 十六进制，例如 `C++` 得到 `x_632b2b`，索引还能额外保存合格的字母数字子词。查询项加引号，防止普通单词被解释成 FTS 操作符。

[构造匹配式](../lindy_assistant/search_index.py#L184) 时同一概念内的别名用 OR 组合。检索按以下顺序执行。

1. 若有多组，优先查组间 AND。另有匹配有效人工纠正的预取分支。
2. 池未满时继续查 OR，按知识 ID 去重。BM25 每批取 250 行，过滤后再判断是否达到目标池。不能在鉴权之前截掉最前面一批以外的结果。
3. 仅当前两阶段没有可用结果时进入 Stage C。4–6 字中文可取不重叠二元组做 AND。7 字及以上按虚词切段后取重叠二元组。保留否定、顺序、比较等逻辑信号，但“不能”“之前”等修饰词单独命中不足以触发宽松回退。另有长问句低分单词命中抑制。

[`ensure_fts_synced`](../lindy_assistant/search_index.py#L729) 检查表、触发器、构建标记、索引版本和 `fts_dirty`。无脏项直接返回。最多 500 个脏 ID 逐条同步，更多则重建。缺表、缺触发器或版本不符也触发修复。已有外层事务时用 `SAVEPOINT`，无法同步时允许降级到批量事实扫描。主查询经 `fts_rowid_map` 连接知识 ID，避免依赖业务表的隐式行号。

**检查两条行号映射路径。** [分批检索](../lindy_assistant/search_index.py#L879)从 FTS 行号查稳定映射，再用 `knowledge_id` 关联事实。[人工纠正预取](../lindy_assistant/knowledge.py#L3313)在本版仍按 `k.rowid = f.rowid` 连接。维护时应分别检查这两条路径，尤其是重建或重排行号后、普通结果很多时。现有[行号回归](../tests/test_backup_and_fts_identity.py)验证了映射重建与查询。本项记录的是实现差异，未据此判定出现了错误召回。

<a id="score"></a>
## 07 BM25 之后怎样重新打分

BM25 决定候选流的顺序。Python 对通过授权和筛选的结果重新算分，两个分数不能直接相加。对照 [FTS 列权重](../lindy_assistant/search_index.py#L27) 与 [`_score_single_query_fields`](../lindy_assistant/knowledge.py#L726)。

| 字段 | BM25 权重 | Python 每个匹配词的系数，乘以 `w` | 整句额外加分 |
|---|---:|---:|---:|
| 标题 | 8 | 5 | 6 |
| 主题 | 3 | 2.5 | 0 |
| 条件 / 例外，各一列 | 3.5 / 3.5 | 各 2.5 | 任一命中合计 2 |
| 正文 | 2 | `1.5 + 0.4 × min(次数 − 1, 2)` | 3 |
| 来源页 | 1.5 | 1 | 0 |
| 别名线索 | 4 | 2.5 | 3.5 |
| 现象线索 | 1.8 | 1.2 | 1.8 |
| 易混线索 `confusable` | 不入列 | 0 | 0 |

- [词权重](../lindy_assistant/knowledge.py#L600) 依次为原词 1、查询别名 0.7、长中文词拆出的二元组 0.35、二元组的别名 0.25。命中同组多个同义词只算一组覆盖。无词命中时单靠整句分不能入选。
- 若覆盖 `g` 个不同概念组，其中 `p` 组至少命中一个权重不低于 0.7 的词，额外得 `2 × max(g − 1, 0) + 1.5 × p`。多种问法分别打分，`m` 种命中时取最高分加 `min(1.5, 0.5 × (m − 1))`，避免改写次数放大得分。
- [最终调整](../lindy_assistant/knowledge.py#L864) 优先用显式偏好层，匹配加 4。否则命中推断案例意图加 4、地图意图加 3。没有目标层时 `judgment` 加 0.5、`map` 加 0.25。人工纠正再加 1。查询按分数降序，再按种类优先级、层级、标题和 ID 破同分。
- **手算。** 查询“排水”，某条 `experience` 的标题是“检查排水”，层为 `judgment`，其余字段均不命中。整句 6 + 标题词 5 + 主概念组 1.5 + 默认层 0.5 = **13.0**。末尾的[算例](#exercise)直接调用该函数校验。

线索会按类别清理空白、边缘标点和重复项。每类至多 12 条，长度 2–120，另有泛词与疑似凭据过滤。[`compute_fact_hash`](../lindy_assistant/cues.py#L52) 对标题、正文、条件 JSON 和例外 JSON 以换行拼接取摘要。实质内容变化后旧线索标为 `stale`，时间戳变化本身不会导致失效。

<a id="hybrid"></a>
## 08 可选语义检索与 RRF

[CLI 混合分支](../lindy_assistant/__main__.py#L3599) 只在 `--cards` 有查询、无指定 ID、语义未关闭且运行条件允许时执行。先有关键词结果，再尝试语义增强。未安装时不自动下载。没有真实模型时仍可运行末尾的融合算例。

1. [分块](../lindy_assistant/semantic.py#L785) 把标题、正文、条件和例外合计不超过 280 字符的记录存为一个 `full` 块。较长记录将正文按最多 320 字符切分，默认步长 272，重叠 48，条件与例外另组成 `cond_exc`，各块带标题。
2. [同步](../lindy_assistant/semantic.py#L986) 比对实例、图谱、模型及修订、分块版本和维度，按事实摘要增量编码。查询前最多处理 16 条知识，积压看 `semantic_sync.partial` 与 `remaining_items`。已同步只意味着无需再编码正文，真实语义查询仍需对查询编码。
3. [检索](../lindy_assistant/semantic.py#L1140) 先求允许参与的 ID，按每批 400 个 ID 读向量，跳过摘要不符的旧向量。归一化向量点积给出相似度，每条取各分块的最大值，多问法再取最大值。BGE-M3 默认阈值 0.50，E5 为 0.86。CLI 单次候选上限为 `max(30, 4 × limit)`。点积工作量与允许的分块数乘以向量维度成正比。
4. [相对裁剪](../lindy_assistant/semantic.py#L1206) 仅当最高分达到 0.65 才启动，保留阈值是 `max(模型阈值, 最高分 − 0.12)`。兼有关键词命中的条目受保护。例如 BGE-M3 最高分 0.80 时，纯语义的 0.66 会被裁掉，兼有关键词命中的 0.52 可保留。
5. [倒数排名融合](../lindy_assistant/semantic.py#L1229) 每路从 1 开始，同一路同 ID 只贡献一次，缺席贡献 0。默认 `RRF(d) = Σ 1 / (60 + rank(d))`。同分优先关键词名次，再按 ID。重新取回可见卡片，分正式和候选两区，各按融合顺序排列，再执行数量与字符限制。

独立算例中，关键词序列为 A、B，语义序列为 B、C。B 得 `1/62 + 1/61 ≈ 0.03252`，A 得 `1/61 ≈ 0.01639`，C 得 `1/62 ≈ 0.01613`，最终是 **B、A、C**。名次高仅表示值得核查，仍要逐条比对否定、条件、例外和纠正。

<a id="budget"></a>
## 09 短 ID、字符预算与结果解释

[`_compute_short_id_map`](../lindy_assistant/knowledge.py#L253) 对去重 ID 排序。共同前缀最长的冲突对象必在相邻项中找到，最短长度取 `max(8, 与前项的公共前缀长 + 1, 与后项的公共前缀长 + 1)`，上限为全长。固定长度 ID 的排序成本为 `O(n log n)`。返回子集只展开相关前缀桶，冲突检查要考虑授权范围。短 ID 用于查找，歧义时报 `ambiguous_id`，写操作取回完整 ID。

[卡片与精简召回](../lindy_assistant/knowledge.py#L3766) 在混合分区且未指定 ID 时，正式和候选分别取目标池 `max(200, 10 × limit)`。这是过滤后按批次检查的目标量。若 `matched_count_is_lower_bound` 为真，命中数仅是下界。

[选择器](../lindy_assistant/knowledge.py#L383) 按排名依次试装完整条目，过大则跳过并继续尝试。允许多样性回填、未指定层、至少选中 4 条非纠正记录且有遗漏时，尝试从后半段一换一补足案例，浏览时还会照顾地图。保留首位和人工纠正，候选不能挤掉正式记录。检索时补入项分数通常至少要达到被换项的一半，替换后还要重新测量并恢复原排名。

| 入口 | 默认字符预算 | 要读懂的字段 |
|---|---:|---|
| `--catalog` | 1,200 | 预算考虑目录 JSON。`payload_chars` 与完整 `returned_chars` 分列，连空结构都放不下时报告 `min_budget_for_empty` |
| `--cards` | 2,000 | `serialize_card_response` 在补齐提示后计算整份紧凑 JSON，必要时移除整张卡片。只有 `budget_too_small` 的明确诊断可超过预算 |
| `--compact` / 普通召回 | 8,000 | 按各自表达计量，精简结果复用来源和备注字典。显式 ID 可在 CLI 再附加 `rel`，不要假定不同模式的长度字段口径一致 |
| `resume` | 日常 1,800 / 深入 5,000 | 分两轮裁剪概览。先保留各区最低项数，再视需要继续删减。接续外层另含环境和任务 |

检查 `omission_reason`、`omitted_by_layer`、`omitted_critical` 和 `suggest_expand`，把无匹配、数量限制和字符不足分开。字符数不能直接换算为模型计费 Token。[P1-D 的实测差异](TESTING.zh-CN.md#p1d)展示了混淆载荷和响应长度的后果。

<a id="identity"></a>
## 10 怎样识别同一个图谱和同一份可见状态

**图谱迁移。** [结构签名](../lindy_assistant/graphs.py#L29) 对逻辑页键排序，计算目录摘要，并对各键取 SHA-256 前 12 个十六进制字符，排序保留最小的 128 个。目录摘要相同直接记 1，v2 样本用 `|A∩B| / |A∪B|`。旧 v1 有候选全集时，用旧样本命中比例乘以较小页数与较大页数之比。

[`relocate_graph`](../lindy_assistant/graphs.py#L350) 有旧签名且结构得分低于 0.6 时拒绝。已有页面主文样本最多 30 页，有样本且匹配率低于 0.5 时也拒绝。块 UUID 命中是辅助诊断，没有单独硬阈值。原路径仍存在且不同，或没有内容样本时，要求人工确认。结构相似不能独立证明身份。

**会话变化。** [`compute_visible_state_token`](../lindy_assistant/resume.py#L109) 排序当前可见知识的 ID、版本、状态、类型、主题、更新时间、陈旧标记和图片元数据，以及检查点的 ID、版本、状态与隐藏标志。加入图谱 ID 和规则摘要，紧凑 JSON 取 SHA-256 前 16 位。原地修订即使条目总数相同也会改变指纹。只改检索线索不在这组直接输入中。

<a id="exercise"></a>
## 11 可独立运行的算例

在仓库根目录启动 Python 3.10+，粘贴以下代码。它直接调用纯计算函数，无须数据库、真实图谱或模型。预期只打印 `OK`。带下划线的符号是当前实现细节，升级时和测试一起核对。

```python
from lindy_assistant.knowledge import _extract_query_spec, _score_item_fields_ex
from lindy_assistant.prep import _compute_incremental_blocks
from lindy_assistant.scope import ScopeRules, classify_page, merge_rules
from lindy_assistant.search_index import tokenize_for_fts
from lindy_assistant.semantic import prune_semantic_tail, rrf_fuse

base = ScopeRules.from_dict({"core_pages": ["A", "B"]})
narrow = ScopeRules.from_dict({"reference_pages": ["A"]})
rules = merge_rules(base, narrow)
assert [classify_page(p, rules) for p in ("A", "B")] == ["reference", "core"]
empty = ScopeRules.from_dict({"core_pages": []})
assert classify_page("B", merge_rules(base, empty)) == "catalog_only"

raw = "- A\n- B\n- C\n- D\n- E\n"
cache = {"block_hashes": _compute_incremental_blocks(raw, None)[3]}
two_edits = raw.replace("A", "a").replace("B", "b")
assert _compute_incremental_blocks(two_edits, cache)[0] == "focused_blocks"
assert _compute_incremental_blocks(two_edits.replace("C", "c"), cache)[0] == "full_fallback"

assert tokenize_for_fts("盆土排水 C++") == ["盆土", "土排", "排水", "x_632b2b"]
phrases, terms = _extract_query_spec(["排水"])
score = _score_item_fields_ex(
    phrases, terms, topic="", title="检查排水", content="", conditions=[],
    exceptions=[], source_page="", all_source_names="", kind="experience",
    layer="judgment", prefer_layer=None, intent_layer="",
)
assert score == (13.0, 1, "direct")
hits = [("B", 0.80), ("C", 0.66), ("A", 0.52)]
kept = prune_semantic_tail(hits, {"A", "B"})
assert [item for item, _ in kept] == ["B", "A"]
assert [row[0] for row in rrf_fuse(["A", "B"], ["B", "C"])] == ["B", "A", "C"]
print("OK")
```

[开发交接目录](DEVELOPER-HANDOFF.zh-CN.md) · [数据流程](DATA-FLOW.zh-CN.md) · [回归测试](TESTING.zh-CN.md)
