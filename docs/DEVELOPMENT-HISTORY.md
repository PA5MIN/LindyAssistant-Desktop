[English](DEVELOPMENT-HISTORY.md) · [简体中文](DEVELOPMENT-HISTORY.zh-CN.md)

# Development history and decision index

[Developer handoff](DEVELOPER-HANDOFF.md) · [Timeline](#timeline) · [Decisions](#decisions) · [Compatibility](#compatibility) · [Verification](#snapshot) · [Log template](#template)

Use this record for the reason behind a change, its version and the consequences of reversing it. See [data workflows](DATA-FLOW.md) and [algorithms](ALGORITHMS.md) for present behavior and the [changelog](CHANGELOG.md) for user-facing release notes.

<a id="timeline"></a>
## 01 Timeline reconstructed from the repository

The local history reviewed runs from `6eb7caf` through `05674d9`. Commit dates do not establish the length of development. Rows for `v0.3.34` through `v0.3.37` use source versions and representative commits. From `v0.4.0` onward the snapshots follow local tags. “Commands / suites” counts `sub.add_parser` declarations and `tests/test_*.py` files in each snapshot. The counts describe the tree, without implying that every historical release was retested.

| Commit date | Version and commit | Commands / suites | Problem and change | Regression |
|---|---|---:|---|---|
| 2026-12-25 | `v0.3.34` · `6eb7caf` | 32 / 46 | First public baseline already contains scope, multiple sources, dialogue, retraction, FTS5, cues and layered retrieval. Use decisions to trace earlier design | [`final_patch_v0334`](../tests/test_final_patch_v0334.py) |
| 2026-12-25 | `v0.3.35` · `402560e` | 32 / 47 | Expose revision on L1 cards so equal-count changes are visible. Reduce filler hits for long Stage C questions | [`phase2_cognitive_inheritance`](../tests/test_phase2_cognitive_inheritance.py) |
| 2026-12-25 | `v0.3.36` · `44498f4` | 43 / 48 | Add resume, visible state token, one-hop relations and ten semantic commands. Protect negation and report stale cues | [`gen2_wp1_wp4_semantic`](../tests/test_gen2_wp1_wp4_semantic.py) |
| 2026-12-25 | `v0.3.37` · `9d06773` | 43 / 49 | Move incremental vector sync before search. Verify authorized downloads and keep models and runtime dependencies outside Git | [`semantic_productization`](../tests/test_semantic_productization.py) |
| 2026-12-25 | `v0.4.0` · `7b7652b` | 43 / 50 | Ship stdlib i18n, installer, English fixtures and paired guides. Keep machine fields stable | [`i18n_v040`](../tests/test_i18n_v040.py) |
| 2026-12-25 | `v0.4.1` · `5590788` | 43 / 51 | Prevent grant expansion from invalidating facts. Separate primary edits from recomputed expansions and check evidence scope on recovery | [`knowledge_reliability_v041`](../tests/test_knowledge_reliability_v041.py) |
| 2026-12-26 | `v0.5.0` · `41da09e` | 47 / 52 | Add multi-format parsing and a separate relation DB with index-build, index-status, index-query and index-prefer | [`v050_relation_index`](../tests/test_v050_relation_index.py) |
| 2026-12-26 | `v0.5.1` · `b7dd6f6` | 48 / 53 | Separate local indexing from body permission with index-auth. Reuse directory stats, compile rules and throttle refresh | [`v051_decoupled_index`](../tests/test_v051_decoupled_index.py) |
| 2026-12-26 | `v0.6.0` · `9612d41` | 48 / 54 | Add research prep, shared blocks, coverage hashes and boundary-aware pagination to read-batch while retaining the basic raw path | [`v060_research_prep`](../tests/test_v060_research_prep.py) |
| 2026-12-26 | `v0.6.1` · `4152a4c` | 48 / 54 | Extend the same suite for changed goals, sensitive edits, shared-block contexts and coverage pruning. File count stays unchanged | [`v060_research_prep`](../tests/test_v060_research_prep.py) |
| 2026-12-26 | `v0.7.0` · `2ec947c` | 48 / 55 | Unify admission across locator and multi-format walks. Add read-only preview, admission hash and evidence_pack | [`v070_admission`](../tests/test_v070_admission.py) |
| 2026-12-26 | `v0.7.1` · `bd34692` | 48 / 56 | Use OS-native paths with legacy compatibility, macOS NFC fallback, POSIX worker handling and cross-platform CI | [`cross_platform_v071`](../tests/test_cross_platform_v071.py) |

### Other commits worth inspecting

- **`v0.3.36` to `v0.3.37`.** `2334fa9` adjusts worker credential handoff and stale vector checks. `8576947` corrects loss of top hits from premature truncation and tightens daily overview budgeting. `476196e` adds license and third-party notices.
- **The website has a separate release path.** `0699f13` introduces the site and Pages workflow. `041f3f2` adds the release-tag check. `9e3859c` updates the site, study flow and prompts. Changes to [`website/src/`](../website/src/) require both languages. The build entry is [`website/build.py`](../website/build.py).
- **Cross-platform finalization in `v0.7.1`.** `c66931c` contains the main path and CI changes. `33bd689` fixes inline-code link detection and language selection. `c45c6e6` and `7747f67` adjust platform assertions and line-ending fixtures. For platform-specific failures start with environment paths, Unicode and LF conventions.
- **After the tag.** `94b7fb8` records D-026 and `05674d9` updates the [`FILES.md`](../FILES.md) snapshot. The runtime version stays unchanged. A release inventory represents one tree. Check `git status`, `git ls-files` and files on disk for current work.

### Four changes best understood alongside their tests

1. **v0.4.1 · Expanding access invalidated earlier conclusions.** New read access, primary edits and expansion recomputation can all change a scan. Propagating all three through reverse dependencies could repeatedly clear other fingerprints. The [scan branch](../lindy_assistant/__main__.py#L1620) separates those events, then checks evidence scope. Compare the initial, expanded-access and unchanged follow-up scans for both full evidence and independent primary candidates in the [reliability suite](../tests/test_knowledge_reliability_v041.py).
2. **v0.5.1 · Small changes incurred global maintenance costs.** The [relation index](../lindy_assistant/relation_index.py#L811) reuses file statistics and skips global recomputation when nothing changed. A [historical synthetic benchmark](CHANGELOG.md) on 13,000 pages under Windows recorded 17,630.0 ms and then 439.8 ms for a no-change scan, with an idle rerun of 298.9 ms. The access distributions differed. Avoid projecting the ratio onto personal graphs. Run both the [earlier scenario](../tests/test_v050_relation_index.py) and the [split authorization scenario](../tests/test_v051_decoupled_index.py), then check results after revocation.
3. **v0.6.1 · Same page, different research question.** A new session can inherit read coverage without saved knowledge. [`_goal_hash`](../lindy_assistant/prep.py#L590) normalizes and hashes `goal` or, if absent, `query`. A changed nonempty digest triggers `goal_changed_reread`. Check `skip_warning`, shared-block `usage_contexts` and image-context review flags in the [incremental reading suite](../tests/test_v060_research_prep.py).
4. **v0.7.1 · An upgrade could appear to lose a store.** Switching to native defaults alone could leave earlier knowledge in the old location. On POSIX, [path selection](../lindy_assistant/paths.py#L93) checks for an existing store under an explicit `APPDATA` and retains a matching legacy path. [Cross-platform tests](../tests/test_cross_platform_v071.py) cover fresh and legacy layouts. Confirm the selected root before considering restore or creating another store.

### Check the history locally

```sh
git log --reverse --date=short --format="%h %ad %s"
git show --stat 5590788
git diff v0.5.0..v0.5.1 -- lindy_assistant/relation_index.py
git log --oneline -- lindy_assistant/prep.py tests/test_v060_research_prep.py
git show v0.7.1:lindy_assistant/__init__.py
```

For example, compare `git diff v0.6.0..v0.6.1 -- tests/test_v060_research_prep.py`. Both versions have 54 suites, but the existing file gains assertions. Suite counts alone miss those changes.

<a id="decisions"></a>
## 02 Durable decisions and regression entry points

[`DECISIONS.md`](../DECISIONS.md) contains only a historical pointer for D-001 through D-015. Directly verifiable entries start at D-016. The following summaries cover documented decisions only. Early P numbers denote development phases, separate from software versions and database schemas.

| Record | Constraint to preserve | Check |
|---|---|---|
| [D-016](../DECISIONS.md#d-016) | Primary-only writes still check contributing sources. Isolate both trial data and cache | [`p2_4_2`](../tests/test_p2_4_2.py) |
| [D-017](../DECISIONS.md#d-017) | Coordinate local writers with short locks, atomic replacement, WAL and checkpoints. Author markers only indicate provenance | [`p3_1`](../tests/test_p3_1.py) |
| [D-018](../DECISIONS.md#d-018) | Separate page completeness from independent evidence. Only constrained primary candidates get the exception. Keep the locator rebuildable | [`p3_2`](../tests/test_p3_2.py) |
| [D-019](../DECISIONS.md#d-019) | Compact output changes representation only. Separate storage, content and retrieval layers. Pass aliases and seen IDs explicitly | [`p3_3`](../tests/test_p3_3.py) |
| [D-020](../DECISIONS.md#d-020) | Preserve one primary and role-specific evidence. Reject location conflicts and isolate the item if a required source is revoked | [`p3_3_1`](../tests/test_p3_3_1.py) |
| [D-021](../DECISIONS.md#d-021) | Revisions require a full ID and expected version. Refresh both topics on a move and preserve isolation on supersession | [`p3_3_4`](../tests/test_p3_3_4.py) |
| [D-022](../DECISIONS.md#d-022) | Reuse the host, Skill and tools first. Document the specific gap and maintenance cost before introducing infrastructure | [`PROJECT_CHARTER.md`](../PROJECT_CHARTER.md) |
| [D-023](../DECISIONS.md#d-023) | Use a reserved source for dialogue. Retain an audit row on retraction and keep it hidden from ordinary retrieval | [`dialogue_memory`](../tests/test_dialogue_memory.py) |
| [D-024](../DECISIONS.md#d-024) | Optimize prefix disambiguation and batch reads. Allow cases under tight budgets while protecting top results and corrections | [`retrieval_p0`](../tests/test_retrieval_p0.py) |
| [D-025](../DECISIONS.md#d-025) | Protect access to decisive conditions and corrections. Keep semantic retrieval replaceable, degrade gracefully and trim in fused order. Adopt GPL-3.0-only | [`semantic_productization`](../tests/test_semantic_productization.py) |
| [D-026](../DECISIONS.md#d-026) | Defer formal MCP and plugin development after a client study. Revisit with evidence of new capabilities or concrete needs | [`FAQ`](FAQ.md) |

D-026 describes one desktop environment on 2026-12-26. Plugin selection, host tool listing and actual model tool use are separate observations. Avoid generalizing those findings across platforms or future versions. This handoff did not repeat the client study.

<a id="compatibility"></a>
## 03 Version boundaries

| Version line | History and source | Maintainer action |
|---|---|---|
| SQLite schema | The [changelog](CHANGELOG.md) describes v8 multi-evidence and revisions, v9 images, v10 cues and v11 monotonic cue versions. The first public snapshot and every version above already use v11 | For schema changes check [`open_store`](../lindy_assistant/store.py#L302), initialization, migration, backup and old-store restore. Evaluate derived-index changes independently |
| `FTS_INDEX_VERSION="4"` | [`search_index.py`](../lindy_assistant/search_index.py) owns tokenization, columns, BM25 parameters and stable row mapping | Evaluate a version bump when changing these semantics. Test old derived tables, missing FTS5, read-only connections and dirty rows |
| `REL_INDEX_VERSION=1` | [`relation_index.py`](../lindy_assistant/relation_index.py) introduced the independent relation DB in `v0.5.0`. Authorization and refresh continued to evolve | Check schema version, policy hash, removal or downgrade cleanup and live query filtering |
| Page cache v2 and structural signature v2 | [Locator](../lindy_assistant/locator.py) validates directory and admission state. [Graph signatures](../lindy_assistant/graphs.py) support relocation | The two v2 formats are independent. Rebuild the cache as needed and preserve signature compatibility |
| `CHUNK_SCHEME="struct_v1"` | [`semantic.py`](../lindy_assistant/semantic.py) records vector model, revision, dimension and chunking | Test re-encoding and rejection of stale vectors after input or chunking changes. Preserve keyword retrieval without a model |

<a id="snapshot"></a>
## 04 Handoff verification on 2026-12-29

- **Scope.** Documented runtime baseline `05674d9` with navigation, persistence and transaction paths, algorithms, traceable decisions and test coverage. No runtime, test or database format changes.
- **Local synthetic checks.** macOS arm64, Python 3.12.16, isolated temporary environment. `setup_check.py` passed, English and Chinese demos each passed 9/9, and 56/56 independent suites passed. These observations cover this environment only.
- **Documentation checks.** Reviewed `--help` for all 48 subcommands, primary keys for 11 application tables and 12 Git snapshots. Executed the algorithm examples, conflict lab, suite runner and index checks from this handbook. The offline Chinese edition indexes 421 top-level functions, classes and class methods in the runtime package, excluding definitions nested inside functions.
- **Additional evaluations.** `eval_retrieval_quality.py` completed its synthetic regression. Layered and retrieval benchmarks ran a smoke check at 1,000 items and 3 hot iterations. The deterministic section of `eval_p1d_acceptance.py` scored **19/20**. Check 17 measures lengths on different bases. See the [reproduction](TESTING.md#p1d). These scripts are separate from the 56 regression suites.
- **Unverified.** No models were downloaded. Real model quality, private material, production third-party tools and GUI hosts were outside these checks. Distinguish the defined CI matrix from local execution.

<a id="template"></a>
## 05 Template for subsequent changes

Record enough for a contributor to reproduce a change. Add durable constraints separately to `DECISIONS.md` and update the bilingual changelog for releases. Use synthetic examples. Omit personal paths, private graph identifiers and note text.

```text
Date / version / commit or PR
Problem and smallest reproduction
Previous expectation, actual behavior and scope of impact
Chosen approach and reasons for rejecting alternatives
Command → function → table or file → returned fields
Permissions, state, old stores and derived-index compatibility
Verification environment, commands, passes, failures and untested cases
Recovery on failure and outstanding work
Updated guides, decision references and related tests
```

[Developer directory](DEVELOPER-HANDOFF.md) · [Tests and troubleshooting](TESTING.md) · [Current progress](../PROGRESS.md)
