# Cross-Platform Test Runner & Anti-Flake Guide

Use these exact commands on Windows PowerShell, macOS, and Linux. Always replace hardcoded sleeps with explicit condition waits.

---

## Auto-Detected Framework Commands

| Framework | Single Failing Test | Full Suite |
| --- | --- | --- |
| **pytest** | `pytest path/to/test_x.py -k "test_name" -x --tb=long` | `pytest -q` |
| **unittest** | `python -m unittest tests.test_x.TestClass.test_name -v` | `python -m unittest discover -s tests -v` |
| **Vitest** | `npx vitest run path/file.test.ts -t "test name"` | `npx vitest run` |
| **Jest** | `npx jest path/file.test.ts -t "test name"` | `npx jest --ci` |
| **Playwright** | `npx playwright test tests/flow.spec.ts -g "name"` | `npx playwright test` |
| **Go** | `go test -v ./pkg -run TestName` | `go test ./...` |
| **Rust** | `cargo test test_name -- --nocapture` | `cargo test` |

---

## Replacing Flaky Waits (`TDG-003`)

- **Playwright:** Never call `page.waitForTimeout(2000)` or `page.wait_for_timeout(2000)`. Use `await expect(locator).toBeVisible()` or `page.wait_for_selector(...)` / `wait_for_load_state("networkidle")`.
- **JS/TS unit tests:** Never rely on `setTimeout` racing async code. Use `vi.useFakeTimers()` / `jest.useFakeTimers()` or `await waitFor(...)`.
- **Python tests:** Never call `time.sleep(...)` to wait for background work. Use `threading.Event.wait(timeout=...)`, mocked clocks, or polling loops with short explicit deadlines.

## Cross-Platform Temp Paths (`TDG-005`)

- **Python:** Use `tmp_path` (pytest) or `tempfile.TemporaryDirectory()` (stdlib), never `/tmp/...`.
- **Node/TS:** Use `fs.mkdtempSync(path.join(os.tmpdir(), "test-"))`, never `/tmp/...`.
- **Go:** Use `t.TempDir()`.
