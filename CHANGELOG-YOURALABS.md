# Changelog — YouraLabs

## v1.0.0 — 2026-12-26 (Initial 100% YouraLabs-Original Release)

- Authored from a clean slate by **YouraLabs** with a new MIT `LICENSE` naming YouraLabs as sole copyright owner.
- Added zero-dependency Python stdlib scanner `scripts/audit_tests.py` covering 12 deterministic rules (`TDG-001`–`TDG-012`) and automatic framework detection (`pytest`, `unittest`, `vitest`, `jest`, `playwright`, `cypress`, `mocha`, `go-test`, `cargo-test`).
- Added CRLF normalization and UTF-8 safe reads across Windows, macOS, and Linux.
- Added `text`, `md`, `json`, and self-contained offline `html` dashboard reports with `0–100` Test Health Score and `--fail-on` CI gate.
- Added `references/root-cause-protocol.md` (5-step debugging Iron Law) and `references/framework-guide.md` (cross-platform runner & anti-flake commands).
- Added unit tests (`tests/test_audit_tests.py`) covering all 12 rules, clean 100/100 baseline, framework detection, and format outputs.
