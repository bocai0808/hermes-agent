import importlib.util
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
READ_INBOX_SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "productivity"
    / "daily-triage"
    / "scripts"
    / "read_inbox.py"
)


def load_read_inbox():
    assert READ_INBOX_SCRIPT_PATH.exists(), f"missing script: {READ_INBOX_SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_triage_read_inbox", READ_INBOX_SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parse_inbox_line_extracts_datetime_content_and_tags():
    module = load_read_inbox()

    item = module.parse_inbox_line("- [ ] 2026-06-15 09:30 跟进日报 skill 上线 #公司 #学习")

    assert item == {
        "raw": "- [ ] 2026-06-15 09:30 跟进日报 skill 上线 #公司 #学习",
        "date": "2026-06-15",
        "time": "09:30",
        "content": "跟进日报 skill 上线",
        "tags": ["公司", "学习"],
    }


def test_parse_inbox_line_accepts_items_without_tags():
    module = load_read_inbox()

    item = module.parse_inbox_line("- [ ] 2026-06-15 22:08 想一下副业游戏 MVP")

    assert item["date"] == "2026-06-15"
    assert item["time"] == "22:08"
    assert item["content"] == "想一下副业游戏 MVP"
    assert item["tags"] == []


def test_extract_unchecked_skips_checked_items_and_blank_lines():
    module = load_read_inbox()
    inbox = """
- [ ] 2026-06-15 07:20 处理一个开发任务 #公司
- [x] 2026-06-15 08:00 已沉淀的阅读笔记 #阅读

- [ ] 2026-06-15 09:00 买牛奶 #生活
"""

    items = module.extract_unchecked(inbox)

    assert [item["content"] for item in items] == [
        "处理一个开发任务",
        "买牛奶",
    ]


def test_extract_unchecked_returns_empty_list_for_empty_inbox():
    module = load_read_inbox()

    assert module.extract_unchecked("") == []
    assert module.extract_unchecked("- [x] 2026-06-15 08:00 已完成 #生活\n") == []


def test_read_inbox_file_reads_bobo_nexus_inbox_without_modifying_it(tmp_path):
    module = load_read_inbox()
    inbox = tmp_path / "01-收件箱" / "inbox.md"
    inbox.parent.mkdir(parents=True)
    original = (
        "- [ ] 2026-06-15 07:20 处理一个开发任务 #公司\n"
        "- [x] 2026-06-15 08:00 已完成 #生活\n"
    )
    inbox.write_text(original, encoding="utf-8")

    items = module.read_inbox_file(tmp_path)

    assert [item["content"] for item in items] == ["处理一个开发任务"]
    assert inbox.read_text(encoding="utf-8") == original


def test_cli_outputs_json_array_for_unchecked_items(tmp_path, capsys):
    module = load_read_inbox()
    inbox = tmp_path / "01-收件箱" / "inbox.md"
    inbox.parent.mkdir(parents=True)
    inbox.write_text("- [ ] 2026-06-15 07:20 处理一个开发任务 #公司\n", encoding="utf-8")

    assert module.main(["--lib", str(tmp_path)]) == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload[0]["content"] == "处理一个开发任务"
