#!/usr/bin/env python3
"""Check exact evidence tokens across an editorial revision."""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from pathlib import Path

SCHEMA_VERSION = "agent-plus-editorial-preservation/v1"

# Preserve the whole written value. Calendar validation or conversion to an
# equivalent instant would lose differences in precision, offset and spelling.
DATE = r"\d{4}(?:-?[Ww]\d{2}(?:-?\d)?|-?\d{3,4}|-\d{2}(?:-\d{2})?)"
CLOCK = r"\d{2}(?::?\d{2}){0,2}(?:[.,]\d+)?"
ZONE = rf"(?:[Zz]|[+−-]{CLOCK})"
MERIDIEM = r"[ \t\u00a0\u202f]*(?:[AaPp][Mm]|[AaPp]\.[Mm]\.)"
TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?"
TIME_LITERAL = rf"(?:{TIME}|{CLOCK})(?:{MERIDIEM}|{ZONE})?"
TIMESTAMP = rf"{DATE}(?:[Tt ]{TIME_LITERAL})?"
STANDALONE_TIME = rf"{TIME}(?:{MERIDIEM}|{ZONE})?"

PREFIX = r"(?:[$£€][+−-]?|[+−-]?[$£€]?)"
# A trailing point is punctuation unless it introduces an exponent.
EXPONENT = r"[Ee][+−-]?\d+"
MANTISSA = rf"(?:\d+(?:,\d+)*(?:\.(?:\d+|(?={EXPONENT})))?|\.\d+)"
UNIT = r"[A-Za-zµμ°]*%?"
NUMBER = rf"{PREFIX}{MANTISSA}(?:{EXPONENT})?{UNIT}"
NUMERIC_PATTERN = re.compile(
    rf"(?<![\w.])(?<!\d,)(?:{TIMESTAMP}|{STANDALONE_TIME}|{NUMBER})(?![\w%°]|[.,]\d)"
)

TOKEN_PATTERNS = (
    re.compile(r"https?://[^\s)>\]}]+"),
    re.compile(r"`[^`\n]+`"),
    NUMERIC_PATTERN,
    re.compile(r"\[[^\]\n]+\]\(https?://[^)\n]+\)"),
    re.compile(r'"[^"\n]+"'),
    re.compile(r"“[^”\n]+”"),
)


def extract_tokens(text: str, protected: Iterable[str]) -> list[str]:
    """Return unique evidence tokens in stable source order."""
    found: list[tuple[int, str]] = []
    for pattern in TOKEN_PATTERNS:
        found.extend((match.start(), match.group(0)) for match in pattern.finditer(text))
    for value in protected:
        if not value:
            raise ValueError("Protected terms must not be empty")
        start = text.find(value)
        if start < 0:
            raise ValueError(f"Protected term is absent from source: {value}")
        found.append((start, value))

    unique: list[str] = []
    seen: set[str] = set()
    for _, token in sorted(found, key=lambda item: (item[0], -len(item[1]), item[1])):
        if token not in seen:
            seen.add(token)
            unique.append(token)
    return unique


def build_receipt(source: str, revised: str, protected: Iterable[str]) -> dict[str, object]:
    tokens = extract_tokens(source, protected)
    numeric_source = set(NUMERIC_PATTERN.findall(source))
    numeric_revised = set(NUMERIC_PATTERN.findall(revised))
    missing = []
    # Revisions often preserve source order. Start at the previous match,
    # then check earlier starts, including any that overlap the cursor.
    cursor = 0
    for token in tokens:
        if token in numeric_source:
            if token not in numeric_revised:
                missing.append(token)
            continue
        position = revised.find(token, cursor)
        if position < 0 and cursor:
            position = revised.find(token, 0, cursor + len(token) - 1)
        if position < 0:
            missing.append(token)
        else:
            cursor = position
    return {
        "schema_version": SCHEMA_VERSION,
        "verdict": "PASS" if not missing else "BLOCK",
        "checked_tokens": len(tokens),
        "missing_tokens": missing,
        "limits": [
            "Exact-token preservation only",
            "Does not verify semantic equivalence, causality, uncertainty, or voice",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("revised", type=Path)
    parser.add_argument("--protect", action="append", default=[])
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        receipt = build_receipt(
            args.source.read_text(encoding="utf-8"),
            args.revised.read_text(encoding="utf-8"),
            args.protect,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        receipt = {
            "schema_version": SCHEMA_VERSION,
            "verdict": "BLOCK",
            "error": str(exc),
        }

    if args.format == "json":
        print(json.dumps(receipt, sort_keys=True, separators=(",", ":")))
    elif receipt["verdict"] == "PASS":
        print(f"PASS: preserved {receipt['checked_tokens']} exact evidence tokens")
    else:
        print(f"BLOCK: {receipt.get('error') or receipt.get('missing_tokens')}")
    return 0 if receipt["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
