[English](OPEN-SOURCE-READINESS.md) · [简体中文](OPEN-SOURCE-READINESS.zh-CN.md)

# Open-Source Readiness Checklist

## 1. Privacy & Git History

- Run `python scripts/privacy_check.py --staged --check-identity` before committing. Enable the hook with `git config --local core.hooksPath .githooks`.
- Keep chat attachments, exported manuals and build directories out of Git. The check rejects forced additions. It cannot recognize text in images.
- Inspect each image and its metadata. Add only approved SHA-256 digests and relative paths to `scripts/reviewed-media.sha256`, separated by two spaces. Review replacements again.
- Verify the remote, history, account and visibility before publishing. Select individual verified packages and checksum files for upload.

## 2. Licensing & Compliance

- [x] License explicitly set to **`GPL-3.0-only`** (not `or-later`) with verbatim [../LICENSE](../LICENSE).
- [x] Core runtime confirmed zero third-party dependencies (Python 3.10+ stdlib + built-in SQLite).
- [x] Optional offline models, isolated venv deps, and external tools (Tine, Caelune, QuickKV, etc.) stay outside the repo under their own licenses (see [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).

## 3. Configs, Examples & Bilingual Docs

- [x] Templates such as `config.example.json` use placeholders and fictional examples only.
- [x] `README.md` / `README.zh-CN.md` clearly state positioning, boundaries, no built-in LLM/vision, and data ownership.
- [x] `docs/AGENT-ONBOARDING.md`, `docs/CLI-REFERENCE.md`, and `docs/INSTALLATION.md` onboard new users and third-party agents.
- [x] Paired `.md` / `.zh-CN.md` language switches, relative links, images, and Mermaid fences checked via `scripts/check_i18n_docs.py`.
- [x] Known limits stated honestly (MCP limited to authorized local desktop clients, no offline two-way cloud sync, image hashes prove file identity not visual understanding, one role per evidence block).

## 4. Reproducible Setup & Testing

- [ ] Re-verify `scripts/setup_check.py` and `LindyAssistant/run_lindy.py` on a fresh machine with no chat history.
- [ ] Verify paths containing spaces and non-ASCII characters across target OS shells.
- [ ] Run every `tests/test_*.py` suite in isolated temporary directories and confirm all pass ([56 in v0.7.1](TESTING.md#suites)).
- [ ] Label untested platforms (e.g., Linux/macOS) honestly until tested.

## 5. Community & Release Hygiene

- [x] English `CONTRIBUTING.md`, `SECURITY.md`, and bilingual doc-sync workflow in place.
- [ ] Document version release cadence and SQLite schema backward-compatibility policy (auto-backup & rollback).
- [ ] Run a zero-context third-party read-only review before major public milestones.
