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
        "",
        "读",
        "读一下这个功能怎么写",
        "阅读 https://example.com/articles/hermes-reading",
        "请读 https://example.com/articles/hermes-reading",
    ],
)
def test_builtin_auto_skill_ignores_non_library_read_requests(text):
    assert resolve_builtin_auto_skill(text) is None
