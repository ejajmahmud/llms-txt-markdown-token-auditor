"""Spec structure, link hygiene, HTML leakage, and token-budget auditor for llms.txt."""
from .core import (
    LlmsTxtAuditError,
    LlmsTxtAuditReport,
    LlmsTxtFinding,
    SectionTokenStats,
    audit_llms_txt,
    estimate_tokens,
    parse_llms_txt,
)

__version__ = "0.1.0"
__all__ = [
    "LlmsTxtAuditError",
    "LlmsTxtAuditReport",
    "LlmsTxtFinding",
    "SectionTokenStats",
    "audit_llms_txt",
    "estimate_tokens",
    "parse_llms_txt",
]
