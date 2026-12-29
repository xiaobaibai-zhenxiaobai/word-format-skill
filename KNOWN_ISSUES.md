# 已知问题与排查 · Known issues

## v0.1.1 · 复核范围 / Review scope

- 题注和代码判断有语言、样式和上下文边界。先从 `inspect` 核实段落角色。重号、并列省略、跨保护区、复杂域和标题中的提及可能只提示或不能识别。正文的独立复查针对本工具编号书签和顶层段落，无法替代逐项检查表格、脚注、文本框和外部软件生成的域。
- 既有列表、历史编号和旧域不会自动重建。对曾经误编号的文档，优先从改号前副本重新检查。`--prior-report` 要求报告的复查文件摘要与当前输入一致。没有报告时无法推断上一步的全部问题。
- 模板候选只作建议。不自动创建缺失的正文规则。保护前置段落不意味着所有节的页边距、页眉或表格均被排除。`--layout` 和专项操作各自核对范围。覆盖项只读或未授权时保留差异并说明。
- `--fit-images` 不自动处理表内、浮动、裁切、旋转、复杂分栏和混合段图片。`--fix-images` 只缓解符合条件的固定行距裁图。静态目录的页码证据无法证明域可刷新，页码重启和含糊的标题需目视确认。
- 发现 `VIS.reference_wrap` 时查看断行和链接范围。出现 Word 启动失败且进程归属未确认时，先核对进程和可用资源，暂停批量重试。不要强行关闭用户正在使用的 Word。
- UNO 可导入仅是环境条件。字体替换、自动空白页与 Writer 回存后的表格边距、行号、校对开关等需在目标软件检查。保留原 DOCX，在另一副本上做另存试验。按[选区规则](references/focus.md)重新定位，区分表格默认边距与已有单元格的实际边距。未验证手机、WPS 或 macOS 的实际显示。
- Caption and code detection use limited context. Check ambiguous, grouped and protected references manually. Reference alerts cover supported generated bookmarks and top-level prose. Review other stories, external fields and nested objects separately. Start from a pre-edit copy when older numbering is unreliable.
- Review both lines and the clickable area for `VIS.reference_wrap`. After a Word startup failure, check resources and any unconfirmed instance before resuming a batch. Leave user sessions untouched.
- Mapping suggestions require review. Protecting paragraphs does not exclude page layout or other native operations. Keep the original report. A renamed copy needs a matching `--prior-report` to carry findings.
- Image fitting is limited to simple inline pictures. Static page evidence cannot certify an editable index. Test a trusted document after the UNO probe. Verify fonts, pagination and Writer resaves on separate copies.

## v0.1.0 · 适用范围 / Limits

- 旧版的章号域在 Writer 中可能显示成章标题，序号也可能跨章继续。已有域不会被自动覆盖。新建的自动章号遇到 `Chapter 1:` 这类带冒号标题时，Writer 24.2 仍可能多出冒号。检查 `QA.native_numbers`。需要跨软件保留此类标题时，参见[固定数字前缀](references/native.md)。改变章节或跨章移动图表后要重新核对。
- In Writer, older fields may display the heading text or continue a count across chapters. Existing fields are preserved. Writer 24.2 may include the colon in new numbers for headings like `Chapter 1:`. Inspect `QA.native_numbers` and the [fixed prefix option](references/native.md). Recheck items moved between chapters.

- 在一份两节的合成稿上，Word 把第二节内容垂直居中并仅给第一节编号。Linux LibreOffice 24.2.7.2 的 PDF 把第二节内容排到页顶，行号延续到第二节。两边都是两页。工具会提示相应节号，不能保证其他版本的表现。参见[跨环境检查](references/pairs.md)。
- In a two-section test, Word centered section two and limited line numbering to section one. The PDF from Linux LibreOffice 24.2.7.2 put section two at the top and continued the numbers. Both PDFs had two pages. Inspect the flagged sections. Other builds can behave differently.

- 自动段距由排版程序计算。行号必须在本节启用。连续分节、分栏、带有继承或额外使用处的样式可能需要人工处理。先查看[六项选区限制](references/advanced.md)。不要用 PDF 判断校对选项是否生效。
- Automatic spacing depends on the renderer. Check section numbering, continuous breaks, columns and every use of a custom style. See [selection limits](references/advanced.md). Verify proofing behavior in the editor.
- 机器负载高时，分别执行 Word 和 Writer 校样。若启动或退出超时，请保存当前日志、确认应用状态并换新目录复验。已导出的文件不能代替完整校验。
- On a busy host, run each renderer separately. If startup or shutdown times out, retain the logs, check the application state and retry in a fresh directory. Verify the full set before using the output.
- Linux 校样失败时，先看最后记录的步骤。遇到 `uno` 或 `connect`，核对匹配的 Python UNO 和 Writer 是否能启动。遇到 `open`、`refresh` 或 `measure`，用可信副本检查能否打开、更新目录和稳定分页。遇到 `export` 或 `close`，核对 PDF 导出与进程退出。步骤只能定位故障范围。不要沿用中断的输出。
- On Linux, check the last recorded step. For `uno` or `connect`, verify the Python UNO bridge and Writer startup. For `open`, `refresh` or `measure`, inspect a trusted copy, index refresh and pagination. For `export` or `close`, check PDF export and shutdown. A step alone cannot establish the cause. Discard incomplete work.

- 如果 Word 自动化启动超时，在继续前先核对实例、打开的文档与后台任务。启动阶段的 PID 只说明发现了新进程，不能证明归属。程序不会强制结束 Word。未取得实例时不能保证自动退出。先核查再用新输出目录重试。
- If Word fails during COM activation, inspect the running instances and open documents before retrying. A possible PID in the diagnostic is not proof of ownership. The worker does not force-close Word and cannot guarantee cleanup of an instance that COM never returned.

- 字符选区限正文顶层普通文字。复杂域、链接、批注、上下标引文、公式、保护区或选区内同项混杂时，保留并复核。选区边界按 Unicode 码点指定，先确认选择完整字形。表格限规则网格，合并、嵌套、浮动、复杂条件样式或边距单位不明确时请人工核对。表头和断行是行标志，须另看实际分页。
- 字体族按正文普通文字和整份 PDF 对照。不同字体别名、转曲、图片、主题、静默回退都会影响结果。多字同形是风险信号，无法识别全部缺字。页面含精确行距时仍需目视复核。交付清单可检查本地文件是否对应，不认证生成者身份。手机、微信和 WPS 未实机验证。
- Plain top-level text and regular tables only. Review fields, links, comments, formulas, protected ranges, mixed effects, merged or nested grids, floating tables and complex styles. Select complete graphemes using Unicode code point offsets. Check actual paging after changing row flags.
- Font families are compared at document level. Aliases, outlines, images, substitutions and complex scripts can hide differences. Repeated glyph detection is heuristic. A manifest checks file consistency without authenticating its author. Mobile viewers, WeChat and WPS require separate testing.

## [v0.1.0-beta.4](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.4) · 预发布版 / Pre-release

- **版面依赖环境。** 屏幕重排、字体替代、分节起始页与引擎差异都会影响分页。手机上用整页或打印布局查看，对照最终 PDF。能提取文字不代表字形可见，缺字体时可能出现方框。
- **真实目录检查有边界。** 多个目录、重复或换行标题、无点引导、非数字页码、复杂控件可能需要人工复核。核验页码不等于逐条点击超链接。请同时看 `TOC.native`、`TOC.refresh`、`TOC.pages` 和 `pagination.json`。
- **Layout depends on the target.** Phone reflow, font substitution and section settings can change pagination. Compare Print Layout with the approved PDF. A readable text layer can coexist with missing glyphs.
- **TOC verification has limits.** Multiple indexes, duplicate or wrapped titles, missing leaders, non-decimal folios and complex fields may need manual checks. Verifying printed numbers does not click each hyperlink. Check `TOC.native`, `TOC.refresh`, `TOC.pages` and `pagination.json`.

[交付验收指南 · Delivery checks](references/delivery.md)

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
