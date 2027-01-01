[English](TESTING.md) · [简体中文](TESTING.zh-CN.md)

# 开发验证与故障定位

[开发交接首页](DEVELOPER-HANDOFF.zh-CN.md) · [最小验证](#quick) · [修订实验](#lab) · [56 套测试索引](#suites) · [排障](#triage) · [独立评测](#p1d) · [提交前检查](#checks)

适用 `v0.7.1`。在仓库根目录用 Python 3.10+ 运行。示例和回归只用虚构资料、临时目录和本地模拟服务。不要用个人图谱做开发夹具，也不要提交实际输出中的路径、标识、数据库或日志。

<a id="quick"></a>
## 01 最小验证

```sh
python scripts/demo.py --lang zh-CN --json
python scripts/demo.py --lang en --json
python tests/test_p0_loop.py
python tests/test_p3_3.py
python tests/test_p3_3_4.py
```

演示分别应为 9/9，退出后临时库已清理。后三个脚本分别检查最小闭环、精简召回与排序、改主题重绘及隔离保护。然后按[下方索引](#suites)挑选与改动有关的专项测试。

完整回归采用 [CI](../.github/workflow-templates/ci.yml) 的发现方式，每个文件独立进程执行。把以下代码作为 Python 脚本从仓库根目录运行，失败时再直接运行对应文件看详细断言。不要开启 `-O`，否则 Python 会跳过 `assert`。

```python
import pathlib, subprocess, sys

suites = sorted(pathlib.Path("tests").glob("test_*.py"))
if not suites:
    raise SystemExit("Run from the repository root")
failed = []
for suite in suites:
    result = subprocess.run([sys.executable, str(suite)], capture_output=True)
    print("FAIL" if result.returncode else "PASS", suite.name, flush=True)
    if result.returncode:
        failed.append(suite.name)
print(f"{len(suites) - len(failed)}/{len(suites)} passed", failed)
sys.exit(bool(failed))
```

套件数以当前目录匹配结果为准。`v0.7.1` 是 56 个脚本，每个脚本可能含多项检查。Ubuntu 与 Windows 的 CI 配置为 Python 3.10、3.13，macOS 为 3.12。标准 CI 不下载语义模型，真实模型验证另见[手动工作流](../.github/workflow-templates/semantic-verify-manual.yml)。

<a id="lab"></a>
## 02 在临时库复现一次修订冲突

下面是可单独运行的 Python 脚本。它在临时目录创建一页虚构材料，每次使用绝对启动器路径和同一组临时参数，不登记正式图谱。每个命令都是独立进程。两次提交使用同一旧版本，顺序模拟迟到的第二个写入者。预期输出 `OK`，实际多进程竞争另见 [`test_p3_3_2.py`](../tests/test_p3_3_2.py)。

```python
import json, subprocess, sys, tempfile
from pathlib import Path

launcher = Path("LindyAssistant/run_lindy.py").resolve()
assert launcher.is_file()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    graph, data, rules = root / "garden", root / "data", root / "rules.json"
    (graph / "pages").mkdir(parents=True)
    (graph / "pages" / "Plant.md").write_text(
        "- Check soil and drainage before watering.\n", encoding="utf-8"
    )
    rules.write_text('{"core_pages":["Plant"]}', encoding="utf-8")

    def cli(*args, rc=0):
        proc = subprocess.run(
            [sys.executable, str(launcher), *args, "--graph", str(graph),
             "--rules", str(rules), "--data-root", str(data), "--json"],
            cwd=root, capture_output=True, text=True, encoding="utf-8",
        )
        assert proc.returncode == rc, (args[0], proc.returncode)
        return json.loads(proc.stdout)

    assert cli("scan", "--preview")["read_only"] and not data.exists()
    assert cli("scan")["ok"]
    fp = cli("read", "--page", "Plant", "--read-only")["fingerprint"]
    new = ["ingest", "--topic", "Garden", "--title", "Watering",
           "--kind", "candidate", "--source-page", "Plant", "--source-fp", fp]
    saved = cli(*new, "--content", "Check soil first.")
    assert saved["ok"] and not cli("recall")["items"]
    query = ["recall", "--candidates-only", "--id", saved["result"]]
    first = cli(*query)["candidates"][0]
    kid, rev = first["knowledge_id"], first["revision"]
    assert len(kid) == 36 and rev == 1
    update = [*new, "--revise-id", kid, "--expected-rev", str(rev)]
    assert cli(*update, "--content", "Check soil and drainage.")["ok"]
    late = cli(*update, "--content", "Check soil.", rc=2)
    assert late["result"].startswith("revision_conflict")
    latest = cli(*query)["candidates"][0]
    assert latest["revision"] == 2 and latest["content"] == "Check soil and drainage."
print("OK")
```

这里有三个验收点。预览不创建数据目录，候选写入后不会混进普通 `recall`，旧版本提交被拒绝后，内容仍是先提交的版本 2。若要调试，分别给 [`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332)、[`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) 和 [`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871) 下断点。

<a id="suites"></a>
## 03 按改动选择测试

每个文件在这份索引中只归入一组，实际覆盖可以跨组。例如改撤权逻辑要同时查 A 的规则、C 的间接依赖、D 的证据、E 的召回和 F 的迁移。名称中的 `p` 或 `v` 表示用例来源，旧用例仍在验证当前版本。

### A　环境、安装与隐私 (7)

| 测试文件 | 重点场景 |
|---|---|
| [`test_query_no_init.py`](../tests/test_query_no_init.py) | 查询空目录时不创建用户数据或数据库 |
| [`test_cross_platform_v071.py`](../tests/test_cross_platform_v071.py) | 原生目录、旧目录回退、Unicode、安装链接和进程键 |
| [`test_i18n_v040.py`](../tests/test_i18n_v040.py) | 语言选择、Skill 结构、双语示例和安装器 |
| [`test_usability_and_prefs.py`](../tests/test_usability_and_prefs.py) | 零配置示例、可选偏好备份和旧恢复参数 |
| [`test_privacy_check.py`](../tests/test_privacy_check.py) | 隐私检查器的正反例与禁止提交的产物 |
| [`test_permission_consistency.py`](../tests/test_permission_consistency.py) | 规则损坏、意外丢失、更宽参数与修复后的读取 |
| [`test_permission_and_checkpoint_rc.py`](../tests/test_permission_and_checkpoint_rc.py) | 稀疏授权收窄与检查点列表、详情的隐藏一致性 |

### B　文件、引用与增量扫描 (10)

| 测试文件 | 重点场景 |
|---|---|
| [`test_p0_loop.py`](../tests/test_p0_loop.py) | 最小闭环、目录隔离、引用变更与纠正持久化 |
| [`test_p0_enhanced.py`](../tests/test_p0_enhanced.py) | 嵌套引用、父链变化、移动和丢失 |
| [`test_p1.py`](../tests/test_p1.py) | 解析边界、权限回归与规模场景 |
| [`test_p1_5.py`](../tests/test_p1_5.py) | 多行嵌入、跨图谱同名、反向依赖与未来 schema |
| [`test_p1_6.py`](../tests/test_p1_6.py) | 旧表迁移、外部配置、权限降级、读失败和增量开销 |
| [`test_p1_6_1.py`](../tests/test_p1_6_1.py) | 只改使用方也保留目标依赖，全量与增量结果一致 |
| [`test_p3_0.py`](../tests/test_p3_0.py) | 子目录、默认图谱、含空格路径和重名冲突 |
| [`test_p3_0_1.py`](../tests/test_p3_0_1.py) | 冲突时排除优先，冲突解除后受保护纠正的恢复 |
| [`test_v070_admission.py`](../tests/test_v070_admission.py) | 统一准入、只读预览、缓存失效、evidence_pack |
| [`test_knowledge_reliability_v041.py`](../tests/test_knowledge_reliability_v041.py) | 扩大授权时避免错误级联，区分主文与展开失效 |

### C　学习、间接依赖和阅读 (14)

| 测试文件 | 重点场景 |
|---|---|
| [`test_p2_0.py`](../tests/test_p2_0.py) | 从核心页发现材料并完成最小引导学习 |
| [`test_p2_1.py`](../tests/test_p2_1.py) | 缺失引用恢复、发现过滤、写入后自动失效 |
| [`test_p2_2.py`](../tests/test_p2_2.py) | 错误指纹、来源权限、原则批准、条件例外和纠正 |
| [`test_p2_3.py`](../tests/test_p2_3.py) | 不完整页、无效块 ID、多查询、条件变化与去重 |
| [`test_p2_4.py`](../tests/test_p2_4.py) | 间接来源权限、纠正身份、字符上限、读取路由和旧表 |
| [`test_p2_4_1.py`](../tests/test_p2_4_1.py) | 普通块引用、嵌套内容依赖与仅导航双链的差异 |
| [`test_p2_4_2.py`](../tests/test_p2_4_2.py) | 仅主文写入的受限依赖防护、试用库与缓存隔离 |
| [`test_p2_4_3.py`](../tests/test_p2_4_3.py) | 多次扫描、重启、重新授权后的间接权限 |
| [`test_p3_2.py`](../tests/test_p3_2.py) | 独立主文候选、候选分区、页面定位缓存与批量读 |
| [`test_p3_2_1.py`](../tests/test_p3_2_1.py) | 扫描后原文或块改变、删除、冲突和 JSON 预算 |
| [`test_progressive_graph_learning.py`](../tests/test_progressive_graph_learning.py) | 一跳扩展、循环、扇出、预算与继续学习 |
| [`test_v050_relation_index.py`](../tests/test_v050_relation_index.py) | 多格式 Markdown、别名组、关系查询与大图谱 |
| [`test_v051_decoupled_index.py`](../tests/test_v051_decoupled_index.py) | 本地索引授权、发现信息、冷却刷新和撤权 |
| [`test_v060_research_prep.py`](../tests/test_v060_research_prep.py) | 增量差异、分页、共享引用、目标变化和接续 |

### D　证据、修订与撤回 (10)

| 测试文件 | 重点场景 |
|---|---|
| [`test_p3_3_1.py`](../tests/test_p3_3_1.py) | 多证据角色、同块冲突、去重、并发与极小预算 |
| [`test_p3_3_2.py`](../tests/test_p3_3_2.py) | 完整 ID、强制预期版本、字段保留和并发冲突 |
| [`test_p3_3_3.py`](../tests/test_p3_3_3.py) | 人工纠正修订、目标类型与版本保护 |
| [`test_p3_3_4.py`](../tests/test_p3_3_4.py) | 新旧主题重绘，防止替代已隔离项 |
| [`test_dialogue_memory.py`](../tests/test_dialogue_memory.py) | 原生对话来源、依据、推断与非破坏性撤回 |
| [`test_retract_consistency.py`](../tests/test_retract_consistency.py) | 撤回后召回、视图、修订与重复写入的表现 |
| [`test_subdir_image_paths.py`](../tests/test_subdir_image_paths.py) | 子目录相对图片路径与多解拒绝 |
| [`test_visual_evidence_and_mass_missing.py`](../tests/test_visual_evidence_and_mass_missing.py) | 图片变化与丢失、批量缺页持续告警 |
| [`test_visual_evidence_consistency.py`](../tests/test_visual_evidence_consistency.py) | 图片去重冲突与文字、图片联合恢复 |
| [`test_final_patch_v0334.py`](../tests/test_final_patch_v0334.py) | AI 推断分区、升格保护和基线兼容性 |

### E　检索、线索与可选语义 (9)

| 测试文件 | 重点场景 |
|---|---|
| [`test_p3_3.py`](../tests/test_p3_3.py) | 精简与完整召回的含义一致，排序、短 ID 与排除列表 |
| [`test_retrieval_p0.py`](../tests/test_retrieval_p0.py) | 前缀性能、批量 SQL、案例回填和遗漏诊断 |
| [`test_classic_retrieval.py`](../tests/test_classic_retrieval.py) | FTS5、BM25、中英文与符号、脏表及降级 |
| [`test_retrieval_cues.py`](../tests/test_retrieval_cues.py) | 三类线索、版本并发、事实摘要和作用域别名 |
| [`test_active_recall.py`](../tests/test_active_recall.py) | 目录、卡片、按 ID 展开、条件与预算 |
| [`test_en_abbrev_and_governance.py`](../tests/test_en_abbrev_and_governance.py) | 中英文混合缩写边界和知识治理 |
| [`test_phase2_cognitive_inheritance.py`](../tests/test_phase2_cognitive_inheritance.py) | 卡片版本、长句虚词与检查点字段约定 |
| [`test_gen2_wp1_wp4_semantic.py`](../tests/test_gen2_wp1_wp4_semantic.py) | 修饰词、状态指纹、单跳关系和模拟语义检索 |
| [`test_semantic_productization.py`](../tests/test_semantic_productization.py) | 增量同步、模型源模拟、安装提醒和相对裁剪 |

### F　多进程、备份与图谱迁移 (6)

| 测试文件 | 重点场景 |
|---|---|
| [`test_p3_1.py`](../tests/test_p3_1.py) | 跨进程可见性、作者信息、检查点与备份恢复 |
| [`test_p3_1_1.py`](../tests/test_p3_1_1.py) | 无需重扫的撤权、派生视图隐藏和恢复后隔离 |
| [`test_p3_1_2.py`](../tests/test_p3_1_2.py) | 恢复后图谱绑定验证、目录丢失与重新定位 |
| [`test_knowledge_continuity.py`](../tests/test_knowledge_continuity.py) | 整库移动、临时缺失和知识连续性 |
| [`test_graph_signature_large.py`](../tests/test_graph_signature_large.py) | 大图谱签名、扩缩容、顺序变化与身份误判 |
| [`test_backup_and_fts_identity.py`](../tests/test_backup_and_fts_identity.py) | 备份清单、缺失规则和 FTS 稳定行号 |

<a id="triage"></a>
## 04 遇到故障从哪一步查

### “刚保存的知识查不到”

1. 核对本次返回的 `ok`、`result`、`fact_saved` 和退出码。把 `status` 中的环境、图谱身份和绑定状态与写入时逐项对照。只在获准的同一环境中查。
2. 确认分区。普通召回默认是正式知识，候选要用 `--candidates-only` 或 `--include-candidates`。`--catalog` 的默认范围不同。`--topic` 精确匹配，先排除拼写或层过滤问题。
3. 用 `recall --id <FULL_ID>` 加适当分区选项确认可见性，调试时先不传关键词。如果按 ID 也看不到，查授权、来源、图像状态、撤回或替代，参考[状态表](DATA-FLOW.zh-CN.md#state)。不得放宽权限来验证猜测。
4. 仅按词查不到时，在合成环境用 `--cards --semantic off --explain` 隔离关键词路径，核对检索词、`why`、`cf` 与 [Stage C](ALGORITHMS.zh-CN.md#search)。再和可选语义路径比较，检查 `semantic_status`。
5. 比对 `matched_count`、`returned_count`、`omission_reason`、数量上限和字符预算。回看完整条目的条件与例外。卡片和同源关系提示本身不足以支持结论。

### 先看命令，再解释退出码

| 现象 | 优先判断 | 安全处理 |
|---|---|---|
| `rc=0` 但批读缺页 | 外层请求成功，单项仍可失败或分页 | 看 `results` 的状态、`coverage`、`has_more`、`next_cursor` |
| `rc=2`，`rules_unreadable` 或 `rules_missing_unexpectedly` | 持久化规则无法核验 | 停止相关读取。检查授权规则与备份，恢复或重新保存规则需授权 |
| `rc=2`，`revision_conflict` 或 `cue_rev_conflict` | 旧版本过期，且事实与线索使用不同版本 | 分别重取 `revision` 或 `cue_rev`，比较差异再提交 |
| `rc=2`，`source_changed_on_disk_rescan_required` | 扫描后文件改变 | 在允许写入的隔离环境重扫、重读，重新选择证据和指纹 |
| `rc=3`，`scan` 返回 `partial` | 读取错误或大面积缺失 | 检查 `warnings`、同步、挂载和编码。不可据此删除知识或重新绑定图谱 |
| `rc=3`，`ingest` / `correct` 返回 `fact_saved=true` | 事实已经保存，附带线索另一次操作失败 | 保留返回 ID，查 `cue-list` 后仅用 `cue-set` 补线索。勿重复写事实 |
| `rc=4`，单页 `read` 返回 `not_found` | 文件未定位或别名只属于其他页面 | 检查准入、页名、`alias_matches` 和目录缓存。`ambiguous` 则须先消歧，不能切换读取器绕过 |
| `graph_binding_unverified` / `confirmation_required` | 恢复后绑定未核验、原目录仍在或证据不足 | 对照[身份算法](ALGORITHMS.zh-CN.md#identity)，明确图谱身份后才可继续。勿自动使用 `--force` |

<a id="p1d"></a>
## 05 检索评测与已复现的长度差异

这些评测脚本独立于常规测试。它们可用于比较同一环境下修改前后的结果。

```sh
python scripts/eval_retrieval_quality.py
python scripts/eval_layered_recall.py --scales 1000 --hot-iters 3
python scripts/bench_retrieval.py --scales 1000 --hot-iters 3 --cli-iters 1
python scripts/eval_p1d_acceptance.py
```

| 脚本 | 能回答的问题 | 解读限制 |
|---|---|---|
| [`eval_retrieval_quality.py`](../scripts/eval_retrieval_quality.py) | 同一合成语料，启用查询别名、线索或多种问法后召回如何变化 | 30 条调试、90 条评测，曾用于开发，部分改写预先编写 |
| [`eval_layered_recall.py`](../scripts/eval_layered_recall.py) | 目录、卡片、展开与精简召回的载荷和开销 | 此处 3 次只用于快速检查。统计比较要增加样本 |
| [`bench_retrieval.py`](../scripts/bench_retrieval.py) | 热调用、冷启动、重建、单次写入和内存 | 保留 Python、SQLite、规模、轮次，分清 RSS 与 Python 分配峰值 |
| [`eval_p1d_acceptance.py`](../scripts/eval_p1d_acceptance.py) | A 区 20 项确定性检查、B 区预写改写评测 | C 区真实 GUI 行为不在脚本内运行。当前基线的第 17 项见下文 |

**2026-12-29 本机复现，macOS arm64，Python 3.12.16。** 最后一条命令退出 1，A 区 **19/20**，仅 `17_tiny_budget_with_many_candidates` 失败。该独立结果与 56 套常规回归全部通过可以同时成立。

- [验收断言](../scripts/eval_p1d_acceptance.py#L233) 对 `--cards --candidates-only --max-chars 120` 要求 `budget.returned_chars <= 120`，同时要求至少省略 35 条。
- [选择器](../lindy_assistant/knowledge.py#L3962) 以精简卡片载荷计量。[CLI](../lindy_assistant/__main__.py#L3797) 随后加入诊断和关系提示，重算整份响应长度。此次仅序列化返回的 `candidates` 字典为 97 字符，完整响应为 756 字符，省略 41 条。数字用于复现一次观察，不能硬编码为长期期望。
- [业务层用例](../tests/test_active_recall.py) 核对载荷，[CLI 用例](../tests/test_gen2_wp1_wp4_semantic.py) 核对完整输出。维护时应分别测量选择预算和整份响应长度。若要改变 CLI 契约，先明确客户端依赖，再同步实现、双语参考和相应用例。本次文档工作保留原断言和运行行为。

**同一台 Mac 上的桌面版复测**　上段保留修复前的基线。[卡片序列化](../lindy_assistant/knowledge.py)现已按最终响应计量，原验收断言未修改。A 区 20/20、B 区 10/10，未执行 C 区真实模型测试。桌面版在原有 56 套测试上增加九套 `tests/test_desktop_*.py`。[原生界面与安装包检查](DESKTOP.zh-CN.md#architecture)使用临时库单独执行。

<a id="checks"></a>
## 06 提交前检查

```sh
python scripts/setup_check.py
python scripts/check_i18n_docs.py
python scripts/privacy_check.py --all
python scripts/privacy_check.py --staged --check-identity
```

- `--all` 遍历 Git 跟踪的文件，`--staged` 读取暂存内容。未跟踪的新文档不能靠空暂存区的扫描验证。`--check-identity` 还会单独核验提交身份，身份错误与正文问题要分开处理。
- 检查双语切换、相对链接、图表代码围栏和实际渲染。`check_i18n_docs.py` 只检查目标文件等基本条件，仍须核对章节锚点、源码行和参数拼写。
- 修改网站时另跑 `python website/build.py`。涉及发布范围时核对 [贡献说明](../CONTRIBUTING.md)、[发布清单](OPEN-SOURCE-READINESS.zh-CN.md) 与[开发记录模板](DEVELOPMENT-HISTORY.zh-CN.md#template)。不要跳过提交钩子。

### 新增命令、移动函数或拆分测试后

源文件前面只增加一行，链接仍能点开，却可能落在错误的分支。下面的独立脚本从仓库根目录运行，读取源码与两份索引，核对命令是否漏列、分发分支行号及测试清单。它不会打开用户数据。当前输出应为 `OK: 48 commands, 56 suites, EN + zh-CN`。如果参数注册或分发写法改变，也要调整脚本的匹配方式。

```python
from pathlib import Path
import re

def read(path):
    return Path(path).read_text(encoding="utf-8")

main = read("lindy_assistant/__main__.py")
names = sorted(re.findall(r'sub\.add_parser\("([\w-]+)"', main))
tests = sorted(p.name for p in Path("tests").glob("test_*.py"))
assert names and tests

for suffix in (".md", ".zh-CN.md"):
    guide = read("docs/DEVELOPER-HANDOFF" + suffix)
    section = guide.split('id="commands"')[1].split('id="change"')[0]
    pairs = re.findall(
        r'\[`([\w-]+)`\]\(\.\./lindy_assistant/__main__\.py#L(\d+)\)', section
    )
    assert sorted(name for name, _ in pairs) == names
    for name, line in pairs:
        assert f'if args.cmd == "{name}":' in main.splitlines()[int(line) - 1], name

    index = read("docs/TESTING" + suffix)
    section = index.split('id="suites"')[1].split('id="triage"')[0]
    assert sorted(re.findall(r'\.\./tests/(test_\w+\.py)', section)) == tests
print(f"OK: {len(names)} commands, {len(tests)} suites, EN + zh-CN")
```

发布前还要抽查算法段落中的函数行号与算例。中文离线手册是固定版本的快照。修改正文或源码后，以双语 Markdown 和实际运行结果为准。若重新分发 HTML，须同步章节、命令帮助、源码节选与测试索引，并断网验证搜索和跳转。

[开发交接目录](DEVELOPER-HANDOFF.zh-CN.md) · [算法算例](ALGORITHMS.zh-CN.md#exercise) · [数据流程](DATA-FLOW.zh-CN.md)
