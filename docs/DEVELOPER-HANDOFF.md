[English](DEVELOPER-HANDOFF.md) · [简体中文](DEVELOPER-HANDOFF.zh-CN.md)

# Lindy Assistant developer handoff

**Baseline**　[`v0.7.1`](../lindy_assistant/__init__.py) · Python 3.10+ · SQLite schema `11` · [FTS index `4`](../lindy_assistant/search_index.py) · [relation index `1`](../lindy_assistant/relation_index.py) · GPL-3.0-only

Start with the [garden walkthrough](#first-run). Then open the [command index](#commands) and jump to the branch you need. For a missing result, trace when the item became invisible before investigating the ranking formula.

## Guide directory

| Question | Start here | What it covers |
|---|---|---|
| How do I navigate the code? | [Tree](#tree), [module map](#modules), [48 command branches](#commands) on this page | Entry points, owners and adjacent checks |
| What persists, and when does it expire? | [Data model and workflows](DATA-FLOW.md) | Files, table keys, transactions, state transitions, revocation, handoff and restore |
| Why did a page or search result disappear or change rank? | [Algorithms and worked examples](ALGORITHMS.md) | Admission, references, fingerprints, incremental updates, aliases, FTS5, reranking, RRF and budgets |
| What led to this design? | [Development history and decisions](DEVELOPMENT-HISTORY.md) | Traceable changes, tradeoffs, compatibility constraints and a log template |
| What should I run after a change? | [Regression tests and troubleshooting](TESTING.md) | 56 suites by failure mode, reproductions, exit codes and pre-release checks |

<a id="first-run"></a>
## 01 Follow one candidate through the system

Run these commands from the repository root. Use a Python 3.10+ interpreter for `python` throughout this guide. On macOS or Linux this may be `python3`. The core needs only the standard library and SQLite. The CLI works without a client, a Skill installation or a model.

```sh
python --version
python scripts/setup_check.py
python LindyAssistant/run_lindy.py --help
python scripts/demo.py --lang en --json
```

The setup report's `ok` checks Python, the Skill file and launcher. Inspect `client_links` separately for installed clients. Expect `ok=true`, `passed_steps=9`, `recalled_candidates=1` and `temp_dir_cleaned=true` from the demo. Each call starts a fresh process with the same temporary `--data-root` and fictional gardening material. The demo cleans up its store on exit. A `--trial` store persists across invocations.

Follow `_run_cli` and `main` in [`scripts/demo.py`](../scripts/demo.py). These five breakpoints cover the nine checks. The last check spans two CLI invocations.

| Steps | Break here | Expected change |
|---|---|---|
| 1–3 Environment, registry, rules | [`inspect_env_state`](../lindy_assistant/paths.py#L263) → [`register_graph`](../lindy_assistant/graphs.py#L161) → [`rules-set`](../lindy_assistant/__main__.py#L2322) | `doctor` leaves a missing store untouched. Registration and scope rules persist across processes |
| 4–6 Scan, read the primary text, deny access | [`scan`](../lindy_assistant/__main__.py#L1220) → [`read`](../lindy_assistant/__main__.py#L1885) | The authorized page supplies `primary_fingerprint` for the write. Denial must expose no restricted contents |
| 7 Save “Check drainage before fertilizing” | [`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332) → [`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) | The demo uses an independent primary-only candidate linked to its supporting block. A new process can see the fact after commit |
| 8 Retrieve in another process | [`_recall_compact_or_cards`](../lindy_assistant/knowledge.py#L3766) | `--candidates-only --compact` returns one entry in `candidates`. Plain `recall` defaults to the formal partition |
| 9 Save and resume | [`save_checkpoint`](../lindy_assistant/checkpoints.py#L46) → [`show_checkpoint`](../lindy_assistant/checkpoints.py#L277) | The first checkpoint references the knowledge ID and starts at `revision=1`. Display rechecks current permissions |

> Use the [synthetic suites](TESTING.md#suites) for reproductions. Keep original notes, attachments and external tools read-only. For a custom fixture, create an empty temporary directory outside the repo and pass the same `--data-root` to every data command. Omitting the environment option may select a production store.

<a id="tree"></a>
## 02 Repository tree

```text
<PROJECT_ROOT>/
├── LindyAssistant/                    Host workflow and launcher
│   ├── SKILL.md                       One contract with bilingual triggers
│   ├── LEARNING_GUIDE{,.zh-CN}.md     Learning method, load one language per session
│   └── run_lindy.py                    Resolve the physical repo and load the package
├── lindy_assistant/                   Standalone local runtime
│   ├── __init__.py · __main__.py       Versions, arguments and command dispatch
│   ├── paths.py · fsutil.py · i18n.py  Paths, file locking and language
│   ├── graphs.py · scope.py            Graph identity and permissions
│   ├── admission.py · locator.py       File admission and page lookup
│   ├── parser.py · fingerprint.py      Outlines, expansion and dependency hashes
│   ├── md_parse.py · relation_index.py Multi-format syntax and relation indexing
│   ├── discovery.py · prep.py          Related pages and batch reading
│   ├── store.py · knowledge.py         SQLite schema and knowledge operations
│   ├── images.py · cues.py             Image evidence and sparse retrieval cues
│   ├── search_index.py · resume.py     Full-text index, overview and one-hop relations
│   ├── semantic.py · semantic_worker.py Optional offline semantic retrieval
│   ├── checkpoints.py · backup.py      Task state and migration
│   └── tools.py · adapters/            Optional tools and read-only adapters
├── scripts/                           Installer, checks, demos and retrieval evaluations
├── examples/                          Fictional graphs, rules and a tool template
├── tests/                             Directly executable test_*.py files and fixtures
├── docs/                              Bilingual guides, changelog and artwork
├── website/                           Separate static site, src/ builds to dist/
├── .github/workflow-templates/ · .githooks/    CI, Pages, manual model checks and commit hook
└── install.sh · install.ps1            Platform wrappers around scripts/install.py
```

The similarly named directories have different roles. [`run_lindy.py`](../LindyAssistant/run_lindy.py) resolves its physical location, adds the repository root to `sys.path`, and calls [`__main__.main`](../lindy_assistant/__main__.py#L499). A client can link to the capitalized folder. Running it still depends on the lowercase package beside it. [`_main_impl`](../lindy_assistant/__main__.py#L516) extracts `--lang` before building the subparsers. Edit [`i18n.py`](../lindy_assistant/i18n.py) for localized messages and preserve JSON keys, enums and error codes.

<a id="modules"></a>
## 03 Module map and data direction

```mermaid
flowchart TD
    Host["Host AI using the Skill / terminal user"] --> CLI["run_lindy.py → __main__.py"]
    CLI --> Guard["Paths, graph binding, scope"]
    Guard --> Read["Admit, locate, read and expand"]
    Notes["Original notes and attachments · read only"] --> Read
    Read --> Scan["Scan state, dependencies and fingerprints"]
    Scan --> DB[("state.db")]
    Guard --> Write["Ingest, revise, correct and retract"]
    Write --> DB
    DB --> Views["Topic Markdown"]
    DB --> Index["Derived search indexes"]
    Guard --> Query["Recall / dynamic overview"]
    DB --> Query
    Index --> Query
    Guard --> Task["Checkpoint JSON"]
    Task --> Query
    Query --> Out["Results filtered under current rules"]
```

Arrows represent data or control flow. A scan updates page state and may invalidate existing knowledge. The host or caller decides what to distill and submits it through a write command. Recall reads facts from SQLite independently of topic Markdown.

| Change | First code to read | Check alongside it |
|---|---|---|
| System paths, isolation, registration | `resolve_paths` in [`paths.py`](../lindy_assistant/paths.py) and `resolve_graph_arg` in [`graphs.py`](../lindy_assistant/graphs.py) | `instance_id`, `graph_id`, restored bindings, atomic replacement and short locks in [`fsutil.py`](../lindy_assistant/fsutil.py) |
| What can be found, read or distilled | [`admission.py`](../lindy_assistant/admission.py) → [`locator.py`](../lindy_assistant/locator.py) → [`scope.py`](../lindy_assistant/scope.py) | Rule merging, collisions, relation metadata, checkpoints, images, derived files and counts |
| Markdown syntax | `parse_markdown_outline` / `expand_text` in [`parser.py`](../lindy_assistant/parser.py) and `parse_document` in [`md_parse.py`](../lindy_assistant/md_parse.py) | The first serves content expansion, the second multi-format relations. New body dependencies also affect [`fingerprint.py`](../lindy_assistant/fingerprint.py) and [`store.py`](../lindy_assistant/store.py) |
| Related pages and batch reading | [`discovery.py`](../lindy_assistant/discovery.py), [`prep.py`](../lindy_assistant/prep.py), [`relation_index.py`](../lindy_assistant/relation_index.py) | Ambiguous aliases, shared blocks, page boundaries, coverage and `evidence_pack` |
| Evidence, revisions, retraction | [`knowledge.py`](../lindy_assistant/knowledge.py) → [`images.py`](../lindy_assistant/images.py) / [`cues.py`](../lindy_assistant/cues.py) | CLI disk validation, transactions, old topic rendering, index sync and visibility |
| Retrieval | [`search_index.py`](../lindy_assistant/search_index.py) → [`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871) → [`resume.py`](../lindy_assistant/resume.py) | ID lookup, browse and FTS fallback paths, partitions, L0 catalog and one-hop links |
| Offline semantic search | [`semantic.py`](../lindy_assistant/semantic.py) and [`semantic_worker.py`](../lindy_assistant/semantic_worker.py) | Missing or switched model, idle release, permission prefiltering, stale vectors and fallback. Keep ML imports optional |
| Tasks or backup | [`checkpoints.py`](../lindy_assistant/checkpoints.py) and [`backup.py`](../lindy_assistant/backup.py) | Free-text redaction, version conflicts, snapshot consistency, empty-target restore and rebinding |
| External tools | [`tools.py`](../lindy_assistant/tools.py), [`tine.py`](../lindy_assistant/adapters/tine.py), [`quickkv.py`](../lindy_assistant/adapters/quickkv.py) | Distinguish configured, existing, executable and functionally verified. See [tool extensions](EXTENDING-TOOLS.md) |
| Release and installation | [Installer](../scripts/install.py), [CI](../.github/workflow-templates/ci.yml), [website build](../website/build.py) | [Site guide](../website/README.md), bilingual content, stable tags and placeholders in [`config.example.json`](../config.example.json) |

<a id="commands"></a>
## 04 CLI command index

Each command links to the executing `if args.cmd == …` branch in [`__main__.py`](../lindy_assistant/__main__.py). Line references target `v0.7.1`. If lines move, search by command name for dispatch and `sub.add_parser` for arguments, then compare the [CLI reference](CLI-REFERENCE.md) with `<command> --help`.

| Area | Execution branches | Follow into |
|---|---|---|
| Environment | [`status`](../lindy_assistant/__main__.py#L982) · [`doctor`](../lindy_assistant/__main__.py#L1051) | `paths.inspect_env_state` · `tools.probe_tools` |
| Graphs | [`graph-list`](../lindy_assistant/__main__.py#L1119) · [`graph-add`](../lindy_assistant/__main__.py#L1135) · [`graph-default`](../lindy_assistant/__main__.py#L1147) · [`graph-remove`](../lindy_assistant/__main__.py#L1157) · [`graph-relocate`](../lindy_assistant/__main__.py#L1167) | `graphs.resolve_graph_arg` · `graphs.relocate_graph` |
| Tools | [`tool-status`](../lindy_assistant/__main__.py#L1178) · [`tool-set`](../lindy_assistant/__main__.py#L1192) · [`tool-locate`](../lindy_assistant/__main__.py#L1199) · [`tine-doctor`](../lindy_assistant/__main__.py#L2296) · [`qkv-search`](../lindy_assistant/__main__.py#L1204) | `tools.probe_tools` · `adapters/` |
| Scope | [`rules-set`](../lindy_assistant/__main__.py#L2322) · [`rules-show`](../lindy_assistant/__main__.py#L2359) | `scope.merge_rules` · `knowledge.sync_rules_revocation` |
| Files and pages | [`scan`](../lindy_assistant/__main__.py#L1220) · [`discover`](../lindy_assistant/__main__.py#L2307) · [`read`](../lindy_assistant/__main__.py#L1885) · [`read-batch`](../lindy_assistant/__main__.py#L2180) · [`image-hash`](../lindy_assistant/__main__.py#L1853) | `locator.build_page_index` · `prep.prepare_research_batch` |
| Knowledge | [`ingest`](../lindy_assistant/__main__.py#L2530) · [`correct`](../lindy_assistant/__main__.py#L2721) · [`retract`](../lindy_assistant/__main__.py#L2821) | `knowledge.ingest_l2_item` · `knowledge.record_manual_correction` |
| Retrieval | [`recall`](../lindy_assistant/__main__.py#L3425) · [`resume`](../lindy_assistant/__main__.py#L3199) · [`cue-set`](../lindy_assistant/__main__.py#L3117) · [`cue-list`](../lindy_assistant/__main__.py#L3151) · [`index-rebuild`](../lindy_assistant/__main__.py#L2850) | `knowledge._collect_allowed_knowledge` · `search_index.ensure_fts_synced` |
| Relations | [`index-auth`](../lindy_assistant/__main__.py#L2873) · [`index-build`](../lindy_assistant/__main__.py#L2948) · [`index-status`](../lindy_assistant/__main__.py#L2974) · [`index-query`](../lindy_assistant/__main__.py#L2985) · [`index-prefer`](../lindy_assistant/__main__.py#L3073) | `relation_index.build_or_update_relation_index` · `relation_index.resolve_target_in_index` |
| Models | [`semantic-status`](../lindy_assistant/__main__.py#L3323) · [`semantic-decline`](../lindy_assistant/__main__.py#L3333) · [`semantic-install`](../lindy_assistant/__main__.py#L3340) · [`semantic-import`](../lindy_assistant/__main__.py#L3351) · [`semantic-verify`](../lindy_assistant/__main__.py#L3357) · [`semantic-switch`](../lindy_assistant/__main__.py#L3363) · [`semantic-remove`](../lindy_assistant/__main__.py#L3404) | `semantic.get_semantic_status` · `semantic.install_model` |
| Vectors and worker | [`semantic-rebuild`](../lindy_assistant/__main__.py#L3370) · [`semantic-idle`](../lindy_assistant/__main__.py#L3410) · [`semantic-unload`](../lindy_assistant/__main__.py#L3417) | `semantic.sync_semantic_index` · `semantic_worker.unload_worker` |
| Checkpoints | [`task-save`](../lindy_assistant/__main__.py#L2402) · [`task-list`](../lindy_assistant/__main__.py#L2441) · [`task-show`](../lindy_assistant/__main__.py#L2470) | `checkpoints.save_checkpoint` · `checkpoints._apply_checkpoint_visibility` |
| Migration | [`backup-export`](../lindy_assistant/__main__.py#L2504) · [`backup-verify`](../lindy_assistant/__main__.py#L2520) · [`backup-restore`](../lindy_assistant/__main__.py#L2525) | `backup.export_backup` · `backup.restore_backup` |

Three similar commands serve different stores. `index-rebuild` rebuilds knowledge FTS, `index-build` builds page relations, and `semantic-rebuild` syncs knowledge vectors. Run `scan` when you need to check freshness of note evidence.

<a id="change"></a>
## 05 Make a first change

1. **Reproduce.** Pick the closest [test](TESTING.md#suites). Record the input, exit status, key fields and which files changed. Use fictional data only.
2. **Locate the responsible layer.** For a missing candidate, confirm graph and permissions, item state and partition, then visibility by ID. Only then compare tokenization, scoring and budgets. See [triage](TESTING.md#triage).
3. **Add a control case.** A new expansion syntax needs an allowed target, a restricted target, a changed target and a cycle. Testing only the success path misses reverse invalidation and access checks.
4. **Update the contract.** When options, configuration or behavior change, update guides in both languages, examples and tests. Review the [Skill](../LindyAssistant/SKILL.md) and [glossary](GLOSSARY-AND-I18N.md). The database and derived indexes carry independent versions.
5. **Leave a record.** [`PROGRESS.md`](../PROGRESS.md) covers current state. The [development log](DEVELOPMENT-HISTORY.md#template) explains motivation, implementation and checks. [`DECISIONS.md`](../DECISIONS.md) preserves durable tradeoffs. The [changelog](CHANGELOG.md) explains released changes to users. Follow the [verification checklist](TESTING.md#checks) before release.

**Maintainer links**　[Repository rules](../AGENTS.md) · [Charter](../PROJECT_CHARTER.md) · [Architecture](ARCHITECTURE.md) · [Permissions](PERMISSIONS.md) · [Knowledge model](KNOWLEDGE.md) · [Migration](MULTI-AGENT-AND-MIGRATION.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md)
