import importlib.util
from datetime import datetime
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "productivity"
    / "daily-report"
    / "scripts"
    / "daily_report.py"
)
REGISTER_SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "productivity"
    / "daily-report"
    / "scripts"
    / "register_cron.py"
)
SKILL_PATH = REPO_ROOT / "skills" / "productivity" / "daily-report" / "SKILL.md"


def load_daily_report():
    assert SCRIPT_PATH.exists(), f"missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_report", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_register_cron():
    assert REGISTER_SCRIPT_PATH.exists(), f"missing script: {REGISTER_SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("register_cron", REGISTER_SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_append_fragment_writes_timestamped_line_to_daily_buffer(tmp_path):
    module = load_daily_report()

    result = module.append_fragment(
        date="2026-06-14",
        text="改了 X，修了 3 个 bug",
        ts=datetime(2026, 6, 14, 9, 5),
        work_report_dir=tmp_path,
    )

    expected = tmp_path / "buffer" / "2026-06-14.md"
    assert result == expected
    assert expected.read_text(encoding="utf-8") == "- 09:05 改了 X，修了 3 个 bug\n"


def test_append_fragment_appends_without_overwriting_existing_entries(tmp_path):
    module = load_daily_report()

    module.append_fragment(
        date="2026-06-14",
        text="上午联调飞书入口",
        ts=datetime(2026, 6, 14, 9, 5),
        work_report_dir=tmp_path,
    )
    module.append_fragment(
        date="2026-06-14",
        text="下午补了日报脚本测试",
        ts=datetime(2026, 6, 14, 15, 30),
        work_report_dir=tmp_path,
    )

    assert (tmp_path / "buffer" / "2026-06-14.md").read_text(encoding="utf-8") == (
        "- 09:05 上午联调飞书入口\n"
        "- 15:30 下午补了日报脚本测试\n"
    )


def test_read_day_fragments_returns_empty_list_when_buffer_missing(tmp_path):
    module = load_daily_report()

    assert module.read_day_fragments(date="2026-06-14", work_report_dir=tmp_path) == []


def test_read_day_fragments_ignores_blank_lines(tmp_path):
    module = load_daily_report()
    buffer_file = tmp_path / "buffer" / "2026-06-14.md"
    buffer_file.parent.mkdir(parents=True)
    buffer_file.write_text("\n- 09:05 上午联调\n\n- 15:30 下午测试\n", encoding="utf-8")

    assert module.read_day_fragments(date="2026-06-14", work_report_dir=tmp_path) == [
        "- 09:05 上午联调",
        "- 15:30 下午测试",
    ]


def test_save_draft_writes_daily_draft_and_returns_path(tmp_path):
    module = load_daily_report()

    result = module.save_draft(
        date="2026-06-14",
        content="# 工作日报\n\n1. 项目推进\n",
        work_report_dir=tmp_path,
    )

    expected = tmp_path / "日报" / "2026-06-14-日报.md"
    assert result == expected
    assert expected.read_text(encoding="utf-8") == "# 工作日报\n\n1. 项目推进\n"


def test_date_is_validated_before_building_paths(tmp_path):
    module = load_daily_report()

    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        module.append_fragment(
            date="../2026-06-14",
            text="不能路径穿越",
            ts=datetime(2026, 6, 14, 9, 5),
            work_report_dir=tmp_path,
        )


def test_collect_context_reports_empty_buffer_without_template_body(tmp_path):
    module = load_daily_report()
    template = tmp_path / "工作日报模板.md"
    template.write_text("# 模板不该在空缓冲时注入\n", encoding="utf-8")

    context = module.collect_context(
        date="2026-06-14",
        work_report_dir=tmp_path / "reports",
        template_path=template,
    )

    assert "DAILY_REPORT_STATUS=empty" in context
    assert "今天还没记" in context
    assert "# 模板不该在空缓冲时注入" not in context


def test_collect_context_includes_fragments_template_and_draft_path(tmp_path):
    module = load_daily_report()
    template = tmp_path / "工作日报模板.md"
    template.write_text("# 工作日报模板\n\n## 今日工作\n", encoding="utf-8")
    module.append_fragment(
        date="2026-06-14",
        text="改了 X，修了 3 个 bug",
        ts=datetime(2026, 6, 14, 9, 5),
        work_report_dir=tmp_path / "reports",
    )

    context = module.collect_context(
        date="2026-06-14",
        work_report_dir=tmp_path / "reports",
        template_path=template,
    )

    assert "DAILY_REPORT_STATUS=ready" in context
    assert f"DRAFT_PATH={tmp_path / 'reports' / '日报' / '2026-06-14-日报.md'}" in context
    assert "## Fragments" in context
    assert "- 09:05 改了 X，修了 3 个 bug" in context
    assert "## Template" in context
    assert "# 工作日报模板" in context


def test_skill_frontmatter_routes_daily_report_and_cron_workflows():
    text = SKILL_PATH.read_text(encoding="utf-8")

    assert "name: daily-report" in text
    for phrase in (
        "日报:",
        "记:",
        "工作日报",
        "碎片",
        "傍晚",
        "cron",
        "飞书",
    ):
        assert phrase in text


def test_work_report_dir_docs_point_at_bobo_nexus_report_root():
    text = SKILL_PATH.read_text(encoding="utf-8")

    for phrase in (
        "/Users/bobo/work/bobo-nexus/04-报告",
        "WORK_REPORT_DIR",
        "04-报告/日报",
    ):
        assert phrase in text

    assert "工作内容不进 bobo-nexus" not in text
    assert "~/.hermes/work-reports" not in text
    assert "WORK_REPORT_DIR/drafts" not in text


def test_skill_requires_buffer_append_before_ack_and_user_only_delivery():
    text = SKILL_PATH.read_text(encoding="utf-8")

    for phrase in (
        "daily_report.py append",
        "追加成功后",
        "👌",
        "草稿只发给用户本人",
        "严禁发到工作群",
        "不编造",
        "缺失留空",
    ):
        assert phrase in text


def test_skill_cron_instructions_collect_template_and_save_draft():
    text = SKILL_PATH.read_text(encoding="utf-8")

    for phrase in (
        "daily_report.py collect",
        "DAILY_REPORT_STATUS=empty",
        "daily_report.py save-draft",
        "工作日报模板.md",
        "不要把模板顶部注释写进日报",
        "不要调用 send_message",
    ):
        assert phrase in text


def test_register_cron_builds_reminder_and_draft_job_specs():
    module = load_register_cron()

    specs = module.build_job_specs(deliver="feishu")

    reminder = next(spec for spec in specs if spec["name"] == "daily-report-reminder")
    draft = next(spec for spec in specs if spec["name"] == "daily-report-draft")
    assert reminder["schedule"] == "30 17 * * 1-5"
    assert reminder["script"] == module.REMINDER_WRAPPER_NAME
    assert reminder["no_agent"] is True
    assert draft["schedule"] == "30 18 * * 1-5"
    assert draft["script"] == module.COLLECT_WRAPPER_NAME
    assert draft["skills"] == ["daily-report"]
    assert draft["deliver"] == "feishu"
    assert "save-draft" in draft["prompt"]


def test_register_cron_installs_wrappers_under_hermes_scripts(tmp_path):
    module = load_register_cron()

    installed = module.install_wrappers(hermes_home=tmp_path)

    collect = tmp_path / "scripts" / module.COLLECT_WRAPPER_NAME
    reminder = tmp_path / "scripts" / module.REMINDER_WRAPPER_NAME
    assert installed == [collect, reminder]
    assert "daily-report" in collect.read_text(encoding="utf-8")
    assert "collect" in collect.read_text(encoding="utf-8")
    assert "今天做了啥" in reminder.read_text(encoding="utf-8")


def test_register_cron_upserts_existing_named_jobs():
    module = load_register_cron()
    calls = []
    existing = [{"id": "abc123", "name": "daily-report-draft"}]
    specs = [
        {
            "name": "daily-report-draft",
            "schedule": "30 18 * * 1-5",
            "prompt": "draft",
            "deliver": "feishu",
            "skills": ["daily-report"],
            "script": module.COLLECT_WRAPPER_NAME,
            "no_agent": False,
        },
        {
            "name": "daily-report-reminder",
            "schedule": "30 17 * * 1-5",
            "prompt": "reminder",
            "deliver": "feishu",
            "script": module.REMINDER_WRAPPER_NAME,
            "no_agent": True,
        },
    ]

    result = module.upsert_job_specs(
        specs,
        list_jobs=lambda include_disabled=True: existing,
        create_job=lambda **kwargs: calls.append(("create", kwargs)) or {"id": "new", **kwargs},
        update_job=lambda job_id, updates: calls.append(("update", job_id, updates)) or {"id": job_id, **updates},
    )

    assert calls[0][0:2] == ("update", "abc123")
    assert calls[1][0] == "create"
    assert result == [
        {"action": "updated", "id": "abc123", "name": "daily-report-draft"},
        {"action": "created", "id": "new", "name": "daily-report-reminder"},
    ]
