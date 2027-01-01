<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

# Lindy Assistant Desktop

> Lindy Assistant Desktop is based on [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant), an open-source project by [EllisMorrow](https://github.com/EllisMorrow). [PA5MIN](https://github.com/PA5MIN) maintains this desktop edition independently.

Explore your memories on a local map, check the original notes and review proposed changes. Grant an MCP client access to one library at a time and revoke it whenever you choose.

**[1.0.0 Preview 2 · Downloads and checksums](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/tag/desktop-v1.0.0-preview.2)** · Both packages include Python and a Simplified Chinese interface.

| System | Download | First launch |
|---|---|---|
| macOS 14+ · Apple Silicon | [DMG](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-macOS-arm64.dmg) · [ZIP](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-macOS-arm64.zip) | [Installation and permissions](docs/DESKTOP.md) |
| Windows 10 / 11 · x64 | [Portable ZIP](https://github.com/PA5MIN/LindyAssistant-Desktop/releases/download/desktop-v1.0.0-preview.2/Lindy-Windows-x64.zip) | [Extract and run](docs/WINDOWS.md) |

The Mac build is ad hoc signed and unnotarized. The unsigned Windows preview still needs native window and clipboard testing. Start with the fictional sample library. Check permissions before connecting an agent. Clients may share authorized excerpts with external models.

![Memory map of the sample library](docs/assets/desktop/atlas.png)

## Project origins and acknowledgments

Thank you to [EllisMorrow](https://github.com/EllisMorrow) for open-sourcing [Lindy Assistant](https://github.com/EllisMorrow/LindyAssistant). The desktop edition builds on [v0.7.1 at commit `05674d9`](https://github.com/EllisMorrow/LindyAssistant/commit/05674d9d0d9b2a302de8c8df0a3c110ba20319bd), including the AI Skill, command-line tools and Python core for storage, retrieval and permissions.

[PA5MIN](https://github.com/PA5MIN) added the macOS and Windows interfaces, interactive memory map, candidate review inbox and local MCP server with per-library permissions.

This edition retains the [GPL-3.0-only license](LICENSE). See [copyright and third-party notices](THIRD_PARTY_NOTICES.md) for the original credits and asset attribution.

[Illustrated manual](docs/ILLUSTRATED-MANUAL.md) · [Quick start](#quick-start) · [Developer handoff](docs/DEVELOPER-HANDOFF.md) · [Privacy and security](docs/PRIVACY-AND-SECURITY.md)

## Lindy for Windows

The [portable Windows 10/11 x64 preview](docs/WINDOWS.md) bundles Python and Electron. Extract the entire `Lindy-Windows-x64.zip` and start `Lindy.exe` for the memory atlas, timeline, evidence review and per-library MCP grants. Build with `python scripts/build_windows.py`. This unsigned package awaits native Windows verification.

## Lindy for macOS

The [desktop guide](docs/DESKTOP.md) covers a local Apple Silicon build for macOS 14+, with an interactive memory map, timeline, human review inbox and per-library MCP grants. The app includes Python and opens a fictional sample library first. For the source build, run `python3 scripts/build_macos.py` on a Mac with Xcode Command Line Tools. The local build is ad hoc signed and unnotarized.

The [Actions templates](.github/workflow-templates) are inactive in this repository.

## Quick Start

### 1. Try the free demo (disposable sandbox, zero personal notes)

```bash
git clone https://github.com/PA5MIN/LindyAssistant-Desktop.git
cd LindyAssistant-Desktop
python3 scripts/demo.py --lang en
```

*(Windows: `python scripts/demo.py --lang en`.)* Runs a 9-step loop inside an auto-cleaned temp folder — zero personal files touched.

### 2. Install the Skill for your AI agent

```bash
# Windows PowerShell
.\install.ps1

# macOS / Linux (Python 3.10+)
python3 scripts/install.py --client auto
```

Or hand this URL to your local-capable AI agent:

> "Install and verify Lindy Assistant from `https://github.com/PA5MIN/LindyAssistant-Desktop`: read `docs/AGENT-SETUP.md` and `docs/INSTALLATION.md`, clone the full repository (do not copy `SKILL.md` alone), link the Skill with `scripts/install.py`, and run `scripts/demo.py --lang en` inside its temporary sandbox. Do not scan my personal notes, download any semantic model, or widen permissions without my explicit approval."

> **Note on `npx skills add`**: Generic skill installers copy only `LindyAssistant/` without the companion `lindy_assistant/` Python package. Always clone/extract the full repo and run `scripts/install.py`.

### 3. Talk naturally

- *"Use Lindy Assistant to connect my notes folder, and allow only these 2 starter notes for now."*
- *"Compare this case with past notes — name one difference that could change the conclusion and cite the original passage."*
- *"Remember this correction: never over-expose highlights in harsh midday sun."*
- *"Continue where the previous AI agent left off."*
- *"Do not save anything from this chat."* / *"Analyze independently without my history."*

More copy-ready examples: [docs/PROMPTS.md](docs/PROMPTS.md).

---

<a id="why-your-notes-outgrow-a-chat-window"></a>

## Why Your Notes Outgrow a Chat Window

<p align="center">
  <img src="docs/assets/research.webp" alt="A researcher moves from piles of notes to three relevant cards with AI" width="88%">
</p>
<p align="center"><em>AI-generated concept illustration, not a product screenshot. Original notes stay read-only on your device.</em></p>

Imagine you’ve built **thousands or tens of thousands of personal notes** over years — and you want AI to truly understand one complex topic. The answers aren’t in a single file; they’re scattered across **hundreds of related notes, block references, aliases, tags, images, and past revisions**.

- **Without Lindy Assistant**: AI’s context window runs out fast. You spend hours hunting, filtering, copying files one by one — and every time a chat fills up or you switch AI tools, you repeat the background from scratch.
- **With Lindy Assistant**: You give your AI a **research goal**, **a few starter notes**, and an **allowed reading scope**. Local code handles deterministic discovery, alias resolution, deduplication, and incremental tracking — while your AI progressively reads, checks conditions and exceptions, saves evidence-backed findings, and picks up cleanly in the next window or agent.

---

## Goal-Driven Progressive Learning

| Local Python Core (deterministic) | Host AI Agent (reasoning) |
|---|---|
| Discovers links, aliases, tags, backlinks & stubs | Understands meaning, nuance & domain tradeoffs |
| Deduplicates shared block UUIDs & multi-alias requests | Compares conditions, exceptions & counterexamples |
| Tracks reading coverage (hash-only) & file changes | Raises new questions & synthesizes insights |
| Stores knowledge, revisions, evidence & checkpoints | Applies past lessons carefully to new problems |

You reuse the AI client you already have (Codex, Gemini / Antigravity, Claude Code, or any CLI-capable agent) paired with a lightweight local Python runtime.

---

<a id="see-it-in-action"></a>

## See It in Action

**“Watering fixed the wilted leaves last time. Should I do it again?”**

<p align="center">
  <img src="docs/assets/evidence.webp" alt="A robot and a researcher compare wilted plants in dry and wet soil" width="82%">
</p>
<p align="center"><em>AI-generated concept illustration, not a product screenshot. Try the full interactive walkthrough on the <a href="https://ellismorrow.github.io/LindyAssistant/en/#demo">official website</a>.</em></p>

<details>
<summary><strong>View the 3-panel gardening comic illustration</strong></summary>
<p align="center">
  <img src="docs/assets/case-en.jpg" alt="Case comic: same wilted-leaves symptom, last time dry soil vs this time wet soil — Lindy reminds you to check conditions before reusing past experience" width="90%">
</p>
</details>

*Fictional gardening scenario (`examples/demo_garden_en/`). Run `python3 scripts/demo.py --lang en` above to try permissions, saving a finding, and fresh-process recall.*

---

## Continuous Growth & Cross-Agent Handoff

One long research project can span **hundreds of notes, many conversations, fresh chat windows, and different AI agents**:

1. **Today’s research becomes tomorrow’s reusable asset** — distilled findings, conditions, counterexamples, and manual corrections stay structured and traceable.
2. **Switch windows or agents without restarting** — `resume --mode daily --with-handoff` restores environment state, overview, active task checkpoint, and targeted recall in one read-only call *(saved artifacts carry over; raw chat logs do not auto-transfer)*.
3. **No platform lock-in** — pure Python stdlib + local SQLite (WAL) + derived Markdown. Back up and move between machines anytime.

---

## Common Focus of General Agent Memory Tools vs. Lindy Assistant

Different tools overlap in features and make smart tradeoffs for different jobs. Below compares **design focus** — not superiority:

| Dimension | General agent memory tools (typical focus) | Lindy Assistant (design focus) |
|---|---|---|
| **Core goal** | Remember chat facts & preferences across sessions | Cultivate a domain-focused personal specialist from years of notes |
| **Knowledge starting point** | Ongoing conversations & agent logs | User-owned Markdown vaults (read-only) + dialogue lessons |
| **What gets learned** | Snippets, preferences, task facts | Judgments, reasoning, conditions, exceptions, counterexamples & corrections |
| **Learning style** | Automatic session capture or chat distillation | Goal-driven, permission-scoped progressive study |
| **Source structure** | Flat memory store / single DB | Multi-format vaults (`Logseq`/`Tine`/`Obsidian`/`Markdown`) with unified admission |
| **Conditions & evidence** | Often concise summaries | First-class conditions/exceptions, multi-source block IDs & image SHA-256 |
| **Handoff & reuse** | Recalling prior facts | Task checkpoints, hash-only coverage cache & compact `evidence_pack` |
| **Long-term direction** | Better general agent recall | Specialist research, contradiction checks & human-led calibration (Levels 4–6) |

---

## Core Capabilities (`v0.7.1`) & Use Cases

Useful anywhere **context flips the right answer** — professional research, software outage postmortems, long-term project decisions, personal study, photography, baking, or gardening.

- **Unified smart file admission & multi-format vaults**: Supports **Logseq (file-based)**, **Tine**, **Obsidian (v1.9+ YAML)**, generic **Markdown**, and **mixed** vaults *(rejects Logseq DB-only `db.sqlite`)*. Automatically skips software/backup/trash internal dirs without dropping legitimate `archive/` notes, and surfaces suspect backup or nested-vault folders via read-only `scan --preview --details`.
- **Token-efficient batch prep & evidence summaries**: `read-batch` deduplicates shared blocks, uses a hash-only coverage cache, and bundles a compact `evidence_pack` separating manual corrections, existing items, and stale items — plus warnings on sensitive edits or caption changes.
- **Active memory, recall-first retrieval & safety**: Layered L0–L3 recall, dialogue memory (`--dialogue-source`), optional offline `bge-m3` INT8 ONNX hybrid search *(explicit consent before download, auto-unloads after 30 min idle)*, optimistic-locked revisions (`--expected-rev`), non-destructive `retract`, SHA-256 image tracking, and WAL-safe ZIP backup/restore.

<details>
<summary><strong>Technical note: token estimates, indexing boundaries & external sources</strong></summary>

- Full technical skip lists (`logseq/bak`, `logseq/.tine-trash`, `.obsidian`, `.git`, `.sync`, dot-entries below vault root, etc.), `admission.py`, and all CLI flags are documented in [docs/CLI-REFERENCE.md](docs/CLI-REFERENCE.md) and [docs/PERMISSIONS.md](docs/PERMISSIONS.md).
- Benchmark comparisons in [CHANGELOG.md](docs/CHANGELOG.md) use a transparent character heuristic — **not** billed provider API tokens. Actual subscription/API savings depend on your host client, model tokenizer, and prompt caching.
- Full-vault relation indexing only maps structure (links, aliases, tags, block ranges); it does **not** read or summarize unauthorized note bodies, and returning text does **not** prove the host AI understood it.
- External PDFs, papers, and web pages can be read by optional external tools (e.g., MCP/CLI tools you connect), **not** by a built-in PDF/web engine inside Lindy Assistant; knowledge storage still requires a valid graph source page.

</details>

---

## Long-Term Capability Roadmap (Level 1–6)

> **Important distinction**: **Level 1–6** describes the *product capability roadmap* below — distinct from **L0/L1/L2/L3** *retrieval/knowledge layers* used during recall. **Levels 5–6 are long-term core goals**, not finished autonomous features.

| Level | Capability | In plain English | Current status |
|---|---|---|---|
| **Level 1** | **Preserve** | Durably save knowledge, experience, corrections & provenance | Basic ready *(ongoing validation)* |
| **Level 2** | **Find** | Locate relevant items cheaply as your store grows | Basic ready *(ongoing validation)* |
| **Level 3** | **Connect** | Carry progress, context & structural links across chats and AIs | Basic ready *(ongoing validation)* |
| **Level 4** | **Apply** | Solve new problems using conditions, exceptions & raw evidence | Relies on host AI |
| **Level 5** | **Spot gaps** | Surface relevant experience, contradictions & blind spots timely | Vision *(prompt guidelines only)* |
| **Level 6** | **Calibrate** | Calibrate cognition via real outcomes, feedback & corrections | Vision *(human-led, not autonomous)* |

**Future directions explored under Levels 5–6** *(planned direction — not yet implemented)*:
- Goal-driven knowledge linking & long-running open research question lists
- Proactively spotting contradictions between old and new notes
- Surfacing easily overlooked counterexamples from past cases
- Highlighting candidate patterns worth verifying based on real feedback
- Identifying blind spots and promising next research directions

See [docs/ROADMAP.md](docs/ROADMAP.md) for full milestones and explicit non-goals.

---

## How It Works & What It Is Not

```mermaid
flowchart TD
    U["You · Research goal & scope"]
    A["Host AI Agent<br/>Codex · Gemini · Claude Code"]
    S["Lindy Assistant Skill<br/>Learning, recall & handoff rules"]
    P["Local Python Core (stdlib)<br/>Scopes · Relations · Prep · Evidence"]
    K[("Local Store<br/>SQLite WAL + derived Markdown")]
    N["Your Notes & Images<br/>(strictly read-only)"]
    V["Optional Offline BGE-M3<br/>(out-of-repo, 30m idle release)"]

    U --> A
    A --> S
    S --> P
    P <--> K
    P -->|authorized only| N
    P -.->|optional RRF hybrid| V
    K -.->|shared across agents| A
    A --> U
```

**Be honest about boundaries**:
- **Skill + local Python runtime** — copying `SKILL.md` alone does not run, and your host AI mode must support local execution (e.g., Codex or verified local desktop modes; in our `2026-12-26` Windows test, ChatGPT Instant did not expose local Skill/CLI/MCP execution — see [FAQ](docs/FAQ.md) and `DECISIONS.md` `D-026`).
- **Indexing ≠ full learning; parsing ≠ AI understanding; progressive ≠ background autonomy.**
- **Cross-window handoff ≠ infinite context or zero forgetting.**
- **Does not** bundle an LLM, train model weights, clone your personality, or guarantee 100% recall/accuracy.
- **Local storage ≠ offline cloud AI**: SQLite, vector embeddings, and indexing stay on your machine, but text sent to a cloud AI host follows that host’s privacy terms.
- **External tools stay external**: optional companion MCP/CLI tools (see [docs/EXTERNAL-TOOLS.md](docs/EXTERNAL-TOOLS.md)) are not built-in features of Lindy Assistant, and PDF/web storage still requires a valid graph source page.
- Five strict scopes (`core`, `progressive`, `reference`, `catalog_only`, `exclude`) keep excluded files unread, unstored, never counted, and never echoed.

---

## Platform Support Matrix

| Platform | Python CI | Local desktop Skill links | Optional real `bge-m3` model |
|---|---|---|---|
| **Windows 10/11 (x64)** | CI automated (`3.10`, `3.13`) | Fully verified (Codex / Antigravity) | Verified on maintainer host |
| **Linux (Ubuntu x64)** | CI automated (`3.10`, `3.13`, XDG paths) | Symlink installer CI-tested; desktop apps untested | Runtime deps unverified in CI *(manual workflow)* |
| **macOS (Apple Silicon `arm64`)** | CI automated (`3.12`, native `Library/` paths) | Symlink installer CI-tested; desktop apps untested | Runtime deps unverified in CI *(manual workflow)* |
| **macOS (Intel `x86_64`)** | Theoretically compatible (untested) | Untested | Untested |

> Default data directories follow OS conventions automatically (`%APPDATA%` / `%LOCALAPPDATA%` on Windows; `~/Library/Application Support` & `~/Library/Caches` on macOS; `$XDG_DATA_HOME` / `$XDG_CACHE_HOME` / `$XDG_CONFIG_HOME` on Linux). Existing legacy `APPDATA` stores are preserved automatically. Regular CI uses zero large model downloads; see [docs/INSTALLATION.md](docs/INSTALLATION.md).

---

## Documentation

**Developer handoff** · [Code map and 48 commands](docs/DEVELOPER-HANDOFF.md) · [Data and workflows](docs/DATA-FLOW.md) · [Algorithms and examples](docs/ALGORITHMS.md) · [Development history](docs/DEVELOPMENT-HISTORY.md) · [Tests and troubleshooting](docs/TESTING.md)

See the [project guide](docs/PROJECT-GUIDE.md) for permissions, evidence, and storage. The [illustrated manual](docs/ILLUSTRATED-MANUAL.md) walks through saving, retrieving, and restoring a sample record.

| Start here | Guides & reference |
|---|---|
| [Quick Start](docs/QUICK-START.md) · [User Guide](docs/USER-GUIDE.md) · [Research Prompts](docs/PROMPTS.md) | [CLI Reference](docs/CLI-REFERENCE.md) · [Architecture](docs/ARCHITECTURE.md) · [Permissions](docs/PERMISSIONS.md) |
| [Trial Guide](docs/TRIAL-GUIDE.md) · [Installation](docs/INSTALLATION.md) · [Agent Setup](docs/AGENT-SETUP.md) | [Onboarding](docs/AGENT-ONBOARDING.md) · [Semantic Models](docs/SEMANTIC-MODELS.md) · [Privacy & Security](docs/PRIVACY-AND-SECURITY.md) |
| [Multi-Agent & Migration](docs/MULTI-AGENT-AND-MIGRATION.md) · [FAQ](docs/FAQ.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) | [External Tools](docs/EXTERNAL-TOOLS.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](docs/CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) |

**License**: [GNU GPL v3.0 only (`GPL-3.0-only`)](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
