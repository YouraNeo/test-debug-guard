---
name: test-debug-guard
description: >-
  Audit test suites for flaky waits, focused/skipped tests, assertion-less stubs,
  tautologies, and swallowed exceptions across pytest, Jest, Vitest, Playwright, Go,
  and Rust, paired with a strict root-cause debugging protocol.
license: MIT
author: YouraLabs
version: 1.0.0
compatibility:
  - claude-code
  - antigravity
  - cursor
  - codex-cli
  - gemini-cli
  - deepseek
network_access: none
---

# Test & Debug Guard (`YouraLabs`)

Offline, zero-dependency test-hygiene auditor and root-cause debugging protocol for AI coding agents.
Uses Python 3 standard library only — **zero external API hosts**, **zero installs**, **zero network calls**.

## When to Activate

- Debugging failing tests, flaky CI runs, or unexplained runtime bugs.
- Writing or reviewing unit, integration, or E2E tests (`pytest`, `unittest`, `Jest`, `Vitest`, `Playwright`, `Go`, `Rust`).
- Auditing a repository's test suite for low-value, skipped, focused, or non-deterministic AI-generated tests.

## Core Workflow

1. **Run the deterministic test-hygiene scanner first:**
   ```bash
   python scripts/audit_tests.py . --format md
   ```
   Options:
   - `--format text` (compact terminal table, default)
   - `--format md` (structured Markdown report with fix guidance)
   - `--format json` (machine-readable output for agents/CI)
   - `--format html --out test-audit-report.html` (self-contained offline HTML dashboard)
   - `--fail-on critical|high|medium|low` (exits `1` when threshold met)

2. **Enforce the Root-Cause Iron Law before editing code:**
   - Never apply speculative patches, retries, sleeps, or mocks to hide a failure.
   - Load `references/root-cause-protocol.md` and follow the 5-step triage loop: **Reproduce → Isolate → Classify (Env/State/Deps/Logic) → Single-Variable Hypothesis → Fail-First Regression Test**.

3. **Use the right runner command (cross-platform):**
   - Load `references/framework-guide.md` for Windows PowerShell + Bash commands and flaky-wait replacements (never use `wait_for_timeout` / `waitForTimeout` / arbitrary `sleep`).

4. **Re-run scanner + affected test suite to verify:**
   ```bash
   python scripts/audit_tests.py . --fail-on high
   ```
   Report before/after Test Health Score (`0–100`), detected frameworks, exact findings fixed, and live test pass counts.

## Rule Coverage (`TDG-001` – `TDG-012`)

| Rule | Severity | Category | Check |
| --- | --- | --- | --- |
| `TDG-001` | CRITICAL | Coverage | Focused test (`.only(`, `fit(`, `fdescribe(`) silencing suite |
| `TDG-002` | HIGH | Quality | Tautological assertion (`assert True`, `expect(true).toBe(true)`) |
| `TDG-003` | HIGH | Flakiness | Hardcoded sleep / `waitForTimeout` / `wait_for_timeout` |
| `TDG-004` | HIGH | Quality | Swallowed exception (`except: pass`, empty `catch {}`) |
| `TDG-005` | HIGH | Portability | Hardcoded `/tmp/` or `/mnt/user-data/` path |
| `TDG-006` | MEDIUM | Coverage | Skipped/disabled test (`.skip(`, `xit(`, `@pytest.mark.skip`, `t.Skip`) |
| `TDG-007` | MEDIUM | Determinism | Unmocked live HTTPS call inside test file |
| `TDG-008` | MEDIUM | Determinism | Unseeded randomness / wall-clock (`Math.random()`, `Date.now()`, `random.random()`) |
| `TDG-009` | MEDIUM | Quality | Overly broad `pytest.raises(Exception)` masking error type |
| `TDG-010` | LOW | Hygiene | Debug leftover (`console.log`, `debugger`, `breakpoint()`, `pdb.set_trace`) |
| `TDG-011` | LOW | Coverage | Test function heuristic with zero assertions detected |
| `TDG-012` | INFO | Portability | Python `open()` / `read_text()` missing explicit `encoding=` |

## Output Quality Standard

Always deliver:
1. **Executive summary:** detected frameworks, test files scanned, Health Score (`0–100`), severity counts.
2. **Prioritized findings table:** `Rule | Severity | File:Line | Issue | Fix`.
3. **Minimal targeted fixes** (no unrelated rewrites).
4. **Verification proof:** before vs. after scanner score + actual test runner output.

## Security & Portability Guarantee

- **Zero network access:** Python stdlib only (`re`, `json`, `html`, `pathlib`, `argparse`).
- **UTF-8 & CRLF safe:** Works identically on Windows PowerShell, macOS, and Linux (Python 3.9+).
- **100% YouraLabs-Original Edition:** Licensed under MIT by YouraLabs.
