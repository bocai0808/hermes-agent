---
name: daily-triage
description: "每日分诊 bobo-nexus 收件箱: 当用户发『分诊:』或 cron 早上运行时，读取 01-收件箱/inbox.md 未完成项，归类、排序、拆下一步，写入 05-分诊 当日清单并通过飞书回推今日三件事。"
version: 1.0.0
author: bocai
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [productivity, daily-triage, inbox, cron, feishu, bobo-nexus]
    category: productivity
    config:
      - key: daily-triage.bobo_nexus_path
        description: bobo-nexus 根目录；也可用 BOBO_NEXUS_PATH 覆盖
        default: "/Users/bobo/work/bobo-nexus"
      - key: daily-triage.schedule
        description: 每日分诊 cron 触发时间
        default: "0 7 * * *"
---

# Daily Triage

每日分诊把 bobo-nexus 的 `01-收件箱/inbox.md` 未完成项整理成当日清单。触发方式是用户显式发送 `分诊:` / `分诊：`，或 cron 早上运行本技能。分诊只推清单,不替用户执行；今日三件事必须等待用户确认。

## Boundaries

- 不要修改 inbox。分诊只是归类和排优先级，不是沉淀完成；不要勾选、重写或移动 `01-收件箱/inbox.md`。
- 不要替 Claude 做复杂方案。开发、立项、复杂判断只标 `→ 待 Claude`，把下一步拆到今天能动手的动作。
- 不要臆造。看不懂的条目归 `其它`，下一步或路由中标明 `需你澄清`。
- 数据留本地。公司敏感内容只写入本地 `05-分诊` 清单，飞书只推今日三件事、路径和统计。

## Inputs

库根优先从 `${HERMES_HOME:-~/.hermes}/.env` 的 `BOBO_NEXUS_PATH` 读取，缺省回退 `/Users/bobo/work/bobo-nexus`。

读取：

- `<库根>/01-收件箱/inbox.md`
- `<库根>/03-模板库/分诊清单模板.md`

输出：

- `<库根>/05-分诊/<今天YYYY-MM-DD>.md`

## Procedure

1. 用 terminal 解析库根，推荐 Python 读取 `${HERMES_HOME:-~/.hermes}/.env` 的 `BOBO_NEXUS_PATH`，没有就用 `/Users/bobo/work/bobo-nexus`。
2. 运行只读脚本取得未勾项 JSON：
   ```bash
   python3 "$SKILL_DIR/scripts/read_inbox.py" --lib "<库根>"
   ```
   stdout 是 JSON 数组；stderr 会有 `COUNT=N`。如果数组为空，inbox 为空也必须回复 `今日收件箱为空,无需分诊`，不要生成空文件，不要回复 [SILENT]。
3. 用 read_file 读取 `<库根>/03-模板库/分诊清单模板.md`，这是格式单一事实来源。
4. 对每条未勾项生成分诊 JSON。每项必须保留脚本返回的 `raw`，并补齐：
   - `category`: 只能是 `公司` / `副业` / `阅读` / `生活` / `学习` / `其它`
   - `priority`: `高` / `中` / `低`
   - `next_step`: 动词开头、今天能动手的一步
   - `route`: `→ 待 Claude` 或 `→ 可自办`
5. 从全部条目中挑最多 3 件作为 `focus`，`focus` 里只放对应条目的原始 `raw` 字符串，确保今日三件事可以追溯到按类清单。
6. 把完整 JSON 写到 `/tmp/triage.json`，结构如下：
   ```json
   {
     "items": [
       {
         "raw": "- [ ] 2026-06-15 09:30 示例 #公司",
         "category": "公司",
         "priority": "高",
         "next_step": "确认今天要推进的最小动作",
         "route": "→ 待 Claude"
       }
     ],
     "focus": ["- [ ] 2026-06-15 09:30 示例 #公司"]
   }
   ```
7. 运行写盘和校验脚本：
   ```bash
   python3 "$SKILL_DIR/scripts/write_triage.py" --lib "<库根>" --triage /tmp/triage.json --inbox-count <未勾数>
   ```

## Validation

`write_triage.py` 会写入 `05-分诊/<今天YYYY-MM-DD>.md` 并校验不变量。任何失败都会输出 `CHECK: FAIL ...` 并非零退出；此时必须把原始告警发给用户，不要美化成成功。

机器校验包括：

- 按类条数等于 inbox 未勾数
- 类别在白名单内
- 今日三件事不超过 3 件
- 今日三件事都能在按类清单中找到
- 文件名日期等于今天

## Reply

成功时回复：

- `📋 今日三件事`
- `05-分诊/<日期>.md`
- 一句话统计：共 N 条 / M 条待 Claude / K 条可自办

失败时回复脚本输出的 `CHECK: FAIL` 或 `ERROR`。只推清单,不替用户执行。

cron 场景也一样：即使 inbox 为空也必须回复用户可见文字，不要回复 [SILENT]。

## Setup

安装或刷新 cron：

```bash
python3 "$SKILL_DIR/scripts/register_cron.py" --deliver feishu
```

默认任务：

- `daily-triage`: `0 7 * * *`，加载 `daily-triage` 技能，通过飞书推送当日分诊清单。

可用环境变量覆盖：`BOBO_NEXUS_PATH`、`DAILY_TRIAGE_DELIVER`、`DAILY_TRIAGE_CRON`。

## Verification

- 发 `分诊:` 后，确认 `05-分诊/今天.md` 生成，`01-收件箱/inbox.md` 没有被修改。
- 检查 `${HERMES_HOME:-~/.hermes}/logs/agent.log` 中有 `daily-triage` 和 `write_triage.py` 记录。
- 故意制造非法类别或漏项时，确认回执包含 `CHECK: FAIL`。
