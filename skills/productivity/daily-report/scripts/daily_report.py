#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys
from datetime import date as date_type, datetime
from pathlib import Path


DEFAULT_NEXUS_PATH = Path("/Users/bobo/work/bobo-nexus")
REPORT_REL_PATH = Path("04-报告")
TEMPLATE_REL_PATH = Path("03-模板库") / "工作日报模板.md"


def _hermes_home() -> Path:
    raw = os.environ.get("HERMES_HOME")
    return Path(raw).expanduser() if raw else Path.home() / ".hermes"


def _load_env_file_value(name: str) -> str | None:
    env_path = _hermes_home() / ".env"
    if not env_path.exists():
        return None
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, _, value = stripped.partition("=")
            if key.strip() == name:
                return value.strip().strip("\"'")
    except OSError:
        return None
    return None


def get_work_report_dir(work_report_dir: str | Path | None = None) -> Path:
    if work_report_dir is not None:
        return Path(work_report_dir).expanduser()
    raw = os.environ.get("WORK_REPORT_DIR") or _load_env_file_value("WORK_REPORT_DIR")
    if raw:
        return Path(raw).expanduser()
    raw_nexus = os.environ.get("BOBO_NEXUS_PATH") or _load_env_file_value("BOBO_NEXUS_PATH")
    nexus = Path(raw_nexus).expanduser() if raw_nexus else DEFAULT_NEXUS_PATH
    return nexus / REPORT_REL_PATH


def get_template_path(template_path: str | Path | None = None) -> Path:
    if template_path is not None:
        return Path(template_path).expanduser()
    raw_template = os.environ.get("WORK_REPORT_TEMPLATE") or _load_env_file_value("WORK_REPORT_TEMPLATE")
    if raw_template:
        return Path(raw_template).expanduser()
    raw_nexus = os.environ.get("BOBO_NEXUS_PATH") or _load_env_file_value("BOBO_NEXUS_PATH")
    nexus = Path(raw_nexus).expanduser() if raw_nexus else DEFAULT_NEXUS_PATH
    return nexus / TEMPLATE_REL_PATH


def normalize_date(value: str | date_type | None = None) -> str:
    if value is None:
        return date_type.today().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date_type):
        return value.isoformat()
    text = str(value).strip()
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError as exc:
        raise ValueError("date must use YYYY-MM-DD format") from exc


def _format_ts(ts: str | datetime | None = None) -> str:
    if ts is None:
        return datetime.now().strftime("%H:%M")
    if isinstance(ts, datetime):
        return ts.strftime("%H:%M")
    text = str(ts).strip()
    if not text:
        return datetime.now().strftime("%H:%M")
    for parser in (
        lambda raw: datetime.fromisoformat(raw),
        lambda raw: datetime.strptime(raw, "%H:%M"),
        lambda raw: datetime.strptime(raw, "%H:%M:%S"),
    ):
        try:
            return parser(text).strftime("%H:%M")
        except ValueError:
            continue
    return text


def buffer_path(date: str | date_type | None = None, work_report_dir: str | Path | None = None) -> Path:
    return get_work_report_dir(work_report_dir) / "buffer" / f"{normalize_date(date)}.md"


def draft_path(date: str | date_type | None = None, work_report_dir: str | Path | None = None) -> Path:
    return get_work_report_dir(work_report_dir) / "日报" / f"{normalize_date(date)}-日报.md"


def append_fragment(
    *,
    date: str | date_type | None = None,
    text: str,
    ts: str | datetime | None = None,
    work_report_dir: str | Path | None = None,
) -> Path:
    body = str(text or "").strip()
    if not body:
        raise ValueError("fragment text is empty")

    path = buffer_path(date, work_report_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"- {_format_ts(ts)} {body}\n")
    return path


def read_day_fragments(
    *,
    date: str | date_type | None = None,
    work_report_dir: str | Path | None = None,
) -> list[str]:
    path = buffer_path(date, work_report_dir)
    if not path.exists():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def save_draft(
    *,
    date: str | date_type | None = None,
    content: str,
    work_report_dir: str | Path | None = None,
) -> Path:
    body = str(content or "")
    if not body.strip():
        raise ValueError("draft content is empty")
    path = draft_path(date, work_report_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def collect_context(
    *,
    date: str | date_type | None = None,
    work_report_dir: str | Path | None = None,
    template_path: str | Path | None = None,
) -> str:
    report_date = normalize_date(date)
    report_dir = get_work_report_dir(work_report_dir)
    fragments = read_day_fragments(date=report_date, work_report_dir=report_dir)
    buffer_file = buffer_path(report_date, report_dir)
    draft_file = draft_path(report_date, report_dir)

    lines = [
        "# Daily Report Cron Context",
        f"DATE={report_date}",
        f"WORK_REPORT_DIR={report_dir}",
        f"BUFFER_PATH={buffer_file}",
    ]
    if not fragments:
        lines.extend(
            [
                "DAILY_REPORT_STATUS=empty",
                "REMINDER=今天还没记，现在补吗？用「日报: ...」发我。",
            ]
        )
        return "\n".join(lines) + "\n"

    template_file = get_template_path(template_path)
    try:
        template = template_file.read_text(encoding="utf-8")
        template_status = "ready"
    except OSError as exc:
        template = f"[模板读取失败: {exc}]"
        template_status = "missing"

    lines.extend(
        [
            "DAILY_REPORT_STATUS=ready",
            f"DRAFT_PATH={draft_file}",
            f"TEMPLATE_PATH={template_file}",
            f"TEMPLATE_STATUS={template_status}",
            "",
            "## Fragments",
            "\n".join(fragments),
            "",
            "## Template",
            template.rstrip(),
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def log_agent_invocation(action: str, detail: str) -> None:
    try:
        log_dir = _hermes_home() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with (log_dir / "agent.log").open("a", encoding="utf-8") as log_file:
            log_file.write(f"{timestamp} INFO daily-report: daily_report.py {action} {detail}\n")
    except OSError:
        pass


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Daily work report helper.")
    parser.add_argument("--work-report-dir", type=Path)
    subparsers = parser.add_subparsers(dest="command", required=True)

    append = subparsers.add_parser("append", help="Append one work fragment to the daily buffer.")
    append.add_argument("--date", default=None)
    append.add_argument("--ts", default=None)
    append.add_argument("--text", required=True)

    read = subparsers.add_parser("read", help="Print today's buffered fragments.")
    read.add_argument("--date", default=None)

    save = subparsers.add_parser("save-draft", help="Save a generated daily report draft.")
    save.add_argument("--date", default=None)
    save.add_argument("--content", default=None)
    save.add_argument("--content-file", type=Path, default=None)

    collect = subparsers.add_parser("collect", help="Print cron context for the daily report agent run.")
    collect.add_argument("--date", default=None)
    collect.add_argument("--template-path", type=Path, default=None)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "append":
            path = append_fragment(
                date=args.date,
                text=args.text,
                ts=args.ts,
                work_report_dir=args.work_report_dir,
            )
            log_agent_invocation("append", f"date={normalize_date(args.date)} path={path}")
            print(path)
            return 0

        if args.command == "read":
            fragments = read_day_fragments(date=args.date, work_report_dir=args.work_report_dir)
            log_agent_invocation("read", f"date={normalize_date(args.date)} count={len(fragments)}")
            if fragments:
                print("\n".join(fragments))
            return 0

        if args.command == "save-draft":
            if args.content_file:
                content = args.content_file.read_text(encoding="utf-8")
            else:
                content = args.content or ""
            path = save_draft(date=args.date, content=content, work_report_dir=args.work_report_dir)
            log_agent_invocation("save-draft", f"date={normalize_date(args.date)} path={path}")
            print(path)
            return 0

        if args.command == "collect":
            context = collect_context(
                date=args.date,
                work_report_dir=args.work_report_dir,
                template_path=args.template_path,
            )
            status = "ready" if "DAILY_REPORT_STATUS=ready" in context else "empty"
            log_agent_invocation("collect", f"date={normalize_date(args.date)} status={status}")
            print(context, end="")
            return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
