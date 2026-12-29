# 目录、插图和表格交付检查 · Delivery checks

请求可编辑 Word 和固定版面 PDF 时，用[双文件交付与复核](pairs.md)。该流程要求可信渲染并保留原检查结论。For a DOCX and its PDF, follow [paired delivery and verification](pairs.md).

## 尺寸、页码与字体 · Geometry, folios and fonts

- `finish --fit-images` 在新副本中等比缩小可判定的独立行内图片。计算单栏节版心、缩进和段落占用，更新两处绘图尺寸，原媒体保持不变。`IMG.fit` 列出前后尺寸，单位为 EMU，每毫米 36,000 EMU。遇到复杂变换、混合段、浮动图或依据不足时跳过。表格内部的图片不在处理范围内。`--fix-images` 另管固定行距，两者可以同时使用。
- `finish --render --trusted` 可检查有清晰标题、制表位或点引导线和十进制页码的简单静态目录。`pagination.json` 的 `toc_origin` 区分来源。`TOC.pages` 不等同于 `TOC.native`。需要原生目录时必须用 `--require-toc`。正文目标不唯一、存在多个页码候选或其他证据不足时，保留未实测。检查目录跳转仍需在目标应用完成。
- `VIS.reference_wrap` 检查同页相邻行间的编号断行。例如上一行末尾是“图 5-”，下一行从“1”开始。对照 PDF 中可点击范围与跳转落点。仅在允许调整的排版范围内处理，保留 REF 域和约定的分隔符。此提示依赖可提取的文字与几何位置，分栏、跨页、扫描件和非标准标签需另查。
- `VIS.reference_wrap` flags a possible break within a hyphenated number on adjacent lines of one PDF page. Check the link area and destination. Preserve REF fields and required separators. Review scans, columns, page breaks and custom labels separately.
- 可加一个或多个 `--expect-font NAME`，按 PDF BaseFont 名核验，顺序对应 `VIS.font`。`--deliver` 会另做字体族和嵌入检查。指定字体出现在全文某处仍需检查局部替换。
- Use `--fit-images` to shrink oversized standalone inline pictures proportionally. Original media stay intact. `--fix-images` addresses line height. Check `toc_origin` and target folios for simple static entries, and use `--require-toc` for a native field. Repeat `--expect-font` to check specific PDF BaseFont names with `--render`.

## 先做只读检查

使用 Python 3.11 或更高版本，以下从项目根目录运行，每次用新的输出目录。不要在未知来源的输入上启用桌面 Word。所有模板、映射、报告和校样只保存在本地。

~~~sh
python scripts/main.py --version
python scripts/main.py --check-env
python scripts/main.py capabilities
python scripts/main.py inspect template.docx --out template-info
python scripts/main.py inspect draft.docx --out draft-info
python scripts/main.py audit draft.docx --all-checks --out baseline
python scripts/main.py finish draft.docx --strict --out check
~~~

`audit --all-checks` 同时检查六个结构专项。需要具体样式规则时传入已经核实的 `--profile` 和角色映射。`finish` 专查原生目录、图片与图表来源，默认不写 DOCX。结构检查没有物理页证据，`finish` 在这种情况下至少保留“未实测”，严格模式返回非零。`--require-toc` 可以单独指定必须含一个原生目录。严格退出码不会回滚已经产生的独立输出。

## 修复与 Word 验收

只有用户授权修改时才使用下列写入选项。示例假设原稿有与大纲逐项匹配的静态目录，已确认第 2、4 张表为能放入单页的短表，稿件可信且本机有 Windows 桌面 Word。表号、制表位和标题段号均须按当前目标文档核对，不能照抄示例。

~~~sh
python scripts/main.py finish draft.docx --fix-images --align-toc --native-toc --bind-sources --keep-tables 2,4 --require-toc --render --trusted --strict --out edited
python scripts/main.py inspect edited/formatted.docx --out final-info
python scripts/main.py audit edited/formatted.docx --all-checks --out final-audit
python scripts/main.py finish edited/formatted.docx --require-toc --render --trusted --strict --out final-proof
~~~

| 选项 | 写入边界和限制 |
| --- | --- |
| `--fix-images` | 对可识别的独立、嵌入式普通图片，若有效固定行距小于图片高度，保留磅值改为最小值。段落样式本身不变。混合文本、表内图片、浮动图和复杂对象仅人工核实 |
| `--align-toc` | 核对同一目录内页码右制表位，默认取最靠右的现有值。可按样本指定 `--toc-right-cm 15`，标题左缩进不变。复杂继承、清除型制表位或版心不明确时停止并复核 |
| `--native-toc` | 将连续、简单、与一至三级标题逐项匹配的静态目录包入 Word TOC 域，补充缺失的目录样式。保留已有目录域。配合所选排版引擎实测时仅同步匹配的简单数字缓存。仅用结构模式无法证明页码已经更新 |
| `--insert-toc-after 7` | 仅首次新建目录时使用，须与 `--native-toc --render --trusted` 一起。7 指示例中已核实的独立目录标题段，文档中不得已有目录。后续只刷新，勿重复插入 |
| `--bind-sources` | 让普通矩形表的末行或独立图片、图题与紧邻的“资料来源”“数据来源”或 Source 等尽量同页。按实际页再次核对。不会猜填来源、移动段落或自动删除分页符 |
| `--keep-tables 2,4` | 只处理点名的简单矩形短表，为非末行段落设置与下段同页，最多 20 行。超高表仍可能跨页，须查 `TBL.kept`。合并、嵌套、浮动、复杂行和不明确的编号不强改 |

对长表，先在目标稿的 `native-plan.json` 中按[原生表格专项](native.md)指定可重复的表头行数与 `cant_split`。审核后按 `apply --enable-native --require-bound-plan` 的既有流程生成副本，再对新副本运行 `finish`。检查 `WORD.table` 的真实起止页、跨页首行和表头，按需另行确认拆表位置。长表自然跨页不是错误。请勿将所有表强制放在一页。

## Linux 目录与校样 · LibreOffice Writer

只在可信的本地 Linux 环境显式选择此引擎。安装完整依赖、Writer 及匹配的 Python UNO 桥。先运行 `soffice --version`，再用相应解释器确认 `import uno`。默认查找 soffice 同目录的 Python 或系统 Python，必要时以 `--uno-python /usr/bin/python3` 指定已核实的解释器。命令使用独立配置和本地管道，禁用文档宏与打开时的外部链接更新。不要用来源不明的文件进行自动渲染。

~~~sh
python scripts/main.py finish draft.docx --native-toc --insert-toc-after 7 --require-toc --renderer libreoffice --render --trusted --strict --out created
python scripts/main.py finish created/formatted.docx --require-toc --renderer libreoffice --render --trusted --strict --out verified
~~~

示例只适用于第 7 段确为独立目录标题的空目录。已有静态列表时删去插入选项。刷新时核对索引与页数是否稳定，仅将已匹配的简单数字同步到新副本。Writer 导出保留自动奇偶空白页，核对引擎页数与 PDF 页数。请检查封面、空白页、可用字体、特殊分节、表格和公式。Writer 的视觉结果不能代替 Word 校样。没有 UNO 时直接报告缺少证据，禁止将普通无头导出当成刷新。控件内的目录按域范围读取，复杂嵌套或锁定域必要时人工处理。未验证每条超链接的交互行为。

Use Linux Writer with the matching Python UNO bridge, full dependencies and a trusted local input. Confirm the contents title paragraph before inserting once. Omit the insertion flag to convert or refresh. Review the final copy in its target application. The adapter uses a private profile and pipe, refreshes the index on a temporary copy and exports a PDF. It does not import a Writer rewrite of the entire DOCX.

## 验收依据

- `TOC.pages` 将刷新后的标题顺序、PDF 可见目录行、正文标题与页眉或页脚印刷数字交叉核对。仅当单节无重编号、无页眉页脚引用且没有检出印刷页码时，才按物理页核对。重复标题、换行、非十进制、无点引导、栏布局或缺失依据可能保留未实测。单独扫描 PDF 时识别到目录会保留证据不足。未检出目录不等于文件中没有目录。
- `pagination.json` 的 `renderer` 标明使用的引擎。按 `toc_validation` 逐条核对目录序号、目录所在物理页、正文物理页、显示页码、核对值、依据和状态。记录不含标题原文。
- PDF-only scans cannot certify page references. Check `TOC.pages` and each `toc_validation` row. Printed numbers take precedence. Physical fallback is limited to simple single-section documents. Unresolved and repeated headings require review.


- `report.json` 与 `report.en.json` 记录结构、修复及复查。`TOC.alignment` 的数值单位为 twip，每英寸 1440。`TOC.refresh` 比较缓存和 Word 重开后的目录，需另核每项正文位置、页码和跳转。多目录、表图目录、控件、域嵌套、自动列表生成的章号、非数字页码和复杂书签可能需要手工处理。
- `pagination.json` 绑定当前副本和 PDF 的 SHA-256。`tables` 保存表号、首尾物理页和表头重复属性。`positions` 给出图或表尾与来源首字的位置。书签只用于 Word 临时校样。缺少可靠对应、来源跨多行或正文含特殊分节时需另核。没有识别到来源标签不能证明来源齐全。
- `VIS.image_clip` 针对足够大的顶层 PDF 图像检查裁剪框，任一方向可见上限不足 80% 时提示。`VIS.toc_alignment` 筛查至少三行点引导页码的右端差异。`VIS.source_break` 标明页首疑似孤立来源。这些规则可能漏掉扫描件、无引导符目录、嵌套图像，也可能提示有意裁切和多栏布局。须看实页。
- 未运行 Word 时，可用 `python scripts/main.py scan proof.pdf --strict --out pdf-review` 检查现有 PDF。分开注明校样来源和未测项。其他环境可参见[跨平台指南](portable.md)。

## English workflow

Use the first command block to inspect the template and the draft separately. Use the full audit for structural checks and specify a reviewed profile for style requirements. The read-only `finish` command records missing pagination evidence when Word is unavailable. Require an automatic table of contents with `--require-toc`. Strict non-passing verdicts exit with 2, or 3 in batch mode. Always check the report and warnings.

Use the second command block only for authorized edits to trusted local files on Windows with desktop Word. Replace all sample table numbers. `--fix-images` changes a too-small exact line height to a minimum on simple standalone pictures. `--align-toc` aligns page tabs without subtracting heading indents. `--native-toc` converts a matching static list into a level 1–3 Word field. With a Word proof it can refresh simple decimal page labels. To create a new TOC, supply `--insert-toc-after N` on the first run only, using an inspected standalone contents title. Complex fields, multiple TOCs or mismatching headings require manual review.

Use `--bind-sources` to keep adjacent sources with supported figures and tables. Reserve `--keep-tables` for selected simple short tables of at most 20 rows. For longer tables use the existing [native table plan](native.md), verify repeating headers and inspect the actual page range. `pagination.json` records measured physical pages and file hashes. Check the final PDF for clipped images, aligned page labels, correct destinations, split tables and separated sources. PDF-only heuristics can miss nonstandard layouts. Intentional crops or decorative lines can trigger warnings. Keep the original report and document any manual findings separately.
