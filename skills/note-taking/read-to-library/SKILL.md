---
name: read-to-library
description: "把文章正文总结成读书笔记并存入bobo-nexus阅读区."
version: 1.0.0
author: bocai
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [note-taking, reading, summarize, bobo-nexus, feishu]
    category: note-taking
    related_skills: [obsidian]
---

# Read to Library Skill

把用户粘贴的文章正文整理成 bobo-nexus 读书笔记，并写入知识库的阅读区。这个技能只处理正文文本；微信公众号、私有飞书等封闭源链接不能自动抓取时，要请用户粘贴正文。

## When to Use

用户说“读”并粘贴文章正文、博文正文、转发正文，或明确要求把一篇正文沉淀成读书笔记时使用。

不要在只有链接、没有正文的情况下尝试生成笔记。若用户只发了微信链接、私有飞书链接或空正文，回复：请把文章正文复制粘贴过来。

## Prerequisites

库根优先从 `${HERMES_HOME:-~/.hermes}/.env` 里的 `BOBO_NEXUS_PATH` 读取。未配置时回退到 `/Users/bobo/work/bobo-nexus`。

文件工具不展开环境变量。先用 `terminal` 解析出绝对库根，再把具体绝对路径交给 `read_file`、`write_file`、`search_files` 或 `patch`。

推荐配置：

```dotenv
BOBO_NEXUS_PATH=/Users/bobo/work/bobo-nexus
```

## How to Run

1. 用 `terminal` 解析库根。推荐用 Python 读取 `${HERMES_HOME:-~/.hermes}/.env`，打印 `BOBO_NEXUS_PATH` 或回退路径。
2. 用 `read_file` 读取 `<库根>/03-模板库/读书笔记模板.md`。这是读书笔记格式的单一事实来源，不要硬编码模板结构。
3. 按模板把正文整理成完整读书笔记。模板里的标题、来源、日期、标签等元信息也由这一步生成；忠于原文，不编造，缺失信息留空。标题优先取正文首行，没有就自拟一个短标题。
4. 用 `write_file` 把整理后的笔记正文写入 `/tmp/reading_note.md`。
5. 用 `terminal` 运行脚本：
   ```bash
   python3 <技能目录>/scripts/save_reading_note.py --title "<标题>" --source "<URL或用户粘贴>" --orig-date "<原文日期或空>" --tags "#阅读" --body-file /tmp/reading_note.md --lib "<库根>"
   ```
6. 用脚本 stdout 里的相对路径回复用户：`✅ 已存入 知识库/阅读:<路径>`，并附一句话概括。

## Quick Reference

- 模板：`<库根>/03-模板库/读书笔记模板.md`
- 输出目录：`<库根>/02-知识库/阅读/`
- 收件箱：`<库根>/01-收件箱/inbox.md`
- 存盘脚本：`scripts/save_reading_note.py`
- 临时正文：`/tmp/reading_note.md`

## Procedure

先判断输入是否包含可总结的正文。正文为空、只有链接、或只有“读”没有内容时，不生成文件，直接请用户粘贴正文。

读取模板后，生成的笔记正文应包含模板要求的完整结构，例如标题、来源、日期、标签、一句话概括、核心观点、对我有用的点、可执行行动项。脚本不会补充或重排正文内容，只会把 `/tmp/reading_note.md` 原样写入知识库。

运行存盘脚本时传入：

- `--title`：最终笔记标题。
- `--source`：原文 URL；没有 URL 时传 `用户粘贴`。
- `--orig-date`：原文日期；未知时传空字符串。
- `--tags`：至少包含 `#阅读`，可按正文主题补充标签。
- `--body-file`：上一步写出的正文文件。
- `--lib`：已解析出的库根绝对路径。

脚本会生成 `<今天YYYY-MM-DD>-<slug>.md`，同名时自动加 `-2`、`-3`，并尝试把收件箱里包含来源或标题的未勾选行改成已勾选。

## Pitfalls

- 不要为封闭源链接编造正文；没有正文就请用户粘贴。
- 不要把公司敏感内容写入个人库。
- 不要覆盖已有阅读笔记；脚本负责去重，始终使用脚本落盘。
- 不要绕过模板；模板改动后，新笔记必须跟随模板。
- 失败时说明原因，不要返回半成品成功消息。

## Verification

完成一次处理后，检查脚本 stdout 是否是库内相对路径，目标文件是否在 `02-知识库/阅读/` 下，文件名是否为日期加 slug，正文是否保留模板里的标题、来源、日期和标签结构。

如果正文来自收件箱，检查 `01-收件箱/inbox.md` 中对应未勾选行是否变成已勾选，并追加 `已沉淀:阅读/<文件名>`。
