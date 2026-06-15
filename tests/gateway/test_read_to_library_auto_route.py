import pytest

from gateway.run import resolve_builtin_auto_skill


@pytest.mark.parametrize(
    "text",
    [
        "读 https://example.com/articles/hermes-reading",
        "读：https://example.com/articles/hermes-reading",
        "读\n这是一段用户直接粘贴出来的文章正文，长度足够进入阅读入库流程。",
    ],
)
def test_builtin_auto_skill_routes_read_requests_to_library(text):
    assert resolve_builtin_auto_skill(text) == "read-to-library"


@pytest.mark.parametrize(
    "text",
    [
        "日报: 改了 X，修了 3 个 bug",
        "日报：下午联调飞书入口",
        "  记: 补了日报脚本测试",
        "记：排查 gateway 重启问题",
    ],
)
def test_builtin_auto_skill_routes_daily_report_fragments(text):
    assert resolve_builtin_auto_skill(text) == "daily-report"


@pytest.mark.parametrize(
    "text",
    [
        "分诊:",
        "分诊：",
        "  分诊: 现在重跑一次",
        "分诊：请重新生成今日清单",
    ],
)
def test_builtin_auto_skill_routes_daily_triage_requests(text):
    assert resolve_builtin_auto_skill(text) == "daily-triage"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "读",
        "读一下这个功能怎么写",
        "阅读 https://example.com/articles/hermes-reading",
        "请读 https://example.com/articles/hermes-reading",
        "日报:",
        "日报：   ",
        "记:",
        "记录一下这个想法",
        "分诊",
        "请分诊一下",
    ],
)
def test_builtin_auto_skill_ignores_non_library_read_requests(text):
    assert resolve_builtin_auto_skill(text) is None
