[English](DESKTOP.md) · [简体中文](DESKTOP.zh-CN.md)

# Lindy Desktop for macOS

> Lindy Assistant Desktop is based on [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant), an open-source project by [EllisMorrow](https://github.com/EllisMorrow). [PA5MIN](https://github.com/PA5MIN) maintains this desktop edition independently. [Project origins and acknowledgments](../README.md#project-origins-and-acknowledgments)

See also the [Windows x64 preview](WINDOWS.md).

**Version 1.0.0 · Apple Silicon · macOS 14 deployment target · Simplified Chinese interface**
Lindy bundles Python 3.12 and the Lindy Assistant core with schema v11. Notes, local search, evidence review, backups and the map work offline. Connect a trusted client that supports local stdio MCP for AI assistance.

![Sample map with a photography memory, its conditions and related entries](assets/desktop/atlas.png)

## Open Lindy for the first time

1. Open `Lindy-macOS-arm64.dmg` and drag **Lindy** to Applications. Launch it from there. The ZIP contains the same application. Choose the final location before configuring a client.
2. This local build has an ad hoc signature. It lacks Developer ID signing and Apple notarization. macOS may block a downloaded copy. Use only a trusted build, check [Apple’s security guidance](https://support.apple.com/102445) or build locally. Leave system protections enabled.
3. **灵感手记** contains fictional examples. Try the blue-hour photography memory, inspect its conditions, exceptions and source, then follow a related entry.
4. Press **⌘O** and choose **我的记忆** for your own library. Press **⌘N** to record your first memory. You can also create a separate library. Edits persist even in the sample library. Memories, source permissions, tasks and grants are scoped to one library.
5. Lindy reopens the last selected desktop library. It does not import an existing CLI store, trial data, note library or agent configuration automatically. Settings can restore a compatible single-graph backup into a fresh library.

## Explore memories

| Action | Result |
|---|---|
| Drag, scroll or pinch | Pan and zoom. Double-click a star to focus. Press ⌘0 to reset |
| Arrow keys, Return or Space on the canvas | Change selection, focus or open details. Reduce Motion is available in Settings |
| Select a topic or press ⌘K | Filter or search titles and content. Candidates carry a separate label |
| List or timeline | Jump by page number, 60 entries at a time. The timeline shows creation and the latest edit, with current content |
| Edit | Keep the ID and increment the revision. Refresh after a conflict before editing again |
| Correct | Create a preferred manual correction. The previous judgment leaves regular recall and can be viewed from the new one while authorized |
| Withdraw or dismiss | Confirm removal from everyday recall. An audit record remains |
| ⌘1 through ⌘6, ⌘R, ⌘, | Switch views, refresh, open Settings |

The map shows up to 160 confirmed memories including the selected one. Colors indicate topics and larger stars mark representative entries. Lines help you navigate shared topics or evidence. Check actual sources before treating two memories as independent evidence or corroboration. The full list, inbox and timeline support paging. Refine a keyword query if it reaches the 3,000-result ceiling.

## Connect a notebook

Select a Markdown root containing `pages` or `journals` in **笔记来源**. Enter any title exclusions, one per line, before connecting. The new desktop library initially lists permitted titles only. Choose access per page, review the changes together and scan.

| Access | Behavior |
|---|---|
| Excluded | Absent from the page list. References, alternate spellings and derived results cannot grant access. Initial exclusions cannot be removed in the UI |
| Catalog only | The desktop lists the title and withholds the body |
| Reference | Read the main text without using it as evidence for a memory |
| Distillable | Record a memory from the page. Saving rechecks permissions and fingerprints |

Lindy leaves original notes and attachments untouched. Permission-scoped reads skip symbolic links, multiply linked files and non-regular files. Exclusions and catalog restrictions account for Unicode normalization, URL encoding and Logseq `___` hierarchy names. Access to bodies still requires explicit permission. Narrowing access can isolate related records permanently. Granting access again does not automatically reactivate isolated rows.

After editing an original note, choose **笔记来源 → 重新扫描**. Stale memories leave regular recall. Compare the current source with your judgment, edit the text if needed, and confirm. Lindy checks the policy, revision and evidence again and retains sources, conditions and exceptions. A renewed candidate still needs approval. Changes made since the last scan may take another scan to appear.

![Review a memory against the changed page without modifying that page](assets/desktop/compare.png)

Desktop renewal handles text evidence that can be compared in full. Page previews are bounded at 36,000 characters. This view does not interpret images or expand references. Use the [CLI workflow](CLI-REFERENCE.md) to review images, blocks, complex dependencies or long pages. When a source directory goes offline or its identity changes, source reads, writes and agent access pause. You can still manage grants. Reattach the original disk or locate the original folder under Sources. Titles alone cannot verify identity.

<a id="agent"></a>
## Connect an MCP client

1. Choose the target library and open **Agent 连接 → 添加连接**. Try the sample library with default read permissions first. Create a separate grant for each trusted client.
2. Select generic JSON or Codex TOML. Set permissions and choose **创建并复制配置**. A temporary local process checks tool lists with both [MCP 2026-07-28 discovery](https://modelcontextprotocol.io/specification/2026-07-28/schema) and `2025-11-25` initialization. Modern discovery and tool lists are marked private with a zero cache lifetime. This check does not submit any query to a client or model.
3. Paste into the client’s **private** configuration within **60 seconds**. Merge only the new entry into an existing JSON `mcpServers` object. For Codex, append the generated tables to your personal `~/.codex/config.toml` as described in the [Codex MCP guide](https://developers.openai.com/codex/mcp/). The secret is only shown via this copy operation. Keep it out of chats, shared repositories and issue reports.
4. Reload the client. Ask it to find `蓝调时刻` in the sample library, open the first match and explain its conditions and exceptions. Check **最近活动** for actual calls. A client with permission can send a proposal to the inbox. Approve it in the window before it can appear in confirmed results.
5. Revoke a grant in its library and remove the old client entry to stop access. Switching libraries or closing the app leaves existing grants in effect. If the app moves, update the command path or recreate the connection.

| Permission | Tools | Access |
|---|---|---|
| Read, enabled by default | `memory_search`, `memory_get`, `memory_related` | Visible confirmed memories, conditions, exceptions, source names and related entries in this library. Search defaults to 12 and accepts up to 50 results. Related entries consider all visible confirmed memories, prioritizing shared sources over topic matches, up to 12 |
| Evidence | `memory_evidence` | Current main text by full memory ID and zero-based source index, up to 12,000 characters. This can include unrelated paragraphs on that page |
| Proposals | `memory_propose` | Submit a candidate. The client cannot approve, edit confirmed memories, withdraw entries or change permissions |
| Shared tasks | `task_resume`, `task_checkpoint` | Read shared tasks and save a goal and next step. Supply the current revision to update. Other authorized clients in this library can access these tasks |

Use the generated configuration in practice. This example uses placeholders. The executable handles `--mcp` separately from the CLI launcher.

```json
{
  "mcpServers": {
    "lindy-example": {
      "command": "<APP_DIR>/Lindy.app/Contents/MacOS/Lindy",
      "args": ["--mcp"],
      "env": { "LINDY_DESKTOP_TOKEN": "<ONE_TIME_TOKEN>" }
    }
  }
}
```

The client starts a local subprocess using [standard input and output](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports). No network listener is required. Lindy has no built-in language model. A client may send results to the cloud. Lindy stores a digest of the secret. Client configuration can retain it in plain text. The app clears an unchanged clipboard after 60 seconds or on normal quit. It cannot recall clipboard history or copies already delivered. Revocation blocks new requests and the server rechecks access before releasing a result. An in-flight write may still complete. The last 100 activity records contain connection name, tool, time and success status.

## Data and recovery

- Default location is `~/Library/Application Support/Lindy Desktop`. Each library has its own SQLite store, rules and derived files. App permissions govern access through Lindy. Other software running with direct filesystem access as the same user can read local files. The privacy curtain only covers the window.
- Export a ZIP from Settings and run Verify Backup for a trial restore. The archive is **unencrypted** and may contain personal memories, tasks, rules, original paths and isolated historical records. Use a trusted private directory. Original notes, attachments, models, agent grants and tokens are separate.
- Recovery always creates a new library. Choose personal notes, the fictional sample or an external notebook and its original directory. Verification reads pages using the permissions stored in the backup. Restore only trusted archives. The desktop supports a single graph and at most 512 MiB of uncompressed entries. Use the CLI for larger or multi-graph archives.
- Reactivation and background checks retry transient read failures once. Repeated failures cover unsaved edits. Choose **重新连接** to verify permissions and continue. Drafts are held in memory only. A policy change closes the editor.
- If the engine disconnects during a write, refresh and check the saved revision before retrying. In older databases a third-party Python caller could save a regular kind as a candidate. If it had already gone stale before this update, the previous partition may be unrecoverable. Treat such historical records as unconfirmed during review.

<a id="architecture"></a>
## Developer orientation

```mermaid
flowchart TB
  UI["Atlas, library, inbox"] -->|typed actions| B["AppKit / Bridge.swift"]
  B -->|private pipe| P["bridge.py / dispatch"]
  P --> W["Workspace and graph binding"]
  Client["Local agent"] -->|stdio| M["Lindy --mcp"]
  M --> G["Credential, binding, tool scopes"]
  G --> W
  W --> R["Authorization and projection"]
  R --> DB[("SQLite facts and revisions")]
  W -->|recheck on write| K["Transactions and checkpoints"]
  K --> DB
  R -->|authorized read| Files["Markdown originals"]
  DB --> Views["Derived Markdown and FTS"]
```

```mermaid
sequenceDiagram
  participant A as Agent
  participant M as MCP
  participant DB as Local library
  participant U as Desktop user
  A->>M: memory_propose
  M->>M: Validate workspace, token and scope
  M->>DB: Save candidate
  M-->>A: Recheck grant and return candidate ID
  U->>DB: Refresh inbox and read details
  U->>DB: Confirm full ID, observed revision and content
  alt Current revision and valid permissions
    DB-->>U: Update in place and advance revision
    A->>M: memory_search
    M-->>A: Confirmed result
  else Conflict or permission change
    DB-->>U: Reject and request a fresh review
  end
```

- Start with [main.swift](../desktop/mac/main.swift) and [Bridge.swift](../desktop/mac/Bridge.swift) for menus, navigation restrictions and native panels. [Engine.swift](../desktop/mac/Engine.swift) serializes commands. [atlas.js](../desktop/ui/atlas.js) owns layout, hit testing, zoom and motion.
- [application.py](../lindy_assistant/desktop/application.py) separates desktop commands from agent calls. [workspace.py](../lindy_assistant/desktop/workspace.py) binds each store to its graph. [projection.py](../lindy_assistant/desktop/projection.py) filters before pagination. [review.py](../lindy_assistant/desktop/review.py) binds a comparison to its source fingerprints and revision.
- [mcp.py](../lindy_assistant/desktop/mcp.py) handles framing, arguments and cancellation. [agents.py](../lindy_assistant/desktop/agents.py) rechecks grants and policy before results leave. [knowledge.py](../lindy_assistant/knowledge.py) implements writes shared with the CLI. See [core architecture](ARCHITECTURE.md) and [decision D-027](../DECISIONS.md#d-027).

### Build and verify

Use an Apple Silicon Mac with Xcode Command Line Tools and Python 3.10+. The first build downloads pinned runtime and license archives and verifies SHA-256. Use `--offline` for cached inputs. The finished application runs without system Python.

```sh
python3 scripts/build_macos.py
python3 scripts/test_macos_bundle.py
python3 scripts/test_macos_bundle.py --zip dist/Lindy-macOS-arm64.zip --launch
python3 scripts/test_macos_ui.py --offline
python3 scripts/test_macos_ui.py --offline --skip-build --script desktop/tests/visual.js --screenshots build/macos/geometry
```

The application, ZIP and DMG appear in `dist/`. Use `--app-only` to skip both archives. Use `--zip` only with trusted builds. The `--launch` option starts the release app in an isolated home and checks the sample. With Codex CLI installed, append `--codex-config` to the bundle test to check an isolated client configuration. UI tests build a separate `--testing` target with a temporary library and private pasteboard. Captures appear in `build/macos/ui/`. For a development run set `LINDY_DESKTOP_HOME` to an empty temporary directory outside the checkout. The MCP process needs the same override. Keep it separate from real notebooks and the CLI store.

With a Codex CLI that supports [App Server tool calls](https://developers.openai.com/codex/app-server/) and `sandbox-exec` available, also run `python3 scripts/test_macos_codex.py`. The test blocks IP networking and uses a temporary configuration and sample library. It checks search, detail, relations, submission, visibility after desktop approval and rejection after revocation on the same thread. It requests no model turn.
