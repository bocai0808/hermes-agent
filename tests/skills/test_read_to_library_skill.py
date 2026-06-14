import importlib.util
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "note-taking"
    / "read-to-library"
    / "scripts"
    / "save_reading_note.py"
)


def load_save_reading_note():
    assert SCRIPT_PATH.exists(), f"missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("save_reading_note", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
