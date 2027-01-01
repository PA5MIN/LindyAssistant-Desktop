[English](DATA-FLOW.md) · [简体中文](DATA-FLOW.zh-CN.md)

# Data model and workflows

[Developer handoff](DEVELOPER-HANDOFF.md) · [Storage](#storage) · [Schema](#schema) · [Side effects](#effects) · [Scan and read](#scan) · [Fact writes](#write) · [State and recovery](#state) · [Handoff and migration](#handoff)

**Keep three identities separate.** `instance_id` identifies a store, `graph_id` partitions its graphs, and `knowledge_id` identifies a revisable item. A topic move preserves the full knowledge ID. Titles, topics, page names and short IDs are unsuitable as update keys.

<a id="storage"></a>
## 01 Storage locations

[`resolve_paths`](../lindy_assistant/paths.py#L161) considers an explicit data directory, trial mode, bootstrap settings and platform defaults. Choose one of `--data-root` or `--trial` for development. A custom data root defaults to its own `cache/` unless an existing `config.json` overrides it. Model storage is resolved separately via `LINDY_MODEL_ROOT`, `model_root` or the OS default. User data, cache and model roots are rejected inside the source tree.

| Location | Owner and consumers | Consequence of loss or rebuilding |
|---|---|---|
| `<GRAPH_DIR>/pages/`, `journals/` and attachments | Original note software, read-only to Lindy | Back these up separately. The knowledge archive omits originals |
| `<DATA_ROOT>/instance.json`, `graphs.json` | [Paths](../lindy_assistant/paths.py) and [registry](../lindy_assistant/graphs.py) | Instance, default graph, path bindings, signatures and verification status. Preserve identity when moving a graph |
| `<DATA_ROOT>/rules/<graph_id>.json` | `rules-set` and [scope](../lindy_assistant/scope.py) | Complete persisted rules per graph. Missing after configuration differs from never configured |
| `<DATA_ROOT>/state.db` | [`store.py`](../lindy_assistant/store.py), [`knowledge.py`](../lindy_assistant/knowledge.py) | SQLite owns facts, evidence, corrections and cues. Scanning notes cannot recreate those judgments |
| `<DATA_ROOT>/checkpoints/<task_id>.json` | [`checkpoints.py`](../lindy_assistant/checkpoints.py) | Independently versioned task progress. The filename uses task ID and the contents associate a graph |
| `<DATA_ROOT>/config.json` | Tool, model, indexing and admission preferences | Omitted from backups by default. Recheck tool paths and index grants on a new machine |
| `<DATA_ROOT>/knowledge/` | [`render_l2_markdown`](../lindy_assistant/knowledge.py#L1274), `write_l1_topic_map` | L2 topic views can be rendered again. L1 topic maps have a separate writer. Editing a view cannot update the database |
| `<CACHE_ROOT>/page_index_<graph_id>.json`, `read_coverage_<graph_id>.json` | [Locator](../lindy_assistant/locator.py), [batch prep](../lindy_assistant/prep.py) | Path and directory validation versus coverage, anchors and hashes. Neither proves a fact was saved |
| `<CACHE_ROOT>/relations_<graph_id>.sqlite`, `semantic_vectors_<graph_id>.sqlite` | [Relations](../lindy_assistant/relation_index.py), [semantic search](../lindy_assistant/semantic.py) | Page syntax relationships versus vectors for knowledge chunks. Both are rebuildable and private |

Storage L1 / L2, retrieval stages L0–L3 and content layers `map` / `judgment` / `case` are independent. For example, a case stored in SQLite can surface on an L1 card and be expanded at L2.

<a id="schema"></a>
## 02 SQLite data dictionary

Read [`__schema_version__`](../lindy_assistant/__init__.py) and the [DDL](../lindy_assistant/store.py#L32) together. Historical helpers `_create_v4_tables` and `_migrate_to_v4` now handle **v11**. The main store's application tables follow in primary-key order within each row.

| Table | Primary key | Role |
|---|---|---|
| `meta` | `key` | Versions, rule digests and persistence markers, FTS build flags and cue metadata health |
| `catalog_state` | `graph_id, page` | Page scope, status, completeness, mtime_ns, size_bytes, two fingerprints and last_error |
| `block_index` | `graph_id, block_id, page` | Block UUID to page lookup. Recheck page permission before reading |
| `dependencies` | `graph_id, src_page, dst_page, dst_block_id, is_embed` | Content edges point from consumer to source. A page embed has an empty block ID |
| `unresolved_refs` | `graph_id, src_page, missing_ref, ref_kind` | Sources waiting for a target to reappear on a later scan |
| `knowledge_items` | `knowledge_id` | Facts, topic, kind, status, conditions, exceptions, revision, evidence scope, supersession and provenance |
| `knowledge_sources` | `knowledge_id, graph_id, source_page, source_block_id` | One primary source, additional evidence or automatic dependencies. The key excludes role |
| `image_evidence` | `knowledge_id, graph_id, relative_path` | Source page and block, file size, timestamps, content hash and evidence status |
| `knowledge_cues` | `cue_id` | Unique (knowledge_id, cue_kind, cue_norm), cue status and corresponding fact_hash |
| `knowledge_cue_meta` | `knowledge_id` | Monotonic cue_rev survives clearing all cues |
| `manual_corrections` | `graph_id, page` | Legacy compatibility. Current corrections live in knowledge_items |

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

These are logical relationships. Python validation and transactions maintain consistency. Do not rely on SQLite cascades. The dialogue source `__dialogue__` has no Markdown page. Join ordinary sources to the catalog on both graph and page. Check graph identity even when titles match across stores.

**Three index structures complement the tables.** In the main store, [`knowledge_fts`, `fts_rowid_map` and `fts_dirty`](../lindy_assistant/search_index.py#L327) serve keyword retrieval. The separate relation DB stores [`pages`, `aliases`, `alias_groups`, `tags`, `blocks`, `refs`, `attachments` and related tables](../lindy_assistant/relation_index.py#L214). In the vector DB, [`semantic_meta` and `semantic_vectors`](../lindy_assistant/semantic.py#L936) use `(knowledge_id, chunk_idx)` to distinguish chunks. See [algorithms](ALGORITHMS.md) for refresh conditions.

### Opening, migration and locks

- [`open_store`](../lindy_assistant/store.py#L302) can create directories and a DB. It sets WAL and a 5,000 ms busy timeout, checks the version and required columns, and refuses newer schemas. Before migrating it uses `Connection.backup()` to write `.bak-v<N>`. Table changes, backfill and version updates run in a transaction with rollback on failure. Legacy corrections with no graph assignment stay isolated.
- Initialization and migration can backfill the maximum `cue_rev` per item. A v11 store already initialized but missing `knowledge_cue_meta` reports `cue_meta_unavailable_restore_from_backup`. Empty cues may reflect an earlier clear, so resetting the revision to zero would lose history.
- JSON and topic writers use same-directory temporary files, flushing and `os.replace` from [`fsutil.py`](../lindy_assistant/fsutil.py). Exclusive lock files coordinate operations that need serialization. No transaction spans SQLite and multiple files. On failure check the fact, index, view and checkpoint independently.

<a id="effects"></a>
## 03 What can a command write?

| Call | Boundary |
|---|---|
| `status`, `doctor`, `graph-list`, `rules-show`, `task-list`, `task-show` | Leave missing directories and databases uninitialized. Start with `initialized` and `env_state` |
| `scan --preview --details` | Builds an in-memory directory for admission diagnostics and returns before saving a page index or opening the store |
| `scan`, `discover` | Ordinary scans update caches, pages, dependencies and item states. `discover` opens the store and can create a DB even for a list of suggestions |
| `read`, `read-batch`, `index-query` | May update locator or coverage caches or refresh an existing relation DB. `--read-only` suppresses the relevant cache writes and refreshes. Combine `--coverage-status --read-only` for coverage inspection |
| Cross-page expansion in `read` | The [expansion branch](../lindy_assistant/__main__.py#L2111) can still call `open_store` on an existing DB. Suppressing cache writes does not guarantee SQLite `mode=ro`. Use `--no-expand --read-only` to inspect primary text alone |
| `recall` | Leaves a missing DB absent and does not write knowledge facts. Existing stores go through `open_store`, allowing schema checks, migration and FTS maintenance. Card queries may update vectors when semantic retrieval is ready |
| `resume` | Uses `mode=ro` on an existing store without scanning notes or running inference. `--with-handoff` can attach a checkpoint and targeted compact recall |
| `rules-set`, `ingest`, `correct`, `retract`, `cue-set`, `task-save` | Persist changes. Distinguish permission, fact, cue and task writes and obtain the corresponding authorization |

<a id="scan"></a>
## 04 From files to evidence

[`resolve_graph_arg`](../lindy_assistant/graphs.py#L462) resolves a default graph, registered name, alias or explicit path. Unverified restored bindings block ordinary use. [`_load_effective_rules`](../lindy_assistant/__main__.py#L434) distinguishes absent, invalid and additional narrowing rules. Readers checking the persistence marker can detect unexpected rule loss. Never substitute a looser temporary rule file for damaged rules.

1. [`scan`](../lindy_assistant/__main__.py#L1220) builds a new `PageIndex`. It handles name conflicts, explicit exclusion and temporary absence separately. Missing files may reflect a sync or mount problem, so the scanner preserves state for verification.
2. Skip eligible pages with unchanged metadata and permissions. Read the rest and update `block_index` before `find_sources_waiting_for` queues sources waiting for new pages or blocks. A target-only edit can resolve an earlier missing reference.
3. [`_load_missing_targets`](../lindy_assistant/__main__.py#L160) adds authorized targets on demand. [`expand_text`](../lindy_assistant/parser.py#L217) yields expanded text, dependencies and warnings. The scan persists `dependencies`, `unresolved_refs` and both primary and composite fingerprints.
4. Handle primary edits, expansion-only changes, tighter scope and read errors separately, then check tracked images and recovery candidates. Compare `changed_count`, `newly_authorized_count`, `expansion_updated_count` and `warnings` before inferring an edit. See [incremental invalidation](ALGORITHMS.md#incremental).
5. [`read`](../lindy_assistant/__main__.py#L1885) checks permissions and collisions first. `auto` reads a unique local Markdown file, with an optional Tine attempt on an admitted local miss. Even explicit `tine` cannot resolve a collision silently. `--outline` gives structure, `--no-expand` primary text. Inspect `completeness` on expanded results.
6. [`read-batch`](../lindy_assistant/__main__.py#L2180) has a basic per-page `raw` path. Mode, aliases, expansion, goals, pagination and compact options can select `prepare_research_batch`. Inspect individual `results`, `coverage`, `has_more` and `next_cursor`. Top-level success can include page-level failures.

<a id="write"></a>
## 05 From evidence to a committed fact

### 5.1 Two checks and one transaction

| Point | Code | Checks and effects |
|---|---|---|
| CLI entry | [`ingest`](../lindy_assistant/__main__.py#L2530), [`_verify_live_source_freshness`](../lindy_assistant/__main__.py#L332) | Choose notes or dialogue. For notes compare disk text, location and block IDs for primary and supplied or preserved evidence. Full mode also checks recorded dependencies |
| Before writing | [`normalize_evidence_list`](../lindy_assistant/knowledge.py#L1121), [`_validate_source`](../lindy_assistant/knowledge.py#L1493) | Graph, distillation scope, state, correct fingerprint, completeness and unresolved refs. Normalize duplicate evidence and reject conflicts |
| Inside transaction | [`ingest_l2_item`](../lindy_assistant/knowledge.py#L1588) | A normal CLI write acquires `BEGIN IMMEDIATE`. Re-read scope, check target and version, sources, transitive dependencies, correction protection and promotion approval |
| Same transaction | `knowledge_items`, `knowledge_sources`, `image_evidence` | Update fact, sources and images as required. Stale affected cues and attempt FTS sync. Database failures roll back the write. Derived indexes can be rebuilt |
| After fact commit | [Rendering](../lindy_assistant/knowledge.py#L1274), [optional cue write](../lindy_assistant/__main__.py#L2690) | Re-read facts and permissions under the topic lock and refresh affected topics. Inline cues take a separate `set_knowledge_cues` call. If `fact_saved=true` retry cues only |

No filesystem transaction spans disk notes and SQLite. Direct Python calls also skip some CLI disk checks. Test both the business function and a launcher invocation with a file changed since the scan.

### 5.2 Sources and deduplication

- **Primary and supporting evidence.** Keep exactly one `primary`. Explicit additional roles are `supporting`, `condition`, `exception` and `case`. Different blocks on one page are allowed. Conflicting roles or fingerprints at one location are rejected. Code derives `embedded` and `referenced` from expanded dependencies.
- **Primary-only candidates.** `--primary-only` requires the `primary_fingerprint` from `read --no-expand` and still checks dependencies. Only `--kind candidate --primary-only --independent-primary-evidence` permits a narrow exception for independently sufficient primary text, recorded as `independent_primary_partial_page` with unverified notes. Restricted material, embedded expansion markers and promotion of incomplete evidence remain out of scope.
- **Images.** [`images.py`](../lindy_assistant/images.py) checks that an authorized page actually references the file and rejects escapes, links and ambiguous paths. It streams SHA-256 over bytes. `scan` checks file metadata first. `--recheck-images` catches same-size, same-time replacements. Visual judgments require a vision-capable host.
- **Dialogue.** `--dialogue-source` uses `__dialogue__` without fictional note blocks or images. `--dialogue-basis` distinguishes user statement, approval, AI inference and joint conclusion. The CLI screens for apparent secrets. AI inference defaults to candidate status. `user_principle` and candidate promotion require explicit approval.
- **New items.** Match graph, topic, title, content, kind, status, conditions, exceptions, primary page and fingerprint, then compare canonical evidence and image signatures. Identical inputs return the existing ID. Different evidence yields `evidence_conflict_use_revise_id`. The withdrawn-match guard prevents automatic recreation.

### 5.3 Concurrent revisions and corrections

Use `recall --id` to fetch the full 36-character `knowledge_id` and latest `revision`. Explicitly include the candidate partition where needed. Supply `--revise-id <FULL_ID> --expected-rev <N>` to revise a fact or correction. If two writers read revision 3 and one commits revision 4, the other's revision 3 request gets `revision_conflict`. Refresh the fact and reconcile the changes before retrying. Blindly incrementing the expected value defeats conflict detection.

| Input | Current behavior |
|---|---|
| Conditions, exceptions, supplemental evidence, image lists | Omitted values retain applicable prior data subject to validation. Explicit empty values clear it, e.g. `--evidence-json "[]"`. Reconfirm existing supporting evidence when changing primary location |
| `--supersedes-id` | [`correct`](../lindy_assistant/knowledge.py#L2095) preserves an omitted pointer on revision. The [`ingest` argument](../lindy_assistant/__main__.py#L677) defaults to an empty string. Storing the pointer and transitioning a prior item's state are separate operations |
| Cue updates | [`cue-set`](../lindy_assistant/cues.py#L133) maintains `cue_rev`. Once positive, `--expected-cue-rev` is required, including after clearing all cues |
| Task updates | [`task-save`](../lindy_assistant/checkpoints.py#L46) uses its own `revision`. Existing tasks require `--expected-rev`, independent of the knowledge version |

A new active **unconditional** correction without a specific target supersedes matching active non-corrections with the same graph, topic, title and primary page. An explicit target must be an eligible `active` or `candidate` non-correction in the same graph. `--conditional` skips the sweep. Merely editing a correction does not sweep other items again. Ordinary `ingest` cannot overwrite a matching active manual correction.

<a id="state"></a>
## 06 Visibility and recovery

`kind` describes the item, `knowledge_items.status` its state, `catalog_state.status` the page state, and `completeness` the read. A `complete` read by itself establishes nothing about the existence of an `active` fact.

| Event | Item state or visibility | Next check |
|---|---|---|
| Candidate or unapproved inference saved | `candidate`, separate from formal items | Promote through an approved revision after verification. Legacy active AI inferences lacking the approval marker enter the candidate partition on read |
| Valid experience or manual correction saved | `active`, subject to current visibility | Keep formal, correction and candidate labels. Check applicability and exceptions |
| Ordinary item's primary text changes, image changes or goes missing | May become `stale`. A failed source read can also block use | Reverify. Exact recovery after a temporary disappearance differs from editing text and later reverting it |
| Only expanded material changes | Recheck composite evidence. Primary-only items may remain usable with matching explicit fingerprints and valid scope | See [`_source_row_fresh_for_item`](../lindy_assistant/knowledge.py#L2490). Preserve legacy `full` scope unless explicitly changed |
| Required source revoked | [`sync_rules_revocation`](../lindy_assistant/knowledge.py#L1414) isolates affected items, syncs FTS and refreshes topics | Relaxation alone never restores them. Scan has a separate recovery branch for corrections after name conflicts resolve and all sources pass |
| Earlier conclusion superseded by an effective correction | `superseded` | No longer current. Ordinary stale propagation must preserve this state |
| Explicit retraction | [`retract_knowledge_item`](../lindy_assistant/knowledge.py#L2398) checks full ID and revision and writes `withdrawn` with a higher revision | Keeps an audit row, hides it from recall and views. Scan, rule relaxation and ordinary revisions cannot revive it |

[Scan recovery](../lindy_assistant/__main__.py#L1694) checks all text and image evidence together for eligible `stale` items. Restoring a single image is insufficient if another source remains invalid. An authorized manual correction can survive transient stale or failed reads. Revocation still isolates it.

<a id="handoff"></a>
## 07 Handoff and migration

1. [Checkpoints](../lindy_assistant/checkpoints.py#L131) store goals, completed and pending pages, knowledge references and a next step. Keep `completed` and `pending` to actual authorized page names and use `open_questions` for questions. Reads refilter pages, IDs and free text. Recheck under current permissions if `restricted_free_text` is present.
2. [`resume --with-handoff`](../lindy_assistant/__main__.py#L3266) selects the most recently updated `active`, `in_progress` or `pending` task, falling back to the latest other task. A query adds `key_items` with `limit=6` and `max_chars=2400` internally. `state_token` indicates visible changes and cannot replace a revision check.
3. [`backup-export`](../lindy_assistant/backup.py#L128) reads instance, registry, rules and checkpoint JSON before and after a SQLite snapshot, retrying up to three attempts on mismatch. The manifest records sizes, SHA-256, rule digests and versions. Default exclusions include full config, models, caches, logs, originals and derived Markdown. Keep the archive private and outside the repository.
4. [`backup-verify`](../lindy_assistant/backup.py#L293) checks format, version, paths and file hashes. [`backup-restore`](../lindy_assistant/backup.py#L370) accepts only a new or empty directory, sets `binding_verified=false` and rebuilds topics under restored rules. With `restore_partial_rebuild_failed` inspect restored data and views independently. Do not assume rollback.
5. After authorization use [`graph-relocate`](../lindy_assistant/graphs.py#L350) to verify identity. Inspect the [signature and content checks](ALGORITHMS.md#identity), then verify graph, candidates, corrections, checkpoints and attachments. Stop for confirmation on `confirmation_required` and never force an automatic merge.

[Developer directory](DEVELOPER-HANDOFF.md) · [Algorithms and examples](ALGORITHMS.md) · [Troubleshooting](TESTING.md#triage)
