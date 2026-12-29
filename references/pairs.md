# Word 与 PDF 配套交付 · Paired delivery

## 把上一步的风险带到校样 · Carry findings forward

使用 `finish edited/formatted.docx --render --trusted --deliver --strict --out pair` 时，程序会自动检查旁边的 `report.json`。复制或改名后可加 `--prior-report edited/report.json`。要求报告中的复查摘要与当前输入一致。用户指定的报告不匹配时停止，自动发现的报告异常时保留复核。上一步存在不符合、待复核、未实测或覆盖限制，会产生 `QA.prior_review`。先修复并在同一范围重查，再重新出校样。若没有上一步报告，无法追溯全部限制。

`verify-pair` 会重新校验文件摘要并检查支持的正文引用。`integrity: verified` 表示文件对应清单。查看 `recorded_verdict`、`reference_alerts` 和当前 `verdict`。不会重新打开排版软件。`QA.unbound_references` 表示未能确认正文引用联动，`QA.caption_role` 提示旧稿的说明句可能被当成题注。出现这些问题时，请从编号前的原稿核实。`compat` 的 `comparison.json` 另列 `font_review`、`layout_review_pages` 和 `reference_alerts`。两份校样即使缺同一字体也需核对。`PORT.table_defaults` 提醒检查 Writer 另存后的表级和单元格边距。

Keep the previous report beside `formatted.docx`, or pass a matching `--prior-report` when using an identical copy under another name. Earlier failures remain blocking. No earlier report means the full history is unknown. `verify-pair` checks file integrity and reruns a limited reference check without opening an editor. Check the current verdict even if the recorded one passed. `compat` reports missing and unembedded fonts separately for each engine. Review the flagged pages even when page counts match.

## 在交付环境运行 · Render in the intended application

### 编号核验 · Chapter numbers

`QA.native_numbers` 将本工具生成的图、表、公式编号书签及普通 REF 正文引用与编辑器读回结果逐组对照。Word 读取已刷新并回存的临时副本，Writer 读取本次导出时的书签与文字引用。看 `pagination.json` 的 `native_numbers`。与缓存不一致时该项不通过。缺读、书签不完整或引用数量不足时保留未实测。问号表示读到的内容超出支持的数字形式。固定章号前缀会有 `QA.fixed_chapter` 复核提醒。用 `compat` 比较同稿时检查 `PAIR.native_numbers`。

Verify target labels and ordinary REF text for the generated figure, table and equation bookmarks. The Word check reads the refreshed temporary copy. Writer supplies live field results during export. In `pagination.json`, inspect `native_numbers`. A changed number fails the check. Missing readings or reference counts leave it unverified. A question mark represents a non-numeric result. Check `QA.fixed_chapter` for literal prefixes and `PAIR.native_numbers` for cross-renderer differences.

这项检查限本工具的命名方式和数字形式。不会改写已有域。结果相同仍需核对 PDF 上的实际字形、引用位置与跳转方向。目录和页码另查。This check covers the tool's naming convention and numeric formats. Existing fields stay intact. Inspect actual PDF glyphs, link destinations, TOC labels and page numbers separately.

先核实来源、版本和范围。`finish` 不会代替模板 `audit` 或六个原生专项。只对可信的本地 DOCX 使用 `--render --trusted`。不需要改动时下列命令将原稿逐字节复制成 `formatted.docx`。需要修复图片、目录或跨页表格时，先按[交付检查](delivery.md)处理并复核所有修改。不要在不可信文档上启动排版软件。

Verify the source, target and authorization first. Audit template and native rules separately. Use these commands only on trusted DOCX files. With no repair switches the editable copy matches the input byte for byte. For authorized repairs see [delivery checks](delivery.md). A fresh output folder is required for every job.

~~~sh
python scripts/main.py finish final.docx --deliver --render --trusted --renderer word --strict --out word-proof
python scripts/main.py verify-pair word-proof --strict
~~~

Windows 使用桌面 Word。Linux 需要 Writer 和 Python UNO，必要时加 `--uno-python /usr/bin/python3`。需要原生目录时加 `--require-toc`，逐项检查 `TOC.native`、`TOC.refresh` 和 `TOC.pages`。核实所有公式，尤其是缺少 Math 组件的环境。

Use desktop Word on Windows. On Linux install Writer and its Python UNO bridge. Select a matching interpreter with `--uno-python` if needed. When a native TOC is mandatory, add `--require-toc` and review the field, refresh and page checks. Verify equation rendering with the optional Math component.

~~~sh
python scripts/main.py finish final.docx --deliver --render --trusted --renderer libreoffice --strict --out writer-proof
python scripts/main.py verify-pair writer-proof --strict
~~~

| 文件 / File | 用途 / Purpose |
| --- | --- |
| `formatted.docx` | 可编辑稿，原件不覆盖。Editable copy. |
| `proof.pdf` | 对应排版环境的校样。Fixed-layout proof from the selected application. |
| `delivery.json`, `delivery.txt` | 完整性校验、状态和阅读说明。Manifest and bilingual instructions. |
| `pagination.json` | 目录、物理页、表格与来源证据。TOC, tables and source placement. |
| `compatibility.json` | 字体、版面风险和未测环境。Font evidence, layout risks and untested environments. |
| `report.json`, `report.html`, `report.en.json`, `report.en.html` | 检查与改动明细。Findings and edits in Chinese and English. |
| `summary.json` | 有限统计。Limited summary. |

`verify-pair` 核对清单所列的文件和记录。根目录另有 Word 或 PDF 文件时停止核验，请关闭编辑器并隔离旧稿。其他未列出的笔记和子目录不在验证范围内。`integrity=verified` 表示清单与关键记录相符。`checked_in_scope` 只表示机器在本次范围内通过，仍须目视核对。`draft_review_required` 表示仅供审阅。操作报错或摘要不符返回 1，严格模式检查未通过返回 2，`--batch` 严格模式返回 3。保留整个目录用于复查。用户若只需要文稿，可在复核后单独交付 DOCX 和 PDF。文档内容、记录和校验值保留在本地。

Close the editor and move additional Word or PDF files out of the delivery folder before verification. Only listed files and records are checked. Extra notes and subfolders are outside its scope.

Keep the complete folder for `verify-pair`. It verifies file integrity and linked records, without certifying authorship or approving layout. `checked_in_scope` still needs a visual check. `draft_review_required` is review-only. Operation errors or modified evidence exit 1. A non-passing strict verdict exits 2 or 3 with `--batch`. After review, provide only the requested files. Regenerate both after any DOCX change.

## 如何比较 · Comparing two renderers

将同一份最终 DOCX 分别送到两个环境。不要让两个环境各自更新并回写不同的页码。在一处汇集两个完整目录。比较使用文件摘要定位同稿，核对两个不同引擎的记录，再比较实际 PDF 和分页证据。两个文件并非同稿时会拒绝比较。仅有两份外来 PDF 可用 `compare`，不能据此认定来自同一 DOCX。

Use the exact same final DOCX in both environments. If one engine updated the TOC, rerender that same final copy on the other engine with no repair switches. Transfer the complete proof folders to one local workspace. `compat` verifies a common DOCX hash and two distinct renderer records. The older `compare` command accepts two PDFs without establishing common source identity.

~~~sh
python scripts/main.py compat word-proof writer-proof --strict --out comparison
~~~

查看 `comparison.json` 和两端报告。`different` 是从 1 开始的记录序号。页数相同仍可能发生换行、偏移、字体替换或墨迹差异。目录页码要在目标引擎重新核验，第二个引擎的结果用于说明差异。单端待复核或两份 PDF 字节完全相同时不能证明跨环境通过。

Read `comparison.json` and both reports. `different` uses one-based record positions. Equal page counts can hide shifts and font differences. A draft or duplicate PDF cannot prove compatibility. Review the actual pages. This workflow does not measure Word on macOS, WPS, WeChat or mobile devices.

## 风险提示和手机阅读 · Limits and mobile viewing

- `PORT.families` 按正文普通文字、可解析样式和主题核对整份 PDF 字体族，`PORT.embedded` 读取 PDF 字体嵌入状态。无法确认每个字符使用何种字体。DOCX 中的嵌入引用不证明字体可用，也不复制字体。
- `VIS.glyphs` 标出同一页多个不同汉字呈现相同形状的风险。每个非旋转页只抽查前 10,000 个字符中的适合尺寸的汉字，6 个不同码点的单色轮廓相同时提示复核。缺字、转曲、手写体和复杂脚本仍需目视检查。
- 手机优先看已核对的 PDF。需要编辑时打开 DOCX，选择打印布局或整页模式，关闭移动重排。手动核对封面、目录、浮动对象、表格、图片、公式和页码。保留未测标记。

Font checks cover detectable ordinary main-story text and PDF font objects. Family aliases and partial substitutions can mislead. DOCX embedding references do not guarantee installed fonts. On unrotated pages, repeated-shape checks sample Han glyphs with suitable bounds in the first 10,000 characters. Six distinct code points with the same monochrome shape trigger review. Inspect the actual output. For phones prefer the verified PDF, or use print layout without mobile reflow for editing. No mobile application was tested by these commands.

## 复测合成稿 · Repeatable integration test

安装完整依赖后按所在平台运行其中一条。三轮分别检查 18 个目标、段落内容、其他文档部件、稳定的 DOCX、PDF 逐页画面和清单。输出的 `rounds.json` 保留每轮状态。适用软件、字体和渲染许可由本地环境提供。

Choose the matching command in a full installation. The generated sample needs Arial and Calibri or a reviewed local substitute. Inspect `rounds.json` for per-pass status, file integrity and rendered page hashes. The test does not access external manuscripts.

~~~sh
python tools/check_rounds.py --renderer word --trusted --out rounds-word
python tools/check_rounds.py --renderer libreoffice --trusted --out rounds-writer
~~~

## 同页数也要看位置 · Equal page counts can conceal layout shifts

`comparison.json` 中的 `toc.different` 表示目录记录的任一字段有差异，包括该条目录所在的物理页。要找真正的印刷页码变化，请读 `toc_labels.changed` 中的 `index`、`word`、`libreoffice`。此处比较的是两个引擎分别核验的正文目标页码。某个引擎未核验、序号无法对应或记录缺失时，查看 `toc_labels.unverified`。目录项目与正文是否一致，还要看各自的原始报告。无目录记录时不生成此项。

Use `toc.different` for any difference in a TOC record, including a change to the physical page carrying the entry. For printed labels on the corresponding body pages, see `toc_labels.changed`. Each entry identifies the index and both engine values. A missing, misaligned or unverified record goes into `toc_labels.unverified`. Check each source report for stale TOC entries. The label comparison is omitted when neither document contains TOC records.

- `different_by_field` 按字段列出目录、表格、图表来源的差异位置。表格还核对重复表头的记录。缺失记录同样要复核。位置从 1 开始。
- `different_by_field` lists one-based positions for each observed difference in TOC, table or source records. Table checks include repeated-header evidence. Missing records require review.
- Writer 校样中的 `PORT.vertical_alignment` 会列出设置了非顶端垂直对齐的节。即使两边都为两页，第二页标题也可能一个居中、一个靠上。核对节号和实际页面后选择交付版本。
- In a Writer proof, `PORT.vertical_alignment` flags sections with non-top alignment. Two applications may both produce two pages and place the second heading at different heights. Check the listed sections and choose a proof in the intended application.

- `PORT.line_numbers` 标记与上一节行号设置不同的节号。检查分节符两侧。若跨节多出行号，请以符合目标要求的排版引擎重新出样。
- `PORT.line_numbers` lists sections whose numbering settings differ from the preceding section. Check both sides of the break. If numbering spills over, produce the final PDF in an editor that honors the required settings.
- `PORT.proofing` 提醒复查正文中直接使用且设置为关闭校对的自定义样式。该检查只观察声明，实际拼写和语法选项需在目标编辑器查看。
- `PORT.proofing` flags custom styles that explicitly disable proofing and are referenced directly in the main story. Confirm the effective spelling and grammar settings in the target editor.

