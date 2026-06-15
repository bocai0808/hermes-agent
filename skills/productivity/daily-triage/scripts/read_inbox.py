#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


INBOX_REL_PATH = Path("01-收件箱") / "inbox.md"
UNCHECKED_RE = re.compile(
    r"^\s*-\s*\[\s*\]\s+"
    r"(?P<date>\d{4}-\d{2}-\d{2})\s+"
    r"(?P<time>\d{2}:\d{2})\s+"
    r"(?P<body>.+?)\s*$"
)
TAG_RE = re.compile(r"(?:^|\s)#(?P<tag>[\w\u4e00-\u9fff-]+)")


def parse_inbox_line(line: str) -> dict[str, object]:
    raw = line.rstrip("\n")
    match = UNCHECKED_RE.match(raw)
    if not match:
        raise ValueError(f"not an unchecked inbox item: {raw}")

    body = match.group("body").strip()
    tags = [item.group("tag") for item in TAG_RE.finditer(body)]
    content = TAG_RE.sub("", body).strip()
    content = re.sub(r"\s{2,}", " ", content)
    return {
        "raw": raw,
        "date": match.group("date"),
        "time": match.group("time"),
        "content": content,
        "tags": tags,
    }


def extract_unchecked(text: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for line in str(text or "").splitlines():
        if not UNCHECKED_RE.match(line):
            continue
        items.append(parse_inbox_line(line))
    return items


def read_inbox_file(lib: str | Path) -> list[dict[str, object]]:
    inbox_path = Path(lib).expanduser() / INBOX_REL_PATH
    text = inbox_path.read_text(encoding="utf-8")
    return extract_unchecked(text)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Read unchecked bobo-nexus inbox items.")
    parser.add_argument("--lib", type=Path, required=True, help="Path to bobo-nexus root")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        items = read_inbox_file(args.lib)
    except OSError as exc:
        print(f"ERROR: cannot read inbox: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(items, ensure_ascii=False, indent=2))
    print(f"COUNT={len(items)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
