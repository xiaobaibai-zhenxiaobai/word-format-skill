# 更新记录 · Changelog

## [v0.1.1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.1) · 2026-12-29 · 正式版 / Stable

**[下载 ZIP · Download](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1.zip)** · [SHA256SUMS.txt](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/SHA256SUMS.txt) · [安装](INSTALL.md) · [Setup](INSTALL.en.md) · [复验 / Validation](RELEASE.md) · [与 v0.1.0 比较 / Compare](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/compare/v0.1.0...v0.1.1)

**从 v0.1.0 升级。** 在新目录安装，保留旧模板库和改号前的文档。重新确认段落对应关系和选区。旧版已经生成的域不会被自动重建。

### 题注与引用

- 扫描正文中的图号、表号和带括号的公式号，按原始编号与真实目标建立关联。说明句保留正文身份，明确的单号、章内号可跟随题注改号。保留数字的局部强调，避免把日期、单位、相近名词或巧合的同号当成目标。
- 遇到“表 1–3”“式（1）至（3）”等范围时，一起保留尚未确认的两端。完整标出的独立引用仍可分别更新。新建外文章号时把冒号等标点留在标题中，防止标点进入动态编号。

### 验收与排版

- `finish` 在生成校样时检查疑似误编号的说明句和未绑定引用。`formatted.docx` 旁有对应 `report.json` 时延续上一步未决项。改名副本可用 `--prior-report` 指定摘要匹配的报告。`verify-pair` 将文件完整性和引用提醒分开显示，双语报告提示草稿状态。
- 保护代码段、大字号混排和可分离的局部强调。`inspect` 提供标题、前置页、模板样本与六个专项的范围建议。简单静态目录新增逐项页码证据。`--fit-images` 可选择等比缩小超宽的独立行内图片。
- Linux 环境诊断尝试导入 UNO。校验指定 PDF 字体，提示编号断行和各端缺少的字体。只读审核补查编辑器另存后的水平表格边距、节内垂直对齐等属性。另存后请重新定位选区。

**Upgrading from v0.1.0.** Install in a new folder. Keep the earlier profile library and a copy from before renumbering. Recheck paragraph mappings and selections. Existing fields are preserved.

### Captions and references

- Match original labels to their targets before renumbering. Keep explanatory sentences in the body. Bind supported figure, table and parenthesized equation references to native REF fields, including single numbers and chapter numbers. Preserve local emphasis when safe.
- Keep both ends of unresolved ranges intact while updating separate, unambiguous mentions. Keep punctuation in new chapter titles out of linked caption counters in Writer.

### Proofs and formatting

- `finish` checks for prose numbered as captions and for unbound references. It carries unresolved findings from a matching `report.json` next to `formatted.docx`. For a renamed file, pass the matching report with `--prior-report`. `verify-pair` separates file integrity from reference alerts. Draft warnings appear in both languages.
- Protect code paragraphs, mixed sizes and local emphasis. Review heading, front matter and template sample suggestions before enabling native operations. Check individual printed page numbers in simple static contents lists. Use `--fit-images` for eligible wide standalone inline pictures.
- Test the UNO import on Linux. Check requested PDF fonts and wrapped labels. Review missing typefaces per renderer. Read-only selection checks cover supported horizontal table margins and section alignment after resaving. Remap selections after each resave.

## [v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0) · 2026-12-28 · 正式版 / Stable

**[下载 ZIP · Download](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0/word-format-skill-v0.1.0.zip)** · [SHA256SUMS.txt](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0/SHA256SUMS.txt) · [安装](INSTALL.md) · [Setup](INSTALL.en.md) · [查看自 Beta 4 以来的源码变化 · Compare](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/compare/v0.1.0-beta.4...v0.1.0)

### 从 Beta 4 升级

首个正式版把模板学习、限定范围的排版和交稿核验连在一起。可以从 Beta 4 直接升级。Beta 5 是本地开发阶段，相关功能已并入本版。请在新目录安装，保留旧模板库。从原模板重新学习新增属性，并为当前文档生成新的定位文件。

- **改到一个字或一个物理格。** 为模板和稿件分别创建[具名选区](references/focus.md)。首批 18 项涵盖 8 种字符效果、8 个内边距和 2 个原生行设置。保留下划线线型、空格和明确的零边距，保护跨段批注、书签与域。文件变化后拒绝旧选区。
- **增加六项控制。** 支持字符边框、自动段前、自动段后、指定段免行号、节内垂直对齐及独立自定义样式的校对开关。修改共享样式前核对所有使用处。[合成示例与复原](references/advanced.md)
- **明确覆盖范围。** `capabilities` 提供 65 个可写键与 67 个属性入口的映射。`coverage.json` 区分已测、范围外、缺证据和必查未测。10 项中文排版设置只读检查，独立列出 7 类格式提示与 6 项 Word 原生操作。[覆盖说明](references/coverage.md)
- **图表、公式和正文引用一起核号。** 新建编号按章、按类别分开计数。`QA.native_numbers` 核对书签和 REF 读回结果，发现章标题混入编号、旧序号跨章延续等问题。支持经确认的固定章号前缀。已有域保留。[编号与限制](references/native.md)
- **Word 和 PDF 成对交付。** `finish --deliver` 另存可编辑稿、对应校样和中英文报告。`verify-pair` 核对 10 个文件及记录，识别缺失、替换和额外文档，保留原始复核结论。[交付流程](references/pairs.md)
- **同稿跨平台对照。** `compat` 分开列出目录所在页、正文位置、印刷页码和未核验条目。比较逐页画面、文字位置、表格、图表来源、字体嵌入与疑似替代。改进中日韩字体别名识别，增加行号、节对齐和校对提示。
- **中断和慢启动诊断。** 增加 Writer 启动及 Word 退出时的限时等待和状态核对。保留超时步骤与待确认进程提示。

### Changes since Beta 4

This first stable release brings template learning, targeted edits and delivery checks into one local workflow. Upgrade directly from Beta 4 in a new directory. The internal Beta 5 work is included. Keep the previous library, learn new evidence into a new profile version and generate fresh maps for each document.

- **Target a character or a physical cell.** [Named selections](references/focus.md) cover eight character effects, eight padding edges and two existing row controls. Preserve underline patterns, whitespace and explicit zero padding. Protect multi-paragraph comments, bookmarks and fields. Reject stale maps.
- **Use six additional controls.** Set character borders, automatic spacing before or after, paragraph line-number suppression, vertical alignment within a section and proofing for a dedicated custom style. Check every use of a shared style. [Try the example and reset](references/advanced.md).
- **See exactly what was checked.** `capabilities` maps 65 writable keys to 67 Word properties. `coverage.json` separates measured, excluded, unverified and required-but-missing checks. Ten read-only East Asian checks, seven signals and six native operations are listed separately. [Coverage](references/coverage.md)
- **Check numbers and references together.** New sequences count separately by chapter and object type. `QA.native_numbers` checks bookmarks and REF results for heading text or old counters in labels. Confirm fixed chapter prefixes where necessary. Existing fields are preserved. [Native fields](references/native.md)
- **Deliver matched files.** `finish --deliver` writes an editable copy, its PDF proof and bilingual reports. `verify-pair` checks ten files and their records, flags missing, replaced or additional documents and preserves the original verdict. [Paired delivery](references/pairs.md)
- **Compare two renderers.** `compat` distinguishes TOC location, physical target, printed label and missing evidence for the same DOCX. Compare page images, text positions, tables, source notes and font embedding or substitution risks. Improved East Asian font aliases and added warnings for line numbering, section alignment and proofing.
- **Diagnose interrupted jobs.** Bounded waits and state checks cover slow Writer startup and delayed Word shutdown. Reports retain timeout context and flag instances that need inspection.

### 正式包实测 · Release validation

| 项目 / Check | 结果 / Result |
| --- | --- |
| Windows · Python 3.11.5 | 391 / 391 passed |
| Ubuntu on WSL · Python 3.12.3 | 389 passed, 2 skipped · 需本机 Office 公式转换文件 / Office conversion stylesheet required |
| 7 组样本 × 2 环境 × 3 轮 / 7 cases × 2 renderers × 3 passes | 42 份校样、537 页 / 42 proofs, 537 pages |
| 首批、扩展、合并样本的改动次数 / Edits by pass | 18 → 0 → 0 · 6 → 0 → 0 · 24 → 0 → 0 |
| 一份复杂稿 / One complex report | Word 33 页 / pages · Writer 34 · 各自目录 / native TOC 46/46 |

同一环境内七组样本的三轮 DOCX 与逐页画面一致。固定同一份 Word 定稿交给两端，46 条目录中有 3 条对应正文的印刷页码不同。另一个两页样本在 Writer 中出现分节居中和行号延续差异。`Chapter 1:` 等标题仍需核对动态章号。手机、微信、WPS 与 macOS 未实机验证。[已知问题和处理方法](KNOWN_ISSUES.md)

Each case kept the same DOCX bytes and page images over three passes within each environment. When both engines rendered the same Word copy, three of 46 printed target labels changed. A two-page case showed differences in vertical alignment and line numbering. Check dynamic prefixes for headings such as `Chapter 1:`. Phones, WeChat, WPS and macOS were not tested. [Known issues and guidance](KNOWN_ISSUES.md)

The verified ZIP retains its build-time wording. 包内“尚未发布”是验收时保留的状态文字。请以[正式发布页](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0)和主分支安装说明为准。

~~~text
559b3e8d728bb7ce1ebf11ea3391cd077cbb877d2705c36b709e433819cc3842  word-format-skill-v0.1.0.zip
~~~

## [v0.1.0-beta.4](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.4) · 2026-12-26 · 预发布版 / Pre-release

[下载 ZIP · Download](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.4/word-format-skill-v0.1.0-beta.4.zip) · [SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.4/SHA256SUMS.txt) · [中文安装](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/INSTALL.md) · [English setup](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/INSTALL.en.md) · [使用示例 · Examples](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/references/delivery.md)

### 中文

**把模板规则、Word 原生排版和真实分页串在一起。** Beta 4 的 `finish` 会单独检查图片、表格、目录与资料来源，获准后只向新副本写入指定修改。原稿保留，检查报告可在本地查看。

- **创建、刷新、验证目录。** 支持从大纲创建原生目录，将与一至三级标题逐条匹配的简单静态目录转成可更新的域，并读取 LibreOffice 回存的内容控件。逐项比对目录行、正文标题、印刷页码，保留物理页和证据类型。
- **Linux 真实校样。** 在安装 Writer、匹配的 Python UNO 和所需字体后，选择 `--renderer libreoffice --render --trusted`。独立进程在临时副本中刷新索引并导出 PDF，检查分页稳定性。简单数字缓存可按需同步。
- **修复文图错位。** 检查固定行距裁切，保留独立图片原始尺寸。控制指定短表同页，核实长表跨页位置、图题和相邻资料来源。继续支持重复表头、行保护、续表、公式编号和文献交叉引用。
- **提高复杂报告的识别准确度。** 避免正文数据表中的姓名字段把整篇报告锁成封面。可复核多级标题候选映射，识别带空格的附录标题，限制文献样式的修改范围。
- **明确验收边界。** PDF 单独扫描不能确认目录跳转目标。模板缺少段落样本、标题无法匹配或无可信分页证据时保留未实测。更新了 `SKILL.md`、双语安装与验收说明。

发布前在 Windows 通过 308 项测试，WSL Linux 通过 306 项，2 项依赖 Office 公式转换组件的测试跳过。真实报告在 Word 和 LibreOffice 分别连续三轮，修改数均为 **54 → 0 → 0**，两边分别核对 **46/46** 条目录。不同平台可能换行和分页不同，请检查实际字体、封面、图表、空白页及目标环境的 PDF。

### English

**Follow a template through to the final page.** The new `finish` command checks pictures, tables, source notes and tables of contents. Select repairs independently and write them to a new file while keeping the original.

- **Create, refresh and verify a native TOC.** Build one from outline levels 1–3, convert a matching static list or read entries inside a Writer content control. Check visible entries against body headings and printed numbers. Inspect individual physical pages and the evidence used.
- **Render on Linux.** With LibreOffice Writer, matching Python UNO and the required fonts, choose `--renderer libreoffice --render --trusted`. An isolated process updates the index in a temporary copy, checks pagination stability and exports a PDF. Simple numeric labels can be synchronized separately.
- **Keep related content together.** Repair clipping from exact line spacing on standalone pictures without shrinking the image. Keep selected short tables together. Check table spans, captions and adjacent source notes alongside repeating headers, row protection, editable equations and citation links.
- **Handle complex reports.** Distinguish name fields in data tables from cover information. Review numeric heading suggestions bound to the manuscript and keep bibliography edits out of recognized appendices.
- **Know what was verified.** A standalone PDF scan cannot certify page destinations. Missing samples, ambiguous titles and absent layout evidence stay visible. The skill instructions and both setup guides describe the checks.

Pre-release testing passed 308 tests on Windows and 306 on WSL Linux. Two tests required an Office math stylesheet unavailable in that Linux environment. On a real report, each engine recorded **54 → 0 → 0** changes and verified **46 of 46** entries against its own layout. Fonts and pagination can differ. Review the cover, illustrations, blank pages and PDF in the target environment.

## [v0.1.0-beta.3](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.3) · 2026-12-22 · 预发布版 / Pre-release

[下载 ZIP · Download](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.3/word-format-skill-v0.1.0-beta.3.zip) · [SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.3/SHA256SUMS.txt) · [中文安装](INSTALL.md) · [English setup](INSTALL.en.md) · [范围与限制 / Coverage](references/coverage.md)

### 中文

- **六项局部排版。** 学习、对比、修改并回读段落底纹、段落边框、制表位、单元格底纹、单元格边框和垂直对齐。可以只改第一张表的表头，保留数据行、未指定的边和其他制表位。
- **排版检查可以追溯到角色。** `capabilities` 列出 34 个可写样式键、10 个页面参数、10 个只读设置和 7 类检测提示。中英文报告和 `coverage.json` 按角色区分已比对、范围外、证据不足和缺少证据的必查项。每个物理格只执行一次格级规则。
- **中文排版只读核验。** 对照模板检查中文与西文、数字间距，网格对齐、右缩进调整、禁则、西文换行和两项标点设置，同时检查分节网格与镜像页边距。保留原文和设置，实际断行仍需看校样。
- **避免误读通过结论。** 报告首屏和结论标出部分属性未核验或旧模板缺少清单，解释哪些制表位和镜像页边距被保留。PDF 检查会参考相邻页连续数字判断位置偏高的页码，仍检查页码上方的真实短行。
- **回归样例。** 六项新属性连续三轮修改 **6 → 0 → 0** 处。两个语言版本的示例分别为 **11 → 0 → 0**，各通过 28 项复查。另一个 82 行合成表格样本同时启用重复表头和禁止跨页拆行，修改 **8 → 0 → 0** 处。桌面 Word 导出四页，四页均有蓝底表头，80 条编号明细顺序完整。

**升级提醒**　保留旧模板库，另学新版本以收集新增证据。自动化请读取 `warning_codes`，避免仅对比结论文字。`coverage.partial` 和 `coverage.legacy` 可随范围内通过出现。用 `--require-coverage` 强制要求证据，缺失时 `--strict` 返回 2，批处理返回 3。

### English

- **Six selective edits.** Learn, audit, apply and verify paragraph shading, paragraph borders, tab stops, cell shading, cell borders and vertical alignment. Target one table header while keeping data rows, unspecified edges and unrelated tab stops intact.
- **Coverage by role.** `capabilities` lists 34 writable style keys, 10 page settings, 10 read-only settings and 7 effects flagged for review. Bilingual reports and `coverage.json` separate comparisons, exclusions, incomplete evidence and missing required checks. Cell rules run once per physical cell.
- **East Asian typography.** Check spacing around Latin letters and digits, grid alignment, right-indent adjustment, line-break restrictions, word wrapping, two punctuation settings, section grids and mirror margins. These checks preserve the source settings. Review actual line breaks in the exported proof.
- **Clearer verdicts and PDF checks.** Both the report banner and verdict flag incomplete coverage or a missing legacy inventory. The report explains preserved tab stops and mirror margins. Consecutive numbers on adjacent pages help identify raised footers while retaining checks for short lines above them.
- **Three-pass results.** The six-property fixture produced **6 → 0 → 0** edits. Each language demo produced **11 → 0 → 0** with 28 checks passing. An 82-row synthetic table combined the new properties with repeating headers and row protection for **8 → 0 → 0** edits. Word exported four pages with the blue header on each and all 80 numbered entries in order.

**Upgrading.** Keep older profiles and learn a new version to collect additional evidence. Read `warning_codes` before accepting a pass. Both `coverage.partial` and `coverage.legacy` can accompany passing results. Use `--require-coverage` to enforce essential evidence. Missing evidence returns 2 in strict mode or 3 in batch mode.

## [v0.1.0-beta.2](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.2) · 2026-12-21 · 预发布版 / Pre-release

[下载 ZIP · Download](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.2/word-format-skill-v0.1.0-beta.2.zip) · [SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.2/SHA256SUMS.txt) · [中文安装](INSTALL.md) · [English setup](INSTALL.en.md) · [已知问题 / Known issues](KNOWN_ISSUES.md)

### 中文

**先选样，再套用。** 模板中混有引文、表注或特殊正文时，用 `evidence.json` 查看冲突值及其样本位置。用 `learn --samples` 只指定某类段落的学习样本。其他角色仍可照常提取。可单独填写普通页眉页脚槽位，并按预期出现次数校验原文替换。

**减少误改。** 保护课程报告封面、评语和签字区。无章商务报告开头的标题、编制方、日期中出现两类即可触发保护。重复日期只算一类。正文起点不明确时，报告列出该段实际角色。只有一类字段、值另起一段或附加签名页时，请设置 `protect_through`。

**让编号和引用保持关联。** 确认为一级标题后，支持 `一、`、`1.`、`1．` 等章号用于图、表和公式。可按文档摘要绑定专项计划，拒绝过期位置。只读检查明确说明不会创建公式书签。结构写入后可按新映射复查。

**跨平台校样。** 新增环境自检、基础 MathML 本地转换和六组 LibreOffice 公式导出对照。PDF 能提示拆页封面、缺失填写线、局部遮挡、越界平行线和未找到的指定字体。行组按基线归并，减少标点和数字页码误报。复杂表格和截图仍需目视复核。

**批量验收。** `--batch` 提供机器可读的命令错误。配合 `--strict` 可区分报告未通过与命令失败。双语报告和摘要可核对固定风险代码。反馈草稿只导入预设结论、计数及允许的风险代码。

### English

- **Select examples by role.** Trace conflicting values in `evidence.json`. Use `learn --samples` to choose representative paragraphs while other roles retain their usual scope. Fill plain header and footer slots or verify the match count for a literal correction.
- **Protect front matter.** Guard course covers, evaluation blocks, signatures and business covers with two of three field categories. Review the actual role at an uncertain boundary. Set `protect_through` for a single category, separate value lines or extra signatures.
- **Keep references connected.** Use additional chapter prefixes on confirmed level-one headings. Bind plans to a document digest and reject stale positions. Read-only checks explain why no bookmark is created. Recheck a structural edit using the saved copy’s map.
- **Proof across environments.** Check dependencies, import supported MathML offline and test six LibreOffice equation exports. Flag potential split covers, missing form lines, overlays, clipped rules and absent expected PDF fonts. Group punctuation by baseline and reduce false alarms on numeric footers.
- **Automate reviews.** Use `--batch` with `--strict` to separate verdicts from command failures. Compare warning codes across the CLI, bilingual reports and summary. Feedback drafts accept only predefined verdicts, counts and permitted codes from summaries.

### 验收 / Verification

| 环境或场景 / Environment or fixture | 结果 / Result |
| --- | --- |
| Windows · Python 3.11 / 3.12 | 256 / 256 × 2 |
| Linux (WSL) · Python 3.12 | 254 passed · 2 skipped (Office MML2OMML.XSL) |
| 中英文缺项封面 / Six incomplete covers | 1 → 0 → 0 edits per sample |
| 四种章号 / Four chapter formats | 36 → 0 → 0 edits per sample |
| Word 导出 / Word PDF | 16 / 16 links reached the matching caption page |
| LibreOffice + Math | 6 / 6 formula samples visible |

升级前请保留旧版及模板库，在新目录安装，为当前稿件重新生成映射和专项计划。[查看跨平台示例](references/portable.md)

Keep the previous installation and profile library. Install in a new directory and regenerate maps and plans for the current draft. [Cross-platform examples](references/portable.md)

## [v0.1.0-beta.1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · 2026-12-21 · 预发布版 / Pre-release

这是首次公开的 Beta 预发布版。下列变更以最初的本地 v0.1.0 为基线。

### 使用者会看到的变化

- **安装与示例**。增加中英文安装教程、英文示例生成器和升级回退步骤。命令行 `--version` 及报告中的工具版本均为 `0.1.0-beta.1`。
- **格式保护**。在样式继承异常、段内混合强调、模板冲突和部分受保护对象上更保守。限定角色和属性时独立验收。保存后逐部件核验，交付前检查文件一致性。
- **连续操作**。结构写入后可用输出映射和复查计划核对新位置。减少中断留下残缺交付目录的风险。Word 校样增加取消、选项恢复和进程退出检查。
- **国际化**。新增英文 HTML、英文 JSON、双语摘要。支持显式选择英文、德文、法文、西班牙文或意大利文章号，补充外文题注、公式号、续表和数字引文检查。
- **反馈与分发**。增加本地反馈草稿、双语安全政策和分发白名单。采用 GitHub 用户名 xiaobaibai-zhenxiaobai 署名。构建时核对完整 MIT 许可与署名。
- **升级提示**。原有中文报告文件名保留。工具版本与 `learn --version v1` 的模板版次相互独立。旧模板库先复制再检查。保守保护可能令原先可写的项目转为待复核。

### Changes for users

This is the first public Beta. The comparison baseline is the original local v0.1.0 build.

- **Setup and examples.** Added bilingual installation and rollback instructions and an English demo. The CLI and reports identify the tool as `0.1.0-beta.1`.
- **Formatting safeguards.** Improved handling of unresolved style inheritance, mixed emphasis, template conflicts and protected objects. Scoped checks follow the selected roles and properties. Saved parts and delivery copies are checked.
- **Repeated runs.** Output maps and review plans help verify new positions after structural edits. Staged delivery reduces partial output after interruption. Word proofing adds cancellation, option restoration and process exit checks.
- **International use.** Added English HTML and JSON, a bilingual summary, explicit English, German, French, Spanish and Italian chapter labels, localized caption and equation references, continued tables and numeric citation checks.
- **Feedback and packaging.** Added offline drafts, a bilingual security policy and a reviewed archive inventory. The MIT notice credits the GitHub username xiaobaibai-zhenxiaobai. The builder checks the complete notice and attribution.
- **Migration.** Existing Chinese report filenames remain available. The tool version is independent of the profile revision in `learn --version v1`. Audit a copy of older profiles before writing. Additional safeguards can now return manual review.

## v0.1.0 · 本地基线 / Local baseline

最早的本地源码包提供模板学习、版本管理、只读检查、局部修改、六个原生专项、表单与校样功能。此前的本地验证版本不代表已对外发布。

The initial local source archive provided versioned templates, read-only audits, scoped edits, six native operations, forms and proof checks. Previous internal builds were local validation snapshots.
