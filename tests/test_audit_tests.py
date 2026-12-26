import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import audit_tests as at  # noqa: E402


BAD_PY_TEST = """\
import pytest
import random
import time
import requests

@pytest.mark.skip
def test_bad_stuff():
    time.sleep(2)
    r = requests.get("https://example.com/api")
    x = random.random()
    p = "/tmp/output.txt"
    data = open(p).read()
    breakpoint()
    try:
        with pytest.raises(Exception):
            pass
    except Exception:
        pass
    assert True

def test_no_assert():
    y = 1 + 1
"""

BAD_JS_TEST = """\
test.only("focused test", async () => {
  await page.waitForTimeout(1500);
  const n = Math.random();
  console.log(n);
  try { doThing(); } catch {}
  expect(true).toBe(true);
});
"""

CLEAN_PY_TEST = """\
import unittest
from pathlib import Path


class TestAdder(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(2 + 2, 4)

    def test_utf8_read(self):
        text = Path("sample.txt").read_text(encoding="utf-8")
        self.assertIsInstance(text, str)
"""


class TestAuditTests(unittest.TestCase):
    def test_catches_all_12_rules(self):
        py_findings = at.scan_test_text(BAD_PY_TEST, "test_sample.py")
        js_findings = at.scan_test_text(BAD_JS_TEST, "app.spec.ts")
        rules = {f.rule for f in (py_findings + js_findings)}
        for idx in range(1, 13):
            expected = f"TDG-{idx:03d}"
            self.assertIn(expected, rules, f"Missing {expected} in {sorted(rules)}")
        self.assertLess(at.compute_score(py_findings + js_findings), 30)

    def test_clean_test_scores_100(self):
        findings = at.scan_test_text(CLEAN_PY_TEST, "test_clean.py")
        self.assertEqual(findings, [])
        self.assertEqual(at.compute_score(findings), 100)

    def test_detect_frameworks_and_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"devDependencies":{"vitest":"^3.0.0","playwright":"^1.50.0"}}', encoding="utf-8")
            (root / "pyproject.toml").write_text('[tool.pytest.ini_options]\n', encoding="utf-8")
            fws = at.detect_frameworks(root)
            self.assertIn("vitest", fws)
            self.assertIn("playwright", fws)
            self.assertIn("pytest", fws)

        findings = at.scan_test_text(BAD_JS_TEST, "app.spec.ts")
        md = at.format_markdown(findings, 1, ["vitest"])
        self.assertIn("| `TDG-001` |", md)
        payload = json.loads(at.format_json(findings, 1, ["vitest"]))
        self.assertEqual(payload["frameworks"], ["vitest"])
        html_out = at.format_html(findings, 1, ["vitest"])
        self.assertIn("Test &amp; Debug Guard Report", html_out)


if __name__ == "__main__":
    unittest.main()
