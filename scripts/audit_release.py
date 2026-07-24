#!/usr/bin/env python3
"""Fail when a release tree appears to contain secrets or private runtime data."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
FORBIDDEN_NAMES = {
    "receiver.env",
    "state.json",
    "pairing.json",
    "receiver.lock",
}
PATTERNS = {
    "Telegram bot token": re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}\b"),
    "OpenAI-style secret": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "private key": re.compile(r"-----BEGIN(?: [A-Z0-9]+)* PRIVATE KEY-----"),
    "private macOS home path": re.compile("/" + r"Users/[^/\s]+/"),
    "private Windows home path": re.compile(
        r"\b[A-Za-z]:\\Users\\[^\\\s]+\\", re.I
    ),
}


def main() -> int:
    findings: list[str] = []
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED for part in relative.parts):
            continue
        if not path.is_file():
            continue
        if path.name in FORBIDDEN_NAMES:
            findings.append(f"{relative}: forbidden runtime filename")
            continue
        if path.stat().st_size > 2_000_000:
            findings.append(f"{relative}: file is unexpectedly large")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append(f"{relative}: unexpected binary file")
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append(f"{relative}: possible {label}")
    if findings:
        print("Release audit failed:", file=sys.stderr)
        for finding in findings:
            print(f"- {finding}", file=sys.stderr)
        return 1
    print("Release audit passed: no secrets or private runtime data detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
