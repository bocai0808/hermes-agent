#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path


FILENAME_ILLEGAL_CHARS = set('/\\:*?"<>|')
READING_DIR = Path("02-知识库") / "阅读"
INBOX_PATH = Path("01-收件箱") / "inbox.md"
URL_RE = re.compile(r"https?://[^\s)>\]\"']+")
FEISHU_HOST_RE = re.compile(r"https?://[^/\s]*(?:feishu\.cn|larksuite\.com)/", re.IGNORECASE)
WECHAT_HOST_RE = re.compile(r"https?://[^/\s]*(?:mp\.weixin\.qq\.com|weixin\.qq\.com)/", re.IGNORECASE)


def select_fetch_strategy(user_input: str) -> str:
    urls = URL_RE.findall(user_input)
    body_candidate = URL_RE.sub("", user_input)
    body_candidate = re.sub(r"^\s*读\s*", "", body_candidate).strip()

    if len(body_candidate) >= 20:
        return "pasted_body"

    if not urls:
        return "request_paste_body"

    first_url = urls[0]
    if WECHAT_HOST_RE.search(first_url):
        return "request_paste_body"
    if FEISHU_HOST_RE.search(first_url):
        return "feishu_doc"
    return "public_web"


def slug(title: str, max_chars: int = 40) -> str:
    parts: list[str] = []
    previous_separator = False

    for char in title.strip():
        if char.isalnum():
            parts.append(char)
            previous_separator = False
            continue
        if char in FILENAME_ILLEGAL_CHARS or unicodedata.category(char)[0] in {"P", "S", "Z"}:
            if parts and not previous_separator:
                parts.append("-")
                previous_separator = True
            continue

    value = "".join(parts).strip("-")
    if not value:
        value = "untitled"
    return value[:max_chars].strip("-") or "untitled"


def dedup_path(target: Path) -> Path:
    if not target.exists():
        return target

    counter = 2
    while True:
        candidate = target.with_name(f"{target.stem}-{counter}{target.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def tick_inbox_line(line: str, *, source: str, title: str, filename: str) -> str:
    if "- [ ]" not in line:
        return line

    source = source.strip()
    title = title.strip()
    match_values = [source] if source.startswith(("http://", "https://")) else [title]
    match_values = [value for value in match_values if value]
    if not any(value in line for value in match_values):
        return line

    newline = "\n" if line.endswith("\n") else ""
    body = line[:-1] if newline else line
    body = body.replace("- [ ]", "- [x]", 1)
    return f"{body} → 已沉淀:阅读/{filename}{newline}"


def tick_inbox_file(inbox_path: Path, *, source: str, title: str, filename: str) -> bool:
    if not inbox_path.exists():
        return False

    lines = inbox_path.read_text(encoding="utf-8").splitlines(keepends=True)
    changed = False
    updated_lines: list[str] = []

    for line in lines:
        if not changed:
            updated = tick_inbox_line(line, source=source, title=title, filename=filename)
            if updated != line:
                changed = True
                updated_lines.append(updated)
                continue
        updated_lines.append(line)

    if changed:
        inbox_path.write_text("".join(updated_lines), encoding="utf-8")
    return changed


def save_reading_note(
    *,
    title: str,
    source: str,
    orig_date: str,
    tags: str,
    body_file: Path,
    lib: Path,
    today: date | None = None,
) -> Path:
    collected = (today or date.today()).isoformat()
    body = body_file.read_text(encoding="utf-8")
    if not body.strip():
        raise ValueError("body file is empty")

    reading_dir = lib / READING_DIR
    reading_dir.mkdir(parents=True, exist_ok=True)

    target = dedup_path(reading_dir / f"{collected}-{slug(title)}.md")
    target.write_text(body, encoding="utf-8")
    tick_inbox_file(lib / INBOX_PATH, source=source, title=title, filename=target.name)
    return target.relative_to(lib)


def log_agent_invocation(rel_path: Path, *, lib: Path) -> None:
    hermes_home_value = os.environ.get("HERMES_HOME")
    hermes_home = Path(hermes_home_value) if hermes_home_value else Path.home() / ".hermes"
    try:
        log_dir = hermes_home / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = (
            f"{timestamp} INFO read-to-library: save_reading_note.py wrote "
            f"{rel_path.as_posix()} in {lib}\n"
        )
        with (log_dir / "agent.log").open("a", encoding="utf-8") as log_file:
            log_file.write(log_line)
    except OSError:
        pass


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Save a reading note into bobo-nexus.")
    parser.add_argument("--title", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--orig-date", required=True)
    parser.add_argument("--tags", required=True)
    parser.add_argument("--body-file", required=True, type=Path)
    parser.add_argument("--lib", required=True, type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        rel_path = save_reading_note(
            title=args.title,
            source=args.source,
            orig_date=args.orig_date,
            tags=args.tags,
            body_file=args.body_file,
            lib=args.lib,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    log_agent_invocation(rel_path, lib=args.lib)
    print(rel_path.as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
