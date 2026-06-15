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
WRITE_TRIAGE_SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "productivity"
    / "daily-triage"
    / "scripts"
    / "write_triage.py"
)
REGISTER_TRIAGE_CRON_SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "productivity"
    / "daily-triage"
    / "scripts"
    / "register_cron.py"
)
DAILY_TRIAGE_SKILL_PATH = REPO_ROOT / "skills" / "productivity" / "daily-triage" / "SKILL.md"


def load_read_inbox():
    assert READ_INBOX_SCRIPT_PATH.exists(), f"missing script: {READ_INBOX_SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_triage_read_inbox", READ_INBOX_SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_write_triage():
    assert WRITE_TRIAGE_SCRIPT_PATH.exists(), f"missing script: {WRITE_TRIAGE_SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_triage_write_triage", WRITE_TRIAGE_SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_register_triage_cron():
    assert REGISTER_TRIAGE_CRON_SCRIPT_PATH.exists(), f"missing script: {REGISTER_TRIAGE_CRON_SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("daily_triage_register_cron", REGISTER_TRIAGE_CRON_SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sample_triage():
    return {
        "items": [
            {
                "raw": "- [ ] 2026-06-15 07:20 处理一个开发任务 #公司",
                "category": "公司",
                "priority": "高",
                "next_step": "确认今天要交付的最小修复范围",
                "route": "→ 待 Claude",
            },
            {
                "raw": "- [ ] 2026-06-15 08:10 读一篇 AI 产品文章 #阅读",
                "category": "阅读",
                "priority": "低",
                "next_step": "转场景2(`读:` + 正文)",
                "route": "→ 可自办",
            },
            {
                "raw": "- [ ] 2026-06-15 09:00 买牛奶 #生活",
                "category": "生活",
                "priority": "中",
                "next_step": "下楼时顺手购买牛奶",
                "route": "→ 可自办",
            },
        ],
        "focus": [
            "- [ ] 2026-06-15 07:20 处理一个开发任务 #公司",
            "- [ ] 2026-06-15 09:00 买牛奶 #生活",
        ],
    }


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


def test_render_triage_uses_template_sections_focus_items_grouping_and_stats():
    module = load_write_triage()
    template = """<!-- 注释不应进入产出 -->
# 分诊 · {{日期}}

## 🎯 今日三件事(待你确认)
1. {{聚焦项1 + 下一步}}
2. {{聚焦项2 + 下一步}}
3. {{聚焦项3 + 下一步}}

## 📋 按类清单

## 📊 统计
共 {{N}} 条未处理 · 今日聚焦 3 件 · {{M}} 条待 Claude 深入 · {{K}} 条可自办
"""

    rendered = module.render(template, sample_triage(), date="2026-06-15")

    assert "<!--" not in rendered
    assert "# 分诊 · 2026-06-15" in rendered
    assert "1. 处理一个开发任务 -> 确认今天要交付的最小修复范围" in rendered
    assert "3. " not in rendered
    assert "### 公司" in rendered
    assert "- [ ] 处理一个开发任务 · 优先级:高 · 下一步:确认今天要交付的最小修复范围 · → 待 Claude" in rendered
    assert "### 阅读(低优先,可即处理)" in rendered
    assert "### 生活" in rendered
    assert "共 3 条未处理 · 今日聚焦 2 件 · 1 条待 Claude 深入 · 2 条可自办" in rendered


def test_validate_accepts_well_formed_triage():
    module = load_write_triage()

    result = module.validate(sample_triage(), inbox_count=3, date="2026-06-15", output_date="2026-06-15")

    assert result.ok is True
    assert result.errors == []


def test_validate_rejects_missing_items_illegal_category_too_many_focus_and_orphan_focus():
    module = load_write_triage()
    triage = sample_triage()
    triage["items"][0]["category"] = "紧急"
    triage["focus"] = [
        "- [ ] 2026-06-15 07:20 处理一个开发任务 #公司",
        "- [ ] 2026-06-15 08:10 读一篇 AI 产品文章 #阅读",
        "- [ ] 2026-06-15 09:00 买牛奶 #生活",
        "- [ ] 2026-06-15 10:00 凭空造出来的任务 #其它",
    ]

    result = module.validate(triage, inbox_count=5, date="2026-06-15", output_date="2026-06-14")

    assert result.ok is False
    assert "按类条数 3 != inbox 未勾数 5" in result.errors
    assert "非法类别: 紧急" in result.errors
    assert "今日三件事超过 3 件" in result.errors
    assert "今日三件事不在按类清单: - [ ] 2026-06-15 10:00 凭空造出来的任务 #其它" in result.errors
    assert "文件名日期 2026-06-14 != 今天 2026-06-15" in result.errors


def test_write_triage_file_writes_today_file_and_returns_stats(tmp_path):
    module = load_write_triage()
    template = tmp_path / "03-模板库" / "分诊清单模板.md"
    template.parent.mkdir(parents=True)
    template.write_text("# 分诊 · {{日期}}\n", encoding="utf-8")

    result = module.write_triage_file(
        lib=tmp_path,
        triage=sample_triage(),
        inbox_count=3,
        date="2026-06-15",
    )

    output = tmp_path / "05-分诊" / "2026-06-15.md"
    assert result.path == output
    assert result.stats == {"total": 3, "focus": 2, "claude": 1, "self": 2}
    assert result.validation.ok is True
    assert output.read_text(encoding="utf-8").startswith("# 分诊 · 2026-06-15")


def test_write_triage_file_exits_before_writing_when_validation_fails(tmp_path):
    module = load_write_triage()
    template = tmp_path / "03-模板库" / "分诊清单模板.md"
    template.parent.mkdir(parents=True)
    template.write_text("# 分诊 · {{日期}}\n", encoding="utf-8")
    triage = sample_triage()
    triage["items"][0]["category"] = "紧急"

    try:
        module.write_triage_file(
            lib=tmp_path,
            triage=triage,
            inbox_count=3,
            date="2026-06-15",
        )
    except SystemExit as exc:
        assert exc.code == 1
    else:
        raise AssertionError("expected validation failure")

    assert not (tmp_path / "05-分诊" / "2026-06-15.md").exists()


def test_skill_frontmatter_and_prompt_describe_daily_triage_workflow():
    text = DAILY_TRIAGE_SKILL_PATH.read_text(encoding="utf-8")

    assert "name: daily-triage" in text
    for phrase in (
        "分诊:",
        "每日分诊",
        "01-收件箱/inbox.md",
        "03-模板库/分诊清单模板.md",
        "05-分诊",
        "read_inbox.py",
        "write_triage.py",
        "/tmp/triage.json",
        "今日三件事",
        "待 Claude",
        "可自办",
        "不要修改 inbox",
        "CHECK: FAIL",
        "inbox 为空也必须回复",
        "不要回复 [SILENT]",
        "只推清单,不替用户执行",
    ):
        assert phrase in text


def test_register_daily_triage_cron_builds_0700_feishu_job_spec():
    module = load_register_triage_cron()

    specs = module.build_job_specs(deliver="feishu")

    assert "inbox 为空也必须回复" in module.DEFAULT_PROMPT
    assert "不要回复 [SILENT]" in module.DEFAULT_PROMPT
    assert specs == [
        {
            "name": "daily-triage",
            "schedule": "0 7 * * *",
            "prompt": module.DEFAULT_PROMPT,
            "deliver": "feishu",
            "skills": ["daily-triage"],
            "script": None,
            "no_agent": False,
        }
    ]


def test_register_daily_triage_cron_upserts_existing_named_job():
    module = load_register_triage_cron()
    calls = []
    existing = [{"id": "triage123", "name": "daily-triage"}]

    result = module.upsert_job_specs(
        module.build_job_specs(deliver="feishu"),
        list_jobs=lambda include_disabled=True: existing,
        create_job=lambda **kwargs: calls.append(("create", kwargs)) or {"id": "new", **kwargs},
        update_job=lambda job_id, updates: calls.append(("update", job_id, updates)) or {"id": job_id, **updates},
    )

    assert calls == [
        (
            "update",
            "triage123",
            {
                "prompt": module.DEFAULT_PROMPT,
                "schedule": "0 7 * * *",
                "name": "daily-triage",
                "deliver": "feishu",
                "skills": ["daily-triage"],
                "script": None,
                "no_agent": False,
            },
        )
    ]
    assert result == [{"action": "updated", "id": "triage123", "name": "daily-triage"}]
