[English](ILLUSTRATED-MANUAL.md) · [简体中文](ILLUSTRATED-MANUAL.zh-CN.md)

# 林迪助手图解使用手册

**Lindy Assistant v0.7.1** · 简体中文 · 适用于 macOS、Linux 终端和 Windows PowerShell

本手册用仓库自带的虚构园艺笔记做练习。最终你会在新窗口找回一条带例外的候选知识、接上一项任务，并验证一份备份。想先了解设计与边界，请读[项目说明书](PROJECT-GUIDE.zh-CN.md)。

- **第一次使用**　[01 跑演示](#01-第一次运行先看三个结果) · [02 接入 AI](#02-让-ai-调用本地程序)
- **跟着做**　[03 建练习库](#03-在仓库外建立练习库) · [04 设权限](#04-保存权限再预览和扫描) · [05 读原文](#05-从原文取得正确的指纹) · [06 存候选](#06-保存并读回第一条候选) · [07 查卡片](#07-为什么默认查询没有结果) · [08 换窗口](#08-保存进度换窗口继续) · [09 查第二篇](#09-比较两篇笔记再下结论)
- **日常维护**　[10 导出](#10-导出并校验练习库) · [11 恢复](#11-恢复到空目录并重新绑定) · [12 修订](#12-修改一条已经保存的判断) · [13 纠正与撤回](#13-人工纠正和撤回分别怎么做) · [14 接入自己的笔记](#14-把练习方法用到自己的笔记)
- **随用随查**　[15 带图笔记](#15-用试用库接入一篇带图笔记) · [16 对话示例](#16-可以直接交给-ai-的任务说明) · [17 故障排查](#17-按现象排查问题)

## 01 第一次运行，先看三个结果

准备完整的项目文件夹。可以从[项目仓库](https://github.com/EllisMorrow/LindyAssistant)下载 ZIP 后解压，也可以在装有 Git 的终端执行下面两行。已经拿到项目的读者直接进入含 `scripts/` 的根目录。

```sh
git clone https://github.com/EllisMorrow/LindyAssistant.git
cd LindyAssistant
```

### 先确认 Python，再运行中文演示

以下命令统一写作 `python`。macOS 或 Linux 通常用 `python3`，Windows PowerShell 也可用 `py -3`。**把后面所有命令开头换成同一个已验证的解释器**。若版本低于 3.10，先选用较新的解释器，或从 [Python 官网](https://www.python.org/downloads/)安装。

```sh
python --version
python scripts/setup_check.py
python scripts/demo.py --lang zh-CN
```

![中文演示的三个验收字段。通过九步、召回一条候选，并成功清理临时目录](assets/handbook/demo.svg)

*图 1　中文演示的实测字段节选。加上 `--json` 可查看机器可读的结果。*

`setup_check.py` 顶层 `ok` 为真，表示 Python 版本和必要入口符合检查要求。只用命令行时，无需预先联接 AI 客户端、安装第三方包或下载模型。

> **为什么演示结束后查不到记录？**　内置演示会自动删除临时目录。[第 03 节](#03-在仓库外建立练习库)将另建一个可保留的练习库。只想用终端操作，可跳过[第 02 节](#02-让-ai-调用本地程序)。

## 02 让 AI 调用本地程序

先确认当前会话能在本机运行 Python。只有聊天能力的窗口可以帮你拟命令，无法直接验证本机的保存结果。支持本地命令但没有原生 Skill 的客户端，可以直接调用仓库内的 `LindyAssistant/run_lindy.py`。

### 第一步，预览将要建立的联接

以下以 Codex 为例。其他客户端将 `codex` 换成 `antigravity`、`gemini` 或 `claude`。`--dry-run` 只预览，不创建联接。

```sh
python scripts/install.py --client codex --dry-run --lang zh-CN
```

出现 `would_link` 后核对目标是否正确。`already_linked` 表示联接已经指向当前仓库。若显示 `refuse_existing_path`，先检查已有目录的用途，保留原目录，避免覆盖。

### 第二步，确认目标后安装并验证

这一步会在客户端的 Skill 目录创建联接。Windows 使用目录联接，macOS 和 Linux 使用符号链接。源目录是完整仓库里的 `LindyAssistant/`。

```sh
python scripts/install.py --client codex --lang zh-CN
python scripts/setup_check.py
```

检查 `client_links.codex.points_to_repo` 是否为 `true`。安装其他客户端时，检查对应名称下的同一字段。然后重开会话，发出下面的请求。

> **发给 AI**　请在林迪助手项目根目录运行中文内置演示。只使用自带的虚构数据，报告通过步数、召回的候选数量和清理结果。不要连接我的笔记或下载模型。

### 怎样判断接入成功

应能看到本次实际执行的命令与三项结果。若对方只能解释步骤，先照[第 01 节](#01-第一次运行先看三个结果)在终端验证。要解除刚才建立的联接，先用 `--uninstall --dry-run` 核对目标，详见[安装与卸载](INSTALLATION.zh-CN.md)。

## 03 在仓库外建立练习库

从这里开始，每条命令都在项目根目录执行。使用 macOS 或 Linux 的 Bash、Zsh，或 Windows PowerShell。它们都能展开 `$HOME`。Windows 的传统 CMD 不能直接套用这里的变量写法。

![练习文件分布。仓库内的示例原件只读，用户主目录下分开保存练习库、归档与恢复副本](assets/handbook/folders.svg)

*图 2　`LindyLab-01` 是本手册选定的练习目录。后面的归档与恢复演练也使用它。*

### 确认这里没有旧数据

先在文件管理器中确认 `$HOME/LindyLab-01` 尚不存在。若已存在，请把下文所有 `LindyLab-01` 换成一个未使用的新名字，并始终保持一致。

```sh
python LindyAssistant/run_lindy.py status --data-root "$HOME/LindyLab-01/store" --json
```

应看到 `env_mode` 为 `custom`、`env_state` 为 `missing_dir`、`initialized` 为 `false`。这个检查本身不会创建目录。结果与预期不符时先停下核对位置。

### 只登记示例笔记

```sh
python LindyAssistant/run_lindy.py graph-add --path examples/demo_garden/graph --name garden --default --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py graph-list --data-root "$HOME/LindyLab-01/store" --json
```

找到 `garden`，检查 `is_default`、`available`、`binding_verified` 均为 `true`。此时可能显示 `config_only_no_db`，第一次普通扫描才会创建知识数据库。**后面始终保留环境参数**，省略后可能指向正式库。

## 04 保存权限，再预览和扫描

本节只用仓库附带的示例规则。`rules-set` 会保存整套权限并同步处理撤权影响，不能把示例文件直接套在自己的图谱上。

### 保存并核对规则

```sh
python LindyAssistant/run_lindy.py rules-set --rules examples/demo_garden/rules.json --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py rules-show --data-root "$HOME/LindyLab-01/store" --json
```

在本地检查 `configured` 为 `true`、`rules_status` 为 `ok`。`core_pages` 应包含《盆栽浇水指南》和《季节养护备忘》。请勿把完整规则或含私人路径的输出粘贴到聊天中。

### 分两次运行扫描命令

先做只读预览。检查 `mode` 为 `scan_preview`、`read_only` 为 `true`，并留意 `collision_count` 与可疑目录。重名或目录异常时先排查。

```sh
python LindyAssistant/run_lindy.py scan --preview --details --data-root "$HOME/LindyLab-01/store" --json
```

确认范围后，执行普通扫描。它会更新练习库的 SQLite 和缓存，保留原始笔记。

```sh
python LindyAssistant/run_lindy.py scan --data-root "$HOME/LindyLab-01/store" --json
```

| 看到的信号 | 如何理解 |
|---|---|
| `ok: true` 且 `status: "ok"` | 普通扫描成功，可以读取示例 |
| `body_loaded_count` 首次为 2 | 本次加载了两篇授权正文，尚未写入知识 |
| 后续该值为 0 | 未变化的内容可能被增量检查跳过 |
| `partial` 或 `mass_missing_detected` | 暂停写入，先核对笔记目录、挂载与同步状态 |

> **不要用扫描数量衡量学习成果**　扫描记录来源与变化。[第 06 节](#06-保存并读回第一条候选)才会明确写入一条候选知识。

## 05 从原文取得正确的指纹

问题是“室内盆栽可以按固定天数浇水吗？”先查已有知识，避免重复保存。刚建好的库通常没有命中。然后完整读取《盆栽浇水指南》。

```sh
python LindyAssistant/run_lindy.py recall --query "浇水" --include-candidates --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py read --page "盆栽浇水指南" --data-root "$HOME/LindyLab-01/store" --json
```

![完整读取的 JSON 节选，依次标出权限、完整性、页面指纹与原文。下一步使用 fingerprint](assets/handbook/read.svg)

*图 3　根据示例实际返回的字段重新排版。`<FP>` 是占位符，指纹以你本次完整读取的结果为准。*

### 现在记下两件事

1. **原文说了什么**　该页把“见干见湿”和“不按固定天数”放在一起，并单列喜湿蕨类与水培植物的例外。原文没有给出统一的天数。
2. **保存时用哪个指纹**　确认 `scope_state` 是 `core`、`completeness` 是 `complete`，复制 `fingerprint` 引号内的值。下节用它替换 `<FP>`。

只读大纲时可用 `--outline`。长文分段可用 `--no-expand --compact --offset 0 --limit-chars 2000`，按 `chunk.next_offset` 续读。大纲、主文切片与完整展开的证据范围不同。本练习必须用上面的完整 `read`。

## 06 保存并读回第一条候选

这条练习判断引用整页，因为支持它的文字和例外分散在两行。带块 ID 的段落讲的是黄叶，不能用它定位浇水频率。

### 写入前先替换占位符

用[第 05 节](#05-从原文取得正确的指纹)的指纹替换整个 `<FP>`，保留外层直引号。长命令在页面上自动折行，在终端里要作为一整行执行。这次只写入练习库。

```sh
python LindyAssistant/run_lindy.py ingest --kind candidate --topic "园艺" --title "浇水看干湿" --content "按干湿决定浇水，不按固定天数。" --conditions "室内盆栽" --exceptions "喜湿蕨类与水培植物需单独维持湿度" --source-page "盆栽浇水指南" --source-fp "<FP>" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

看到 `ok: true` 后，把 `result` 中的完整 ID 记为 `<ID>`。每个练习库的值不同。若返回 `source_fingerprint_mismatch`，重新扫描、完整读取并复核内容后再试。

### 用 ID 读回，比对五个字段

从现在起，把 `<ID>` 替换为该条知识的完整 36 字符 ID。下列命令保留完整输出，便于核对版本。

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

| 在 `candidates[0]` 中查看 | 这次练习的预期内容 |
|---|---|
| `status` 和 `revision` | `candidate` 和 `1` |
| `source_page` | 盆栽浇水指南 |
| `conditions` | 室内盆栽 |
| `exceptions` | 喜湿蕨类与水培植物需单独维持湿度 |

`items` 为空而 `candidates` 有记录，说明这条判断仍在候选区。保留这个标记，下一节用同一条记录比较两种查询结果。

## 07 为什么默认查询没有结果

先用默认方式查询“浇水”，再把候选一起查出。两条命令使用同一个练习库，查询范围不同。

```sh
python LindyAssistant/run_lindy.py recall --query "浇水" --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py recall --query "浇水" --cards --include-candidates --semantic off --data-root "$HOME/LindyLab-01/store" --json
```

![左侧展示默认召回的空数组，右侧展示含候选卡片的标题、版本及条件和例外标志](assets/handbook/cards.svg)

*图 4　同一次练习的两种查询结果。第二条关闭语义检索，基础功能不依赖模型。*

### 选中卡片后展开

卡片中的 `t` 是标题，`r` 是版本，`f.cond` 和 `f.exc` 提示需要核对条件与例外。把 `<ID>` 换成[第 06 节](#06-保存并读回第一条候选)记录的 ID，也可以在这条查询中使用卡片的短 `id`。

```sh
python LindyAssistant/run_lindy.py recall --compact --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

读 `candidates[0].c`、`cond` 和 `exc`。通过 `s` 的值在 `sources` 中找到来源页。要修订时再做一次非精简查询。

> **当场判断**　如果下一次问的是水培，先指出它属于例外。现有记录不支持给出固定浇水间隔。需要更多材料时回到授权原文，避免只凭标题作答。

## 08 保存进度，换窗口继续

把刚才核过的《盆栽浇水指南》记为已完成，把《季节养护备忘》列为待查。将 `<ID>` 换成候选知识的完整 ID，任务名固定使用 `garden-01`。

```sh
python LindyAssistant/run_lindy.py task-save --task-id garden-01 --goal "整理浇水条件" --completed "盆栽浇水指南" --pending "季节养护备忘" --knowledge-ids "<ID>" --next-step "核对冬季休眠条件" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

### 新开一个终端或 AI 会话

再次进入同一项目根目录，选用同一 Python。如果换的是 AI 客户端，明确告诉它只使用这个自定义练习库。下列命令只读接续，不重新扫描笔记。

```sh
python LindyAssistant/run_lindy.py resume --mode daily --with-handoff --query "浇水" --data-root "$HOME/LindyLab-01/store" --json
```

![接续结果包含环境、概览、任务和相关条目，标出应当核对的字段](assets/handbook/handoff.svg)

*图 5　`active_task` 在有可用任务时出现。传入 `--query` 后，还能检查 `key_items`。*

有多个任务时可用下面的命令指定任务。首次保存后 `checkpoint.revision` 为 1。以后更新同名任务，先重新查询，并给 `task-save` 加上检查点自己的 `--expected-rev`。

```sh
python LindyAssistant/run_lindy.py task-show --task-id garden-01 --data-root "$HOME/LindyLab-01/store" --json
```

`--completed` 和 `--pending` 只填已获准的真实页名。问题放在 `--open-questions`，下一步写进 `--next-step`，避免自由文本因无法核验而被遮蔽。

## 09 比较两篇笔记，再下结论

接手后的任务是核对冬季条件。先看 `stale_sources` 和 `rules_changed_rescan_recommended`。若来源可能有变化且允许更新练习索引，先重复[第 04 节](#04-保存权限再预览和扫描)的普通扫描。

### 围绕一个问题准备材料

```sh
python LindyAssistant/run_lindy.py read-batch --pages "盆栽浇水指南" "季节养护备忘" --mode focused --query "浇水" --compact --read-only --data-root "$HOME/LindyLab-01/store" --json
```

`results` 中的 `matched_blocks` 给出命中片段和行范围。本例的 `coverage.returned_focused` 为 2。若出现 `evidence_pack.existing_items`，先与已保存的候选比较。`--read-only` 在此关闭阅读覆盖写入与自动刷新，页面定位仍可能用到缓存。

### 回到第二篇原文查限定词

```sh
python LindyAssistant/run_lindy.py read --page "季节养护备忘" --data-root "$HOME/LindyLab-01/store" --json
```

| 材料 | 可以据此说明 | 不足以推出 |
|---|---|---|
| 《盆栽浇水指南》 | 室内盆栽应看干湿，注意喜湿和水培例外 | 所有植物都按同一周期浇水 |
| 《季节养护备忘》 | 冬季室内休眠期要控制水量，暂停浓肥 | 所有植物一到冬天就要停水 |

**示范回答**　先确认这株盆栽是否在室内休眠。若符合，第二篇提示控制水量。两篇都没有给出固定间隔，因此暂时不能订出每隔几天浇一次的规则。

### 扩大到更多页面时

`overview` 看大纲，`focused` 找片段，`deep` 深读，`incremental` 查变化。收到 `next_cursor` 时，沿用原参数并传入 `--cursor` 续读。遇到 `skip_warning` 或 `recheck_required`，先检查缺口或改动，再决定是否需要重读。

## 10 导出并校验练习库

此时应该已有候选“浇水看干湿”和任务 `garden-01`。先保留这个时间点的快照，再练习修订。下面只演练本地恢复，重要资料还应在独立介质上另存副本。

![备份把数据库和规则检查点等打包为归档，原始笔记和图片单独保管，恢复后重新绑定](assets/handbook/backup.svg)

*图 6　归档与笔记是两份独立资产。示例笔记仍在仓库中，演练无需复制或修改原件。*

### 导出一致性快照

确认 `garden.zip` 尚不存在。若已存在，换一个新文件名，并让下一节使用同名归档。

```sh
python LindyAssistant/run_lindy.py backup-export --out "$HOME/LindyLab-01/garden.zip" --data-root "$HOME/LindyLab-01/store" --json
```

检查 `ok` 为 `true`，`archive` 指向预期文件。备份会使用 SQLite 快照并校验相关配置的一致性。不要用同步盘直接复制正在写入的数据库。

### 独立检查归档

```sh
python LindyAssistant/run_lindy.py backup-verify --archive "$HOME/LindyLab-01/garden.zip" --json
```

应见 `status: "verified"` 和 `schema_version: 11`。此命令直接检查 ZIP，无需指定数据目录。校验失败时保留原库，先重新导出或换用已知完好的备份。

> **保管范围**　归档含知识、授权规则和任务等敏感信息。默认不含原始笔记、附件、完整本机配置、缓存或模型。不要把归档提交到 Git 或发给公共聊天。

## 11 恢复到空目录并重新绑定

本节使用 `restored` 作为恢复副本，保留 `store` 原样。目标必须是新目录或空目录。选错目录时停止操作，不要为腾空目录而删除既有文件。

### 恢复后，先看图谱状态

```sh
python LindyAssistant/run_lindy.py backup-restore --archive "$HOME/LindyLab-01/garden.zip" --target-data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py graph-list --data-root "$HOME/LindyLab-01/restored" --json
```

`status: "restored"` 只表示知识资产已恢复。此时 `env_state` 为 `unverified_restore`，`binding_verified` 为 `false`，这是预期的保护措施。即使原路径仍可访问也要核验。

### 确认笔记身份，再绑定

以下路径仅适用于本次练习。实际迁移要指向已经单独迁移并确认身份的原始笔记根目录。多个图谱需要逐个核验。

```sh
python LindyAssistant/run_lindy.py graph-relocate --name garden --path examples/demo_garden/graph --data-root "$HOME/LindyLab-01/restored" --json
```

看到 `binding_verified: true` 后继续。若出现 `identity_mismatch` 或 `confirmation_required`，核对旧位置、目标目录与笔记来源，停止强制操作。

### 从恢复副本抽查结果

```sh
python LindyAssistant/run_lindy.py scan --recheck-images --data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py recall --candidates-only --query "浇水" --data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py task-show --task-id garden-01 --data-root "$HOME/LindyLab-01/restored" --json
```

**通过条件**　扫描成功，候选的标题、来源、条件、例外与[第 06 节](#06-保存并读回第一条候选)一致，任务仍能读出“核对冬季休眠条件”。练习到此已可结束。第 [12](#12-修改一条已经保存的判断)、[13](#13-人工纠正和撤回分别怎么做) 节是可选的写入练习。

## 12 修改一条已经保存的判断

本节回到 `store` 练习库，保留 `restored` 用于对照。只改写候选的措辞，仍保留条件和例外。如果忘了 ID，可先按[第 07 节](#07-为什么默认查询没有结果)查出卡片，用短 ID 查询完整记录。

### 取得当前版本和出处

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py read --page "盆栽浇水指南" --data-root "$HOME/LindyLab-01/store" --json
```

| 替换这个标记 | 从哪里取值 |
|---|---|
| `<ID>` | 第一条命令返回的 `candidates[0].knowledge_id`，完整 36 字符 |
| `<REV>` | 同条记录最新的 `revision`，填整数，勿使用任务版本 |
| `<FP>` | 第二条命令的 `fingerprint`。与存档不一致时先重新扫描和核对原文 |

### 在同一个 ID 上修订

```sh
python LindyAssistant/run_lindy.py ingest --revise-id "<ID>" --expected-rev "<REV>" --kind candidate --topic "园艺" --title "浇水看干湿" --content "按盆土干湿判断，不按日历浇水。" --source-page "盆栽浇水指南" --source-fp "<FP>" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

再次运行上面的完整 `recall`。本练习从第 1 版变为第 2 版，ID 相同。未传的条件、例外及补充证据默认保留，仍须通过权限和有效性检查。改换主来源时应显式重核证据。

> **两个人同时修改怎么办？**　若另一位助手先保存，旧版本会触发 `revision_conflict`。先读新版本，比较两人改动，再决定是否合并。不要直接把预计版本加一重试。

短 ID 只用于查询。若 `stale_cues` 提示旧线索已过期，可用 `cue-list` 核对。线索自身的版本号叫 `cue_rev`，与知识版本独立。

## 13 人工纠正和撤回分别怎么做

如果只是改进表述，按上一节修订。用户明确指出某条理解错误，用 `correct` 记录人工纠正。若决定停止使用整条记录，用 `retract` 撤回。下面是两个独立操作，目标不同。

### 例一，记录用户明确给出的纠正

假设用户明确说“这次练习只讨论土培”。这个限定来自对话，使用 `--dialogue-source`。示例创建一条独立纠正，不指定被替代条目。

```sh
python LindyAssistant/run_lindy.py correct --topic "园艺" --title "练习纠正" --content "这次练习只讨论土培。" --dialogue-source --agent guide --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py recall --query "练习纠正" --data-root "$HOME/LindyLab-01/store" --json
```

读回的 `kind` 应为 `manual_correction`，`source_page` 为 `__dialogue__`。它有自己的 ID。以后如需改这条纠正，先用它的 ID 完整召回，再给 `correct` 传 `--revise-id` 和 `--expected-rev`。

### 例二，选择是否撤回原候选

**需要保留候选时跳过本例。** 下面的 `<ID>` 始终指“浇水看干湿”。先单独执行查询，确认标题、来源、完整 ID 和最新 `revision`。不要沿用上一节写入前的版本。

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

只有确定要停止使用它时，才用刚查到的值替换 `<ID>` 与 `<REV>` 并执行。

```sh
python LindyAssistant/run_lindy.py retract --id "<ID>" --expected-rev "<REV>" --reason "练习结束" --data-root "$HOME/LindyLab-01/store" --json
```

`withdrawn` 表示已撤回。再次查询原 ID 应找不到可用条目。审计行仍在，既有备份也不会随之改写。撤回是终态，不能靠普通修订恢复。独立的人工纠正仍可单独查询。

## 14 把练习方法用到自己的笔记

先选一至三篇可以用于测试的笔记。确定笔记目录、用于保存结果的仓库外数据目录，以及可读、可保存和禁止访问的范围。此处不沿用练习目录，也不自动切换正式库。

### 检查图谱结构

```text
<GRAPH_DIR>/
  pages/
    观察记录.md
    季节对照.md
  journals/
  assets/
```

`pages/` 与 `journals/` 是默认查找位置，可包含子目录。额外目录需配置并预览。登记时指向包含这些目录的根目录。同名文件可能冲突。请勿为试验直接移动或改写原始笔记。

### 先在本地拟一份权限文件

下面是虚构的最小例子，保存为仓库外的 UTF-8 JSON 文件。`core_pages` 允许正文阅读和提炼，`reference_pages` 只供临时查证。未列页面默认仅可编目。敏感页需在本地另行配置排除规则，切勿向模型提供排除清单。

```json
{
  "core_pages": ["观察记录"],
  "reference_pages": ["季节对照"]
}
```

1. **选环境**　先用 `status` 核实环境。个人试用可固定使用 `--trial` 或一个新的 `--data-root`。检查 `graph-list`，防止误改已有图谱。
2. **分步授权**　确认后按第 [03](#03-在仓库外建立练习库)、[04](#04-保存权限再预览和扫描) 节登记正确的图谱、保存完整规则、在本地核对，再预览和扫描。多图谱时以 `--graph` 明确目标。`rules-set --rules` 接受 JSON 文件路径。
3. **先看提案**　让 AI 给出拟保存的判断、条件、例外与来源。若含图片，先确认宿主有视觉能力且已经看过。哈希值只用于核验文件是否改变。
4. **少量写入**　明确同意后存为候选，完整读回并在新会话核对。检查备份前，不扩大到整批资料。

> **关键边界**　排除规则优先于其他授权。不能先全库搜索再删去敏感结果。目录页正文不得发给模型。外部工具、云端推理和直接读盘需要单独控制。详见[权限说明](PERMISSIONS.zh-CN.md)。

## 15 用试用库接入一篇带图笔记

这是一组独立的操作模板。只在同意登记笔记、设置规则和试读后执行。下文沿用[第 14 节](#14-把练习方法用到自己的笔记)的虚构页名，将 `<GRAPH_DIR>` 和 `<RULES_FILE>` 换成笔记根目录与规则文件的完整路径。实际使用时还要同步替换页名和图片相对路径。

### 先确认试用环境为空

```sh
python LindyAssistant/run_lindy.py status --trial --json
```

应见 `env_mode: "trial"` 和 `env_state: "missing_dir"`。若已有试用数据，先停止。可以另选一个仓库外的新目录，把本节每处 `--trial` 统一替换为 `--data-root "<DIR>"`，重新核对位置。

### 登记图谱，保存规则

```sh
python LindyAssistant/run_lindy.py graph-add --name pilot --path "<GRAPH_DIR>" --trial --json
python LindyAssistant/run_lindy.py rules-set --graph pilot --rules "<RULES_FILE>" --trial --json
python LindyAssistant/run_lindy.py rules-show --graph pilot --trial --json
python LindyAssistant/run_lindy.py scan --graph pilot --preview --trial --json
```

逐条检查 `ok`。核对 `core_pages`、读取范围和预览中的同名冲突，再执行下一组。试用库会保留数据，后续仍须指定相同环境。

### 试读并核对附件

```sh
python LindyAssistant/run_lindy.py scan --graph pilot --trial --json
python LindyAssistant/run_lindy.py read --graph pilot --page "观察记录" --trial --json
```

仅当 `attachments` 中确有这张获准的本地图片时，才按原链接计算指纹。

```sh
python LindyAssistant/run_lindy.py image-hash --graph pilot --page "观察记录" --path "../assets/leaf.webp" --trial --json
```

核对 `relative_path` 和 `content_hash`。到这里尚未保存候选，也没有把图片绑定到知识条目。若需以图作证，请在实际看图并获准后按[图片证据参数](CLI-REFERENCE.zh-CN.md)保存，之后用 `scan --recheck-images` 复核已绑定图片。

## 16 可以直接交给 AI 的任务说明

把方括号换成已授权的目标。先说清环境和读写范围，再说明要得到的结果。真实路径仅在可信本地环境中填写。以下示例分开使用，上一轮授权不自动延伸到新任务。

### 接手一个旧任务

> 请使用林迪助手，只在［指定数据目录］的［图谱］中只读接续［任务名］。先核对环境和绑定，再报告已完成页面、待查页面、最近纠正和下一步。不要扫描、改规则或写知识。缺失的原文和图片请标明未核查。

### 从原文提炼一条候选

> 只读［获准的两篇笔记］，围绕［问题］对照原文。请列出原文位置、判断、适用条件、例外和仍不确定的部分。先查是否已有相同判断，把人工纠正和 AI 推断分列。只给我拟稿，等我确认再保存。

### 比较新旧案例

> 查找与［现象］有关的正式知识和候选，分开说明。展开有条件或例外标志的条目，检查更新的纠正和同源重复。指出一个足以改变结论的差异。如果证据不足，请说明缺哪条事实，不要替我补齐。

### 保存获准的进度

> 只把刚才明确确认的判断存为候选，保留来源、条件与例外，读回核验。把进度保存为［任务名］，已完成与待办只填获准页名，问题另列。更新旧任务前先查当前版本。完成后告诉我新窗口如何核对。

### 暂停使用历史知识

> 这轮只根据我现在提供的文字独立分析。不要调用林迪助手，不查历史，不扫描，不保存，不通过其他工具访问我的资料。

这些话约束助手本次如何工作。客户端实际能做什么仍取决于本地工具权限。核对实际返回结果后，再接受“已保存”或“已恢复”的结论。

## 17 按现象排查问题

先保留错误码和发生问题的命令名。向他人求助时删除私有路径、ID、笔记正文和完整规则。优先检查环境、绑定与权限，再处理检索和数据问题。

| 现象或返回值 | 下一步 |
|---|---|
| 找不到 `python` 或版本太旧 | 试 `python3 --version` 或 `py -3 --version`，确认版本至少为 3.10。检查当前目录下有 `scripts/` |
| `points_to_repo: false` | 检查所选客户端，再按[第 02 节](#02-让-ai-调用本地程序)预览联接。CLI 可先独立运行 |
| `no_default_graph` 或换窗口后为空 | 对照 `status` 的环境、目录与实例，再查 `graph-list`。确认是同一图谱，必要时明确 `--graph` |
| `graph_binding_unverified` | 按[第 11 节](#11-恢复到空目录并重新绑定)核对原图谱并重新绑定。不要用强制参数跳过核验 |
| `rules_unreadable` 或 `rules_missing_unexpectedly` | 暂停读取和写入，检查规则文件或从可信备份恢复，保留原权限边界 |
| `ambiguous`、`not_found` | 核对逻辑页名、默认扫描目录、同名页和授权。目录刚变化时可用 `read --fresh-index` 重新定位 |
| `partial`、`truncated`、`read_failed` | 检查引用、分页游标、读取失败项与附件。无法核实的内容不要作为完整结论保存 |
| 召回为空或缺少例外 | 带上 `--include-candidates`。主题名须完全匹配，模糊查词用 `--query`。检查 `budget` 并按 ID 展开 |
| `revision_conflict` | 按[第 12 节](#12-修改一条已经保存的判断)重新取得完整 ID 和最新版本，合并改动。任务与知识的版本分别查询 |
| `fact_saved: true` 且 `partial: true` | 事实已经保存。先读回，再按 `next_action` 处理线索，不要重复提交事实 |
| `restricted_free_text: true` | 检查任务是否引用失权材料或把备注写进页名列表。保留遮蔽，不借别的工具绕过 |
| `db_corrupt` 或归档校验失败 | 停止写入，保留原库，选取可信备份恢复至新空目录。验收通过后再决定是否切换 |

更多细节可查[故障排查](TROUBLESHOOTING.zh-CN.md)、[完整命令参考](CLI-REFERENCE.zh-CN.md)和[迁移指南](MULTI-AGENT-AND-MIGRATION.zh-CN.md)。练习结束后，确认无需保留成果，再手动清理自己创建的练习目录。
