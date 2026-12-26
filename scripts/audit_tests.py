#!/usr/bin/env python3
"""
Test & Debug Guard — Zero-Dependency Test-Hygiene & Anti-Flake Auditor
Copyright (c) 2026 YouraLabs — MIT License

Scans test files across Python, JS/TS, Playwright, Go, and Rust strictly locally
using Python 3 stdlib only. UTF-8 and CRLF safe. Zero network access.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Sequence

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
SEVERITY_PENALTY = {"CRITICAL": 25, "HIGH": 10, "MEDIUM": 4, "LOW": 2, "INFO": 0}
FAIL_LEVELS = ("critical", "high", "medium", "low", "info")

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "target",
    ".next",
    "coverage",
}
TEST_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs"}

TEST_NAME_RE = re.compile(
    r"(?:^test_.*\.py$|_test\.py$|\.(?:test|spec)\.(?:[mc]?[jt]sx?)$|_test\.go$)",
    re.IGNORECASE,
)

# Rule patterns
FOCUSED_RE = re.compile(r"\b(?:it|test|describe)\.only\s*\(|\bfit\s*\(|\bfdescribe\s*\(|@pytest\.mark\.only\b")
TAUTOLOGY_RE = re.compile(
    r"^\s*assert\s+True\s*(?:#.*)?$"
    r"|\bexpect\s*\(\s*true\s*\)\s*\.toBe\s*\(\s*true\s*\)"
    r"|\bexpect\s*\(\s*1\s*\)\s*\.toBe\s*\(\s*1\s*\)"
    r"|\bassert_eq!\s*\(\s*1\s*,\s*1\s*\)",
    re.IGNORECASE,
)
FLAKY_WAIT_RE = re.compile(
    r"\btime\.sleep\s*\(|\bwaitForTimeout\s*\(|\bwait_for_timeout\s*\(|\bThread\.sleep\s*\("
)
SWALLOW_PY_RE = re.compile(r"except(?:\s+Exception|\s+BaseException)?\s*(?:as\s+\w+)?\s*:\s*pass\b")
SWALLOW_JS_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")
LINUX_TEMP_RE = re.compile(r"""['"](?:/tmp/|/mnt/user-data/)""")
SKIPPED_RE = re.compile(
    r"\b(?:it|test|describe)\.skip\s*\(|\bxit\s*\(|\bxdescribe\s*\(|@unittest\.skip\b|@pytest\.mark\.skip\b|\bt\.Skip\s*\("
)
LIVE_HTTP_RE = re.compile(
    r"""\b(?:requests\.(?:get|post|put|delete)|httpx\.(?:get|post)|fetch|http\.Get)\s*\(\s*['"]https://"""
)
NONDET_RE = re.compile(r"\b(?:Math\.random\s*\(\)|Date\.now\s*\(\)|random\.random\s*\(\))")
BROAD_RAISES_RE = re.compile(r"pytest\.raises\s*\(\s*(?:Exception|BaseException)\s*\)")
DEBUG_LEFT_RE = re.compile(r"\b(?:console\.log\s*\(|debugger\s*;|breakpoint\s*\(\)|pdb\.set_trace\s*\(|fmt\.Println\s*\()")
PY_OPEN_NO_ENC_RE = re.compile(r"\b(?:open|read_text|write_text)\s*\([^)]*\)")
PY_ASSERT_KW_RE = re.compile(r"\b(?:assert|self\.assert\w*|pytest\.raises|assertRaises)\b")
JS_ASSERT_KW_RE = re.compile(r"\b(?:expect|assert|should|toBe|toEqual|toHave)\b")
GO_ASSERT_KW_RE = re.compile(r"\b(?:t\.(?:Error|Errorf|Fatal|Fatalf|Fail)|require\.|assert\.)")


@dataclass
class Finding:
    rule: str
    severity: str
    category: str
    file: str
    line: int
    message: str
    snippet: str
    fix: str


def detect_frameworks(root: Path) -> List[str]:
    """Detect test frameworks from repository config files without executing anything."""
    if not root.exists() or root.is_file():
        return []
    found: List[str] = []
    pkg_json = root / "package.json"
    if pkg_json.is_file():
        txt = pkg_json.read_text(encoding="utf-8", errors="replace").lower()
        for fw in ("vitest", "jest", "playwright", "cypress", "mocha"):
            if f'"{fw}"' in txt:
                found.append(fw)
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        txt = pyproject.read_text(encoding="utf-8", errors="replace").lower()
        if "pytest" in txt:
            found.append("pytest")
    if (root / "pytest.ini").is_file() or (root / "conftest.py").is_file():
        if "pytest" not in found:
            found.append("pytest")
    if (root / "go.mod").is_file():
        found.append("go-test")
    if (root / "Cargo.toml").is_file():
        found.append("cargo-test")
    if any(TEST_NAME_RE.match(p.name) and p.suffix == ".py" for p in _iter_test_files(root)):
        if "pytest" not in found:
            found.append("unittest")
    return sorted(set(found))


def _iter_test_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    if not target.exists():
        return []
    results: List[Path] = []
    for p in target.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() not in TEST_EXTS:
            continue
        in_test_dir = any(part.lower() in {"tests", "test", "__tests__", "e2e", "spec"} for part in p.parts)
        if TEST_NAME_RE.match(p.name) or (in_test_dir and p.suffix.lower() == ".rs"):
            results.append(p)
        elif p.suffix.lower() == ".rs":
            txt = p.read_text(encoding="utf-8", errors="replace")
            if "#[test]" in txt or "#[cfg(test)]" in txt:
                results.append(p)
    return sorted(set(results))


def _check_empty_py_tests(lines: Sequence[str], display_path: str, add) -> None:
    """Heuristic for Python test functions lacking any assertion keyword."""
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)def\s+(test_[A-Za-z0-9_]+)\s*\(", lines[i])
        if not m:
            i += 1
            continue
        indent = len(m.group(1))
        name = m.group(2)
        start = i
        i += 1
        body_lines: List[str] = []
        while i < len(lines):
            raw = lines[i]
            if not raw.strip():
                i += 1
                continue
            cur_indent = len(raw) - len(raw.lstrip(" "))
            if cur_indent <= indent:
                break
            body_lines.append(raw)
            i += 1
        body = "\n".join(body_lines)
        if body_lines and not PY_ASSERT_KW_RE.search(body):
            add(
                "TDG-011",
                "LOW",
                "Coverage",
                start + 1,
                f"Test function '{name}' contains no assertion keyword.",
                lines[start],
                "Assert an observable outcome (return value, state change, or specific exception).",
            )


def scan_test_text(text: str, display_path: str) -> List[Finding]:
    """Analyze a single test file string (CRLF-normalized) and return sorted findings."""
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.splitlines()
    suffix = Path(display_path).suffix.lower()
    is_py = suffix == ".py"
    findings: List[Finding] = []
    add = lambda rule, sev, cat, ln, msg, snip, fix: findings.append(
        Finding(rule, sev, cat, display_path, ln, msg, snip.strip()[:160], fix)
    )

    for idx, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        ln = idx + 1

        if FOCUSED_RE.search(raw):
            add(
                "TDG-001",
                "CRITICAL",
                "Coverage",
                ln,
                "Focused/exclusive test modifier silently skips the rest of the test suite.",
                raw,
                "Remove .only / fit / fdescribe before committing.",
            )
        if TAUTOLOGY_RE.search(raw):
            add(
                "TDG-002",
                "HIGH",
                "Quality",
                ln,
                "Tautological always-true assertion provides zero regression protection.",
                raw,
                "Replace with an assertion against real behavior or output.",
            )
        if FLAKY_WAIT_RE.search(raw):
            add(
                "TDG-003",
                "HIGH",
                "Flakiness",
                ln,
                "Hardcoded sleep/timeout wait causes flaky and slow CI runs.",
                raw,
                "Wait on explicit conditions (expect(locator).toBeVisible(), Event.wait, or fake timers).",
            )
        if SWALLOW_PY_RE.search(raw) or SWALLOW_JS_RE.search(raw):
            add(
                "TDG-004",
                "HIGH",
                "Quality",
                ln,
                "Exception is silently swallowed inside a test.",
                raw,
                "Let unexpected errors fail the test, or assert the specific exception type.",
            )
        # Multi-line Python `except ...:\n    pass`
        if is_py and re.match(r"^\s*except(?:\s+[^:]+)?\s*:\s*$", raw) and idx + 1 < len(lines):
            if re.match(r"^\s+pass\s*(?:#.*)?$", lines[idx + 1]):
                add(
                    "TDG-004",
                    "HIGH",
                    "Quality",
                    ln,
                    "Multi-line except block silently passes inside a test.",
                    raw,
                    "Remove the bare pass and fail loudly or assert the expected exception.",
                )
        if LINUX_TEMP_RE.search(raw):
            add(
                "TDG-005",
                "HIGH",
                "Portability",
                ln,
                "Hardcoded Linux-only path (/tmp/ or /mnt/user-data/) breaks Windows CI.",
                raw,
                "Use tmp_path / tempfile.TemporaryDirectory() (Python), os.tmpdir() (Node), or t.TempDir() (Go).",
            )
        if SKIPPED_RE.search(raw):
            add(
                "TDG-006",
                "MEDIUM",
                "Coverage",
                ln,
                "Skipped/disabled test found.",
                raw,
                "Fix the root cause or document a tracked issue ID next to the skip reason.",
            )
        if LIVE_HTTP_RE.search(raw):
            add(
                "TDG-007",
                "MEDIUM",
                "Determinism",
                ln,
                "Live HTTPS call inside a test introduces network flakiness.",
                raw,
                "Mock the HTTP boundary or replay a local recorded fixture.",
            )
        if NONDET_RE.search(raw):
            add(
                "TDG-008",
                "MEDIUM",
                "Determinism",
                ln,
                "Unseeded random or live wall-clock call can make assertions non-deterministic.",
                raw,
                "Inject a deterministic seed or freeze the clock with fake timers.",
            )
        if is_py and BROAD_RAISES_RE.search(raw):
            add(
                "TDG-009",
                "MEDIUM",
                "Quality",
                ln,
                "pytest.raises(Exception) is overly broad and can mask unintended failures.",
                raw,
                "Assert the exact exception subclass (and optional match= pattern).",
            )
        if DEBUG_LEFT_RE.search(raw):
            add(
                "TDG-010",
                "LOW",
                "Hygiene",
                ln,
                "Debug statement left inside a test file.",
                raw,
                "Remove console.log / debugger / breakpoint / pdb.set_trace / fmt.Println.",
            )
        if is_py:
            for om in PY_OPEN_NO_ENC_RE.finditer(raw):
                call = om.group(0)
                if "encoding=" not in call and "'rb'" not in call and '"rb"' not in call and "'wb'" not in call and '"wb"' not in call:
                    if call.startswith("open(") and ("read_text" not in call):
                        add(
                            "TDG-012",
                            "INFO",
                            "Portability",
                            ln,
                            "Python text open()/read_text()/write_text() omits explicit encoding='utf-8'.",
                            call,
                            "Pass encoding='utf-8' so Windows cp1252 defaults do not break tests.",
                        )
                    elif call.startswith("read_text(") or call.startswith("write_text("):
                        add(
                            "TDG-012",
                            "INFO",
                            "Portability",
                            ln,
                            "Python text read_text()/write_text() omits explicit encoding='utf-8'.",
                            call,
                            "Pass encoding='utf-8' so Windows cp1252 defaults do not break tests.",
                        )

    if is_py:
        _check_empty_py_tests(lines, display_path, add)

    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.file, f.line, f.rule))
    return findings


def compute_score(findings: Sequence[Finding]) -> int:
    penalty = sum(SEVERITY_PENALTY.get(f.severity, 0) for f in findings)
    return max(0, 100 - penalty)


def summarize_counts(findings: Sequence[Finding]) -> dict:
    counts = {sev: 0 for sev in SEVERITY_ORDER}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    return counts


def format_text(findings: Sequence[Finding], files_scanned: int, frameworks: Sequence[str]) -> str:
    score = compute_score(findings)
    counts = summarize_counts(findings)
    fw_str = ", ".join(frameworks) if frameworks else "none detected"
    out = [
        f"Test & Debug Guard (YouraLabs) | Files: {files_scanned} | Score: {score}/100 | Frameworks: {fw_str}",
        "Counts: " + " | ".join(f"{k}={v}" for k, v in counts.items()),
    ]
    if not findings:
        out.append("PASS — No test-hygiene findings detected.")
        return "\n".join(out)
    out.append("-" * 92)
    out.append(f"{'RULE':<8} {'SEV':<9} {'LOCATION':<34} MESSAGE")
    out.append("-" * 92)
    for f in findings:
        out.append(f"{f.rule:<8} {f.severity:<9} {f.file + ':' + str(f.line):<34} {f.message}")
    return "\n".join(out)


def format_markdown(findings: Sequence[Finding], files_scanned: int, frameworks: Sequence[str]) -> str:
    score = compute_score(findings)
    counts = summarize_counts(findings)
    fw_str = ", ".join(frameworks) if frameworks else "none detected"
    lines = [
        "# Test & Debug Guard Audit Report",
        "",
        f"> **Test Health Score:** **{score}/100** | **Files Scanned:** {files_scanned} | **Frameworks:** {fw_str} | "
        f"**Critical:** {counts['CRITICAL']} | **High:** {counts['HIGH']} | "
        f"**Medium:** {counts['MEDIUM']} | **Low:** {counts['LOW']} | **Info:** {counts['INFO']}",
        "",
    ]
    if not findings:
        lines.append("All scanned test files passed with zero findings.")
        return "\n".join(lines)
    lines.extend([
        "| Rule | Severity | Location | Category | Finding | Fix |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for f in findings:
        lines.append(
            f"| `{f.rule}` | **{f.severity}** | `{f.file}:{f.line}` | {f.category} | "
            f"{f.message.replace('|', '\\|')} | {f.fix.replace('|', '\\|')} |"
        )
    lines.extend(["", "_Generated offline by Test & Debug Guard — YouraLabs (MIT License)._"])
    return "\n".join(lines)


def format_json(findings: Sequence[Finding], files_scanned: int, frameworks: Sequence[str]) -> str:
    payload = {
        "tool": "test-debug-guard",
        "vendor": "YouraLabs",
        "version": "1.0.0",
        "frameworks": list(frameworks),
        "files_scanned": files_scanned,
        "score": compute_score(findings),
        "counts": summarize_counts(findings),
        "findings": [asdict(f) for f in findings],
    }
    return json.dumps(payload, indent=2)


def format_html(findings: Sequence[Finding], files_scanned: int, frameworks: Sequence[str]) -> str:
    score = compute_score(findings)
    counts = summarize_counts(findings)
    fw_str = html.escape(", ".join(frameworks) if frameworks else "none detected")
    tone = "#15803d" if score >= 85 else "#b45309" if score >= 60 else "#b91c1c"
    badge_colors = {
        "CRITICAL": ("#fee2e2", "#991b1b"),
        "HIGH": ("#ffedd5", "#9a3412"),
        "MEDIUM": ("#fef3c7", "#92400e"),
        "LOW": ("#e0f2fe", "#075985"),
        "INFO": ("#f1f5f9", "#475569"),
    }
    rows = []
    for f in findings:
        bg, fg = badge_colors.get(f.severity, ("#f1f5f9", "#334155"))
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(f.rule)}</code></td>"
            f"<td><span class='pill' style='background:{bg};color:{fg}'>{html.escape(f.severity)}</span></td>"
            f"<td><code>{html.escape(f.file)}:{f.line}</code></td>"
            f"<td>{html.escape(f.message)}<div class='fix'>Fix: {html.escape(f.fix)}</div></td>"
            "</tr>"
        )
    tbody = "\n".join(rows) or "<tr><td colspan='4'>No findings detected.</td></tr>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Test &amp; Debug Guard Report — YouraLabs</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 32px; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  .head {{ display: flex; justify-content: space-between; align-items: center; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; margin-bottom: 18px; }}
  .score {{ font-size: 32px; font-weight: 800; color: {tone}; }}
  .stats {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 18px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 16px; }}
  .card span {{ display: block; font-size: 11px; color: #64748b; text-transform: uppercase; letter-spacing: .04em; }}
  .card strong {{ font-size: 22px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 12px 14px; border-bottom: 1px solid #e2e8f0; font-size: 13px; vertical-align: top; }}
  th {{ background: #f1f5f9; font-size: 11px; text-transform: uppercase; color: #475569; }}
  .pill {{ display: inline-block; padding: 3px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .fix {{ color: #475569; font-size: 12px; margin-top: 4px; }}
  .foot {{ margin-top: 14px; font-size: 12px; color: #64748b; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div><h1 style="margin:0;font-size:20px">Test &amp; Debug Guard Report</h1><div style="color:#64748b;font-size:13px">YouraLabs &middot; {files_scanned} file(s) &middot; Frameworks: {fw_str}</div></div>
    <div class="score">{score}/100</div>
  </div>
  <div class="stats">
    <div class="card"><span>Critical</span><strong>{counts['CRITICAL']}</strong></div>
    <div class="card"><span>High</span><strong>{counts['HIGH']}</strong></div>
    <div class="card"><span>Medium</span><strong>{counts['MEDIUM']}</strong></div>
    <div class="card"><span>Low</span><strong>{counts['LOW']}</strong></div>
    <div class="card"><span>Info</span><strong>{counts['INFO']}</strong></div>
  </div>
  <table>
    <thead><tr><th>Rule</th><th>Severity</th><th>Location</th><th>Finding &amp; Fix</th></tr></thead>
    <tbody>{tbody}</tbody>
  </table>
  <div class="foot">Offline report generated by Test &amp; Debug Guard (YouraLabs, MIT License). Zero network calls.</div>
</div>
</body>
</html>
"""


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offline test-hygiene & anti-flake auditor (YouraLabs).")
    parser.add_argument("path", nargs="?", default=".", help="Test file or repository directory to scan.")
    parser.add_argument("--format", choices=("text", "md", "json", "html"), default="text", help="Output format.")
    parser.add_argument("--out", help="Optional output file path.")
    parser.add_argument("--fail-on", choices=FAIL_LEVELS, help="Exit 1 if any finding is at or above this severity.")
    args = parser.parse_args(argv)

    target = Path(args.path)
    files = _iter_test_files(target)
    if not files:
        print(f"No test files found at: {target}", file=sys.stderr)
        return 2

    frameworks = detect_frameworks(target if target.is_dir() else target.parent)
    all_findings: List[Finding] = []
    for fpath in files:
        try:
            display = fpath.relative_to(target).as_posix() if target.is_dir() else fpath.name
        except ValueError:
            display = fpath.name
        content = fpath.read_text(encoding="utf-8", errors="replace")
        all_findings.extend(scan_test_text(content, display))

    all_findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.file, f.line, f.rule))
    if args.format == "md":
        rendered = format_markdown(all_findings, len(files), frameworks)
    elif args.format == "json":
        rendered = format_json(all_findings, len(files), frameworks)
    elif args.format == "html":
        rendered = format_html(all_findings, len(files), frameworks)
    else:
        rendered = format_text(all_findings, len(files), frameworks)

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.format} report to {args.out} ({len(all_findings)} finding(s), score {compute_score(all_findings)}/100).")
    else:
        print(rendered)

    if args.fail_on:
        threshold = SEVERITY_ORDER[args.fail_on.upper()]
        if any(SEVERITY_ORDER[f.severity] <= threshold for f in all_findings):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
