# 已知问题与排查 · Known issues

[中文说明](README.md) · [English guide](README.en.md) · [反馈 / Feedback](FEEDBACK.md)

## v0.1.0-beta.1 的适用范围

本轮验收以 Windows 上的 Python 3.11、3.12 和本机桌面 Word 为主。只读结构验证与在目标电脑上重开、分页和打印的结果可能不同。其他 Python 版本、macOS、Linux、WPS 和海外语言版 Office 仍需当地复测。

| 遇到的现象 | 处理方法 |
| --- | --- |
| 找不到 py、lxml、docx 或 PDF 依赖 | 确认 Python 至少 3.11。用同一虚拟环境的解释器运行 pip 和脚本，生成示例、测试和 PDF 检查请装完整依赖 |
| 能看到技能却无法运行 | 核对实际选中的路径、解释器和工具版本。旧的同名安装可能仍被选中 |
| 目录已存在或模板版次冲突 | 指定新输出目录或新版本。不要为了重跑删除原稿或模板库 |
| 第一次示例检查显示未通过 | 合成稿故意有 11 处差异。对比修改前后两份报告。严格模式返回 2 时先确认是否生成了报告，再查命令语法 |
| 文档拒绝写入 | 使用普通过渡版 OOXML 的 DOCX。DOTX 仅供检查和学习。加密、宏、Strict OOXML 等不受支持。签名、修订或保护可能触发只读限制 |
| 看起来应当修改但内容没变 | 先看冲突、角色映射、继承链和局部强调。检查是否只选了部分属性，或缺少页面、表格、原生操作授权 |
| 章号或引用不符合本地规范 | 核实语言、后缀、分章与全文计数方式。罗马章号、附录、复杂域和文献插件要人工复核。数字引文检查不验证 APA、MLA 或 IEEE 全部规则 |
| 有空白、孤行或表题告警 | 自动检查可能误报。查看对应物理页、相邻页和真实表格。浮动对象、字体缺失、极高行、跨页合并和长公式都需目视确认 |
| Word 校样超时或任务被强制终止 | 先确认本次任务已经结束。核对打开和打印时的链接、域更新选项。不要批量结束其他 Word 进程。暂存目录 `.wordskill-*` 可能有文稿副本。确认归属后再处理，换新目录重试 |
| 英文报告仍有中文或终端乱码 | 命令行帮助及诊断主要为中文。报告保留原文和部分技术值。重定向的 CLI 输出按 UTF-8 解码。终端显示异常时先查看 UTF-8 报告文件 |

发现意外改文、丢失对象或泄露风险时暂停批量处理，保留输入与输出供本人比对。使用合成样本反馈，勿公开真实材料。

## Scope and troubleshooting

Testing focused on Windows with Python 3.11 and 3.12 and local desktop Word. Structural checks cannot predict every page or printed result. Other Python versions, macOS, Linux, WPS and other language editions of Office need independent testing.

| Symptom | What to check |
| --- | --- |
| Missing launcher, lxml, docx or PDF libraries | Verify Python 3.11 or later. Use the same virtual environment interpreter for pip and the CLI. Install full dependencies for demos, tests and PDF checks. |
| Skill appears but cannot run | Confirm the selected skill path, interpreter and CLI version. Check for an earlier copy with the same name. |
| Output or version exists | Use a new directory or profile revision. Keep the original files and template library. |
| The first example fails | The draft has 11 intentional differences. Compare the reports. For exit code 2 check for a new report and check syntax. |
| Write refused | Use ordinary transitional OOXML DOCX. DOTX supports inspection and learning. Encrypted, macro-enabled and Strict OOXML packages are unsupported. Signatures, revisions or protection may force read-only mode. |
| Some formatting stays unchanged | Check conflicts, roles, inherited styles, mixed emphasis and property selection. Review explicit layout, table and native write options. |
| Local chapter or citation rules differ | Verify language, suffix and numbering scope. Review Roman numerals, appendices, complex fields and reference manager content. Numeric checks do not certify APA, MLA or IEEE compliance. |
| Whitespace or orphan warning | Inspect the physical page, adjacent pages and tables. False positives are possible. Check floating objects, font availability, tall rows, merged cells across pages and long equations visually. |
| Word times out or execution is interrupted | Check whether this job has ended. Verify link and field update settings for opening and printing. Leave unrelated Word processes alone. Temporary `.wordskill-*` folders may contain private copies. Confirm ownership before cleanup and retry in a new directory. |
| Chinese text or garbled output | CLI diagnostics are primarily Chinese. Source text and some technical values remain untranslated. Decode redirected CLI output as UTF-8 and inspect the saved UTF-8 reports. |

If content changes unexpectedly, objects disappear or a privacy issue is suspected, pause batch work and compare the originals and copies privately. Report only a synthetic reproduction.
