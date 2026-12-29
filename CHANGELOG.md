# 更新记录 · Changelog

## v0.1.1 · 本地候选版 / Local candidate

- 将普通段落中的图表说明句与题注区分。支持单号、章内号及带括号的公式号。按原始目标建立 REF，避免重跑时把碰巧相同的新号当成原目标。保留无法安全拆分的混合格式与并列引用。对图表和公式范围的两端一并核查，避免只替换一端。
- `finish` 核对未绑定的正文引用、疑似错误题注和上一步的未解决项。`verify-pair` 显示文件完整性与引用告警。中英文校样报告标示草稿。检查可能在连字符处断行的图、表与公式编号。完全无改动的常规 `apply` 保留 DOCX 的文件摘要。
- 改进代码与大字号混排保护，增加模板样本、前置边界与六个原生模块的本地建议。新建的外文章号与动态题注联动时，将章末标点保留在标题文字，避免标点进入引用数字。
- `audit --focus` 在保护写入范围的同时，补查水平表格中完整的起止侧边距和显式水平节的垂直对齐，分别报告另存后的表级与格级差异。
- 简单静态目录增加逐项页码证据。`--fit-images` 可以等比缩小独立超宽图片。Linux 自检尝试导入 UNO。配套交付可以指定 PDF 字体名，跨环境报告列出分端缺失字体、未验证编号和需要复核的页。
- Separate figure and table mentions from captions. Bind supported single numbers, chapter labels and equation references to their source targets. Preserve unresolved groups and uncertain formatting. Check both ends of a range to avoid changing just one endpoint. Check old labels again before binding any existing field.
- Carry unresolved findings for the exact checked copy. Show reference alerts independently of delivery integrity. Mark draft proofs in both languages. Flag numbers that may wrap at a hyphen. Keep byte identity on unchanged output.
- Read-only selection audits recognize complete logical edges in horizontal tables and explicit horizontal sections after an editor resave. Writing restrictions stay in place.
- Review code, mixed sizes, missing samples, front matter and six native modules before writing. Keep punctuation out of new linked chapter counters. Verify static contents, proportional image fitting, selected PDF fonts and the Python UNO import.

## [v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0) · 正式版 / Stable

- 新增 65 个可写键与 67 个属性入口的机器可读映射。区分目录的物理位置、目标页与印刷页码，标明未核验序号。补充分节对齐、行号延续及样式校对提示。
- Added a machine-readable mapping of 65 writable keys to 67 Word properties. Separated physical TOC positions, body pages and printed labels. Added diagnostics for unverified entries, section layout, line numbering and proofing.

包含下方 Beta 5 本地试验版的全部改进。公开的 Beta 4 用户可以直接在新目录安装本版，保留旧模板库。用新版本目录学习需要新增证据的模板。

This build includes the local Beta 5 work below. Users of the public Beta 4 can install in a new folder and keep the original library. Learn fresh profile versions to collect the new evidence.

- 增加[六项控制](references/advanced.md)。支持字符边框、分别自动计算段前与段后间距、单段跳过行号、整节垂直对齐及自定义样式校对开关。增加使用位置确认、复原测试及中英文复查建议。
- Added character borders, automatic spacing before and after, suppression of line numbers, section vertical alignment and style proofing. The new example checks three passes and an explicit reset.
- 加强下划线线型、空格、样式和分节边界保护。对慢启动的 Writer 和慢退出的 Word 增加有时限的等待与退出核验。保留超时诊断。
- Protected underline patterns, spaces, style usage and section boundaries. Added bounded waits for slow Writer startup and delayed Word shutdown with diagnostics.

- 修复 Writer 把一级标题文字带入图表、公式号和引用的问题。每章每类对象使用独立的自动序列。新增编号与正文引用读回核验。对英文冒号标题可明确确认固定前缀，保留章内自动编号并提示复核。
- Prevented Writer from inserting heading text into new chapter-based labels. Each chapter and object type has its own native sequence. Compare bookmarks and REF results with the checked DOCX. A document-bound fixed prefix is available for headings ending in a colon.

## v0.1.0-beta.5 · 本地试验，未公开发布 / Local milestone, unpublished

- 识别华文行楷、全角日文字体名等中日韩别名，减少 Word 与 PDF 字体名称不同引起的误报。华文楷体与楷体、MS Gothic 与 MS PGothic 等不同字体仍分开检查。Linux 校样失败时提示最后执行的步骤。
- Recognize localized Chinese, Japanese and Korean font names, including STXingkai and full-width Japanese names. Keep distinct families such as MS Gothic and MS PGothic separate. Report the last recorded step if a Writer proof fails.
- 保护跨段批注、书签和域中间的选区。保存前复核授权边界，拦截多余的单元格写入。核验时拒绝交付根目录中的多份 Word 或 PDF。Word 启动异常时报告待核对的隐藏实例。
- Protected blocks inside multi-paragraph ranges. Checked for unrelated table edits and ambiguous extra Word or PDF files. Added diagnostics for delayed Word automation startup.

- 选区绑定本稿摘要。增加八项字符效果与八项内边距控制，复用表格专项的重复表头、跨页断行。支持预检、学习、修订、差异、限定参数写入和保存后复核。详见[选区规则](references/focus.md)。
- 新增 [Word 与 PDF 配套交付](references/pairs.md)、清单核验和跨排版引擎对比。检查 PDF 字体嵌入、疑似字体替代和多字同形风险。保留未解决项，禁止把待复核稿标成通过。
- Added [document-bound selections](references/focus.md) for 18 Word properties, including two existing row controls. Learn, revise and recheck 15 parameters without reformatting entire roles.
- Added [paired proofs and comparison](references/pairs.md). Verify matching files, page evidence, font embedding and possible missing glyphs. A draft keeps its original verdict. The examples and integration tests use generated documents only.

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
