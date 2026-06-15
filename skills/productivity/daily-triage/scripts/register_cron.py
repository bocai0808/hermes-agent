#!/usr/bin/env python3
import argparse
import os
import sys
from pathlib import Path
from typing import Callable, Iterable


DEFAULT_SCHEDULE = "0 7 * * *"
DEFAULT_DELIVER = "feishu"
DEFAULT_PROMPT = (
    "执行每日分诊：读取 bobo-nexus 收件箱未完成项，生成今日清单，并回复今日三件事、路径和统计。"
    "inbox 为空也必须回复「今日收件箱为空,无需分诊」，不要回复 [SILENT]。"
)


def build_job_specs(
    *,
    deliver: str | None = None,
    schedule: str | None = None,
) -> list[dict]:
    delivery_target = deliver or os.environ.get("DAILY_TRIAGE_DELIVER") or DEFAULT_DELIVER
    triage_schedule = schedule or os.environ.get("DAILY_TRIAGE_CRON") or DEFAULT_SCHEDULE
    return [
        {
            "name": "daily-triage",
            "schedule": triage_schedule,
            "prompt": DEFAULT_PROMPT,
            "deliver": delivery_target,
            "skills": ["daily-triage"],
            "script": None,
            "no_agent": False,
        }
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
    schedule: str | None = None,
) -> list[dict]:
    from cron.jobs import create_job, list_jobs, update_job

    return upsert_job_specs(
        build_job_specs(deliver=deliver, schedule=schedule),
        list_jobs=list_jobs,
        create_job=create_job,
        update_job=update_job,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Register daily triage cron job.")
    parser.add_argument("--deliver", default=None, help="Cron delivery target, default: feishu")
    parser.add_argument("--schedule", default=None, help="Cron expression, default: 0 7 * * *")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    results = register_jobs(deliver=args.deliver, schedule=args.schedule)
    for result in results:
        print(f"{result['action']} {result['name']} ({result['id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
