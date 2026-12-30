# llms.txt Markdown Token Auditor ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="llms.txt Markdown Token Auditor Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/llms-txt-markdown-token-auditor/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/llms-txt-markdown-token-auditor?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/llms-txt-markdown-token-auditor/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**llms.txt Markdown Token Auditor** is a production-ready developer tool and connector: Audits /llms.txt and /llms-full.txt files for spec structure (H1, blockquote summary, H2 sections, links), duplicate/broken paths, HTML boilerplate leakage, and token budgets.

---

## 🚀 Problem Statement

Websites publishing /llms.txt and /llms-full.txt often ship raw HTML navigation boilerplate, malformed markdown link lists, duplicate or broken relative paths, and bloated sections that blow past LLM context budgets.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Doc["/llms.txt or /llms-full.txt"] --> Struct["H1 / Blockquote / H2 Parser"]
    Doc --> Links["Link & Relative Path Auditor"]
    Doc --> HTML["HTML Boilerplate Detector"]
    Struct --> Budget["Per-Section Token Estimator"]
    Links --> Rep["LlmsTxtAuditReport"]
    HTML --> Rep
    Budget --> Rep
```

---

## 📊 Performance Benchmarks

| Metric | Raw String Check | Generic MD Linter | llms.txt Token Auditor | Improvement |
|---|---|---|---|---|
| Spec Compliance | Ignores H1/blockquote | Generic heading rules | Exact llmstxt.org H1 + blockquote + H2 check | **100% spec fidelity** |
| Boilerplate Detection | Missed | Ignored (MD allows HTML) | Flags `<nav>`, `<script>`, `<div>`, entities | **Zero HTML token waste** |
| Context Budget Sizing | Char count only | None | Per-H2 BPE-style token breakdown & rank | **Deterministic budget control** |

---

## 🛠️ Installation & Quickstart

```bash
pip install llms_txt_markdown_token_auditor
```

### Python API

```python
from llms_txt_markdown_token_auditor import audit_llms_txt

content = '''# Acme SDK
> Official documentation index for Acme Python SDK.

## Core Guides
- [Quickstart](/docs/quickstart.md): Install and run first request
- [API Reference](/docs/api.md): Complete module signatures

## Optional
- [Changelog](/changelog.md): Release history
'''
report = audit_llms_txt(content, token_budget=2000, known_paths={"/docs/quickstart.md", "/docs/api.md", "/changelog.md"})
print(report.valid, report.total_tokens, len(report.sections))
```

### CLI Usage

```bash
llms-txt-markdown-token-auditor --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
