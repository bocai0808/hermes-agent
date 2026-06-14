import importlib.util
import re
from datetime import date
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "note-taking"
    / "read-to-library"
    / "scripts"
    / "save_reading_note.py"
)
SKILL_PATH = REPO_ROOT / "skills" / "note-taking" / "read-to-library" / "SKILL.md"


def load_save_reading_note():
    assert SCRIPT_PATH.exists(), f"missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("save_reading_note", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_skill_description_targets_link_document_and_body_ingestion():
    text = SKILL_PATH.read_text(encoding="utf-8")
    match = re.search(r'^description: "?(.*?)"?$', text, re.MULTILINE)

    assert match is not None
    description = match.group(1)
    for phrase in (
        "文章/网页/飞书文档",
        "链接或正文",
        "读书笔记",
        "存入 bobo-nexus 知识库阅读区",
        "读",
        "沉淀",
        "存档",
        "入库",
    ):
        assert phrase in description


def test_skill_requires_library_save_before_replying():
    text = SKILL_PATH.read_text(encoding="utf-8")

    for phrase in (
        "write_file",
        "/tmp/reading_note.md",
        "save_reading_note.py",
        "02-知识库/阅读/",
        "只在聊天框回总结而不落库 = 失败",
        "给用户回执前",
        "文件必须已在",
    ):
        assert phrase in text


def test_skill_declares_owner_role_and_original_url_source():
    text = SKILL_PATH.read_text(encoding="utf-8")

    for phrase in (
        "读+存档",
        "归口(owner)",
        "只读不存",
        "通用 research",
        "--source",
        "原始链接 URL",
    ):
        assert phrase in text


@pytest.mark.parametrize(
    ("user_input", "expected"),
    [
        ("读\n这是一段已经粘贴出来的文章正文，足够直接整理成读书笔记。", "pasted_body"),
        ("读 https://example.feishu.cn/docx/AbCdEfGhiJKl", "feishu_doc"),
        ("读 https://example.com/articles/hermes-reading", "public_web"),
        ("读 https://mp.weixin.qq.com/s/example-wechat-post", "request_paste_body"),
    ],
)
def test_select_fetch_strategy_routes_common_read_inputs(user_input, expected):
    module = load_save_reading_note()

    result = module.select_fetch_strategy(user_input)

    assert result == expected


def test_slug_normalizes_mixed_chinese_english_punctuation_and_spaces():
    module = load_save_reading_note()

    result = module.slug(' AI 读书：Hello, 世界 / Growth? <Draft>  ')

    assert result == "AI-读书-Hello-世界-Growth-Draft"


def test_slug_removes_filename_illegal_characters():
    module = load_save_reading_note()

    result = module.slug('计划/草稿\\v1: 读*书? "好" <坏>|尾')

    assert result == "计划-草稿-v1-读-书-好-坏-尾"
    assert not any(ch in result for ch in '/\\:*?"<>|')


def test_slug_truncates_to_roughly_forty_characters():
    module = load_save_reading_note()

    result = module.slug("知" * 80)

    assert result == "知" * 40


def test_slug_uses_untitled_for_all_punctuation_title():
    module = load_save_reading_note()

    result = module.slug('！？/\\:*?."<>|')

    assert result == "untitled"


def test_dedup_path_returns_numbered_variant_without_overwriting(tmp_path):
    module = load_save_reading_note()
    target = tmp_path / "2026-06-14-AI-阅读.md"
    target.write_text("first", encoding="utf-8")

    result = module.dedup_path(target)

    assert result == tmp_path / "2026-06-14-AI-阅读-2.md"


def test_dedup_path_skips_existing_numbered_variants(tmp_path):
    module = load_save_reading_note()
    target = tmp_path / "2026-06-14-AI-阅读.md"
    target.write_text("first", encoding="utf-8")
    (tmp_path / "2026-06-14-AI-阅读-2.md").write_text("second", encoding="utf-8")

    result = module.dedup_path(target)

    assert result == tmp_path / "2026-06-14-AI-阅读-3.md"


def test_tick_inbox_line_checks_matching_unchecked_url_line():
    module = load_save_reading_note()
    line = "- [ ] 待读 https://example.com/post AI 阅读材料\n"

    result = module.tick_inbox_line(
        line,
        source="https://example.com/post",
        title="AI 阅读材料",
        filename="2026-06-14-AI-阅读材料.md",
    )

    assert result == "- [x] 待读 https://example.com/post AI 阅读材料 → 已沉淀:阅读/2026-06-14-AI-阅读材料.md\n"


def test_tick_inbox_line_leaves_non_matching_line_unchanged():
    module = load_save_reading_note()
    line = "- [ ] 待读 https://example.com/other 另一篇\n"

    result = module.tick_inbox_line(
        line,
        source="https://example.com/post",
        title="AI 阅读材料",
        filename="2026-06-14-AI-阅读材料.md",
    )

    assert result == line


def test_tick_inbox_file_prefers_source_url_over_title(tmp_path):
    module = load_save_reading_note()
    inbox = tmp_path / "inbox.md"
    inbox.write_text(
        "- [ ] 待读 用户粘贴 AI 阅读材料\n"
        "- [ ] 待读 https://example.com/post 真正来源\n",
        encoding="utf-8",
    )

    changed = module.tick_inbox_file(
        inbox,
        source="https://example.com/post",
        title="AI 阅读材料",
        filename="2026-06-14-AI-阅读材料.md",
    )

    assert changed is True
    assert inbox.read_text(encoding="utf-8") == (
        "- [ ] 待读 用户粘贴 AI 阅读材料\n"
        "- [x] 待读 https://example.com/post 真正来源 → 已沉淀:阅读/2026-06-14-AI-阅读材料.md\n"
    )


def test_main_smoke_writes_note_ticks_inbox_and_prints_relative_path(tmp_path, capsys):
    module = load_save_reading_note()
    lib = tmp_path / "bobo-nexus"
    inbox = lib / "01-收件箱" / "inbox.md"
    inbox.parent.mkdir(parents=True)
    inbox.write_text("- [ ] 待读 https://example.com/post AI 阅读材料\n", encoding="utf-8")
    body_file = tmp_path / "reading_note.md"
    body_file.write_text("# 一句话概括\nAI 阅读要进入长期知识库。\n", encoding="utf-8")

    exit_code = module.main(
        [
            "--title",
            "AI 阅读材料",
            "--source",
            "https://example.com/post",
            "--orig-date",
            "2026-06-01",
            "--tags",
            "#阅读,#AI",
            "--body-file",
            str(body_file),
            "--lib",
            str(lib),
        ]
    )

    today = date.today().isoformat()
    rel_path = Path("02-知识库") / "阅读" / f"{today}-AI-阅读材料.md"
    target = lib / rel_path
    assert exit_code == 0
    assert capsys.readouterr().out == f"{rel_path.as_posix()}\n"
    assert target.read_text(encoding="utf-8") == "# 一句话概括\nAI 阅读要进入长期知识库。\n"
    assert inbox.read_text(encoding="utf-8") == (
        f"- [x] 待读 https://example.com/post AI 阅读材料 → 已沉淀:阅读/{target.name}\n"
    )


def test_main_logs_invocation_to_agent_log(tmp_path, monkeypatch, capsys):
    module = load_save_reading_note()
    hermes_home = tmp_path / ".hermes"
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    lib = tmp_path / "bobo-nexus"
    body_file = tmp_path / "reading_note.md"
    body_file.write_text("# 一句话概括\nAI 阅读要进入长期知识库。\n", encoding="utf-8")

    exit_code = module.main(
        [
            "--title",
            "AI 阅读材料",
            "--source",
            "https://example.com/post",
            "--orig-date",
            "2026-06-01",
            "--tags",
            "#阅读,#AI",
            "--body-file",
            str(body_file),
            "--lib",
            str(lib),
        ]
    )

    assert exit_code == 0
    rel_path = capsys.readouterr().out.strip()
    log_text = (hermes_home / "logs" / "agent.log").read_text(encoding="utf-8")
    assert "read-to-library" in log_text
    assert "save_reading_note.py" in log_text
    assert rel_path in log_text


def test_main_rejects_empty_body_without_writing_note(tmp_path, capsys):
    module = load_save_reading_note()
    lib = tmp_path / "bobo-nexus"
    body_file = tmp_path / "reading_note.md"
    body_file.write_text("", encoding="utf-8")

    exit_code = module.main(
        [
            "--title",
            "空正文",
            "--source",
            "用户粘贴",
            "--orig-date",
            "",
            "--tags",
            "#阅读",
            "--body-file",
            str(body_file),
            "--lib",
            str(lib),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert "body file is empty" in captured.err
    assert not (lib / "02-知识库" / "阅读").exists()


def test_save_reading_note_keeps_traversal_title_inside_reading_dir(tmp_path):
    module = load_save_reading_note()
    lib = tmp_path / "bobo-nexus"
    body_file = tmp_path / "reading_note.md"
    body_file.write_text("# 笔记\n正文\n", encoding="utf-8")

    rel_path = module.save_reading_note(
        title="../../etc/x",
        source="用户粘贴",
        orig_date="",
        tags="#阅读",
        body_file=body_file,
        lib=lib,
    )

    assert rel_path.as_posix().endswith("-etc-x.md")
    assert "/" not in rel_path.name
    assert ".." not in rel_path.name
    target = (lib / rel_path).resolve()
    reading_dir = (lib / "02-知识库" / "阅读").resolve()
    assert target.is_relative_to(reading_dir)
    assert target.read_text(encoding="utf-8") == "# 笔记\n正文\n"
