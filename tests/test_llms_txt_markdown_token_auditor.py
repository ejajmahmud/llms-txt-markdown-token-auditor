import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from llms_txt_markdown_token_auditor import (
    LlmsTxtAuditError,
    audit_llms_txt,
    estimate_tokens,
)
from llms_txt_markdown_token_auditor.cli import main


class TestLlmsTxtMarkdownTokenAuditor(unittest.TestCase):
    VALID_LLMS = """# Example Docs
> Concise documentation index for Example AI SDK.

## Guides
- [Getting Started](/guides/start.md): Quickstart instructions
- [Auth](/guides/auth.md): Bearer and OAuth guide

## Optional
- [FAQ](/faq.md): Frequently asked questions
"""

    def test_valid_llms_txt_passes(self):
        rep = audit_llms_txt(
            self.VALID_LLMS,
            token_budget=1000,
            known_paths={"/guides/start.md", "/guides/auth.md", "/faq.md"},
        )
        self.assertTrue(rep.valid)
        self.assertEqual(rep.title, "Example Docs")
        self.assertTrue(rep.has_blockquote)
        self.assertEqual(rep.total_links, 3)
        self.assertGreater(rep.total_tokens, 20)

    def test_detects_missing_h1_blockquote_and_html_leakage(self):
        bad = """## Only Section
<div class="sidebar">Navigation &nbsp; menu</div>
<script>console.log(1)</script>
- [Same](/a.md)
- [Same](/a.md)
"""
        rep = audit_llms_txt(bad)
        codes = {f.code for f in rep.findings}
        self.assertFalse(rep.valid)
        self.assertIn("MISSING_H1_TITLE", codes)
        self.assertIn("MISSING_BLOCKQUOTE_SUMMARY", codes)
        self.assertIn("HTML_BOILERPLATE_LEAK", codes)
        self.assertIn("DUPLICATE_LINK_URL", codes)

    def test_broken_relative_paths_and_unsafe_schemes(self):
        md = """# Site
> Summary

## Links
- [Escape](../etc/passwd): Traversal
- [Missing](/docs/nonexistent.md): Missing file
- [Evil](javascript:alert(1)): Bad scheme
"""
        rep = audit_llms_txt(md, known_paths={"/docs/real.md"})
        codes = {f.code for f in rep.findings}
        self.assertFalse(rep.valid)
        self.assertIn("BROKEN_RELATIVE_TRAVERSAL", codes)
        self.assertIn("BROKEN_RELATIVE_PATH", codes)
        self.assertIn("LINK_UNSAFE_SCHEME", codes)

    def test_token_budget_and_code_fence_html_ignored(self):
        md = """# Code Site
> Summary with code example.

## Snippets
- [Example](/ex.md): Code snippet below

```html
<div class="ok-in-fence">Example HTML</div>
```
"""
        rep_ok = audit_llms_txt(md, token_budget=500, is_full=True)
        self.assertTrue(rep_ok.valid)

        rep_over = audit_llms_txt(md, token_budget=5, is_full=True)
        self.assertFalse(rep_over.valid)
        self.assertIn("TOKEN_BUDGET_EXCEEDED", {f.code for f in rep_over.findings})
        self.assertGreater(estimate_tokens(md), 5)

    def test_empty_input_raises_error(self):
        with self.assertRaises(LlmsTxtAuditError):
            audit_llms_txt("   ")

    def test_cli_demo_and_input_file(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        demo = json.loads(buf.getvalue())
        self.assertTrue(demo["reports"][0]["valid"])
        self.assertFalse(demo["reports"][1]["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "llms.txt"
            p.write_text(self.VALID_LLMS, encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc2 = main(["--input", str(p), "--json"])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(out.getvalue())["valid"])


if __name__ == "__main__":
    unittest.main()
