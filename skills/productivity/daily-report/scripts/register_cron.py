#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path
from typing import Callable, Iterable


COLLECT_WRAPPER_NAME = "daily_report_collect.py"
REMINDER_WRAPPER_NAME = "daily_report_reminder.py"
DEFAULT_REMINDER_SCHEDULE = "30 17 * * 1-5"
DEFAULT_DRAFT_SCHEDULE = "30 18 * * 1-5"
DEFAULT_DELIVER = "feishu"


def hermes_home(value: str | Path | None = None) -> Path:
    if value is not None:
        return Path(value).expanduser()
    raw = os.environ.get("HERMES_HOME")
    return Path(raw).expanduser() if raw else Path.home() / ".hermes"


def render_collect_wrapper() -> str:
    return f'''#!/usr/bin/env python3
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path


hermes_home = Path(os.environ.get("HERMES_HOME", str(Path.home() / ".hermes"))).expanduser()
script = hermes_home / "skills" / "productivity" / "daily-report" / "scripts" / "daily_report.py"
sys.argv = [str(script), "collect"] + sys.argv[1:]
runpy.run_path(str(script), run_name="__main__")
'''


def render_reminder_wrapper() -> str:
    return '''#!/usr/bin/env python3
print("今天做了啥？用『日报:』随手发我。")
'''


def _write_executable(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install_wrappers(*, hermes_home: str | Path | None = None) -> list[Path]:
    home = globals()["hermes_home"](hermes_home)
    scripts_dir = home / "scripts"
    collect = scripts_dir / COLLECT_WRAPPER_NAME
    reminder = scripts_dir / REMINDER_WRAPPER_NAME
    _write_executable(collect, render_collect_wrapper())
    _write_executable(reminder, render_reminder_wrapper())
    return [collect, reminder]


def build_job_specs(
    *,
    deliver: str | None = None,
    reminder_schedule: str | None = None,
    draft_schedule: str | None = None,
) -> list[dict]:
    delivery_target = deliver or os.environ.get("DAILY_REPORT_DELIVER") or DEFAULT_DELIVER
    reminder_cron = (
        reminder_schedule
        or os.environ.get("DAILY_REPORT_REMINDER_CRON")
        or DEFAULT_REMINDER_SCHEDULE
    )
    draft_cron = (
        draft_schedule
        or os.environ.get("DAILY_REPORT_DRAFT_CRON")
        or DEFAULT_DRAFT_SCHEDULE
    )
    draft_prompt = (
        "根据 daily_report_collect.py 注入的上下文生成今天的工作日报草稿。"
        "如果 DAILY_REPORT_STATUS=empty，只回复提醒，不要写草稿。"
        "如果 ready，只使用碎片和工作日报模板.md，不编造；生成草稿后运行 "
        "daily_report.py save-draft 保存，并把草稿作为最终回复。不要调用 send_message。"
    )
    return [
        {
            "name": "daily-report-reminder",
            "schedule": reminder_cron,
            "prompt": "提醒用户今天做了啥，用『日报:』随手记录。",
            "deliver": delivery_target,
            "script": REMINDER_WRAPPER_NAME,
            "no_agent": True,
        },
        {
            "name": "daily-report-draft",
            "schedule": draft_cron,
            "prompt": draft_prompt,
            "deliver": delivery_target,
            "skills": ["daily-report"],
            "script": COLLECT_WRAPPER_NAME,
            "no_agent": False,
        },
    ]


def _create_kwargs(spec: dict) -> dict:
    return {
        "prompt": spec.get("prompt"),
        "schedule": spec["schedule"],
        "name": spec["name"],
        "deliver": spec.get("deliver"),
        "skills": spec.get("skills"),
        "script": spec.get("script"),
        "no_agent": bool(spec.get("no_agent")),
    }


def _update_payload(spec: dict) -> dict:
    return {
        "prompt": spec.get("prompt"),
        "schedule": spec["schedule"],
        "name": spec["name"],
        "deliver": spec.get("deliver"),
        "skills": spec.get("skills") or [],
        "script": spec.get("script"),
        "no_agent": bool(spec.get("no_agent")),
    }


def upsert_job_specs(
    specs: Iterable[dict],
    *,
    list_jobs: Callable[..., list[dict]],
    create_job: Callable[..., dict],
    update_job: Callable[..., dict | None],
) -> list[dict]:
    existing_by_name = {
        str(job.get("name") or ""): job
        for job in list_jobs(include_disabled=True)
        if job.get("name")
    }
    results: list[dict] = []
    for spec in specs:
        existing = existing_by_name.get(spec["name"])
        if existing:
            updated = update_job(existing["id"], _update_payload(spec)) or existing
            results.append(
                {
                    "action": "updated",
                    "id": updated.get("id", existing["id"]),
                    "name": spec["name"],
                }
            )
            continue
        created = create_job(**_create_kwargs(spec))
        results.append(
            {
                "action": "created",
                "id": created.get("id"),
                "name": spec["name"],
            }
        )
    return results


def register_jobs(
    *,
    deliver: str | None = None,
    reminder_schedule: str | None = None,
    draft_schedule: str | None = None,
    hermes_home: str | Path | None = None,
) -> list[dict]:
    install_wrappers(hermes_home=hermes_home)
    from cron.jobs import create_job, list_jobs, update_job

    specs = build_job_specs(
        deliver=deliver,
        reminder_schedule=reminder_schedule,
        draft_schedule=draft_schedule,
    )
    return upsert_job_specs(
        specs,
        list_jobs=list_jobs,
        create_job=create_job,
        update_job=update_job,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Register daily report cron jobs.")
    parser.add_argument("--deliver", default=None, help="Cron delivery target, default: feishu")
    parser.add_argument("--reminder-schedule", default=None)
    parser.add_argument("--draft-schedule", default=None)
    parser.add_argument("--hermes-home", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    results = register_jobs(
        deliver=args.deliver,
        reminder_schedule=args.reminder_schedule,
        draft_schedule=args.draft_schedule,
        hermes_home=args.hermes_home,
    )
    for result in results:
        print(f"{result['action']} {result['name']} ({result['id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
