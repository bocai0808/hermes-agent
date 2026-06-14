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


def load_daily_report():
    assert SCRIPT_PATH.exists(), f"missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_report", SCRIPT_PATH)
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

    expected = tmp_path / "drafts" / "2026-06-14-日报.md"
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
    assert "DRAFT_PATH=" in context
    assert "## Fragments" in context
    assert "- 09:05 改了 X，修了 3 个 bug" in context
    assert "## Template" in context
    assert "# 工作日报模板" in context
