"""Offline English presentation of the canonical findings. Never translate document runs."""
import re

# Only these stable identifiers may leave a report in the anonymous summary.
WARNINGS = {
    "mapping.uncertain":"Review paragraph roles and front matter before relying on the result.",
    "coverage.legacy":"Legacy profile with no inventory. Only stored rules were checked. Relearn the original template under a new version.",
    "coverage.partial":"Some template properties lack evidence. See Property coverage.",
    "plan.unbound":"Unbound plan. Verify positions or use inspect + --require-bound-plan.",
}

STATUS = {"不符合":"Mismatch","待复核":"Manual review","未实测":"Not tested",
          "已修复":"Changed","通过":"Passed","未适用":"Not applicable"}
VERDICT = {"未通过":"Failed","需复核":"Review required","证据不足":"Insufficient evidence",
           "范围内通过":"Passed in scope",
           "范围内通过（部分属性未核验）":"Passed in scope (some properties unverified)",
           "范围内通过（旧模板缺少属性清单）":"Passed in scope (legacy profile without inventory)"}
MODULES = dict(styles="Text and paragraphs",page="Page setup",scope="Scope",mapping="Roles",
               review="Objects and links",numbering="Heading numbers",sections="Sections and pagination",
               captions="Captions",equations="Equations",tables="Tables",bibliography="References",
               compatibility="Environment comparison",fill="Form fields",math="Math")
MODULES["visual-qa"]="Page proof"
META = {"任务":"Task","原稿 SHA-256":"Source SHA-256","复查文件 SHA-256":"Checked file SHA-256",
        "外部专项计划":"External native plan",
        "模板":"Profile","规则 SHA-256":"Rules SHA-256","段落分布":"Paragraphs by role",
        "样式范围":"Style scope","角色":"Roles","原生专项":"Native operations","专项执行摘要":"Native module summary","单元格":"Cells",
        "校样":"Proof","跨环境":"Comparison","校样 SHA-256":"Proof SHA-256",
        "第二份校样 SHA-256":"Second proof SHA-256","输入 SHA-256":"Input SHA-256"}
LOCATIONS = {
    "两份校样":"Both proofs","Word 表格":"Word tables","保存副本":"Saved copy",
    "正文":"Body","样式":"Styles","正文及脚注":"Body and footnotes","文末":"End of document",
    "表格":"Tables","正文段落":"Body paragraph","正文与表格":"Body and tables","全文":"Entire document",
    "文档":"Document","文本框":"Text boxes","嵌入对象":"Inline objects","浮动锚点":"Floating anchors",
    "手动分页":"Manual page breaks","文后条目":"Reference list","文后条目及正文":"References and body",
    "引文与文后列表":"Citations and references","参考文献及正文":"References and body",
    "引文选区":"Citation selection","引文转换":"Citation conversion","脚注":"Footnotes","尾注":"Endnotes",
    "Word 保存副本并重开":"Reopened Word copy","Word 域":"Word fields","页数":"Page count",
    "页眉":"Header","页脚":"Footer","目录":"Contents","分页":"Pagination","公式":"Equations",
    "书签":"Bookmarks","超链接":"Hyperlinks","图片":"Images","浮动对象":"Floating object",
    "内链":"Internal link","外链":"External link","文献":"Reference","段落":"Paragraph","原段":"Source paragraph",
    "段":"Paragraph","行":"Row","单元格":"Cell","校样":"Proof","注释":"Notes","域":"Field",
}
TEXT = {
    "前景图像或填充区域与文字重叠":"Foreground image or fill overlaps text",
    "核对文字是否被遮挡":"Check for obscured text",
    "多条平行线超出页面裁剪框":"Multiple parallel rules extend beyond the crop box",
    "核对表格边缘和单元格内容是否完整":"Check table edges and cell contents for clipping",
    "检出指定字体":"Expected font detected","未检出指定字体":"Expected font not detected",
    "未读取到字体名":"No font names available",
    "已核对文档摘要":"Document digest verified",
    "未绑定，请核对段号和表号":"Unbound. Verify paragraph and table positions.",
    "未验证公式渲染":"Equation rendering not tested",
    "核对目标软件导出的公式校样":"Check equations in a PDF exported by the target application",
    "仅修改授权部件":"Only authorized parts edited","先确认章节":"Confirm the chapter first",
    "前两页均有不同的封面字段":"Different cover fields on the first two pages",
    "确认封面是否应为单页":"Check whether the cover should fit on one page",
    "封面字段附近未检出预期长横线":"Expected horizontal rules not detected near cover labels",
    "确认填写线是否完整":"Check the form lines",
    "未定位足够的封面字段":"Too few cover labels detected","手工核对封面填写线":"Check cover lines manually",
    "末行疑似标题或表题":"Possible heading or table caption on the last line",
    "核对是否与下段或表格同页":"Check that the next paragraph or table is on this page",
    "实际内容完整可见":"All content visible","核实未读出坐标的字符":"Check characters with unreadable coordinates",
    "人工复核页内阅读方向":"Confirm reading orientation","含替代字符或连续空框":"Replacement glyphs or empty boxes detected",
    "核实缺字、字体映射与方框用途":"Check glyphs, font mapping and boxes","疑似域报错文字":"Possible field error",
    "核对 REF、书签、目录与题注域":"Check REF, bookmarks, contents and caption fields",
    "未发现明显墨迹":"No visible marks","确认是否有意留白":"Confirm intentional blank page",
    "仅页边区域有明显墨迹":"Only margins contain visible marks","确认是否仅有页眉或页脚":"Check for header or footer only",
    "页面有墨迹，未提取到文字":"Visible content without extracted text","目视核对矢量图、扫描件或文字映射":"Check vectors, scans or character mapping",
    "页首疑似上一页图片的图题":"Possible caption for image on previous page","核对图片与图题是否同页":"Check image and caption share a page",
    "末行仅一至两个字符":"Only one or two characters on final line","核对孤字、编号或表格末行":"Check isolated characters, numbers or final rows",
    "两份 PDF 字节相同":"Identical PDF bytes","请另行导出第二份独立校样":"Export an independent second proof",
    "第二份校样缺页":"Missing page in second proof","第二份校样增页":"Extra page in second proof",
    "未发现明显差异":"No apparent difference","同源校样文字、方向、位置和可见内容一致":"Matching text, orientation, placement and visible content",
    "纸张尺寸或方向不同":"Paper size or orientation differs","字体集合有差异，核实替代字体及别名":"Fonts differ. Check substitutes and aliases",
    "部分字形位置或字体未读出":"Some glyph positions or fonts unreadable","栅格尺寸不同，需并排复核":"Raster dimensions differ. Compare side by side",
    "打印前更新域已开启":"Field updates before printing enabled","核对校样和重开后的域结果":"Compare proof and reopened field results",
    "未能逐表对应 XML 表号与物理页":"Could not map XML tables to physical pages","人工核对表格范围和分页":"Check table range and pagination",
    "复核重复表头、行边界和续表题":"Check repeated headers, row breaks and continuation labels",
    "书签重复或范围不完整":"Duplicate or incomplete bookmark","图片关系失效":"Broken image relationship",
    "有效图片关系":"Valid image relationship","外部关系":"External relationship","包内嵌图":"Embedded image","缺失或为空":"Missing or empty",
    "可编辑 Word 原生公式":"Editable Word equation","已检查公式结构":"Equation structure checked",
    "逐项核对上下标、符号、分式和矩阵":"Review scripts, symbols, fractions and matrices",
    "表顶、表头首格下沿、表底依次为继承、继承、继承":"Inherited top, header and bottom borders",
    "缺少原表编号，请提供续表标题":"Missing source table number. Specify a continuation caption.",
    "本表保留原样。":"Table preserved.","已有续表，不能重复拆分":"Existing continuation detected. Split skipped.",
    "专项独立运行":"No profile (native checks)","无模板":"No profile","未选择":"None selected",
    "无":"None","未指定":"Unspecified","空":"Empty","未单独指定":"No separate selection",
    "选定角色的可用属性":"Available properties of selected roles","未实测，仅核对文档结构":"Structure only, no rendered proof",
    "本机 Word 及 PDF":"Local Word and PDF","未对比":"Not compared","已对比用户提供的第二份 PDF":"Compared with supplied PDF",
    "已保留":"Preserved","明确角色":"Confirm role","模板样本不一致":"Template samples disagree","明确规则":"Confirm the rule",
    "无对应段落":"No matching paragraphs","所选角色需存在":"Selected role must exist","无可检测对象":"No measurable items",
    "所选角色需有适用属性":"Applicable property required","所选属性需有适用段落":"Applicable paragraph required",
    "没有匹配项":"No matches","至少一条可检测规则":"At least one measurable rule","缺失":"Missing",
    "模板指定必备角色":"Role required by template","指定适用规则":"Provide a matching rule","在目标环境核对":"Check in the target application",
    "未选表格":"No tables selected","用 --cells 或 tables 规则":"Use --cells or a tables plan",
    "无适用规则":"No applicable rule","需要模板或专项":"Select a profile or native checks","仅只读检查":"Read-only inspection",
    "复杂结构":"Complex structure","常规段落":"Ordinary paragraph","存在":"Present","无嵌入标识":"Missing embed ID",
    "尺寸为正":"Positive dimensions","图片关系":"Image relationship","非空图片部件":"Nonempty image part",
    "书签不存在":"Missing bookmark","唯一且配对的书签":"Unique paired bookmark","独立文本框":"Separate text box",
    "内容可见且无遮挡":"Visible, unobstructed content","链接图片":"Linked image","可离线显示":"Available offline",
    "未识别标题":"No heading identified","依据稿件分级":"Check heading levels","无手打号":"No manual number",
    "单套编号":"One numbering system","保留分节设置":"Keep section settings","保留注释":"Keep notes",
    "标记与普通注释一一对应":"One marker per note","无题注":"No captions","按图表情况检查":"Check against figures and tables",
    "表上":"Above table","图下":"Below figure","位置相反":"Opposite position","相邻对象缺失":"No adjacent object",
    "独立图像后无图题":"No caption after image","核对图题、组合图或装饰图":"Review caption, group or decoration",
    "明确的章节归属":"Identify chapter","无独立公式":"No display equations","按公式情况检查":"Check display equations",
    "无编号":"Unnumbered","确认是否需要编号":"Confirm numbering","未确认双制表位":"Two tab stops not confirmed",
    "已设双制表位":"Both tabs set","公式居中，编号右齐":"Centered equation, right-aligned number",
    "无顶层表格":"No top-level tables","无需处理":"No action","未指定表格属性":"No table properties selected",
    "未读取分页":"No pagination data","按实际页复核表头与拆行":"Check headers and split rows on rendered pages",
    "Word 实际行分页":"Row pagination in Word","未识别文献条目":"No entries found","核对是否要求文献列表":"Confirm if references are required",
    "未分类":"Unclassified","核对文献类型或特殊体例":"Check reference type or citation convention",
    "非单段条目或其他列表":"Different list or multiline entry","核实序号及行界":"Check numbering and entry boundaries",
    "混合体例或跨段":"Mixed styles or paragraphs","明确每条著录边界":"Confirm entry boundaries",
    "按文献类型核对字段形态":"Fields by source type","编号、书签、REF 目标、跳转开关及上标":"Numbers, bookmarks, REF targets, links and superscripts",
    "按首次引用连续编号":"Sequential in citation order","首引顺序一致":"First-citation order",
    "Word 自动编号、书签和 REF 域":"Word numbering, bookmarks and REF fields",
    "与前文共节":"Same section as previous text","另节起页":"New section and page",
    "物理页数、目录内容和主要对象计数稳定":"Stable page count, contents and object counts",
    "无常见域报错、失效目标，锁定域用途明确":"No field errors or missing targets, locked fields intentional",
    "正文区域仅一个文字行组":"Only one text line group","内容集中于页面上部":"Content concentrated near the top",
    "核对分页与孤行":"Check page breaks and isolated lines","核对章末、强制分页和前置页":"Check chapter ends, page breaks and front matter",
    "未命中自动筛查条件":"No automatic flags","重读结构一致":"Reopened structure matches","未变更其他部件":"Other parts unchanged",
    "无适用对象":"No applicable objects","核对授权范围":"Confirm scope","一个可用的目标":"One valid target",
    "明确的图表引用":"Unambiguous figure or table reference","章内唯一编号":"Unique number within chapter",
    "确认是标题而非正文数量":"Verify the number is a heading label","核实年度或编号":"Check year or heading number",
}
DETAIL = {
    "目标已有编号域，旧号可能已重排。核对后用 targets 明确指定。":"This target already has a field. Check the source numbering and specify targets explicitly.",
    "编号内格式不同且长度变化，保留原文。":"The number has mixed formatting and its length would change. Text preserved.",
    "并列或范围编号无法逐个确认，已保留原文":"A grouped reference or range could not be resolved individually. Text preserved.",
    "同稿仍有未绑定的引用或疑似正文误编号。请回到原稿确认。":"Check unlinked references or numbered prose in the shared DOCX before comparing proofs.",
    "逐端检查缺失、未嵌入和未解析字体。字体名相同也需留意替换和局部字形。":"Check missing, unembedded and unresolved fonts in each PDF. Identical names can hide font substitution.",
    "Writer 另存可能把表格默认边距写到单元格。保留原 DOCX，另存后逐格复查。":"Writer may move table defaults to individual cells when saving. Keep the original DOCX and check each cell after saving.",
    "按节版心和缩进等比缩小独立图片，保留原始媒体。尺寸单位为 EMU。":"Scaled to the section and paragraph width without modifying the original media. Sizes in EMU.",
    "无法安全推定图片空间或变换方式，保留原尺寸。":"Image geometry or available space is uncertain. Original dimensions preserved.",
    "字号差异较大，保留原段落布局。请核实行距、缩进和制表位。":"Large size differences. Paragraph layout was preserved. Review spacing, indentation and tabs.",
    "疑似代码段，保留文字、行距、缩进和制表位。确认后用映射指定角色。":"Possible code. Text, spacing, indentation and tabs were preserved. Confirm the role in the map.",
    "发现未绑定或类型不符的图表、公式引用，请比对正文与对应编号。":"Check unlinked or mismatched figure, table and equation mentions against the actual labels.",
    "说明句含题注编号域，请核实对象位置和正文角色。":"A sentence appears to contain a caption field. Check the object position and paragraph role.",
    "上一步有未解决的项目。请查看原报告，在相同范围复核后再交付。":"Resolve earlier findings and repeat the same checks before delivery.",
    "上一步报告与本稿不匹配，须用同一副本复核。":"Verify that the previous report matches this copy.",
    "编号跨越受保护的文字边界，已保留原文":"A number crosses a protected text boundary. Original text preserved.",
    "对照题注与公式的编号书签、章号和正文引用，分别查看两端核验状态。":
        "Compare numbered bookmarks, chapter prefixes and cross-references. Check the verification status in each renderer.",
    "章号前缀为固定数字。移动或增删章节后请核对前缀、章内序号和正文引用。":
        "The chapter prefix is fixed. Check prefixes, sequences and references after moving, adding or removing chapters.",
    "核对编号书签和正文引用。若与编辑器读回值不同，请检查章节、编号域及引用后重新出样。":
        "Compare caption and equation numbers and their references with the editor readings. Check chapters, fields and links before exporting again.",
    "下列节的行号设置与前一节不同。Writer 可能把行号延续到其他节，请核对分节处两侧的页边。":
        "Line numbering changes at each listed section. Writer may continue numbering across sections. Inspect the margins on both sides of each break.",
    "请逐节核对页面垂直对齐。Writer 可能将内容排到页顶，页数相同也会发生偏移。":
        "Review vertical alignment in each listed section. Writer may place content at the top even if the page count matches.",
    "文档使用了关闭校对的自定义样式。请在目标编辑器中核对拼写和语法设置，PDF 无法验证。":
        "A custom style with proofing disabled is in use. Check spelling and grammar settings in the target editor. A PDF cannot verify them.",
    "核对 PDF 文字对象的字体嵌入，转曲、图片与受限字体需另查。":
        "Checked font embedding for PDF text objects. Check outlines, images and restricted fonts separately.",
    "按普通文字的样式和主题核对字体族，别名或转曲可能影响结果，局部替代需目视确认。":
        "Compared font families from ordinary text, styles and themes. Check aliases, outlines and local substitutions visually.",
    "存在未解析的样式或字体，核对原稿与校样。":"Unresolved style or font. Check against the source.",
    "原稿有东亚文字，校样未提取到对应文字，请确认字形。":
        "East Asian text is present in the source but was not extracted from the PDF. Check the glyphs.",
    "复核浮动对象、固定高度、分栏或固定行距，实际显示依赖字体与排版环境。":
        "Inspect floating objects, fixed heights, columns and exact spacing in the target application.",
    "任一环境的校样有待处理项目时，先复核原报告。":"Review any open findings in both reports.",
    "单独核对正文印刷页码。物理位置变化可能不影响页码。完整差异和未核验序号见 comparison.json。":
        "Compare printed target page labels separately. Physical page shifts may leave labels unchanged. See comparison.json for all changes and unverified indices.",
    "按记录顺序核对目录页码、表格起止页或图表来源所在页。":
        "Check TOC labels, table pages or source placement by record index.",
    "对比两份 PDF 中实际读取的字体名，复核别名、替代字体及部分字形。":
        "Compare PDF font names, aliases, substitutions and individual glyphs.",
    "分页差异会影响页码和目录，请以交付环境为准。":
        "Pagination affects printed labels and the TOC. Use the intended delivery environment.",
    "图表或公式编号可能在连字符处断行。核查相邻两行及引用链接范围，保留原编号规则。":
        "A figure, table or equation number may wrap at the hyphen. Review both lines and the link area. Keep the required numbering scheme.",
    "多个不同汉字显示为相同图形，疑似缺字。请对照原文、实际字体和本页校样。":
        "Distinct Han characters share one raster shape. Check this page for missing glyphs against the source and installed fonts.",
    "保留原边框。请核对文字选区、边框线型、颜色、宽度和间距。":
        "Kept the original border. Check the selection, border pattern, color, width and spacing.",
    "保留原段距。请核对段落保护、样式继承和自动段距设置。":
        "Kept the original paragraph spacing. Check protection, style inheritance and automatic spacing.",
    "保留行号设置。请核对本节是否启用了行号、段落保护和继承来源。":
        "Kept line numbering unchanged. Check that this section numbers its lines, then check protection and inheritance.",
    "保留页面对齐。请核对分节方式、相邻连续节、文字方向和分栏。":
        "Kept page alignment unchanged. Check section breaks, adjacent continuous sections, text direction and columns.",
    "保留校对设置。请核对样式继承、所有使用位置和局部覆盖。":
        "Kept proofing unchanged. Check style inheritance, every use of the style and local overrides.",
    "按水平表格的起止侧核对所存边距。表级默认值与已有单元格实际边距应分别检查。":
        "Checked stored start and end margins in a horizontal table. Review table defaults and effective cell margins separately.",
    "只核对显式水平节的垂直对齐设置，实际位置仍须对照校样。":
        "Checked stored vertical alignment in a horizontal section. Verify the actual position in the rendered proof.",
    "保留表格。请核对保护范围、网格、边距单位、条件样式和行设置。":
        "Kept the table setting. Check protection, grid, padding units, conditional styles and row settings.",
    "混合格式、特殊结构或缺少可见线型，保留原样":
        "Preserved a mixed or protected selection, unsupported markup or missing visible underline.",
    "已按选区写入并重读":"Applied within the selected range and checked after reopening.",
    "模板无可用段落样本，请补充正文或确认映射。页面核对不代表正文样式已核验。":"No usable paragraph samples. Review the mapping or add body examples. Page checks do not cover body styles.",
    "已读取内容控件中的目录条目，正文段号保持不变。":"Read TOC entries within a content control without renumbering the body.",
    "已同步排版引擎刷新后的页码。":"Synchronized page labels from the refreshed contents.",
    "逐项比较目录缓存与排版引擎刷新后的标题和页码。":"Compared cached titles and labels with the refreshed index.",
    "连续刷新后的目录与页数稳定，已核对导出页数。":"The index and page count stabilized. The PDF count agrees.",
    "无法可靠对应全部表格，请核对校样。":"Not all tables could be located reliably. Review the proof.",
    "请检查续页表头和跨页行。":"Review repeated headers and rows on subsequent pages.",
    "仅凭 PDF 不能核实目录目标页，请用原稿和渲染校样逐条核验。":"PDF alone cannot establish TOC destinations. Verify against the source and a rendered proof.",
    "按序核对目录、正文标题和印刷页码。无重编号的单节无页码稿使用物理页，歧义项保留未实测。":"Checked visible entries against body headings and printed folios. Physical fallback applies only to simple unnumbered documents. Ambiguous entries remain unverified.",
    "目录域起止或分隔标记不完整，请先修复域结构。":"Incomplete TOC field markers. Repair the field structure first.",
    "嵌入对象高于段落固定行距，可能被裁切。请改为最小值并检查校样。":"The inline object exceeds the exact line height. Check the minimum line height and inspect the proof.",
    "图像裁剪框显著小于原图，请检查固定行距和有意裁切。":"The image is severely clipped. Check exact line spacing and intentional cropping.",
    "多行点引导符后的页码右端不同，请复核目录层级。":"Dotted leaders end in different page-number columns. Inspect the TOC.",
    "页首出现来源行，请核对是否与上一页的图表分离。":"A source line starts this page. Check the previous table or figure.",
    "未读取到目录条目，请检查嵌套控件或空目录并在 Word 中更新。":"No entries read. Check for a nested or empty TOC and refresh in Word.",
    "目录不是单个自动域，请核对静态页码和更新能力。":"No single TOC field found. Review static page labels and refresh behavior.",
    "已识别目录域，需核对刷新后的内容。":"TOC field detected. Verify refreshed entries.",
    "制表位缺失、超出版心或存在多种右制表位，请对照模板。":"Check missing, ambiguous or out-of-bounds page tabs against the template.",
    "目录页码右制表位不统一。仅标题左缩进应随层级变化。":"Page-number tabs differ. Check left indents and align the right tabs.",
    "目录右端一致，仍需核对实际校样。":"Page tabs agree. Inspect the proof.",
    "部分目录行没有独立的制表符与页码。":"Some entries lack a distinct tab and page label.",
    "仅调整目录页码的右制表位。":"Only the right page tab was adjusted.",
    "保留目录显示文字，加入可更新的 Word 目录域。":"Inserted a Word TOC field and preserved the displayed entries.",
    "无法逐项核对刷新后的目录标题和页码。":"Could not verify every refreshed TOC entry.",
    "已同步 Word 刷新后的页码。":"Synchronized page labels from the refreshed Word TOC.",
    "比较当前目录缓存与 Word 重开后的目录。":"Compared cached entries to the reopened Word TOC.",
    "仅将独立图片段落的固定行距改为最小值。":"Changed the standalone image paragraph to minimum line spacing.",
    "将简单表尾或图片、图题与紧邻的来源保持在一起。":"Kept the table end or picture and caption with the adjacent source.",
    "仅给选定短表的非末行添加与下段同页，分页仍需实测。":"Kept selected table rows together. Check actual page spans.",
    "已按标题生成目录条目。":"Generated entries from headings.",
    "已为缺失的目录层级补充样式，保留原有定义。":"Added missing TOC styles and kept existing definitions.",
    "未可靠匹配相邻的图表和来源，请确认归属。":"Could not pair the source with an adjacent table or figure.",
    "请在实际校样中核对图表与资料来源是否同页。":"Check the physical pages of the object and its source.",
    "按图像或表尾和来源首字的物理页核对。":"Compared the picture or table end with the first character of its source.",
    "检查指定短表起止页是否相同。":"Checked the first and last pages of this selected short table.",
    "结构检查不能证明分页、页码或图片显示正常。":"Structure alone cannot verify pagination, page labels or image visibility.",
    "本次验收要求单个 Word 原生目录。":"One native Word TOC is required.",

    "稿件未明确设置镜像页边距，未推断开关状态，请在页面设置中确认":"No explicit mirror margins setting. Check Page Setup. No default was assumed.",
    "只读核对镜像页边距，无法解析的值需人工确认":"Read-only mirror margins check. Review ambiguous values manually.",
    "稿件有模板之外的制表位，保留全部位置，请核对后手动调整":"Extra tab stops found. All positions preserved. Review and adjust manually.",
    "复杂属性或受保护单元格，保留原样":"Complex property or protected cell. Preserved.",
    "中文排版只读检查，缺省值不作推断":"Read-only East Asian typography check. No assumed defaults.",
    "保留继承边框、额外制表位或域与公式布局":"Inherited borders, extra tabs or field and equation layout preserved.",
    "文档设置只读检查，多节网格需确认节顺序":"Read-only document check. Confirm section order for multiple grids.",
    "必查属性缺少完整证据，请核对模板、角色和检查范围":"Missing evidence for a required property. Check the profile, roles and scope.",
    "按绘制顺序和对象边界筛查，透明图像或装饰也可能触发。":"Based on paint order and bounds. Transparent images and decorations may trigger this warning.",
    "仅检查越界线条，装饰线或有意出血也可能触发。":"Decorative rules and intentional bleed may also cross the page boundary.",
    "按参数顺序核对 PDF 字体名。别名、转曲或字体替换均可能导致差异。":"Check PDF font names in argument order. Aliases, outlines and substitutions can cause differences.",
    "只读检查保留手打编号，不创建书签。请核对编号和写入授权。":"Read-only check. Typed number retained. Verify the number and authorize changes before creating bookmarks.",
    "保留已有编号域，未识别到唯一的公式书签":"Existing field retained. No unique equation bookmark identified.",
    "未找到 LibreOffice Math 组件，导出可能缺少公式。请补齐匹配版本并复测。":"LibreOffice Math was not found. Equations may disappear. Install the matching component and retest.",
    "使用 LibreOffice 时请核实 Math 组件，并用 math_probe.py 检查导出。":"For LibreOffice, check the Math component and test the export with math_probe.py.",
    "前置页边界待确认，请映射首章为 h1 或指定 protect_through":"Confirm front matter. Map the first chapter to h1 or set protect_through.",
    "按指定次数替换，值未写入报告":"Count verified. Values are omitted.",
    "请对照前两页与模板，排除有意分开的登记页。":"Compare both pages with the template. The split may be intentional.",
    "只检查可见长横线，无法判定源文件的下划线属性。":"Only visible long rules are checked. Source underlining cannot be inferred.",
    "已匹配手打题注，章节未确认，保留原文":"Typed caption matched. Confirm chapter membership before linking.",
    "确认章标题并在 map.json 映射 h1，不能只凭题注推断章节":"Confirm the chapter heading and map it to h1 in map.json.",
    "出血和有意裁剪也会触发。":"Bleed and intentional cropping can also trigger this warning.",
    "旋转页跳过行组位置推断。":"Line positions were not inferred on a rotated page.",
    "相同副本不足以证明两个排版环境的一致性。":"An identical copy provides no independent rendering evidence.",
    "按物理页比较，不能据此验证导出工具身份。":"Physical pages compared. Exporting software cannot be verified.",
    "合并单元格或行内分页可能影响行号定位。":"Merged cells or internal page breaks may affect row numbers.",
    "未读取外部资源":"External content was not fetched.","请在原文档重新嵌入":"Check the original image and embed it again.",
    "替换次数与槽位种类，值未写入报告":"Replacement count and distinct slots. Values are omitted.",
    "保留段落属性，未自动添加公式编号。":"Paragraph properties preserved. No equation number added.",
    "语法转换不能证明数学含义相同。":"Verify mathematical meaning separately.",
    "只核对直接属性":"Only direct settings checked.",
    "注意超高单行、手工分页及嵌套表。":"Check tall rows, manual page breaks and nested tables.",
    "有跨页时检查续表、表头及表尾。":"Check continuation labels, headers and bottom borders across pages.",
    "仍需目视复核遮挡、图表细节和分页。":"Visually inspect overlaps, figures and page breaks.",
    "按本轮指定边界处理，须重新分页确认各段。":"Repaginate and verify the requested split points.",
    "题注跳号或章号不符，已有自动域，保留并核实刷新结果":"Caption number or chapter mismatch. Refresh the existing field and verify.",
    "题注跳号或章号不符，本章同类题注含保护项或已有序列，整组保留以免 Word 刷新后重号":"Caption mismatch. The sequence contains protected items or fields and was preserved.",
    "未明确设置":"No explicit setting found.","与规则不符":"Does not match the rule.",
    "写入后复查一致":"Verified after the change.","写入后未能确认":"Could not confirm after writing.",
    "字符样式已保留":"Character style preserved.","段内存在不同取值，保留局部强调":"Mixed formatting preserved. Check local emphasis.",
    "保持原样":"Left unchanged.","没有可检查的普通文字":"No plain text to check.",
    "独立字符样式不参与普通文字验收":"Text with separate character styles is excluded.",
    "写入后复查一致，保留独立字符样式":"Verified after writing. Character styles preserved.",
    "样式继承链缺失或循环，保留原段落":"Missing or cyclic style inheritance. Paragraph preserved.",
    "样式继承链缺失或循环，跳过普通样式学习与写入":"Missing or cyclic inheritance. Style learning and writing skipped.",
    "当前行距模式不兼容或未知，切换时请同时选择 line_rule 和行距值":"Select line_rule and the corresponding spacing value together.",
    "转换行距单位需要给出对应行距值":"Provide the spacing value for the new unit.",
    "该项未强制套用，详见模板的 conflicts":"No change imposed. Check conflicts in the profile.",
    "模板没有该角色的文字或段落参数":"The profile has no text or paragraph properties for this role.",
    "可能是标题或列表，请显式指定角色":"Heading or list. Map the role explicitly.",
    "首个章节前的普通段落按前置页保护，如需处理请映射为 body":"Front matter protected. Map to body to include it.",
    "对象、链接或分页的显示效果不由段落属性保证":"Inspect objects, links and page breaks on the rendered copy.",
    "已核对的几何参数数目":"Number of page settings checked.","页面几何属性，写入需要 --layout":"Use --layout to change page settings.",
    "仅比较名义版心，缩进、分栏和分页需看渲染结果":"Compare indents, columns and page breaks on a rendered proof.",
    "缺少有效 wp:extent，请检查对象大小":"Invalid or missing wp:extent. Check object size.",
    "仅验包内关系及部件，未解码图片":"Internal parts and relationships checked. Image not decoded.",
    "请核对替代图或旧版图形":"Inspect fallbacks or legacy drawings.","对象大于名义版心":"Object exceeds the text area.",
    "请在 Word 中检查跳转目标":"Check the link target in Word.",
    "已核对内部超链接与书签配对，未实测跳转":"Bookmark pairing checked. Test navigation in Word.",
    "按标识核对，排除分隔符和续页分隔符":"IDs checked, excluding separators.",
    "检查文本溢出和浮动位置，框内文字未参与正文验收":"Check overflow and positioning. Text box contents excluded.",
    "缺父级，不自动虚构标题":"Missing parent level. No heading inserted.",
    "无既定编号、复杂结构或不明确标题，整组不转换":"Unclear label or complex heading. Outline preserved.",
    "核对 Word 中实际显示的章号，保留既有列表":"Existing list preserved. Verify rendered numbers in Word.",
    "显示编号缺失或定义无效，查重开后的列表":"Missing or invalid numbering. Reopen and check the list.",
    "列表与手打号并存":"Both native and typed numbers found.","疑似金额或度量，整组保留":"Possible quantity. Outline preserved.",
    "确认图文关系和浮动锚点，保留原位置":"Check adjacency and floating anchors. Position preserved.",
    "已有自动域，保留并核实刷新结果":"Field preserved. Refresh and verify in Word.",
    "题注跳号或章号不符，手打题注":"Typed caption with a sequence gap or chapter mismatch. Verify its number before renumbering.",
    "手打题注":"Typed caption.","手动提及，未联动":"Typed reference without a live link.",
    "重复或找不到原始编号，需明确目标段号":"Missing or duplicate number. Specify the target paragraph.",
    "尺寸单位为 twip":"Units in twips.","显示效果需刷新域后核对":"Refresh fields and check the display.",
    "仅盘点直接行属性":"Only direct row properties inventoried.",
    "按节内宽度设置居中和右对齐制表位，核对长式溢出":"Center and right tabs use section width. Check long equations.",
    "结构校验。增删联动和跳转需在 Word 中复测。":"Structure checked. Test navigation and renumbering in Word.",
    "题录真实性及原文支持需另核。":"Verify source accuracy and supporting evidence separately.",
    "字段形态不足，未猜填元数据。":"Check missing reference fields. Metadata left unchanged.",
    "自动编号、链接、复杂对象及未授权的标点保持原样。":"Numbering, links, complex objects and unapproved punctuation preserved.",
    "静态编号不保证增删联动。":"Static references may need renumbering after edits.",
    "仅验证本机当前 Word 环境。导出校样时对临时副本的刷新不会写回源文件。":"Tested in local Word. Only the temporary copy was refreshed.",
}
GUIDANCE = {
    "styles":"Check the property and character styles before editing.",
    "mapping":"Verify the paragraph role in the source map.",
    "scope":"Verify the selected rules and document scope.",
    "page":"Check section order and page dimensions.",
    "review":"Check this object and its target in Word.",
    "numbering":"Check the heading level, parent and number sequence.",
    "sections":"Check section breaks, headers, footers and page numbering.",
    "tables":"Inspect row breaks, headers and alignment on the rendered page.",
    "equations":"Check equation layout, number and reference targets.",
    "captions":"Check label order, chapter and cross-reference targets.",
    "bibliography":"Check citation numbers, entry boundaries and links.",
    "visual-qa":"Inspect this page in the rendered proof.",
    "compatibility":"Compare the two proofs visually.",
}

PATTERNS = [
    (r"预期字体 #(\d+)",r"Expected font #\1"),
    (r"(\d+) 处文字或图像超出裁剪框",r"\1 text or image elements outside crop box"),
    (r"去空白后第 (\d+) 个字符起不同，可能是提取顺序或换页变化",r"First nonspace difference at character \1. Check extraction order and pagination"),
    (r"对应字符中心最大单轴偏移 ([\d.]+) pt",r"Maximum single-axis character shift \1 pt"),
    (r"墨迹差异 ([\d.]+%)，检查字形、颜色与位置",r"Visible difference \1. Check glyphs, colors and positions"),
    (r"物理页 (\d+) 至 (\d+)，后续页首行序号 (.+)",r"Pages \1 to \2, first rows on later pages \3"),
    (r"(.+) 已转为 1 条 m:oMath",r"\1 converted to one m:oMath"),
    (r"重复前 (\d+) 行",r"Repeat first \1 rows"),(r"(\d+) 行有差异",r"\1 rows differ"),
    (r"原有 (\d+) 处不符，写回后已按属性复查",r"\1 mismatches rechecked after writing."),
    (r"原有 (\d+) 处不符",r"\1 mismatches."),
    (r"只核对直接属性。差异行 (.+)",r"Direct settings only. Rows affected \1."),
    (r"题注跳号或章号不符，章内 SEQ 编号和书签 (\w+)",r"Caption mismatch. Chapter SEQ field and bookmark \1."),
    (r"旧号→新号 (.+)。定稿须执行增删联动测试。",r"Old to new \1. Test renumbering before delivery."),
    (r"(\d+) 段",r"\1 paragraphs"),(r"(\d+) 个顶层段落",r"\1 top-level paragraphs"),
    (r"(\d+) 条，(\d+) 个属性有差异",r"\1 entries, \2 differences"),
    (r"(\d+) 条手动文献",r"\1 manual references"),(r"(\d+) 条手动编号",r"\1 manual entries"),
    (r"(\d+) 条",r"\1 entries"),(r"(\d+) 个引文域",r"\1 citation fields"),
    (r"首次出现 (.+)",r"First use \1"),(r"层级 (\d+)",r"Level \1"),
    (r"前一层级不低于 (\d+)",r"Previous level at least \1"),
    (r"同一多级列表第(\d+)级",r"Level \1 of the same list"),
    (r"列表 (\d+) 模式 (.+) 格式 (.+)",r"List \1, pattern \2, format \3"),
    (r"原生引用 (.+)",r"Live reference \1"),
    (r"书签 (\w+) 与显示值比对",r"Compared with displayed value of bookmark \1."),
    (r"书签 (\w+)",r"Bookmark \1"),(r"章内 SEQ 编号和书签 (\w+)",r"Chapter SEQ field and bookmark \1."),
    (r"转为原生引用，目标原段 (\d+)",r"Linked to source paragraph \1."),
    (r"文后缺项 (.+)，未见正文引用 (.+)。含英文作者或附注时逐项确认。",r"Missing entries \1. Uncited entries \2. Verify manually."),
    (r"(\d+) 行，重复行 (.+)，禁止拆行 (\d+) 行",r"\1 rows, repeating \2, unsplittable \3"),
    (r"重复前 (\d+) 行表头，行内不跨页",r"Repeat \1 header rows. Keep rows together."),
    (r"重复行号 (.+)，禁止跨页 (.+) 行",r"Repeating rows \1, unsplittable \2"),
    (r"小数点对齐列 (.+)，右对齐列 (.+)",r"Decimal columns \1, right-aligned columns \2"),
    (r"小数制表位 (\d+) 段，右对齐 (\d+) 段",r"Decimal tabs in \1 paragraphs, right-aligned in \2"),
    (r"本节内居中，固定列宽共 ([\d.]+) 厘米",r"Centered in section, fixed width \1 cm"),
    (r"网格合计 ([\d.]+) 厘米，自动或继承列宽",r"Grid \1 cm, auto or inherited widths"),
    (r"三线表，上下 ([\d.]+) 磅、表头下 ([\d.]+) 磅",r"Top and bottom \1 pt, header \2 pt"),
    (r"原始第 (.+) 行前插入续表标题并重复表头",r"Repeat header and continuation before source rows \1"),
    (r"(?:共 )?(\d+) 行",r"\1 rows"),
    (r"Word ([\d.]+)，重开后 (\d+) 页，PDF (\d+) 页，已在临时副本刷新常用域，结构统计稳定",
     r"Word \1, \2 pages reopened, \3 PDF pages. Fields refreshed on copy, stable structure."),
    (r"疑似报错 (\d+)，无目标引用 (\d+)，锁定域 (\d+)",r"Possible errors \1, missing targets \2, locked fields \3"),
    (r"(\d+) 个文字行组，(\d+) 幅较大图片",r"\1 line groups, \2 large images"),
]
PATTERNS=[(re.compile(p),v) for p,v in PATTERNS]
KEYS={"宽mm":"width_mm","高mm":"height_mm","版心宽mm":"text_width_mm","版心高mm":"text_height_mm",
      "标记":"markers","注释":"notes","缺失":"missing","未引用":"unused"}
HAN=re.compile("[一-龥]")


def location(value):
    if value in LOCATIONS:return LOCATIONS[value]
    if not HAN.search(value) or value.startswith("custom-"):return value
    value=re.sub(r"正文第 (\d+) 段",r"Body paragraph \1",value)
    value=re.sub(r"第\s*(\d+)\s*(节|页|张表)",lambda m:{"节":"Section","页":"Page","张表":"Table"}[m[2]]+" "+m[1],value)
    value=re.sub(r"表(\d+)行(\d+)格(\d+)段(\d+)",r"Table \1 row \2 cell \3 paragraph \4",value)
    value=re.sub(r"文献 (\d+)（段 (\d+)）",r"Reference \1 (paragraph \2)",value)
    return re.sub(r"(^| / )([一-龥]+)(?= |$)",lambda m:m[1]+LOCATIONS.get(m[2],m[2]),value)


def translate(value):
    if isinstance(value,dict):return {KEYS.get(k,k):v for k,v in value.items()}
    if not isinstance(value,str) or not HAN.search(value):return value
    if value in TEXT:return TEXT[value]
    for pattern,replacement in PATTERNS:
        match=pattern.fullmatch(value)
        if match:
            return match.expand(replacement).replace(" 空,"," empty,").replace(" 无,"," none,").replace(" 未知"," unknown")
    return value


def finding(row):
    r=dict(row)
    r["status"]=STATUS.get(r["status"],"Manual review")
    r["location"]=location(r["location"])
    code=r["code"]
    # Source excerpts, headers, client labels and font names are evidence.
    for key in ("actual","expected"):
        if (key=="actual" and ((code=="SEC.story" and r.get(key)=="空") or
                               (code=="numbering.sequence" and r.get(key)=="无手打号"))):
            r[key]=TEXT[r[key]]
            continue
        if (code in ("BIB.PUNCT","BIB.STOP","SEC.story","numbering.sequence","fill.slots")
                or code.startswith("style.font_") or
                (key=="actual" and code in ("numbering.protected","numbering.measure","numbering.ambiguous",
                                          "captions.chapter","captions.pattern","captions.ambiguous","equations.protect"))):
            continue
        if key in r:r[key]=translate(r[key])
    if code=="COMP.page" and isinstance(r.get("actual"),str):
        r["actual"]=". ".join(translate(part) for part in r["actual"].split("。"))
    detail=r.get("detail","")
    if detail and HAN.search(detail):
        msg=DETAIL.get(detail,translate(detail))
        if code=="numbering.sequence":
            reason={"重号":"Duplicate number","手动编号":"Typed number","跳号或父编号不符":"Gap or parent mismatch"}
            msg=reason.get(detail.split("，")[0],"Check sequence")+(". Converted to a Word list." if row["status"]=="已修复" else ". Text preserved.")
        if HAN.search(msg):
            msg=GUIDANCE.get(r["module"],"Check the original finding.")+" See report.json for the original note."
        r["detail"]=msg
    return r


def english(result):
    return dict(result,verdict=VERDICT[result["verdict"]],
                summary={STATUS.get(k,k):v for k,v in result["summary"].items()},
                meta={META.get(k,k):translate(v) for k,v in result["meta"].items()},
                checks=[finding(r) for r in result["checks"]],changes=[finding(r) for r in result["changes"]])
