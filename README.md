# Test & Debug Guard — YouraLabs Edition

> **100% offline, zero-dependency test-hygiene auditor & root-cause debugging protocol** for pytest, unittest, Jest, Vitest, Playwright, Go, and Rust.

- **Owner:** YouraLabs (`github.com/YouraNeo`)
- **License:** MIT (`LICENSE` — Copyright 2026 YouraLabs)
- **Runtime:** Python 3.9+ stdlib only (UTF-8 & CRLF safe, zero installs, zero network calls)
- **Outputs:** Terminal table, Markdown (`--format md`), structured JSON (`--format json`), and self-contained offline HTML report (`--format html`)

## Quick Start

```bash
# Audit repo test suite and print Markdown report
python scripts/audit_tests.py . --format md

# Generate offline HTML dashboard
python scripts/audit_tests.py . --format html --out test-audit-report.html

# Fail CI when HIGH or CRITICAL test-hygiene issues exist
python scripts/audit_tests.py . --fail-on high
```

## What It Catches (`TDG-001` – `TDG-012`)

- Focused/exclusive tests (`.only(`, `fit(`, `fdescribe(`) silently skipping CI suites (`TDG-001`)
- Tautological always-true assertions (`assert True`, `expect(true).toBe(true)`) (`TDG-002`)
- Hardcoded flaky waits (`time.sleep`, `waitForTimeout`, `wait_for_timeout`, `Thread.sleep`) (`TDG-003`)
- Swallowed exceptions (`except: pass`, empty `catch {}`) (`TDG-004`)
- Hardcoded Linux temp paths (`/tmp/`, `/mnt/user-data/`) breaking Windows (`TDG-005`)
- Skipped tests, unmocked live HTTPS calls, unseeded randomness, broad `pytest.raises(Exception)`, debug leftovers, assertion-less test stubs, and missing UTF-8 encoding (`TDG-006`–`TDG-012`)

## Verification

```bash
python -m unittest discover -s tests -v
```
