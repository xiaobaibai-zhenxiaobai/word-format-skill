# 用户反馈 · User feedback

[中文排查](KNOWN_ISSUES.md) · [English troubleshooting](KNOWN_ISSUES.md) · [安装](INSTALL.md) · [Install](INSTALL.en.md)

## 中文

安装问题、排版缺陷或功能建议可使用[中英文反馈表单](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose)。公开反馈只写虚构示例和核对过的计数。工具不会自动上报。

**发现意外改文、数据丢失或校样中断后设置异常时，请先暂停相关操作并在本机保留证据。** 涉及漏洞或隐私事件时遵循[安全政策](SECURITY.md)，不要公开细节。私密入口不可用时请保留本地草稿。

### 生成草稿

在技能根目录运行。第一条适用于安装失败、没有报告的情况，只需 Python 标准库。第二条读取[中文示例](README.md)的计数。两条都只创建本地 Markdown 文件，已存在的文件会被拒绝。

~~~powershell
py -3.11 tools/feedback.py --language zh --topic install --out setup-zh.md
.\.venv\Scripts\python.exe tools/feedback.py --language zh --topic format --summary outputs/zh-after/summary.json --out feedback-zh.md
~~~

`--topic` 可选 install 安装、template 模板、format 格式或内容、native 原生专项、proof 校样、report 报告、idea 建议。草稿记录工具版本、系统家族和 Python 主次版本。可选输入只接受本版本的 `summary.json`，只带入预设结论、计数和固定风险代码，不会读取旁边的文稿、报告或日志。分享前检查所有字段。

### 没装好 Python 也可以手填

- 使用的版本、操作系统、Python 与办公软件版本
- 触发问题的命令和语言，用示例文件名替换真实路径
- 最少复现步骤，例如新建一个标题和两段正文
- 预期、实际结果、退出码和检查编号，例如 `review.bookmark`
- 是否每次都发生、是否影响原文或其他 Word 会话

建议用虚构文本和新建的空白文档重现。不要发送真实稿件、模板库、映射、完整报告、访问令牌、账号、个人路径、文件摘要或含有这些信息的截图。

## English

For installation issues, formatting bugs or feature requests, use the [English or Chinese forms](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose). Share only synthetic examples and reviewed counts. The tool never submits feedback automatically.

**Pause affected work and preserve evidence locally after unexpected text edits, data loss or altered Word settings.** For vulnerabilities or privacy incidents, follow the [security policy](SECURITY.md). Keep details private and save a draft locally if private reporting is unavailable.

### Create a draft

Run from the skill root. The first command only needs the Python standard library and works without a report. The second uses counts from the [English example](README.en.md). Both create a new local Markdown file and refuse to overwrite an existing file.

~~~powershell
py -3.11 tools/feedback.py --language en --topic install --out setup-en.md
.\.venv\Scripts\python.exe tools/feedback.py --language en --topic format --summary outputs/en-after/summary.json --out feedback-en.md
~~~

Choose a topic from install, template, format, native, proof, report or idea. Drafts include the tool version, operating system family and Python major and minor version. The optional input accepts only this version's `summary.json`. It imports only predefined outcomes, counts and fixed warning codes. The tool does not open adjacent documents, reports or logs. Review all fields before sharing.

### Manual template for systems without Python

- Tool version, operating system, Python and office suite versions
- Command and language, using sample filenames in place of private paths
- Minimal steps, such as creating one heading and two paragraphs
- Expected result, actual result, exit code and check code such as `review.bookmark`
- Frequency and impact on document content or other Word sessions

Use invented text in a fresh document. Omit real manuscripts, profiles, maps, full reports, tokens, accounts, personal paths, file digests and screenshots containing them.
