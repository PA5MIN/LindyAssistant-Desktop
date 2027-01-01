# Lindy Assistant · current development baseline

**`v0.7.1`** · Python 3.10+ · SQLite schema `v11` · `FTS_INDEX_VERSION="4"` · `REL_INDEX_VERSION=1` · [GPL-3.0-only](LICENSE)

**Start here** · [Developer handoff](docs/DEVELOPER-HANDOFF.md) · [中文开发交接手册](docs/DEVELOPER-HANDOFF.zh-CN.md) · [Development history](docs/DEVELOPMENT-HISTORY.md) · [开发记录](docs/DEVELOPMENT-HISTORY.zh-CN.md)

## Current implementation

- [Windows x64 preview](docs/WINDOWS.md) · [Windows 中文指南](docs/WINDOWS.zh-CN.md) shares the UI and Python core. The ZIP includes Electron and embedded CPython. Cross-host checks passed. Windows-native launch, panels and clipboard still need verification.
- [Lindy Desktop 1.0.0](docs/DESKTOP.md) · [macOS 中文指南](docs/DESKTOP.zh-CN.md) targets Apple Silicon macOS 14+. It bundles a private Python runtime, a local AppKit/WebKit interface and a grant-scoped stdio MCP entry. Its version and stores are independent of the CLI release.
- The [Skill](LindyAssistant/SKILL.md) guides a host agent. The standalone [launcher](LindyAssistant/run_lindy.py) calls a standard-library Python package with [48 command branches](docs/DEVELOPER-HANDOFF.md#commands). The core needs no external model or Python packages.
- [Storage and visibility](docs/DATA-FLOW.md) cover SQLite WAL, derived Markdown, multi-source evidence, image fingerprints, dialogue promotion, optimistic revisions, retraction, permission changes, task checkpoints and snapshot backups.
- [Retrieval](docs/ALGORITHMS.md#search) combines permission checks, FTS5, sparse cues, layered recall and optional offline semantic ranking. Models and the isolated semantic runtime stay outside the repository. The optional worker uses local IPC and releases idle resources.
- [Recent changes](docs/DEVELOPMENT-HISTORY.md#timeline) include independent relation-index authorization (`v0.5.1`), research preparation and coverage tracking (`v0.6.x`), shared filesystem admission and evidence packs (`v0.7.0`), and platform-native paths with legacy-store compatibility, Unicode lookup and cross-platform CI (`v0.7.1`).

## Verification and maintenance

- Start with `python scripts/setup_check.py` and `python scripts/demo.py --lang en --json`. Use synthetic fixtures and isolated temporary stores. See the [56-suite test index](docs/TESTING.md#suites) and [CI matrix](.github/workflow-templates/ci.yml).
- The [original verification record](docs/DEVELOPMENT-HISTORY.md#snapshot) documents 56 suites and a [P1-D budget discrepancy](docs/TESTING.md#p1d). With the desktop changes, the local run covers 65 suites, 20 deterministic P1-D checks and 10 prewritten rewrite cases. Live model behavior remains untested.
- Follow [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for privacy, model-weight exclusions, paired English and Simplified Chinese docs, and checks before committing. Use the [glossary](docs/GLOSSARY-AND-I18N.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Next direction

- Prioritize observed needs in personal use under the [Level 1–6 roadmap](docs/ROADMAP.md). Record the problem, code path, compatibility impact and checks with the [development log template](docs/DEVELOPMENT-HISTORY.md#template).
- [D-026](DECISIONS.md#d-026) records the Instant study. [D-027](DECISIONS.md#d-027) enables local MCP for a concrete desktop use case. Instant-specific integration and plugin development remain deferred.
