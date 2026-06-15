#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date as date_type, datetime
from pathlib import Path
from typing import Any


TRIAGE_REL_PATH = Path("05-分诊")
TEMPLATE_REL_PATH = Path("03-模板库") / "分诊清单模板.md"
ALLOWED_CATEGORIES = ("公司", "副业", "阅读", "生活", "学习", "其它")
ITEM_PREFIX_RE = re.compile(r"^\s*-\s*\[\s*\]\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+")
TAG_RE = re.compile(r"(?:^|\s)#[\w\u4e00-\u9fff-]+")


@dataclass
class ValidationResult:
    errors: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class WriteResult:
    path: Path
    stats: dict[str, int]
    validation: ValidationResult


def _hermes_home() -> Path:
    raw = os.environ.get("HERMES_HOME")
    return Path(raw).expanduser() if raw else Path.home() / ".hermes"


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


def _items(triage: dict[str, Any]) -> list[dict[str, Any]]:
    items = triage.get("items", [])
    return items if isinstance(items, list) else []


def _focus(triage: dict[str, Any]) -> list[str]:
    focus = triage.get("focus", [])
    return [str(item) for item in focus] if isinstance(focus, list) else []


def item_title(raw: str) -> str:
    title = ITEM_PREFIX_RE.sub("", str(raw or "")).strip()
    title = TAG_RE.sub("", title).strip()
    return re.sub(r"\s{2,}", " ", title)


def stats_for(triage: dict[str, Any]) -> dict[str, int]:
    items = _items(triage)
    return {
        "total": len(items),
        "focus": len(_focus(triage)),
        "claude": sum(1 for item in items if "Claude" in str(item.get("route", ""))),
        "self": sum(1 for item in items if "可自办" in str(item.get("route", ""))),
    }


def validate(
    triage: dict[str, Any],
    *,
    inbox_count: int,
    date: str | date_type | None = None,
    output_date: str | date_type | None = None,
) -> ValidationResult:
    expected_date = normalize_date(date)
    actual_date = normalize_date(output_date)
    items = _items(triage)
    focus = _focus(triage)
    errors: list[str] = []

    if len(items) != inbox_count:
        errors.append(f"按类条数 {len(items)} != inbox 未勾数 {inbox_count}")

    for item in items:
        category = str(item.get("category", "")).strip()
        if category not in ALLOWED_CATEGORIES:
            errors.append(f"非法类别: {category}")

    if len(focus) > 3:
        errors.append("今日三件事超过 3 件")

    item_raws = {str(item.get("raw", "")) for item in items}
    for raw in focus:
        if raw not in item_raws:
            errors.append(f"今日三件事不在按类清单: {raw}")

    if actual_date != expected_date:
        errors.append(f"文件名日期 {actual_date} != 今天 {expected_date}")

    return ValidationResult(errors)


def _strip_template_comment(template: str) -> str:
    return re.sub(r"^\s*<!--.*?-->\s*", "", template, count=1, flags=re.DOTALL)


def _heading_from_template(template: str, rendered_date: str) -> str:
    body = _strip_template_comment(template)
    for line in body.splitlines():
        if line.strip().startswith("# "):
            return line.replace("{{日期}}", rendered_date).rstrip()
    return f"# 分诊 · {rendered_date}"


def _group_items(items: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped = {category: [] for category in ALLOWED_CATEGORIES}
    for item in items:
        category = str(item.get("category", "")).strip()
        grouped.setdefault(category, []).append(item)
    return grouped


def render(template: str, triage: dict[str, Any], *, date: str | date_type | None = None) -> str:
    rendered_date = normalize_date(date)
    items = _items(triage)
    by_raw = {str(item.get("raw", "")): item for item in items}
    grouped = _group_items(items)
    stats = stats_for(triage)
    lines: list[str] = [
        _heading_from_template(template, rendered_date),
        "",
        "## 🎯 今日三件事(待你确认)",
    ]

    for index, raw in enumerate(_focus(triage), start=1):
        item = by_raw.get(raw, {})
        lines.append(f"{index}. {item_title(raw)} -> {item.get('next_step', '')}")
    if not _focus(triage):
        lines.append("（今日没有自动挑选聚焦项）")

    lines.extend(["", "## 📋 按类清单"])
    for category in ALLOWED_CATEGORIES:
        category_items = grouped.get(category, [])
        if not category_items:
            continue
        heading = "### 阅读(低优先,可即处理)" if category == "阅读" else f"### {category}"
        lines.extend(["", heading])
        for item in category_items:
            title = item_title(str(item.get("raw", "")))
            priority = str(item.get("priority", "")).strip()
            next_step = str(item.get("next_step", "")).strip()
            route = str(item.get("route", "")).strip()
            lines.append(f"- [ ] {title} · 优先级:{priority} · 下一步:{next_step} · {route}")

    lines.extend(
        [
            "",
            "## 📊 统计",
            (
                f"共 {stats['total']} 条未处理 · 今日聚焦 {stats['focus']} 件 · "
                f"{stats['claude']} 条待 Claude 深入 · {stats['self']} 条可自办"
            ),
        ]
    )

    clarification = [
        item_title(str(item.get("raw", "")))
        for item in items
        if "澄清" in str(item.get("next_step", "")) or "澄清" in str(item.get("route", ""))
    ]
    if clarification:
        lines.append(f"⚠️ 需你澄清:{'、'.join(clarification)}")

    return "\n".join(lines).rstrip() + "\n"


def log_agent_invocation(action: str, detail: str) -> None:
    try:
        log_dir = _hermes_home() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with (log_dir / "agent.log").open("a", encoding="utf-8") as log_file:
            log_file.write(f"{timestamp} INFO daily-triage: write_triage.py {action} {detail}\n")
    except OSError:
        pass


def write_triage_file(
    *,
    lib: str | Path,
    triage: dict[str, Any],
    inbox_count: int,
    date: str | date_type | None = None,
) -> WriteResult:
    rendered_date = normalize_date(date)
    output_path = Path(lib).expanduser() / TRIAGE_REL_PATH / f"{rendered_date}.md"
    validation = validate(
        triage,
        inbox_count=inbox_count,
        date=rendered_date,
        output_date=output_path.stem,
    )
    if not validation.ok:
        for error in validation.errors:
            print(f"CHECK: FAIL {error}", file=sys.stderr)
        raise SystemExit(1)

    template_path = Path(lib).expanduser() / TEMPLATE_REL_PATH
    template = template_path.read_text(encoding="utf-8")
    output = render(template, triage, date=rendered_date)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(output, encoding="utf-8")
    computed_stats = stats_for(triage)
    log_agent_invocation(
        "write",
        f"date={rendered_date} path={output_path} total={computed_stats['total']} "
        f"claude={computed_stats['claude']} self={computed_stats['self']}",
    )
    return WriteResult(path=output_path, stats=computed_stats, validation=validation)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Write a rendered daily triage list.")
    parser.add_argument("--lib", type=Path, required=True, help="Path to bobo-nexus root")
    parser.add_argument("--triage", type=Path, required=True, help="Path to triage JSON")
    parser.add_argument("--inbox-count", type=int, required=True)
    parser.add_argument("--date", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        triage = json.loads(args.triage.read_text(encoding="utf-8"))
        result = write_triage_file(
            lib=args.lib,
            triage=triage,
            inbox_count=args.inbox_count,
            date=args.date,
        )
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(result.path.relative_to(Path(args.lib).expanduser()))
    print(
        f"STATS total={result.stats['total']} focus={result.stats['focus']} "
        f"claude={result.stats['claude']} self={result.stats['self']}"
    )
    print("CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
