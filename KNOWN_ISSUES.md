# 已知问题与排查 · Known issues

**v0.1.0-beta.4 · 本地候选，未发布 / Unpublished local candidate.** [交付验收说明 / Delivery checks](references/delivery.md)

Linux 的 `finish --renderer libreoffice --render --trusted` 支持通过 Writer 刷新索引、生成校样和核验页码。需要系统中的 LibreOffice Writer、兼容的 Python UNO 桥及完整依赖。可用 `--uno-python /usr/bin/python3` 指定解释器。阅读[使用条件与示例](references/delivery.md)，核对目录条目、页码依据和实际版面。

On Linux, `finish --renderer libreoffice --render --trusted` updates the index, exports a proof and checks page labels. Install Writer, a compatible Python UNO bridge and full dependencies. Select a matching interpreter with `--uno-python /usr/bin/python3` if needed. Review the [examples and limitations](references/delivery.md).

回存目录支持按域读取。PDF 单独扫描不证明页码正确。检测到多级数字标题时，先复核候选映射。

Check nested contents, unresolved page destinations and numeric heading suggestions manually. Standalone scans do not verify navigation.

只对简单静态目录与一至三级标题的明确对应关系执行自动转换。多目录、复杂域、非数字页码、故意裁切、合并长表、非连续来源均需人工核对。结构检查不能替代桌面 Word 的分页验收。

Automatic conversion requires a simple list matching level 1–3 headings. Review multiple TOCs, complex fields, non-decimal labels, deliberate image crops, merged tables and nonadjacent sources manually. Verify pagination in the delivery application.

## [v0.1.0-beta.3](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.3) · 预发布版 / Pre-release

**封面末行**　`VIS.tail` 可能标出页底的两字表单标签，如“年级”。请先核对该行文字和位置。相邻页连续数字可帮助识别页码，特殊页脚仍需查看原页。

**Short lines on covers.** `VIS.tail` can flag a short form label near the foot of a cover page. Check the actual line and its position. Consecutive numbers help identify page numbers on adjacent pages. Review custom footers visually.

仅对明确的普通属性负责。条件表格样式、主题色、合并及空白单元格、复杂继承和实际中文断行仍需人工核验。检查结论中的未核验提示、coverage.partial 或旧模板提醒 coverage.legacy。严格检查请指定必查项。旧模板须另学新版本才有新增证据。

Review conditional table styles, theme effects, empty and merged cells, complex inheritance and actual line breaks manually. A qualified pass can carry a coverage.partial or coverage.legacy notice. Require evidence explicitly and relearn old templates under a new version. [Details](references/coverage.md)

[中文说明](README.md) · [English guide](README.en.md) · [反馈 / Feedback](FEEDBACK.md)

## [v0.1.0-beta.2](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.2) · 预发布版 / Pre-release

无章商务报告需确认报告题目、编制单位和日期是否集中在开头。识别到其中两类即可保护。只有一类字段、值分行或署名另起一页时请显式指定前置页范围。页底孤立数字可能被当作页码，请核对实际表格和数字结果。旧式扁平计划与缺摘要的新版计划处理方式不同，见[计划格式](references/portable.md)。PDF 的绘制顺序、越界线和预期字体检查仅提示部分风险。单元格内部截断、透明蒙版及逐字字体替代仍需人工检查，详见[校样说明](references/proof.md)。

Confirm the boundary of unsectioned business reports, especially with a single field category, values on separate lines or extra signatures. Review isolated numbers at the bottom of the page since they can look like page numbers. Check the [plan format](references/portable.md). PDF flags cannot reliably establish whether content was clipped inside cells, masked or rendered using an unintended font for individual glyphs.

前置页识别依赖文档开头的字段组合，不能从 DOCX 还原所有物理分页。务必检查 `inspect` 给出的正文起点和被跳过的段落。扫描版、非标准标签、多列或断行字段仍可能漏检。缺少 LibreOffice Math 时公式可能在导出后消失。请运行[导出对照](references/portable.md#libreoffice-math)，并人工核实数学含义。

Cover detection uses early field clusters. Inspect the boundary and skipped paragraphs before applying styles. Scans, unusual labels and split or multi-column fields may be missed. Without LibreOffice Math, equations can disappear on export. Use the [export probe](references/portable.md#libreoffice-math) and review the actual notation.

本次在 Windows 和 WSL2 的 Ubuntu 22.04 上用合成材料测试。未核实 Ubuntu 24.04 原机、LibreOffice 实际分页、macOS 和 WPS。旧专项计划没有文档摘要，请优先用新计划和 `--require-bound-plan`。封面检查基于标签与横线，不能判断源文件下划线属性或是否刻意换页。详见[跨平台指南](references/portable.md)。

Synthetic cases ran on Windows and Ubuntu 22.04 under WSL2. Native Ubuntu 24.04, LibreOffice pagination, macOS and WPS remain unverified. Legacy plans cannot detect stale coordinates. Use `--require-bound-plan` and review cover warnings visually.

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
