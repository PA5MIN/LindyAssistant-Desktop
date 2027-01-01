[English](TESTING.md) · [简体中文](TESTING.zh-CN.md)

# Regression tests and troubleshooting

[Developer handoff](DEVELOPER-HANDOFF.md) · [Quick checks](#quick) · [Revision lab](#lab) · [56 suites](#suites) · [Triage](#triage) · [Separate evaluations](#p1d) · [Pre-commit](#checks)

For `v0.7.1`, run from the repository root with Python 3.10+. Use fictional material, temporary directories and local mocks. Keep personal graphs out of development fixtures and never commit paths, identifiers, databases or logs from actual output.

<a id="quick"></a>
## 01 Quick checks

```sh
python scripts/demo.py --lang zh-CN --json
python scripts/demo.py --lang en --json
python tests/test_p0_loop.py
python tests/test_p3_3.py
python tests/test_p3_3_4.py
```

Both demos should pass 9/9 and remove their temporary stores. The last three scripts check the minimal loop, compact retrieval and ranking, and topic repainting plus isolation protection. Then select focused suites using the [index](#suites).

Full regression follows [CI discovery](../.github/workflow-templates/ci.yml) with a fresh process per file. Run the block as a Python script from the repository root. Run a failed file directly for assertion details. Avoid `-O` because it disables Python assertions.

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

Count files in the current tree. `v0.7.1` has 56 scripts with potentially multiple checks per script. CI specifies Python 3.10 and 3.13 on Ubuntu and Windows, and 3.12 on macOS. Normal CI avoids model downloads. See the separate [manual workflow](../.github/workflow-templates/semantic-verify-manual.yml) for real model verification.

<a id="lab"></a>
## 02 Reproduce a revision conflict in a temporary store

Run this self-contained Python script. It creates one fictional page, uses an absolute launcher path and temporary arguments throughout, and leaves production graph registration untouched. Each command runs in its own process. Two sequential writes with the same expected revision simulate a late second writer. Expect `OK`. For actual process contention see [`test_p3_3_2.py`](../tests/test_p3_3_2.py).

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

Three checks matter here. Preview leaves the data directory absent. A saved candidate stays out of ordinary `recall`. After the stale writer is rejected, the first writer's revision 2 survives. Break at [`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332), [`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) and [`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871).

<a id="suites"></a>
## 03 Pick tests by change area

Each file appears in one group even when coverage spans several. A revocation change, for example, needs A for rules, C for dependencies, D for evidence, E for recall and F for migration. The `p` and `v` names record origins. Historical cases still test the current release.

### A　Environment, installation and privacy (7)

| Suite | Primary scenario |
|---|---|
| [`test_query_no_init.py`](../tests/test_query_no_init.py) | Queries leave missing stores untouched |
| [`test_cross_platform_v071.py`](../tests/test_cross_platform_v071.py) | Native and legacy paths, Unicode, installer links and worker keys |
| [`test_i18n_v040.py`](../tests/test_i18n_v040.py) | Language selection, Skill structure, both demos and installer |
| [`test_usability_and_prefs.py`](../tests/test_usability_and_prefs.py) | Zero-config demo, opt-in preference backups and legacy restore flag |
| [`test_privacy_check.py`](../tests/test_privacy_check.py) | Positive and negative privacy fixtures and prohibited artifacts |
| [`test_permission_consistency.py`](../tests/test_permission_consistency.py) | Damaged or unexpectedly missing rules, looser flags and repair |
| [`test_permission_and_checkpoint_rc.py`](../tests/test_permission_and_checkpoint_rc.py) | Sparse narrowing and consistent redaction of checkpoint lists and details |

### B　Files, references and incremental scans (10)

| Suite | Primary scenario |
|---|---|
| [`test_p0_loop.py`](../tests/test_p0_loop.py) | Minimal loop, path isolation, reference changes and durable corrections |
| [`test_p0_enhanced.py`](../tests/test_p0_enhanced.py) | Nested references, parent changes, moves and missing targets |
| [`test_p1.py`](../tests/test_p1.py) | Parser boundaries, scope regressions and scale |
| [`test_p1_5.py`](../tests/test_p1_5.py) | Multiline embeds, cross-graph names, reverse dependencies and future schema |
| [`test_p1_6.py`](../tests/test_p1_6.py) | Legacy tables, external config, downgrades, read failure and scan cost |
| [`test_p1_6_1.py`](../tests/test_p1_6_1.py) | Editing only the consumer preserves edges. Full versus incremental parity |
| [`test_p3_0.py`](../tests/test_p3_0.py) | Subdirectories, default graphs, spaces in paths and collisions |
| [`test_p3_0_1.py`](../tests/test_p3_0_1.py) | Exclusion precedence on collision and protected correction recovery |
| [`test_v070_admission.py`](../tests/test_v070_admission.py) | Shared admission, preview, cache invalidation and evidence_pack |
| [`test_knowledge_reliability_v041.py`](../tests/test_knowledge_reliability_v041.py) | Avoid false cascades when grants expand. Separate primary and composite changes |

### C　Learning, indirect dependencies and reading (14)

| Suite | Primary scenario |
|---|---|
| [`test_p2_0.py`](../tests/test_p2_0.py) | Minimal guided learning from core pages |
| [`test_p2_1.py`](../tests/test_p2_1.py) | Missing-reference recovery, discovery filtering and invalidation |
| [`test_p2_2.py`](../tests/test_p2_2.py) | Bad fingerprint, source scope, principle approval, exceptions and corrections |
| [`test_p2_3.py`](../tests/test_p2_3.py) | Incomplete pages, invalid block IDs, multiple queries and changed conditions |
| [`test_p2_4.py`](../tests/test_p2_4.py) | Indirect scope, correction identity, budgets, read routing and old tables |
| [`test_p2_4_1.py`](../tests/test_p2_4_1.py) | Block references, nested content and ordinary navigation links |
| [`test_p2_4_2.py`](../tests/test_p2_4_2.py) | Primary-only dependency guard, trial and cache isolation |
| [`test_p2_4_3.py`](../tests/test_p2_4_3.py) | Indirect permissions across scans, restarts and renewed grants |
| [`test_p3_2.py`](../tests/test_p3_2.py) | Independent primary candidates, partitions, lookup cache and batch reads |
| [`test_p3_2_1.py`](../tests/test_p3_2_1.py) | Post-scan edits, missing blocks or pages, collisions and JSON budgets |
| [`test_progressive_graph_learning.py`](../tests/test_progressive_graph_learning.py) | Page expansion, cycles, fan-out, budgets and resumption |
| [`test_v050_relation_index.py`](../tests/test_v050_relation_index.py) | Multi-format Markdown, alias groups, relation queries and large graphs |
| [`test_v051_decoupled_index.py`](../tests/test_v051_decoupled_index.py) | Local indexing grants, discovery, cooldown and revocation |
| [`test_v060_research_prep.py`](../tests/test_v060_research_prep.py) | Incremental diff, pagination, shared references, goal changes and handoff |

### D　Evidence, revisions and retraction (10)

| Suite | Primary scenario |
|---|---|
| [`test_p3_3_1.py`](../tests/test_p3_3_1.py) | Evidence roles, block conflicts, deduplication, concurrency and tiny budgets |
| [`test_p3_3_2.py`](../tests/test_p3_3_2.py) | Full IDs, mandatory expected revision, omitted fields and conflicts |
| [`test_p3_3_3.py`](../tests/test_p3_3_3.py) | Correction revision, target kind and revision checks |
| [`test_p3_3_4.py`](../tests/test_p3_3_4.py) | Refresh old and new topics and guard isolated targets |
| [`test_dialogue_memory.py`](../tests/test_dialogue_memory.py) | Dialogue provenance, inference and non-destructive retraction |
| [`test_retract_consistency.py`](../tests/test_retract_consistency.py) | Post-retraction retrieval, views, revisions and repeat writes |
| [`test_subdir_image_paths.py`](../tests/test_subdir_image_paths.py) | Nested image paths and ambiguity rejection |
| [`test_visual_evidence_and_mass_missing.py`](../tests/test_visual_evidence_and_mass_missing.py) | Changed and missing images, persistent mass-missing alerts |
| [`test_visual_evidence_consistency.py`](../tests/test_visual_evidence_consistency.py) | Image deduplication conflicts and joint text/image recovery |
| [`test_final_patch_v0334.py`](../tests/test_final_patch_v0334.py) | AI inference partition, promotion protection and baseline compatibility |

### E　Retrieval, cues and optional semantics (9)

| Suite | Primary scenario |
|---|---|
| [`test_p3_3.py`](../tests/test_p3_3.py) | Compact versus full fidelity, ranking, short IDs and exclusions |
| [`test_retrieval_p0.py`](../tests/test_retrieval_p0.py) | Prefix cost, batch SQL, case backfill and omission diagnostics |
| [`test_classic_retrieval.py`](../tests/test_classic_retrieval.py) | FTS5, BM25, languages and symbols, dirty rows and fallback |
| [`test_retrieval_cues.py`](../tests/test_retrieval_cues.py) | Cue kinds, revision races, fact hashes and scoped aliases |
| [`test_active_recall.py`](../tests/test_active_recall.py) | Catalog, cards, ID expansion, conditions and budgets |
| [`test_en_abbrev_and_governance.py`](../tests/test_en_abbrev_and_governance.py) | Acronyms next to Chinese text and governance |
| [`test_phase2_cognitive_inheritance.py`](../tests/test_phase2_cognitive_inheritance.py) | Card revisions, long-query fillers and checkpoint fields |
| [`test_gen2_wp1_wp4_semantic.py`](../tests/test_gen2_wp1_wp4_semantic.py) | Modifiers, state tokens, one-hop relations and simulated semantic retrieval |
| [`test_semantic_productization.py`](../tests/test_semantic_productization.py) | Incremental sync, mock model sources, install prompts and relative pruning |

### F　Processes, backup and relocation (6)

| Suite | Primary scenario |
|---|---|
| [`test_p3_1.py`](../tests/test_p3_1.py) | Cross-process visibility, attribution, checkpoints and restore |
| [`test_p3_1_1.py`](../tests/test_p3_1_1.py) | Immediate revocation, view redaction and isolation after restore |
| [`test_p3_1_2.py`](../tests/test_p3_1_2.py) | Restored bindings, missing directories and relocation |
| [`test_knowledge_continuity.py`](../tests/test_knowledge_continuity.py) | Whole-graph moves, temporary absence and continuity |
| [`test_graph_signature_large.py`](../tests/test_graph_signature_large.py) | Large signatures, growth, shrinkage, reordering and false matches |
| [`test_backup_and_fts_identity.py`](../tests/test_backup_and_fts_identity.py) | Backup manifest, missing rules and stable FTS row identity |

<a id="triage"></a>
## 04 Troubleshooting order

### A newly saved item is missing

1. Inspect `ok`, `result`, `fact_saved` and exit status. Compare the environment, graph identity and binding from `status` with the write. Stay in the same authorized environment.
2. Confirm partition. Ordinary recall defaults to formal knowledge. Use `--candidates-only` or `--include-candidates` for candidates. `--catalog` differs. `--topic` is exact, so check spelling and layer filters.
3. Test visibility using `recall --id <FULL_ID>` with the right partition and no keywords. If still missing, check authorization, sources, image state, retraction or supersession in the [state table](DATA-FLOW.md#state). Keep existing access restrictions in place.
4. If only keyword retrieval fails, isolate that path in a synthetic environment with `--cards --semantic off --explain`. Check terms, `why`, `cf` and [Stage C](ALGORITHMS.md#search). Then compare the optional semantic path and inspect `semantic_status`.
5. Compare `matched_count`, `returned_count`, `omission_reason`, result limit and character budget. Expand to inspect conditions and exceptions. Cards and shared-source hints alone cannot establish a conclusion.

### Interpret the exit code in command context

| Symptom | Check first | Safe action |
|---|---|---|
| `rc=0` with pages missing from a batch | Top-level success permits individual failures or pagination | Inspect `results`, `coverage`, `has_more` and `next_cursor` |
| `rc=2` with `rules_unreadable` or `rules_missing_unexpectedly` | Cannot verify current rules | Stop affected reads and inspect approved rules and backups. Restoring or saving rules needs authorization |
| `rc=2` with `revision_conflict` or `cue_rev_conflict` | Stale version, with separate counters for facts and cues | Fetch current `revision` or `cue_rev` and reconcile before resubmitting |
| `rc=2` with `source_changed_on_disk_rescan_required` | File changed after scan | In an isolated environment where writes are allowed, rescan, reread and reselect evidence and fingerprint |
| `rc=3` from `scan` with `partial` | Read failure or mass absence | Check `warnings`, sync, mounts and encoding. Do not infer a need to delete facts or rebind graphs |
| `rc=3` from `ingest` / `correct` with `fact_saved=true` | The fact committed before inline cue failure | Keep the ID, inspect `cue-list` and retry only `cue-set`. Avoid resubmitting the fact |
| `rc=4` from single `read` with `not_found` | Missing file or alias owned elsewhere | Check admission, name, `alias_matches` and the location cache. For `ambiguous` resolve the collision before reading |
| `graph_binding_unverified` / `confirmation_required` | Pending verification, original directory still exists or insufficient evidence | Review [identity checks](ALGORITHMS.md#identity) and verify before proceeding. Never automatically add `--force` |

<a id="p1d"></a>
## 05 Retrieval evaluations and a reproduced length discrepancy

The following scripts are separate from regular regression suites. Compare before and after results in the same environment.

```sh
python scripts/eval_retrieval_quality.py
python scripts/eval_layered_recall.py --scales 1000 --hot-iters 3
python scripts/bench_retrieval.py --scales 1000 --hot-iters 3 --cli-iters 1
python scripts/eval_p1d_acceptance.py
```

| Script | What it measures | Limits |
|---|---|---|
| [`eval_retrieval_quality.py`](../scripts/eval_retrieval_quality.py) | Retrieval with aliases, cues or multiple phrasings on one synthetic corpus | 30 tuning and 90 evaluation queries used during development, with some prewritten rewrites |
| [`eval_layered_recall.py`](../scripts/eval_layered_recall.py) | Catalog, cards, expansion and compact payload costs | Three iterations here are a smoke check. Increase sample size for statistical comparisons |
| [`bench_retrieval.py`](../scripts/bench_retrieval.py) | Warm calls, cold starts, rebuilds, writes and memory | Record Python, SQLite, scale and repetitions. Separate RSS from peak Python allocations |
| [`eval_p1d_acceptance.py`](../scripts/eval_p1d_acceptance.py) | Section A has 20 deterministic checks, B evaluates prewritten rewrites | C does not run live GUI behavior. See check 17 below |

**Local reproduction on 2026-12-29, macOS arm64, Python 3.12.16.** The last command exited 1. Section A scored **19/20** with only `17_tiny_budget_with_many_candidates` failing. All 56 regular suites passed independently.

- The [assertion](../scripts/eval_p1d_acceptance.py#L233) expects `budget.returned_chars <= 120` and at least 35 omissions for `--cards --candidates-only --max-chars 120`.
- The [selector](../lindy_assistant/knowledge.py#L3962) measures the compact card payload. The [CLI](../lindy_assistant/__main__.py#L3797) then includes diagnostics and relation hints and recomputes full response length. On this run the dictionary containing only `candidates` serialized to 97 characters. The full response was 756 characters and 41 items were omitted. Treat these as observations, not permanent expected values.
- The [business-layer test](../tests/test_active_recall.py) checks payload size and the [CLI test](../tests/test_gen2_wp1_wp4_semantic.py) checks the full output. Measure the selection budget and final response length separately. Before changing the CLI contract, review client expectations and synchronize implementation, bilingual reference and tests. This documentation change preserves both the runtime and assertion.

**Desktop follow-up on the same Mac.** The preceding paragraph records the pre-fix baseline. [Card serialization](../lindy_assistant/knowledge.py) now fits the final response. The original acceptance assertion passes unchanged. Sections A and B yielded 20/20 and 10/10 respectively. Section C was not run. The desktop adds nine `tests/test_desktop_*.py` suites to the original 56. [Native UI and bundle checks](DESKTOP.md#architecture) run separately against temporary libraries.

<a id="checks"></a>
## 06 Pre-commit checks

```sh
python scripts/setup_check.py
python scripts/check_i18n_docs.py
python scripts/privacy_check.py --all
python scripts/privacy_check.py --staged --check-identity
```

- `--all` traverses tracked files and `--staged` reads staged blobs. An empty index diff cannot verify new untracked docs. `--check-identity` separately verifies author and committer. Distinguish identity and content errors.
- Check language switches, relative links, diagram fences and rendered output. `check_i18n_docs.py` covers basics such as target file existence. Verify heading anchors, source lines and option spelling separately.
- For website edits also run `python website/build.py`. For releases review [contributing](../CONTRIBUTING.md), [readiness](OPEN-SOURCE-READINESS.md) and the [log template](DEVELOPMENT-HISTORY.md#template). Keep commit hooks enabled.

### After adding commands, moving functions or splitting tests

Even a one-line edit can leave a working link pointed at the wrong branch. Run the standalone script below from the repository root. It reads source and both indexes to check command coverage, dispatch lines and test inventory without opening user data. Expect `OK: 48 commands, 56 suites, EN + zh-CN` at this baseline. Adjust the patterns if command registration or dispatch changes.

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

Spot-check the function links and executable examples in the algorithms guide before release. The offline Chinese handbook captures a fixed version. After changes, consult the bilingual Markdown and running code. When redistributing the HTML, refresh chapters, help output, source excerpts and test entries together, then check search and navigation offline.

[Developer directory](DEVELOPER-HANDOFF.md) · [Algorithm examples](ALGORITHMS.md#exercise) · [Data workflows](DATA-FLOW.md)
