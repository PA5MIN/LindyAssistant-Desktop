[English](ALGORITHMS.md) · [简体中文](ALGORITHMS.zh-CN.md)

# Core algorithms and worked examples

[Developer handoff](DEVELOPER-HANDOFF.md) · [Scope](#scope) · [Location and expansion](#expand) · [Invalidation](#incremental) · [Batch reading](#prep) · [Relations](#relations) · [Retrieval](#search) · [Scoring](#score) · [Fusion](#hybrid) · [Budgets](#budget) · [Identity](#identity) · [Runnable example](#exercise)

This guide follows the `v0.7.1` implementation. Constants, thresholds and ordering apply to that baseline. Examples use fictional inputs. Complexity estimates describe where work accumulates, without implying particular latencies or model costs.

<a id="scope"></a>
## 01 Scope evaluation in two steps

[`classify_page`](../lindy_assistant/scope.py#L59) evaluates a logical page name against one rule set. It checks equality or substring matches against `exclude_pages`, then prefixes in `exclude_prefixes`, followed by explicit `catalog_only`, `core`, `progressive`, `reference` and finally the default `catalog_only`. Avoid repeating a page across different grant lists in a single file.

| Result | Catalog | AI body access | Distillation source |
|---|:---:|:---:|:---:|
| `core`, `progressive` | Yes | Yes | Yes |
| `reference` | Yes | Yes | No |
| `catalog_only` | Yes | No | No |
| `exclude` | No | No | No |

[`merge_rules`](../lindy_assistant/scope.py#L91) combines persistent and per-call rules. Restriction lists are combined and restricted pages removed from distillable sets. If the caller supplies `core_pages` or `progressive_pages`, intersect the distillable sets and retain `core` only on both sides. With restrictions alone, keep the remaining existing grants.

Suppose A and B are persisted as core, and C as progressive. Each row below starts independently from that state.

| Call rules | A | B | C | Reason |
|---|---|---|---|---|
| `{"reference_pages":["A"]}` | `reference` | `core` | `progressive` | Only A is narrowed |
| `{"core_pages":["A","C"]}` | `core` | `catalog_only` | `progressive` | B leaves the intersection and C cannot be upgraded |
| `{"core_pages":[]}` | `catalog_only` | `catalog_only` | `catalog_only` | An explicit empty set differs from omission |

`ScopeRules.from_dict` records that distinction in `_has_explicit_allow`. Enforce scope on direct reads, indirect expansions, aliases, counts, caches and derived views. `exclude` always wins. File discovery, local indexing, AI body access and persistent distillation each require their own decision.

<a id="expand"></a>
## 02 Locating files and expanding references

**Admission.** [`classify_dir_admission`](../lindy_assistant/admission.py#L224) rejects links, immutable system directories, applicable internal directories and user exclusions before descending. `keep_dirs` matches exact relative paths and cannot override these earlier checks. Suspect backups, nested vaults and AI exports can be flagged for review. File checks include suffixes, hidden files, cloud placeholders, links and duplicate hard links. Disguised binary Markdown has an additional read-time check.

**Lookup.** [`build_page_index`](../lindy_assistant/locator.py#L92) walks `pages/`, `journals/` and configured sections recursively. A page key uses the filename stem. Journals add `journals/`. Thus `pages/spring/Log.md` and `pages/autumn/Log.md` collide. [`PageIndex.resolve`](../lindy_assistant/locator.py#L65) checks exact keys before NFC fallback, returning `ambiguous` on multiple candidates. The v2 cache checks graph, root, admission hash and directory modification times. A valid location cache says nothing about whether body text changed.

**Expansion.** [`expand_text`](../lindy_assistant/parser.py#L217) recursively processes page embeds, block embeds and block references. A path-local `seen` prevents cycles. Branches share an expansion counter. Defaults are depth 4, 64 expansions and a text truncation threshold of 8,000 characters per expansion call. [`_load_missing_targets`](../lindy_assistant/__main__.py#L160) separately allows up to 128 additional pages by default.

| Input | Content returned | Material in the composite fingerprint |
|---|---|---|
| Ordinary `[[page]]` | Keep the link | Link syntax already belongs to the primary text. No target body added |
| Block reference `((<BLOCK_ID>))` | Target block text, recursive | Owning page, parent chain and block text |
| Block embed | Target block with subtree, recursive | Includes the subtree as well |
| Page embed | Target page, recursive | Entire target page text |

Truncation warnings take precedence as `truncated`. Missing, restricted, over-depth, over-budget, cyclic or ambiguous references can produce `partial`. With no such warnings expansion is `complete`. `primary_only` from `--no-expand` and `outline_only` from `--outline` identify separate read modes.

<a id="incremental"></a>
## 03 Fingerprints, incremental scans and reverse invalidation

[`compute_page_fingerprint`](../lindy_assistant/fingerprint.py#L10) starts SHA-256 with primary text. It deduplicates block IDs with embeds winning over references, sorts those IDs, and adds the material above. It deduplicates and sorts embedded page names, using a marker for missing targets. The fingerprint takes the first 16 hex characters. `primary_fingerprint` uses only newline-normalized primary text encoded as UTF-8 and the same digest length. Without content dependencies the values can coincide. Their roles remain distinct.

The [scan branch](../lindy_assistant/__main__.py#L1490) first compares scope, `mtime_ns` and `size_bytes`. It skips unchanged metadata in eligible prior states. `--force-recheck` rechecks text, while `--recheck-images` covers images. A same-size replacement with a preserved timestamp can defeat the metadata fast path.

```text
A uses a block in B, and B embeds C
Forward validation      A → B → C      Check contributing sources before writing
Reverse invalidation    C → B → A      Find consumers affected by an edit to C
Ordinary page link      D → [[C]]      Navigation alone contributes no body
```

[Forward and reverse traversals](../lindy_assistant/store.py#L431) use visited sets. The forward traversal retains the strongest role per page. The reverse traversal finds transitive consumers excluding the root itself. Adjacency-list work depends on reachable vertices and edges. This implementation also queries SQLite per visited page, so SQL count and indexing matter.

| [Comparison](../lindy_assistant/__main__.py#L1568) | Scan behavior |
|---|---|
| Previously cataloged page receives body access | Record `newly_authorized_pages` and avoid treating the grant as a primary edit |
| Primary fingerprint changes, or the change branch lacks an old primary fingerprint | Add to `primary_changed` and propagate through reverse dependencies |
| Primary matches, only the composite fingerprint changes or is filled from null | Add to `expanded_only_changed`, recheck defined evidence scope and avoid a new cascade next round |
| Temporary disappearance | Separate missing-file and reverse suspension logic. While at least 5 body pages are tracked and at least 50% are missing, report `mass_missing_detected` with scan exit 3 |

An edit to C may require checking A and B's composite fingerprints. An item based independently on A's primary text can remain usable if all explicit primary fingerprints match and scope and image checks pass. Full evidence relying on C needs verification. Revocation takes the [isolation path](DATA-FLOW.md#state) regardless of a matching hash.

<a id="prep"></a>
## 04 Reducing duplicate material in batch reads

[`prepare_research_batch`](../lindy_assistant/prep.py#L595) resolves eligible unique aliases and deduplicates canonical pages before optional one-hop discovery, knowledge summaries and image checks. `overview` extracts an outline. `focused` tests case-folded query terms of length at least two against heading paths and block text. `deep` returns body text. `incremental` compares coverage history.

1. [Block splitting](../lindy_assistant/prep.py#L76) preserves fences, tables, headings and indented list children. Anchors use an explicit block ID when available, otherwise a heading-path digest and ordinal within the heading. The coverage cache stores hashes, anchors and coverage state without copying note text.
2. A matching primary fingerprint with a complete prior read, sufficient reference coverage and no changed goal can yield `unchanged_skip`. When no knowledge was distilled, watch for `skip_warning`. A changed goal hash triggers `goal_changed_reread`.
3. The [diff algorithm](../lindy_assistant/prep.py#L467) returns `first_read` without block history. Fall back to full text if either side has fewer than 3 blocks, matched anchors number less than half the old anchor count, or changed blocks exceed 40% of current blocks. Deletions are counted separately. A complete match may skip. Otherwise emit added or modified blocks with heading context. Two changed blocks out of five are exactly 40%. Three trigger full fallback.
4. Edits involving negation or correction, conditions or exceptions, numbers, units or dates raise review signals. Recheck image-to-text associations even if image bytes match. [Pagination](../lindy_assistant/prep.py#L220) prefers safe boundaries, advancing at a newline or character boundary with a split flag for oversized blocks. Resume with `next_cursor` instead of inferring position from output length.
5. `--expand` shares a UUID's block through `shared_blocks` with usage contexts. Inspect unexpanded refs and budget truncation. `evidence_pack` only covers returned pages, separating corrections, existing items and stale items. Ordinary existing summaries are capped at 20.

<a id="relations"></a>
## 05 Related pages, aliases and the independent relation index

[`discover_candidates`](../lindy_assistant/discovery.py#L27) aggregates page links, page embeds, block references, block embeds and reverse dependencies across all allowed starting pages. Sort by distinct starting pages descending, then distinct link types descending and page name ascending before applying `max_candidates`. Repeating the same link type on one page cannot inflate either count.

[`build_or_update_relation_index`](../lindy_assistant/relation_index.py#L811) uses the multi-format Markdown path. `catalog` lists files, `metadata` extracts headers and `structure` parses structure. Additional local indexing grants can apply to eligible default-unlisted pages. Explicit catalog-only pages stay locked. Discovery metadata exposure separately checks `expose_indexed_metadata`. No body permission means no snippets. No indexing grant overrides `exclude`.

- **Maintenance.** Compare cached file metadata, index level, permissions and policy digest. A no-change sweep can update the timestamp and skip global recomputation. Changed files commit in batches of 500 by default. Rebuild alias groups and ref resolution when necessary. Automatic refresh reloads persisted policy and defaults to a 10-second cooldown. Read-only mode, a missing index and a busy lock have separate skip reasons.
- **Live resolution.** [`resolve_target_in_index`](../lindy_assistant/relation_index.py#L1449) finds direct path or name hits and alias declarations, then performs deduplicated breadth-first traversal over currently exposable pages and aliases. Hidden intermediates must never bridge groups. Coexisting direct and alias matches, stubs and multiple owners have distinct outcomes. `index-prefer` only records a preference.
- **Three meanings of alias.** Note aliases locate pages. `query_aliases` rewrites one query in global or topic scope without recursion. `knowledge_cues.alias` supplies a retrieval term for an item. Changing one leaves the others independent.

<a id="search"></a>
## 06 Retrieval dispatch and FTS5

[`recall`](../lindy_assistant/__main__.py#L3425) validates flags, environment and graph. `--catalog` has a separate [SQL aggregation path](../lindy_assistant/knowledge.py#L4083) without body fetches and includes candidate awareness by default. Ordinary queries, cards and compact results default to formal items. `--topic` filters by exact match.

```mermaid
flowchart TD
    Input["recall"] --> L0["--catalog · aggregate topics and counts"]
    Input --> Collect["_collect_allowed_knowledge"]
    Collect --> ID["ID · primary key or prefix range"]
    Collect --> FTS["Query · FTS5 / BM25"]
    Collect --> Browse["No query · browse by kind"]
    Collect --> Scan["FTS unavailable · batch scan facts"]
    ID --> Filter["State, all sources, images and live permissions"]
    FTS --> Filter
    Browse --> Filter
    Scan --> Filter
    Filter --> Rank["Partition, score fields and sort"]
    Rank --> Payload["Full results, compact or cards"]
    Payload --> Fusion["Optional semantic fusion for non-ID card queries"]
```

[`_collect_allowed_knowledge`](../lindy_assistant/knowledge.py#L2871) prefetches sources, images, cues and page states in batches. A required source failing a check removes the entire item even if FTS matched it. Apply excluded IDs, formal or candidate partition, layer and query criteria. Browse prioritizes corrections and principles before other kinds. Layer inference starts with explicit `layer:` notes, then looks at kind, topic and title, allowing unclassified records.

### 6.1 Tokenization and candidate generation

[`tokenize_for_fts`](../lindy_assistant/search_index.py#L93) keeps one- and two-character Chinese runs intact and turns longer runs into adjacent overlapping bigrams. “盆土排水” yields “盆土”, “土排”, “排水”. Exact long Chinese phrases require adjacency. Symbol-bearing terms become `x_` plus lowercase UTF-8 hex, so `C++` yields `x_632b2b`. The index can also keep eligible alphanumeric subwords. Quoting prevents words from executing as FTS operators.

[Expression building](../lindy_assistant/search_index.py#L184) combines aliases of a concept with OR. The retrieval order is as follows.

1. Prefer AND across multiple groups. A separate prefetch handles active matching corrections.
2. If the pool has room, continue with OR, deduplicating by knowledge ID. BM25 streams 250 rows per batch. Check the target pool size after filtering. An early cutoff on raw hits could starve permitted results.
3. Stage C runs only if earlier passes yielded no usable results. Four to six Chinese characters can use non-overlapping bigrams joined with AND. Longer runs of at least seven characters split on filler terms before overlapping bigram extraction. Preserve negation, comparison and order, but modifiers like “不能” or “之前” alone cannot trigger loose fallback. A further guard suppresses weak single-term hits for long questions.

[`ensure_fts_synced`](../lindy_assistant/search_index.py#L729) checks tables, triggers, build status, version and `fts_dirty`. A clean index returns immediately. Sync at most 500 dirty IDs individually. Rebuild above that, or repair if tables, triggers or the version require it. A `SAVEPOINT` protects an outer transaction. Sync failure permits a batched scan of facts. The primary FTS query joins through `fts_rowid_map` to avoid tying stable IDs to implicit business-table row numbers.

**Check both row identity paths.** [Streaming retrieval](../lindy_assistant/search_index.py#L879) maps the FTS row to a stable `knowledge_id` before joining facts. The [manual-correction pre-pass](../lindy_assistant/knowledge.py#L3313) still joins on `k.rowid = f.rowid` in this version. Exercise both paths after row reordering or a rebuild, especially with a large ordinary hit set. The [row identity suite](../tests/test_backup_and_fts_identity.py) covers mapping recovery and lookup. This observation describes the code paths. It does not establish a wrong retrieval result.

<a id="score"></a>
## 07 Reranking after BM25

BM25 orders the candidate stream. Python scores eligible matches again on a separate scale. Compare [FTS weights](../lindy_assistant/search_index.py#L27) and [`_score_single_query_fields`](../lindy_assistant/knowledge.py#L726).

| Field | BM25 weight | Python per-term coefficient multiplied by `w` | Whole-phrase bonus |
|---|---:|---:|---:|
| Title | 8 | 5 | 6 |
| Topic | 3 | 2.5 | 0 |
| Condition / exception, two columns | 3.5 / 3.5 | 2.5 each | 2 total if either matches |
| Body | 2 | `1.5 + 0.4 × min(count − 1, 2)` | 3 |
| Source page | 1.5 | 1 | 0 |
| Alias cue | 4 | 2.5 | 3.5 |
| Phenomenon cue | 1.8 | 1.2 | 1.8 |
| `confusable` | Omitted | 0 | 0 |

- [Term weights](../lindy_assistant/knowledge.py#L600) are 1 for an original term, 0.7 for a query alias, 0.35 for a bigram from a long Chinese term and 0.25 for that bigram's alias. Multiple synonyms of a concept count once toward group coverage. A phrase bonus cannot qualify an item without a term hit.
- Covering `g` groups with `p` groups having a term of weight 0.7 or higher adds `2 × max(g − 1, 0) + 1.5 × p`. Multiple phrasings score independently. With `m` matching phrasings, take the best score plus `min(1.5, 0.5 × (m − 1))` to bound rewrite inflation.
- [Final adjustments](../lindy_assistant/knowledge.py#L864) give a match on an explicitly preferred layer 4 points. Otherwise inferred case intent adds 4 or map intent adds 3. With no target layer, `judgment` adds 0.5 and `map` adds 0.25. A manual correction adds 1. Queries sort by descending score, then kind priority, layer, title and ID.
- **Worked example.** Query “排水” matches only the title “检查排水” of an `experience` on the `judgment` layer. Phrase 6 + title term 5 + primary group 1.5 + default layer 0.5 = **13.0**. The [runnable example](#exercise) checks this directly.

Cue validation normalizes whitespace and edge punctuation and deduplicates per kind. Each kind allows up to 12 cues of length 2–120, with filters for generic terms and apparent secrets. [`compute_fact_hash`](../lindy_assistant/cues.py#L52) hashes title, content, condition JSON and exception JSON separated by newlines. Substantive changes stale existing cues. A timestamp alone leaves them intact.

<a id="hybrid"></a>
## 08 Optional semantic retrieval and RRF

The [hybrid CLI branch](../lindy_assistant/__main__.py#L3599) runs for `--cards` with queries, no specific IDs, semantic mode enabled and a suitable runtime. It obtains keyword results first and attempts semantic enhancement. There is no implicit model download. The fusion example below needs no actual model.

1. [Chunking](../lindy_assistant/semantic.py#L785) uses one `full` chunk for up to 280 characters of combined title, content, conditions and exceptions. Longer items use body chunks of at most 320 characters, default stride 272 and overlap 48. A separate `cond_exc` chunk preserves conditions and exceptions. Each chunk carries the title.
2. [Sync](../lindy_assistant/semantic.py#L986) compares instance, graph, model and revision, chunk scheme and dimension, then encodes changes by fact hash. Pre-query sync handles up to 16 items. Inspect `semantic_sync.partial` and `remaining_items` for backlog. A synchronized index saves passage encoding. A real semantic query still needs query encoding.
3. [Search](../lindy_assistant/semantic.py#L1140) computes allowed IDs before ranking, fetches vectors in batches of 400 IDs, and skips stale hashes. Dot products of normalized vectors give similarity. Take the maximum across chunks per item, then across queries. Default thresholds are 0.50 for BGE-M3 and 0.86 for E5. The CLI retrieves up to `max(30, 4 × limit)` per query vector. Dot-product work scales with allowed chunks times dimension.
4. [Relative pruning](../lindy_assistant/semantic.py#L1206) activates only at a top score of at least 0.65, using `max(model threshold, top score − 0.12)`. Keyword hits stay protected. With BGE-M3 and a top score of 0.80, a semantic-only 0.66 is pruned while a keyword-backed 0.52 survives.
5. [Reciprocal rank fusion](../lindy_assistant/semantic.py#L1229) ranks from 1, counts an ID once per list and assigns zero for absence. Defaults give `RRF(d) = Σ 1 / (60 + rank(d))`. Break ties by keyword rank, then ID. Re-fetch authorized cards, sort each partition by fused order, then apply final quantity and character limits.

For an independent example, keywords rank A, B and semantics rank B, C. B receives `1/62 + 1/61 ≈ 0.03252`, A receives `1/61 ≈ 0.01639`, C receives `1/62 ≈ 0.01613`. The order is **B, A, C**. A high rank warrants verification of negation, conditions, exceptions and corrections.

<a id="budget"></a>
## 09 Short IDs, budgets and interpretation

[`_compute_short_id_map`](../lindy_assistant/knowledge.py#L253) sorts unique IDs. The longest shared prefix can be found among adjacent IDs. Choose `max(8, previous common prefix + 1, next common prefix + 1)`, capped at full length. Sorting costs `O(n log n)` for fixed-length IDs. A subset needs only relevant prefix buckets. Disambiguation must respect authorization. Short IDs are for lookup. Ambiguity yields `ambiguous_id`. Retrieve the full ID before writing.

[Card and compact recall](../lindy_assistant/knowledge.py#L3766) use separate formal and candidate target pools of `max(200, 10 × limit)` in mixed mode without explicit IDs. Those targets are checked by batch after filtering. With `matched_count_is_lower_bound`, the count is a lower bound.

The [selector](../lindy_assistant/knowledge.py#L383) tries whole items in rank order, skipping oversized entries and continuing. With reservation enabled, no explicit layer, at least four non-corrections selected and some omissions, it tries one-for-one tail swaps for cases and, in browse mode, maps. Protect the first hit and corrections. A candidate cannot displace a formal item. For positive query scores, a replacement needs at least half the victim's score. Re-measure and restore rank order after swaps.

| Entry | Default character budget | Interpretation |
|---|---:|---|
| `--catalog` | 1,200 | Counts the catalog JSON. Separate `payload_chars` and full `returned_chars`. Reports `min_budget_for_empty` when even the empty structure cannot fit |
| `--cards` | 2,000 | `serialize_card_response` fits the full compact JSON after adding hints. It drops whole cards if necessary. Only the explicit `budget_too_small` diagnostic can exceed the budget. |
| `--compact` / ordinary recall | 8,000 | Each measures its own representation. Compact results share sources and notes. Explicit ID expansion can attach `rel` later at the CLI. Length fields vary across modes |
| `resume` | Daily 1,800 / deep 5,000 | Two trimming passes first protect section floors, then remove more if necessary. The handoff wrapper can add environment and task data |

Inspect `omission_reason`, `omitted_by_layer`, `omitted_critical` and `suggest_expand` to distinguish no match, quantity limits and character limits. Character counts are not billed model tokens. See [the P1-D discrepancy](TESTING.md#p1d) for a measured example of payload versus response length.

<a id="identity"></a>
## 10 Graph and visible-state identity

**Relocation.** A [structural signature](../lindy_assistant/graphs.py#L29) sorts logical keys and computes a catalog digest. For each key, take 12 hex characters of SHA-256 and keep the smallest 128 sorted hashes. Identical catalog digests score 1. v2 samples otherwise use `|A∩B| / |A∪B|`. For legacy v1 with a full candidate key set, multiply old-sample containment by the smaller-to-larger page count ratio.

[`relocate_graph`](../lindy_assistant/graphs.py#L350) rejects a structural score below 0.6 when an old signature exists. It checks up to 30 previously cataloged body samples and rejects a match ratio below 0.5 when samples exist. Block UUID overlap is diagnostic without a separate threshold. A different still-existing old path or absence of content samples requires confirmation. Structure alone cannot establish identity.

**Session changes.** [`compute_visible_state_token`](../lindy_assistant/resume.py#L109) sorts visible item IDs, revisions, states, kinds, topics, update times, stale flags and image metadata, plus checkpoint IDs, revisions, states and redaction flags. Include graph ID and rules hash and take the first 16 hex characters of SHA-256 over compact JSON. In-place revisions can change the token without changing counts. Cue-only edits are outside the direct inputs.

<a id="exercise"></a>
## 11 Runnable examples

Start Python 3.10+ from the repository root and paste the code below. It calls computation-only functions and requires no DB, graph or model. Expect `OK`. Names beginning with an underscore are implementation details. Recheck them alongside tests after upgrades.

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

[Developer directory](DEVELOPER-HANDOFF.md) · [Data workflows](DATA-FLOW.md) · [Regression tests](TESTING.md)
