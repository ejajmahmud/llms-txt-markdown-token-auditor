"""CLI entrypoint for llms-txt-markdown-token-auditor."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import LlmsTxtAuditError, audit_llms_txt


def _demo_reports() -> List[Dict[str, Any]]:
    good_md = """# Acme Cloud AI
> Developer index for Acme Cloud APIs and SDKs.

## Docs
- [Quickstart](/docs/quickstart.md): Deploy your first worker
- [Authentication](/docs/auth.md): Configure OAuth tokens

## Optional
- [Changelog](/changelog.md): Version history
"""
    bad_md = """## Missing H1
<nav class="top-bar"><a href="/home">Home</a></nav>
- [Broken](../secret/path.md): Bad traversal
- [XSS](javascript:alert(1)): Unsafe scheme
"""
    return [
        audit_llms_txt(
            good_md,
            token_budget=1024,
            known_paths={"/docs/quickstart.md", "/docs/auth.md", "/changelog.md"},
        ).to_dict(),
        audit_llms_txt(bad_md, token_budget=20).to_dict(),
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="llms-txt-markdown-token-auditor",
        description="Audit /llms.txt and /llms-full.txt structure, links, HTML leakage, and token budgets.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in valid and failing llms.txt demos")
    parser.add_argument("--input", type=str, help="Path to llms.txt Markdown file or JSON {content, token_budget}")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.demo:
        reports = _demo_reports()
        if args.json:
            print(json.dumps({"demo": True, "reports": reports}, indent=2))
        else:
            for idx, rep in enumerate(reports, start=1):
                print(
                    f"demo[{idx}] valid={rep['valid']} tokens={rep['total_tokens']}/{rep['token_budget']} "
                    f"findings={len(rep['findings'])}"
                )
        return 0

    if not args.input:
        parser.error("Provide --input <path> or --demo")

    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        if args.input.lower().endswith(".json"):
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise LlmsTxtAuditError("input JSON must be an object")
            known = set(data["known_paths"]) if isinstance(data.get("known_paths"), list) else None
            report = audit_llms_txt(
                str(data.get("content", "")),
                token_budget=int(data.get("token_budget", 4096)),
                known_paths=known,
                is_full=bool(data.get("is_full", False)),
            )
        else:
            report = audit_llms_txt(raw)
    except (OSError, json.JSONDecodeError, LlmsTxtAuditError, TypeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(
            f"valid={report.valid} title={report.title} tokens={report.total_tokens}/{report.token_budget} "
            f"findings={len(report.findings)}"
        )
        for f in report.findings:
            print(f"[{f.severity}] L{f.line} {f.code}: {f.message}")
    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
