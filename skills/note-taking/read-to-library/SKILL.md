---
name: read-to-library
description: "把用户发来的文章/网页/飞书文档(链接或正文)总结成读书笔记并存入 bobo-nexus 知识库阅读区。用户说『读』某篇、或要把文章/文档沉淀、存档、入库时使用。"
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

把用户发来的文章正文或链接中的正文整理成 bobo-nexus 读书笔记，并写入知识库的阅读区。这个技能要先尽力取得正文；只有取不到正文时，才请用户粘贴正文。

本技能是“读+存档”的归口(owner)：区别于只读不存的通用 research 技能。只要用户要把一篇文章、网页或文档沉淀进知识库，就由本技能负责取正文、整理笔记和落库。

## When to Use

用户说“读”并粘贴文章正文、博文正文、转发正文，或发来文章、网页、飞书文档链接并要求阅读、沉淀、保存、入库时使用。

输入是链接也适用。`web_extract`、`feishu_doc_read`、浏览器读取和 `lark-cli` 都只是获取正文的手段；取完必须继续走存库，不要停在聊天总结。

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
   python3 <技能目录>/scripts/save_reading_note.py --title "<标题>" --source "<原始链接 URL或用户粘贴>" --orig-date "<原文日期或空>" --tags "#阅读" --body-file /tmp/reading_note.md --lib "<库根>"
   ```
6. 用脚本 stdout 里的相对路径回复用户：`✅ 已存入 知识库/阅读:<路径>`，并附一句话概括。

存库是强制终点：只在聊天框回总结而不落库 = 失败。无论正文来自粘贴、飞书文档还是公开网页，最终都必须 `write_file` 到 `/tmp/reading_note.md`，再运行 `save_reading_note.py` 写入 `02-知识库/阅读/`。

给用户回执前，文件必须已在 `02-知识库/阅读/`。如果脚本没有返回相对路径、目标文件不存在、或正文为空导致脚本失败，不要发送成功回执；说明失败原因或请用户补正文。

## Quick Reference

- 模板：`<库根>/03-模板库/读书笔记模板.md`
- 输出目录：`<库根>/02-知识库/阅读/`
- 收件箱：`<库根>/01-收件箱/inbox.md`
- 存盘脚本：`scripts/save_reading_note.py`
- 临时正文：`/tmp/reading_note.md`

## Procedure

先按优先级取得可总结的正文：

1. 用户已粘贴正文：直接使用粘贴正文。
2. 飞书文档链接（`*.feishu.cn` 或 `*.larksuite.com`）：用 `lark-cli` 或 feishu-cli/feishu-doc 读取正文，例如 `lark-cli docs +fetch --doc <文档链接或token>`。
3. 公开网页链接：用 `web_extract` 或浏览器读取正文。
4. 微信公众号链接、封闭源链接、读取失败或只有“读”没有内容：不生成文件，回复：请把文章正文复制粘贴过来。

读取模板后，生成的笔记正文应包含模板要求的完整结构，例如标题、来源、日期、标签、一句话概括、核心观点、对我有用的点、可执行行动项。脚本不会补充或重排正文内容，只会把 `/tmp/reading_note.md` 原样写入知识库。

运行存盘脚本时传入：

- `--title`：最终笔记标题。
- `--source`：经链接读取时传原始链接 URL，便于按 URL 回写收件箱；没有 URL 时传 `用户粘贴`。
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
- 不要只在聊天框里总结。总结只是回执的一部分，不是本技能的完成条件。
- 失败时说明原因，不要返回半成品成功消息。

## Verification

完成一次处理后，检查脚本 stdout 是否是库内相对路径，目标文件是否在 `02-知识库/阅读/` 下，文件名是否为日期加 slug，正文是否保留模板里的标题、来源、日期和标签结构。

如果正文来自收件箱，检查 `01-收件箱/inbox.md` 中对应未勾选行是否变成已勾选，并追加 `已沉淀:阅读/<文件名>`。
