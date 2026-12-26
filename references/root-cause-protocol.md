# Root-Cause Debugging Protocol

**Iron Law:** Never edit application code to fix a failure you cannot reproduce and explain with evidence.

---

## 5-Step Triage Loop

### 1. Reproduce Deterministically
- Run **only** the failing test or minimal command with verbose tracebacks.
- Capture the exact exit code, error message, stack trace, and environment (OS, runtime version).

### 2. Isolate State & Variables
- Does it fail when run alone?
  - **Passes alone, fails in suite:** shared mutable state, uncleaned temp files, leftover env vars, or execution-order coupling.
  - **Fails alone too:** deterministic setup/config/logic bug.

### 3. Classify Before Editing Source Code
Check in this exact order:
1. **Environment / Fixtures:** missing env var, wrong working directory, stale cache, path separator (`\` vs `/`), UTF-8/cp1252 encoding.
2. **Dependencies / Mocks:** version mismatch, outdated mock signature, network call leaking in CI.
3. **Async / Timing:** race condition, missing `await`, unawaited promise, hardcoded sleep hiding real readiness.
4. **Application Logic:** boundary condition, null/empty input, off-by-one, wrong state transition.

### 4. Single-Variable Hypothesis + Fail-First Regression Test
- State one testable hypothesis (e.g., *"Parser drops trailing row when file uses CRLF line endings"*).
- Write or narrow a test that **fails for that exact reason** before touching production code.

### 5. Minimal Fix & Suite Verification
- Fix only the root cause — do not wrap errors in broad `try/except` or add arbitrary sleeps/retries.
- Re-run the targeted test, then the full affected suite, then `python scripts/audit_tests.py . --fail-on high`.
