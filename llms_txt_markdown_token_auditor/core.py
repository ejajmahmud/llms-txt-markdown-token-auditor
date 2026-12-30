"""Core parser and auditor for /llms.txt and /llms-full.txt Markdown specifications."""
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse


MD_LINK_RE = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)]+)\)(?:\s*:\s*(.+))?\s*$")
INLINE_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
HTML_BOILERPLATE_RE = re.compile(
    r"<\s*(?:script|style|nav|footer|header|aside|div|span|iframe|svg|form|button)\b|<!--",
    re.IGNORECASE,
)
HTML_ENTITY_RE = re.compile(r"&(?:nbsp|amp|lt|gt|quot|mdash|ndash);")
TOKEN_CHUNK_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]")


class LlmsTxtAuditError(ValueError):
    """Raised when llms.txt input is empty or non-string."""


@dataclass(frozen=True)
class LlmsTxtFinding:
    """Single structural, hygiene, leakage, or budget finding."""

    code: str
    severity: str
    line: int
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "line": self.line,
            "message": self.message,
        }


@dataclass(frozen=True)
class SectionTokenStats:
    """Token and link statistics for one H2 section."""

    heading: str
    tokens: int
    links: int
    chars: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "heading": self.heading,
            "tokens": self.tokens,
            "links": self.links,
            "chars": self.chars,
        }


@dataclass(frozen=True)
class LlmsTxtAuditReport:
    """Aggregated audit report for /llms.txt or /llms-full.txt."""

    valid: bool
    title: Optional[str]
    has_blockquote: bool
    total_tokens: int
    token_budget: int
    total_links: int
    sections: List[SectionTokenStats] = field(default_factory=list)
    findings: List[LlmsTxtFinding] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "title": self.title,
            "has_blockquote": self.has_blockquote,
            "total_tokens": self.total_tokens,
            "token_budget": self.token_budget,
            "total_links": self.total_links,
            "sections": [s.to_dict() for s in self.sections],
            "findings": [f.to_dict() for f in self.findings],
        }


def estimate_tokens(text: str) -> int:
    """Deterministic subword-aware token estimator without external tokenizers."""
    if not text:
        return 0
    chunks = TOKEN_CHUNK_RE.findall(text)
    total = 0.0
    for ch in chunks:
        if ch.isalnum() or "_" in ch:
            total += max(1.0, math.ceil(len(ch) / 4.0))
        else:
            total += 0.6
    return max(1, int(round(total)))


def parse_llms_txt(content: str) -> Dict[str, Any]:
    """Parse an llms.txt document into title, blockquote, sections, and links."""
    if not isinstance(content, str) or not content.strip():
        raise LlmsTxtAuditError("llms.txt content must be a non-empty string")

    lines = content.splitlines()
    h1_titles: List[Tuple[int, str]] = []
    blockquotes: List[Tuple[int, str]] = []
    sections: List[Dict[str, Any]] = []
    current_section: Optional[Dict[str, Any]] = None
    preamble_lines: List[str] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            h1_titles.append((idx, stripped[2:].strip()))
        elif stripped.startswith("## "):
            if current_section is not None:
                sections.append(current_section)
            current_section = {
                "heading": stripped[3:].strip(),
                "line": idx,
                "lines": [],
                "links": [],
            }
        else:
            if current_section is None:
                preamble_lines.append(line)
                if stripped.startswith(">"):
                    blockquotes.append((idx, stripped[1:].strip()))
            else:
                current_section["lines"].append(line)
                m = MD_LINK_RE.match(line)
                if m:
                    current_section["links"].append(
                        {"line": idx, "label": m.group(1).strip(), "url": m.group(2).strip(), "desc": (m.group(3) or "").strip()}
                    )
                else:
                    for lm in INLINE_LINK_RE.finditer(line):
                        current_section["links"].append(
                            {"line": idx, "label": lm.group(1).strip(), "url": lm.group(2).strip(), "desc": ""}
                        )

    if current_section is not None:
        sections.append(current_section)

    return {
        "h1_titles": h1_titles,
        "blockquotes": blockquotes,
        "preamble": "\n".join(preamble_lines),
        "sections": sections,
    }


def _validate_link_url(
    url: str,
    line_no: int,
    seen_urls: Set[str],
    known_paths: Optional[Set[str]],
) -> List[LlmsTxtFinding]:
    findings: List[LlmsTxtFinding] = []
    if not url:
        findings.append(LlmsTxtFinding("LINK_URL_EMPTY", "error", line_no, "Markdown link has empty URL"))
        return findings

    if " " in url:
        findings.append(LlmsTxtFinding("LINK_URL_UNESCAPED_SPACE", "error", line_no, f"URL '{url}' contains spaces"))

    lowered = url.lower()
    if lowered.startswith(("javascript:", "data:", "vbscript:")):
        findings.append(LlmsTxtFinding("LINK_UNSAFE_SCHEME", "error", line_no, f"Unsafe URL scheme in '{url}'"))
        return findings

    if url in seen_urls:
        findings.append(LlmsTxtFinding("DUPLICATE_LINK_URL", "warning", line_no, f"Duplicate URL '{url}' in llms.txt"))
    else:
        seen_urls.add(url)

    parsed = urlparse(url)
    if not parsed.scheme:
        path_part = parsed.path
        segments = [seg for seg in path_part.split("/") if seg]
        if ".." in segments:
            findings.append(
                LlmsTxtFinding("BROKEN_RELATIVE_TRAVERSAL", "error", line_no, f"Relative traversal '..' in '{url}'")
            )
        if known_paths is not None and path_part not in known_paths:
            findings.append(
                LlmsTxtFinding("BROKEN_RELATIVE_PATH", "error", line_no, f"Relative path '{path_part}' not found in site inventory")
            )
    return findings


def audit_llms_txt(
    content: str,
    *,
    token_budget: int = 4096,
    known_paths: Optional[Set[str]] = None,
    require_blockquote: bool = True,
    is_full: bool = False,
) -> LlmsTxtAuditReport:
    """Audit /llms.txt or /llms-full.txt for spec structure, link hygiene, HTML leakage, and token budget."""
    parsed = parse_llms_txt(content)
    findings: List[LlmsTxtFinding] = []

    h1s = parsed["h1_titles"]
    title: Optional[str] = h1s[0][1] if h1s else None
    if not h1s:
        findings.append(LlmsTxtFinding("MISSING_H1_TITLE", "error", 1, "llms.txt must start with a '# Title' H1 heading"))
    elif len(h1s) > 1:
        findings.append(
            LlmsTxtFinding("MULTIPLE_H1_HEADINGS", "error", h1s[1][0], "llms.txt must contain exactly one H1 heading")
        )
    elif h1s[0][0] != 1:
        findings.append(
            LlmsTxtFinding("H1_NOT_FIRST_LINE", "warning", h1s[0][0], "H1 title should appear on the first line")
        )

    has_blockquote = len(parsed["blockquotes"]) > 0
    if require_blockquote and not has_blockquote:
        findings.append(
            LlmsTxtFinding("MISSING_BLOCKQUOTE_SUMMARY", "error", 2, "Expected '> summary' blockquote after H1 title")
        )

    lines = content.splitlines()
    in_code_fence = False
    for line_no, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            continue
        if HTML_BOILERPLATE_RE.search(line):
            findings.append(
                LlmsTxtFinding(
                    "HTML_BOILERPLATE_LEAK",
                    "error",
                    line_no,
                    "Detected raw HTML layout/script tag leaked into Markdown",
                )
            )
        elif HTML_ENTITY_RE.search(line):
            findings.append(
                LlmsTxtFinding(
                    "HTML_ENTITY_LEAK",
                    "warning",
                    line_no,
                    "Detected unescaped HTML entity in Markdown",
                )
            )

    sections_raw = parsed["sections"]
    if not sections_raw and not is_full:
        findings.append(
            LlmsTxtFinding("MISSING_H2_SECTIONS", "error", len(lines), "llms.txt must contain at least one '## Section'")
        )

    seen_urls: Set[str] = set()
    section_stats: List[SectionTokenStats] = []
    total_links = 0

    for sec in sections_raw:
        sec_text = f"## {sec['heading']}\n" + "\n".join(sec["lines"])
        sec_tokens = estimate_tokens(sec_text)
        links = sec["links"]
        total_links += len(links)
        if not links and not is_full:
            findings.append(
                LlmsTxtFinding(
                    "EMPTY_SECTION_LINKS",
                    "warning",
                    sec["line"],
                    f"Section '## {sec['heading']}' contains no markdown links",
                )
            )
        for lk in links:
            findings.extend(_validate_link_url(lk["url"], lk["line"], seen_urls, known_paths))

        section_stats.append(
            SectionTokenStats(
                heading=sec["heading"],
                tokens=sec_tokens,
                links=len(links),
                chars=len(sec_text),
            )
        )

    total_tokens = estimate_tokens(content)
    if token_budget > 0 and total_tokens > token_budget:
        findings.append(
            LlmsTxtFinding(
                "TOKEN_BUDGET_EXCEEDED",
                "error",
                1,
                f"Estimated {total_tokens} tokens exceeds budget of {token_budget}",
            )
        )

    return LlmsTxtAuditReport(
        valid=not any(f.severity == "error" for f in findings),
        title=title,
        has_blockquote=has_blockquote,
        total_tokens=total_tokens,
        token_budget=token_budget,
        total_links=total_links,
        sections=sorted(section_stats, key=lambda s: s.tokens, reverse=True),
        findings=findings,
    )
