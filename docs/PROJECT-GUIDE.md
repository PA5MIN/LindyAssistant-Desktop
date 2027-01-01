[English](PROJECT-GUIDE.md) · [简体中文](PROJECT-GUIDE.zh-CN.md)

# Lindy Assistant project guide

**v0.7.1** · Python 3.10+ · SQLite schema v11 · GPL-3.0-only

Start with sections 01–04 to decide whether Lindy fits your notes. Sections 05–10 cover evidence, retrieval, handoff, and deployment checks. For a hands-on walkthrough, see the [illustrated manual](ILLUSTRATED-MANUAL.md). Both editions follow the same fictional Chinese garden notes so you can compare results across languages.

## 01 What should another session be able to recover?

You once decided to water indoor plants according to soil moisture. Would the same advice work for a hydroponic plant? A useful record preserves the original statement, conditions, exceptions, and evidence. A fresh session should be able to identify the exception, say that the record is still a candidate, and explain what remains unknown.

![A source note supplies a condition (indoor plants), judgment (check moisture), and exception (ferns and hydroponics). The example does not establish a fixed interval.](assets/handbook/evidence.svg)

*Figure 1. The judgment drawn from the garden fixture still needs review.*

This approach fits long-running research, case reviews, and work that moves across AI sessions. Keep conflicting examples and later feedback alongside decisions. A checkpoint captures completed pages, questions, and the next step. The next session can use those saved results without the complete chat transcript.

## 02 Responsibilities

Lindy pairs an AI workflow specification with a local program. The CLI works on its own. To use natural-language instructions, choose an AI client that can actually run commands on the computer holding the data.

![The user sets scope, an AI follows the Skill, and the CLI reads authorized originals and writes a separate knowledge store. The user can also call the CLI directly.](assets/handbook/architecture.svg)

| Participant | Responsibility | What to check |
|---|---|---|
| User | Defines the question, authorized pages, and approved writes | Scope and proposed wording |
| Host AI and Skill | Plan the steps, compare sources, label inferences | Conditions, counterexamples, and citations |
| Local Python runtime | Locates pages, enforces scope, retrieves, writes, and exports | CLI status, errors, and revision |
| Knowledge store | Retains items, evidence links, rules, and tasks | Reopen an item or checkpoint from a fresh process |

The core uses the Python standard library and SQLite. Keep the complete repository. `SKILL.md` alone cannot run the program. The project ships no LLM, vision engine, or general PDF reader. Optional embeddings assist retrieval. Saving a record does not train the host model. A cloud AI service may process excerpts the client sends to it.

## 03 Four locations and four environments

| Location | Contents | Handling |
|---|---|---|
| `<PROJECT_ROOT>` | `LindyAssistant/`, `lindy_assistant/`, `scripts/` | Keep one complete source tree. Clients may link to the same Skill. |
| `<GRAPH_DIR>` | Markdown under `pages/` and `journals/` by default, often with attachments in `assets/` | Register the note root. Originals stay read-only and need their own backup. |
| `<DATA_ROOT>` | `state.db`, `graphs.json`, `instance.json`, `rules/`, `checkpoints/` | Keep outside the repo. SQLite is authoritative for knowledge items. |
| `<CACHE_ROOT>` | Page location, reading coverage, relations, optional vectors | Rebuildable and still sensitive. A cache cannot restore the knowledge store. |

`scripts/demo.py` cleans up its temporary directory. `--trial` persists in a separate trial environment. `--data-root "<DIR>"` selects a custom store with a default `cache/` beneath it. Choose one of the two flags. Omitting both selects the formal environment.

Windows uses `APPDATA` and `LOCALAPPDATA`, macOS uses the user Library, and Linux follows XDG conventions. Overrides and existing legacy stores can change placement. Check `env_mode`, `data_root` and `cache_root` with `status`. Use the revision commands to edit saved knowledge. Markdown under `knowledge/` is a derived view and may be regenerated.

## 04 From finding a file to learning from it

Check file admission, permission to read a body, and permission to retain a conclusion separately. The default walker descends into `pages/` and `journals/`. Additional directories require explicit configuration. Loose files at the root are outside the default search. File-based Logseq, Tine, Obsidian, and ordinary Markdown are supported within the parser's limits. DB-only Logseq cannot be used as a file vault.

`scan --preview --details` checks admission without writing state. Inspect collisions, possible backups, nested vaults, cloud placeholders, and links before scanning. Discovery grants no permission to read a body.

| Scope | Catalog | AI body access | Distill | Typical use |
|---|:---:|:---:|:---:|---|
| `core` | Yes | Yes | Yes | Initial pages |
| `progressive` | Yes | Yes | Yes | Later approved pages |
| `reference` | Yes | Yes | No | Temporary reference |
| `catalog_only` | Yes | No | No | Default for unlisted pages |
| `exclude` | No | No | No | Never read, store, transmit, echo, or count |

Actual operations still require user authorization. `rules-set` saves a complete policy. When one exists, `--rules` on an individual operation can only narrow it. `exclude_pages` matches logical page names or substrings. `exclude_prefixes` matches the start of the logical name, so it cannot generally protect a filesystem folder.

`exclude` wins across references, embeds, derived indexes, and statistics. Independent indexing grants do not widen AI body access. Scope other tools and filesystem access before querying them. See [permissions](PERMISSIONS.md).

## 05 Evidence and freshness

Each note-based item has one primary source. Add supporting evidence from the same graph when needed. Confirm the location, completeness, and freshness of every required source.

| Evidence | Record | Pause when |
|---|---|---|
| `primary` | Page and current fingerprint. Use a block ID only when the block supports the claim. | Page changed, name is ambiguous, or block is missing |
| Additional sources | `supporting`, `condition`, `exception`, or `case` | One location has conflicting roles or another graph is involved |
| Expanded material | Check references, embeds, and unresolved dependencies. Plain unexpanded links are leads. | Required content is restricted, stale, missing, or unreadable |
| Images | Track an authorized referenced file by SHA-256. Record observations separately. | No visual access, a file changed or disappeared, or its surrounding text changed |

Ordinary `read` returns a `fingerprint` covering the text and expanded dependencies. `read --no-expand` returns a `primary_fingerprint` for the unexpanded text. Keep them distinct. The `content_hash` from `image-hash` identifies bytes. Only a vision-capable host can inspect their visual meaning.

In the fixture, the block with an ID concerns yellow leaves and drainage. The watering statement and its exception occupy adjacent lines. The manual cites the page to avoid attributing the complete judgment to an unrelated block.

For `partial` or `truncated` reads, recover missing material first. A narrow [independent primary candidate](CLI-REFERENCE.md) path exists when the primary evidence independently supports the claim. Known restricted dependencies remain blocked.

## 06 Candidates, formal items, and manual corrections

`kind` describes what an item is. `status` describes how it can be used. For instance, a `manual_correction` can have `active` status. Retrieval alone tells you little about user approval.

![A candidate awaits review, an active item needs a scope check, and manual corrections are protected. Changed sources require review, revoked access isolates records, and retraction retains an audit row.](assets/handbook/lifecycle.svg)

- Search for duplicates first. Save unconfirmed conclusions with `ingest --kind candidate`, retaining conditions, exceptions, and unknowns. Repeated matches never promote a candidate.
- For dialogue, use `--dialogue-source` and identify a user statement, user approval, AI inference, or joint conclusion. The source is `__dialogue__`. Do not fabricate pages, block IDs, or image evidence. AI inference as the dialogue basis allows only `candidate` or `ai_inference`.
- Promotion to formal knowledge requires explicit approval. A `user_principle` requires `--user-approved`. Reserve `correct` for an explicit user correction. Check what it supersedes before saving.

Recheck an item if any required source becomes invalid. Revocation isolates affected items and redacts derived views. Restoring access does not automatically revive them. `retract` sets the terminal status `withdrawn`, hides the item from recall and views, and retains its audit row. This is not erasure.

## 07 From index card to source

![L0 checks the catalog, L1 selects cards, L2 expands items, and L3 checks the original evidence.](assets/handbook/recall.svg)

These levels describe query depth. The content layers `map`, `judgment`, and `case` describe different kinds of material. Go straight to `--id` for a known item.

Ordinary `recall` defaults to formal items. Use `--include-candidates` and distinguish `items` from `candidates`. The catalog includes candidates by default. `--topic` matches an exact topic and `--query` searches more broadly. Inspect card flags such as `f.cond`, `f.exc`, and `f.img`, then expand the relevant item. `f.ss` warns against treating shared sources as independent evidence.

Check `budget.omission_reason`. A `no_match` applies to the current scope, while `limit` and `budget` indicate omitted results. Full output can give a separate reason for candidates. If `omitted_critical` is positive or `suggest_expand` is true, increase the budget or request specific IDs.

Before reusing a conclusion, check matching premises, changed variables, exceptions, corrections or replacements, stale sources or images, and missing decisive evidence.

## 08 Choose a retrieval tool

| Question | Start with | Interpretation |
|---|---|---|
| What links here? | `index-status` and `index-query --read-only` | Check the index scope, authorization, and freshness |
| Where is watering discussed? | `read-batch --mode focused --query "浇水"` | Inspect nearby conditions in authorized source text |
| What decisions have I saved? | `recall --cards --include-candidates` | Expand relevant records before drawing conclusions |
| What if my wording differs? | Sparse cues or optional semantic search | Similarity can suggest leads. Check negation and exceptions. |

`index-auth` manages local relation indexing in `catalog`, `metadata`, and `structure` modes. Expanding local indexing, exposing discovery metadata, and granting body access are separate decisions. Explicit catalog-only restrictions and exclusions continue to apply.

Sparse retrieval cues include `alias`, `phenomenon_cue`, and `confusable`. The last warns of confusion and does not expand matches as a synonym. Cues have a separate `cue_rev`. Recheck them after substantive changes.

Optional offline semantic search can merge keyword and vector rankings. Confirm model, source, storage, dependencies, and consent before installing. Basic search works without downloads. The optional worker starts on demand and normally releases after 30 idle minutes. See [semantic models](SEMANTIC-MODELS.md).

## 09 Handoff, concurrent edits, and migration

Check that clients on the same machine share the intended data root and graph. `task-save` retains the goal, real page names, knowledge IDs, questions, and next step. `resume --mode daily --with-handoff` returns a read-only overview and an available checkpoint. Add `--query` for related records. Use `task-show --task-id` for a specific task.

`state_token` identifies visible state. It cannot replace a source scan or a write revision. Review `stale_sources`. If originals may have changed and scanning is authorized, run an ordinary `scan`.

| Change | Read first | Write with |
|---|---|---|
| Knowledge or correction | Full `knowledge_id` and latest `revision` from non-compact `recall --id` | `--revise-id` and `--expected-rev` |
| Existing task | Checkpoint `revision` from `task-show` | Same `--task-id` and `--expected-rev` |
| Retrieval cues | `cue_rev` from `cue-list` | `--expected-cue-rev` |

On a revision conflict, read the latest record and reconcile changes. `--agent` indicates provenance only.

Export a consistent SQLite snapshot, registry, rules, and checkpoints using `backup-export`. Back up original notes and attachments separately. The archive omits the full local config, caches, and models. Restore to a new empty directory, verify graph identity, rescan, and check a sample item and checkpoint. See [manual sections 10 and 11](ILLUSTRATED-MANUAL.md#10-export-and-verify).

## 10 Deployment acceptance

| Test | Pass condition | Still to verify |
|---|---|---|
| `python scripts/setup_check.py` | `python_supported`, `repo_has_skill_md`, `repo_has_launcher` are true | Client-specific `points_to_repo` |
| `python scripts/demo.py --lang zh-CN` | Nine steps pass, one candidate returns, and the temporary directory is removed | Your data, actual client, and any real models |
| Manual sections 03–09 | A fresh process recovers the watering exception and pending task | Human assessment of the summary |
| Manual sections 10–11 | A verified archive restores, rebinds, and returns the item and task | Independent backup of notes and attachments |

### Source map

See [version constants](../lindy_assistant/__init__.py), the [command parser](../lindy_assistant/__main__.py), and [CLI reference](CLI-REFERENCE.md). Relation index version 1 and database schema 11 are separate. For implementation details, see [admission](../lindy_assistant/admission.py), [scope](../lindy_assistant/scope.py), [material preparation](../lindy_assistant/prep.py), [knowledge](../lindy_assistant/knowledge.py), [checkpoints](../lindy_assistant/checkpoints.py), and [backup](../lindy_assistant/backup.py).

Related guides cover [installation](INSTALLATION.md), [architecture](ARCHITECTURE.md), [privacy](PRIVACY-AND-SECURITY.md), [migration](MULTI-AGENT-AND-MIGRATION.md), and [troubleshooting](TROUBLESHOOTING.md). See the [GPL-3.0-only license](../LICENSE) and [third-party notices](../THIRD_PARTY_NOTICES.md).
