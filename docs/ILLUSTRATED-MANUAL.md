[English](ILLUSTRATED-MANUAL.md) · [简体中文](ILLUSTRATED-MANUAL.zh-CN.md)

# Lindy Assistant illustrated manual

**v0.7.1** · For Bash or Zsh on macOS and Linux, and Windows PowerShell

Follow a single fictional example from a new store to a restored copy. To match the illustrations in the [Chinese edition](ILLUSTRATED-MANUAL.zh-CN.md), the commands use the Chinese garden fixture. Copy its page titles and queries exactly. All diagrams show the expected fields or the sample workflow. For system design, see the [project guide](PROJECT-GUIDE.md).

[Run the demo](#01-run-the-demo) · [Start the lab](#03-create-an-isolated-lab) · [Save a candidate](#06-save-and-read-back-a-candidate) · [Continue in another window](#08-continue-in-another-window) · [Back up](#10-export-and-verify) · [Use your own notes](#14-move-to-your-own-notes) · [Image check](#15-try-a-note-with-an-image-in-a-separate-trial-store) · [Troubleshoot](#17-troubleshoot)

## 01 Run the demo

Get the complete [repository](https://github.com/EllisMorrow/LindyAssistant) as a ZIP or clone it. If you already have a copy, enter the directory containing `scripts/`.

```sh
git clone https://github.com/EllisMorrow/LindyAssistant.git
cd LindyAssistant
```

Commands use `python` throughout. On macOS or Linux you may need `python3`. In PowerShell you can also try `py -3`. Use the same interpreter for all steps after checking that it is at least 3.10.

```sh
python --version
python scripts/setup_check.py
python scripts/demo.py --lang zh-CN
```

![Sample JSON fields indicate nine steps passed, one candidate was recalled, and the temporary directory was cleaned.](assets/handbook/demo.svg)

*Figure 1. Add `--json` to the demo for machine-readable results. To explore the separate English fixture, run the demo with `--lang en`.*

A top-level `ok` from `setup_check.py` confirms the Python version and essential entry files. The CLI requires no AI client link, model, or third-party library. The demo cleans up its store. [Section 03](#03-create-an-isolated-lab) creates another store that persists.

## 02 Connect a local AI client

Check that the current session can run Python on the target machine. A chat-only client can suggest commands. A client with local execution but no native Skill support can call `LindyAssistant/run_lindy.py` directly.

### Preview the link

This example targets Codex. Substitute `antigravity`, `gemini`, or `claude` as applicable. The dry run makes no changes.

```sh
python scripts/install.py --client codex --dry-run --lang zh-CN
```

Check the target for `would_link`. An existing correct link returns `already_linked`. If you see `refuse_existing_path`, inspect the existing directory and preserve its contents.

### Install only if desired

The installer links the client to the repository's `LindyAssistant/` directory via a junction on Windows or a symlink on macOS and Linux.

```sh
python scripts/install.py --client codex --lang zh-CN
python scripts/setup_check.py
```

Look for `client_links.codex.points_to_repo: true` or the equivalent field for your client. Try this request in a fresh session.

> Run the Chinese built-in demo from the Lindy Assistant repository root. Use only the fictional fixture. Report steps passed, candidates recalled, and cleanup status. Do not connect my notes or download a model.

Confirm that the client actually executed the command. You can always run [section 01](#01-run-the-demo) directly. To preview removing the link, add `--uninstall --dry-run` to the install command. See [installation](INSTALLATION.md).

## 03 Create an isolated lab

Run all subsequent commands from the project root. Bash, Zsh, and PowerShell expand `$HOME`. Windows Command Prompt uses a different syntax.

![The repository supplies the launcher, graph and rules. Under the user home, LindyLab-01 contains a store, a ZIP and a separate restored copy.](assets/handbook/folders.svg)

*Figure 2. Keep the sample originals untouched. All persistent lab output goes under one new directory.*

Make sure `$HOME/LindyLab-01` does not exist. If it does, choose an unused name and consistently replace `LindyLab-01` throughout the manual.

```sh
python LindyAssistant/run_lindy.py status --data-root "$HOME/LindyLab-01/store" --json
```

Expect `env_mode: "custom"`, `env_state: "missing_dir"`, and `initialized: false`. The check does not create the directory. Investigate other results before proceeding.

### Register just the sample graph

```sh
python LindyAssistant/run_lindy.py graph-add --path examples/demo_garden/graph --name garden --default --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py graph-list --data-root "$HOME/LindyLab-01/store" --json
```

For `garden`, check that `is_default`, `available`, and `binding_verified` are true. `config_only_no_db` is normal until the first regular scan. Keep the explicit data-root flag throughout. Omitting it can select the formal environment.

## 04 Save scope, preview, and scan

Use the fixture's scope file only on this example. `rules-set` persists a complete policy and synchronizes revocations.

```sh
python LindyAssistant/run_lindy.py rules-set --rules examples/demo_garden/rules.json --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py rules-show --data-root "$HOME/LindyLab-01/store" --json
```

Locally confirm `configured: true`, `rules_status: "ok"`, and that `core_pages` contains `盆栽浇水指南` and `季节养护备忘`. Never paste full rules or private paths into chat.

Examine admission without writing state. Look for `mode: "scan_preview"` and `read_only: true`. Review `collision_count` and suspect directories before continuing.

```sh
python LindyAssistant/run_lindy.py scan --preview --details --data-root "$HOME/LindyLab-01/store" --json
```

Once satisfied, run a normal scan. It updates SQLite and cache in the lab while leaving originals intact.

```sh
python LindyAssistant/run_lindy.py scan --data-root "$HOME/LindyLab-01/store" --json
```

| Result | Meaning |
|---|---|
| `ok: true` and `status: "ok"` | Ready to read |
| `body_loaded_count` is 2 on the first scan | Two authorized bodies were loaded. No judgment has been saved. |
| A later scan loads zero bodies | Unchanged pages may have been skipped |
| `partial` or `mass_missing_detected` | Pause writes and check paths, mounts, and synchronization |

## 05 Get the right source fingerprint

The question is whether indoor plants should be watered on a fixed schedule. Search the store for duplicates, then read the complete watering note.

```sh
python LindyAssistant/run_lindy.py recall --query "浇水" --include-candidates --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py read --page "盆栽浇水指南" --data-root "$HOME/LindyLab-01/store" --json
```

![A read response highlights scope_state, completeness, fingerprint, and expanded text. Copy the current fingerprint.](assets/handbook/read.svg)

*Figure 3. Selected fields from the sample. Replace `<FP>` with the actual value from the full read.*

Check that `scope_state` is `core` and `completeness` is `complete`. The note recommends checking moisture, flags exceptions for ferns and hydroponic plants, and gives no fixed interval. Copy the value of `fingerprint` without its JSON quotes.

For a large note, start with `--outline`. To slice unexpanded text, use `--no-expand --compact --offset 0 --limit-chars 2000` and continue from `chunk.next_offset`. For this exercise use the full read above.

## 06 Save and read back a candidate

The relevant lines span a judgment and an exception. The block with an explicit ID is about yellow leaves. Use a page-level source for the watering claim.

Replace all of `<FP>` including angle brackets, keeping the straight quotes. Each command is a single shell line even if the page wraps.

```sh
python LindyAssistant/run_lindy.py ingest --kind candidate --topic "园艺" --title "浇水看干湿" --content "按干湿决定浇水，不按固定天数。" --conditions "室内盆栽" --exceptions "喜湿蕨类与水培植物需单独维持湿度" --source-page "盆栽浇水指南" --source-fp "<FP>" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

With `ok: true`, save the full ID in `result` as `<ID>`. If you see `source_fingerprint_mismatch`, rescan, read, and recheck the content before retrying.

Replace `<ID>` with the actual 36-character knowledge ID throughout. Use a full response to verify the version.

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

| Field in `candidates[0]` | Expected |
|---|---|
| `status` and `revision` | `candidate` and `1` |
| `source_page` | 盆栽浇水指南 |
| `conditions` | 室内盆栽 |
| `exceptions` | 喜湿蕨类与水培植物需单独维持湿度 |

The empty `items` array and populated `candidates` array keep the new claim distinct from formal knowledge.

## 07 Why ordinary recall can be empty

Compare default recall with cards that include candidates in the same store.

```sh
python LindyAssistant/run_lindy.py recall --query "浇水" --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py recall --query "浇水" --cards --include-candidates --semantic off --data-root "$HOME/LindyLab-01/store" --json
```

![Ordinary recall has zero formal results. A candidate card shows the watering title, revision, and flags for conditions and exceptions.](assets/handbook/cards.svg)

*Figure 4. The second command disables semantic retrieval. The exercise needs no model.*

The card shows the title `t`, revision `r`, and flags `f.cond` and `f.exc`. Expand it with the ID from [section 06](#06-save-and-read-back-a-candidate). This read-only lookup can also accept an unambiguous short card ID.

```sh
python LindyAssistant/run_lindy.py recall --compact --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

Read `candidates[0].c`, `cond`, and `exc`. Follow `s` to the corresponding entry in `sources`. For hydroponics the exception applies, so the record cannot support a fixed watering interval. Reopen the full record before editing.

## 08 Continue in another window

Pass the full candidate ID in place of `<ID>`. The watering note is complete. The seasonal note remains to be checked for winter dormancy.

```sh
python LindyAssistant/run_lindy.py task-save --task-id garden-01 --goal "整理浇水条件" --completed "盆栽浇水指南" --pending "季节养护备忘" --knowledge-ids "<ID>" --next-step "核对冬季休眠条件" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

### Open a fresh shell or AI session

Return to the same repository and interpreter. When changing AI clients, explicitly keep the same custom data root. The following read-only call does not rescan notes.

```sh
python LindyAssistant/run_lindy.py resume --mode daily --with-handoff --query "浇水" --data-root "$HOME/LindyLab-01/store" --json
```

![The handoff bundle contains environment, overview, an available active task, and matching items when a query is provided.](assets/handbook/handoff.svg)

*Figure 5. Check `env` and `resume`, then inspect `active_task` and the `key_items` returned for the query.*

Select an exact task when several exist.

```sh
python LindyAssistant/run_lindy.py task-show --task-id garden-01 --data-root "$HOME/LindyLab-01/store" --json
```

The initial `checkpoint.revision` is 1. Before updating it, query again and supply the checkpoint's own `--expected-rev`. Use only authorized page names for `--completed` and `--pending`. Use `--open-questions` and `--next-step` for prose.

## 09 Compare the two notes

Check `stale_sources` and `rules_changed_rescan_recommended`. If sources may have changed and index updates are authorized, repeat the regular scan from [section 04](#04-save-scope-preview-and-scan).

```sh
python LindyAssistant/run_lindy.py read-batch --pages "盆栽浇水指南" "季节养护备忘" --mode focused --query "浇水" --compact --read-only --data-root "$HOME/LindyLab-01/store" --json
```

Look at `results`, `matched_blocks`, and line ranges. The sample has `coverage.returned_focused` equal to 2. Compare any `evidence_pack.existing_items` with your candidate. In this mode `--read-only` suppresses coverage writes and auto-refresh. Page location can still use cache.

```sh
python LindyAssistant/run_lindy.py read --page "季节养护备忘" --data-root "$HOME/LindyLab-01/store" --json
```

The first page advises checking moisture and names exceptions. The second says to control water and suspend concentrated fertilizer during indoor winter dormancy. First check whether this plant is dormant. Neither source gives a fixed interval or says to stop all watering in winter.

For larger batches, use `overview` for outlines, `focused` for snippets, `deep` for close reading, and `incremental` for changes. Continue from `next_cursor` using `--cursor` and the same query options. Investigate `skip_warning` and `recheck_required` before assuming coverage.

## 10 Export and verify

Preserve the original candidate and checkpoint before practicing edits. This local exercise checks recoverability. Important data also needs a backup on independent media.

![Export the store to garden.zip and verify before restoring. Migrate original notes and attachments separately, then verify the binding.](assets/handbook/backup.svg)

*Figure 6. The example notes stay in the repository throughout the exercise.*

Choose a new archive name if `garden.zip` already exists. Use the same name in [section 11](#11-restore-to-an-empty-directory-and-rebind).

```sh
python LindyAssistant/run_lindy.py backup-export --out "$HOME/LindyLab-01/garden.zip" --data-root "$HOME/LindyLab-01/store" --json
```

Check `ok` and the destination in `archive`. Export uses a SQLite snapshot and consistency checks. Avoid live synchronization of an open database. Verify the archive independently.

```sh
python LindyAssistant/run_lindy.py backup-verify --archive "$HOME/LindyLab-01/garden.zip" --json
```

Expect `status: "verified"` and `schema_version: 11`. If verification fails, retain the original store and re-export or select a known good backup. Archives contain sensitive knowledge, rules, and tasks. By default they omit raw notes, attachments, full machine configuration, caches, and models. Keep them private and out of Git.

## 11 Restore to an empty directory and rebind

Leave `store` alone and restore to a new or empty `restored` directory. Preserve any existing files if the target is wrong.

```sh
python LindyAssistant/run_lindy.py backup-restore --archive "$HOME/LindyLab-01/garden.zip" --target-data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py graph-list --data-root "$HOME/LindyLab-01/restored" --json
```

`status: "restored"` indicates restored assets. Expect `env_state: "unverified_restore"` and `binding_verified: false` even if the source path still exists.

Verify that you have the intended original note directory. For real migrations, rebind each graph to its independently moved originals.

```sh
python LindyAssistant/run_lindy.py graph-relocate --name garden --path examples/demo_garden/graph --data-root "$HOME/LindyLab-01/restored" --json
```

Proceed when `binding_verified` is true. If you get `identity_mismatch` or `confirmation_required`, compare the old and new locations and check graph identity. Do not force a binding.

```sh
python LindyAssistant/run_lindy.py scan --recheck-images --data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py recall --candidates-only --query "浇水" --data-root "$HOME/LindyLab-01/restored" --json
python LindyAssistant/run_lindy.py task-show --task-id garden-01 --data-root "$HOME/LindyLab-01/restored" --json
```

The scan should succeed. Verify the title, source, conditions, and exception from [section 06](#06-save-and-read-back-a-candidate), plus the task's next step `核对冬季休眠条件`. The lab is now complete. Sections [12](#12-revise-a-saved-judgment) and [13](#13-manual-corrections-and-retraction) are optional writes.

## 12 Revise a saved judgment

Return to `store` and preserve `restored` for comparison. If you lost the ID, use the card from [section 07](#07-why-ordinary-recall-can-be-empty) to look up the full record. With real data, obtain permission before revising anything.

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py read --page "盆栽浇水指南" --data-root "$HOME/LindyLab-01/store" --json
```

| Placeholder | Obtain from |
|---|---|
| `<ID>` | Full `candidates[0].knowledge_id` from the first command |
| `<REV>` | Latest integer `revision` of this item. Task revisions are separate. |
| `<FP>` | Current `fingerprint` from the second command. If changed, rescan and verify the original. |

```sh
python LindyAssistant/run_lindy.py ingest --revise-id "<ID>" --expected-rev "<REV>" --kind candidate --topic "园艺" --title "浇水看干湿" --content "按盆土干湿判断，不按日历浇水。" --source-page "盆栽浇水指南" --source-fp "<FP>" --agent guide --data-root "$HOME/LindyLab-01/store" --json
```

Repeat full recall. The lab revision moves from 1 to 2 with the same ID. Omitted conditions, exceptions, and supporting sources are preserved subject to revalidation. Reconfirm evidence explicitly when changing the primary source.

On `revision_conflict`, read the newest value and reconcile edits before retrying. Never guess a version or use a short ID for a write. If `stale_cues` appears, inspect `cue-list`. Cue revisions use `cue_rev`.

## 13 Manual corrections and retraction

Use [section 12](#12-revise-a-saved-judgment) to improve wording. Use `correct` for a user's explicit correction. Use `retract` to stop using a record. These examples target separate items.

### Record an explicit user statement

Here the user specifies that the exercise covers only soil-grown plants. Create a separate dialogue correction, without specifying a record to supersede.

```sh
python LindyAssistant/run_lindy.py correct --topic "园艺" --title "练习纠正" --content "这次练习只讨论土培。" --dialogue-source --agent guide --data-root "$HOME/LindyLab-01/store" --json
python LindyAssistant/run_lindy.py recall --query "练习纠正" --data-root "$HOME/LindyLab-01/store" --json
```

Verify `kind: "manual_correction"` and `source_page: "__dialogue__"`. The correction has its own ID. To change it later, first use full `recall --id`, then pass `--revise-id` and `--expected-rev` to `correct`.

### Optionally withdraw the original candidate

Skip this example to keep the candidate. `<ID>` below is the ID of `浇水看干湿`. Run the following lookup first and confirm title, source, full ID, and current revision.

```sh
python LindyAssistant/run_lindy.py recall --include-candidates --id "<ID>" --data-root "$HOME/LindyLab-01/store" --json
```

Only if you intend to withdraw the candidate, substitute that ID and the latest revision.

```sh
python LindyAssistant/run_lindy.py retract --id "<ID>" --expected-rev "<REV>" --reason "练习结束" --data-root "$HOME/LindyLab-01/store" --json
```

Expect `withdrawn`. Repeating the lookup should return no usable item. An audit row and previous backups remain. Retraction is terminal. The independent manual correction remains queryable.

## 14 Move to your own notes

Select one to three authorized test notes. Choose a separate data root outside the repository and the intended scope. Leave the lab and formal environments unchanged.

```text
<GRAPH_DIR>/
  pages/
    观察记录.md
    季节对照.md
  journals/
  assets/
```

By default, Lindy checks `pages/` and `journals/` recursively. Register the root containing these directories. Additional directories need configuration and preview. Check name collisions. Do not move or edit originals to run the experiment.

Prepare a complete UTF-8 JSON rule file outside the repository. These example names are fictional. `core_pages` can supply long-term knowledge, while `reference_pages` are temporary references. Unlisted pages default to catalog only. Set sensitive exclusions locally without sending the exclusion list to a model.

```json
{
  "core_pages": ["观察记录"],
  "reference_pages": ["季节对照"]
}
```

1. Check `status` and `graph-list`. Use a consistent `--trial` or a fresh `--data-root`.
2. Once authorized, follow sections [03](#03-create-an-isolated-lab) and [04](#04-save-scope-preview-and-scan) with your target graph and complete rule file. `rules-set --rules` takes a file path. Inspect scope locally, preview, then scan. Select a graph with `--graph` when needed.
3. Review the proposed wording, source, conditions, and exceptions. For an image, verify that a vision-capable host actually inspected it. A file hash cannot provide that judgment.
4. Save only approved candidates, check full readback from a fresh session, and verify a backup before expanding.

Exclusions take precedence. Limit access before any search. Keep catalog-only bodies out of models. External tools, cloud inference, and direct filesystem access require separate controls. See [permissions](PERMISSIONS.md).

## 15 Try a note with an image in a separate trial store

This optional template assumes permission to register a graph, set its policy, and read the selected note. Use the fictional names from [section 14](#14-move-to-your-own-notes). Replace `<GRAPH_DIR>` and `<RULES_FILE>` with the actual graph root and complete policy file paths. Substitute your authorized page name and actual image link consistently.

### Check for a fresh trial environment

```sh
python LindyAssistant/run_lindy.py status --trial --json
```

Expect `env_mode: "trial"` and `env_state: "missing_dir"`. Stop if trial data already exists. You can instead choose another unused directory outside the repository, replace every `--trial` in this section with `--data-root "<DIR>"`, and recheck the location.

### Register and verify scope

```sh
python LindyAssistant/run_lindy.py graph-add --name pilot --path "<GRAPH_DIR>" --trial --json
python LindyAssistant/run_lindy.py rules-set --graph pilot --rules "<RULES_FILE>" --trial --json
python LindyAssistant/run_lindy.py rules-show --graph pilot --trial --json
python LindyAssistant/run_lindy.py scan --graph pilot --preview --trial --json
```

Check `ok` after each command. Inspect `core_pages`, reading scope, and preview collisions locally before proceeding. The trial store persists. Continue to specify the same environment.

### Read and check the attachment

```sh
python LindyAssistant/run_lindy.py scan --graph pilot --trial --json
python LindyAssistant/run_lindy.py read --graph pilot --page "观察记录" --trial --json
```

Only when `attachments` contains the authorized local image, hash it using its actual link.

```sh
python LindyAssistant/run_lindy.py image-hash --graph pilot --page "观察记录" --path "../assets/leaf.webp" --trial --json
```

Check `relative_path` and `content_hash`. This has not saved a candidate or attached the image to a knowledge item. To use the image as evidence, inspect it visually, obtain approval, and follow the [image evidence options](CLI-REFERENCE.md). Use `scan --recheck-images` to recheck tracked images.

## 16 Prompts to adapt

Replace bracketed values in a trusted local session. Use the appropriate prompt for the current task and scope.

### Resume a task

> Use Lindy Assistant in [data root] on [graph] to resume [task] read-only. Check the environment and binding. Report completed pages, pending pages, recent corrections, and the next step. Do not scan, change rules, or write knowledge. Mark any unverified originals and images.

### Draft a candidate

> Read only [two authorized notes] for [question]. Show the passages, judgment, conditions, exceptions, and uncertainties. Check for duplicates. Separate manual corrections from AI inference. Wait for my confirmation before saving.

### Compare cases

> Find formal items and candidates for [symptom]. Keep them separate. Expand conditions and exceptions, check newer corrections and repeated sources, then identify one difference that could change the outcome. Specify missing evidence.

### Save approved progress

> Save only the confirmed judgment as a candidate, preserving the source, conditions, and exceptions. Read it back. Update [task] with authorized page names and separate questions. Check the task revision before updating. Explain how to verify the result in another window.

### Pause memory

> Use only the text I give you now. Do not call Lindy Assistant, look up history, scan, save, or use other tools to access my material.

Confirm actual execution and returned fields before relying on a report of success.

## 17 Troubleshoot

Keep the command name and error code. Remove private paths, identifiers, bodies, and policy contents from support requests. Check environment, binding, and rules before trying to repair data.

| Symptom | Next step |
|---|---|
| Interpreter missing or too old | Try `python3 --version` or `py -3 --version`. Use 3.10+ and check the project root. |
| `points_to_repo: false` | Preview the right client link in [section 02](#02-connect-a-local-ai-client) or use the CLI directly. |
| `no_default_graph` or an empty new session | Compare environment, data root, and instance via `status`. Check `graph-list` and select `--graph` explicitly if needed. |
| `graph_binding_unverified` | Follow [section 11](#11-restore-to-an-empty-directory-and-rebind) to verify originals and rebind without forcing. |
| `rules_unreadable` or `rules_missing_unexpectedly` | Pause reads and writes. Repair or restore the original policy from a trusted backup. |
| `ambiguous` or `not_found` | Check the logical name, directory layout, collisions, and authorization. After directory changes consider `read --fresh-index`. |
| `partial`, `truncated`, or `read_failed` | Check references, pagination, failures, and attachments. Withhold unsupported claims. |
| Empty recall or missing exceptions | Include candidates, check exact topics versus `--query`, inspect `budget`, and expand by ID. |
| `revision_conflict` | Re-read the full ID and revision and reconcile changes. Task and item revisions are independent. |
| `fact_saved: true` with `partial: true` | Read back the saved fact. Follow `next_action` to repair cues without resubmitting it. |
| `restricted_free_text: true` | Check references and page-name fields. Respect redaction. |
| `db_corrupt` or failed archive verification | Preserve the original. Restore a trusted backup to a fresh empty directory and verify before switching. |

See [troubleshooting](TROUBLESHOOTING.md), [CLI reference](CLI-REFERENCE.md), and [migration](MULTI-AGENT-AND-MIGRATION.md). When finished, confirm you have no remaining use for the lab data before manually removing the lab directory you created.
