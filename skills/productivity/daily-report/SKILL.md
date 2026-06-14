---
name: daily-report
description: "捕获『日报:』/『记:』工作碎片，傍晚按 bobo-nexus 的工作日报模板整理成草稿并通过 cron 发回用户本人。Use when users send daily work report fragments, ask to record work notes for today's report, or run scheduled daily report drafting."
version: 1.0.0
author: bocai
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [productivity, daily-report, cron, feishu, bobo-nexus]
    category: productivity
    config:
      - key: daily-report.work_report_dir
        description: 工作日报碎片缓冲和草稿目录；也可用 WORK_REPORT_DIR 覆盖
        default: "/Users/bobo/work/bobo-nexus/04-报告"
      - key: daily-report.bobo_nexus_path
        description: bobo-nexus 根目录；也可用 BOBO_NEXUS_PATH 覆盖
        default: "/Users/bobo/work/bobo-nexus"
---

# Daily Report

把用户全天发来的工作碎片追加到 `WORK_REPORT_DIR` 下的缓冲，并在 cron 运行时按 `工作日报模板.md` 整理成日报草稿，再通过飞书 cron 投递给用户本人。当前 `WORK_REPORT_DIR` 指向 `/Users/bobo/work/bobo-nexus/04-报告`；草稿保存到 `04-报告/日报/`，缓冲保存到 `04-报告/buffer/`。

## Capture Flow

当用户消息以前缀 `日报:`、`日报：`、`记:` 或 `记：` 开头时，只做捕获，不生成草稿。

1. 提取前缀后的正文；正文为空时请用户补充，不写文件。
2. 运行脚本追加碎片；命令模式是 `daily_report.py append`：
   ```bash
   python3 "$SKILL_DIR/scripts/daily_report.py" append --text "<碎片正文>"
   ```
3. 只有脚本追加成功后，回复轻确认：`👌 已记`。失败时说明脚本错误，不要假装成功。

碎片是一行一条，带时间，写入 `WORK_REPORT_DIR/buffer/YYYY-MM-DD.md`。

## Cron Draft Flow

cron 拼装任务必须加载本技能，并使用 `daily_report.py collect` 输出的上下文。注册脚本会把 cron 可执行 wrapper 安装到 `${HERMES_HOME:-~/.hermes}/scripts/daily_report_collect.py`。

如果上下文包含 `DAILY_REPORT_STATUS=empty`：

1. 不要生成空日报。
2. 不要调用 `daily_report.py save-draft`。
3. 最终回复提醒：`今天还没记，现在补吗？用「日报: ...」发我。`

如果上下文包含 `DAILY_REPORT_STATUS=ready`：

1. 读取上下文中的 `## Fragments` 和 `## Template`。模板来自 bobo-nexus 的 `03-模板库/工作日报模板.md`，这是格式单一事实来源。
2. 只整理用户给的碎片，不编造。缺失留空；缺失的 `明日计划`、`遇到问题及解决方案` 留占位待填。
3. 按项目或类别分组编号；使用 `工作内容：`，必要时用 `*` 子要点；事故或拆分事项可用 3.1/3.2。
4. 不要把模板顶部注释写进日报。
5. 把生成的完整草稿写到临时文件，再运行：
   ```bash
   python3 "$SKILL_DIR/scripts/daily_report.py" save-draft --date YYYY-MM-DD --content-file /tmp/daily-report-draft.md
   ```
6. 最终回复草稿正文，并附上脚本返回的草稿路径。

草稿只发给用户本人，严禁发到工作群、领导或任何非本人会话。cron 会自动投递最终回复；不要调用 send_message，且不要调用 `send_message` 另行外发。

## Setup

安装或刷新 cron：

```bash
python3 "$SKILL_DIR/scripts/register_cron.py" --deliver feishu
```

默认注册两个工作日任务：

- `daily-report-reminder`：`30 17 * * 1-5`，提醒今天做了啥。
- `daily-report-draft`：`30 18 * * 1-5`，收集碎片、整理草稿并投递给用户本人。

可用环境变量覆盖：`WORK_REPORT_DIR`、`BOBO_NEXUS_PATH`、`WORK_REPORT_TEMPLATE`、`DAILY_REPORT_DELIVER`、`DAILY_REPORT_REMINDER_CRON`、`DAILY_REPORT_DRAFT_CRON`。

## Verification

- 发 `日报: 改了X、修了3个bug` 后，确认 `WORK_REPORT_DIR/buffer/今天.md` 出现该行。
- 手动运行 `python3 "$SKILL_DIR/scripts/daily_report.py" collect`，确认 ready/empty 分支正确。
- 草稿生成后确认 `WORK_REPORT_DIR/日报/今天-日报.md` 存在。
- 检查 `${HERMES_HOME:-~/.hermes}/logs/agent.log` 中有 `daily-report` 和 `daily_report.py` 记录。
