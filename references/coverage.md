# 属性覆盖与局部排版 · Property coverage

`catalog.focus` 中有 21 个选区参数，`focus_word_properties` 映射到 24 个 Word 属性入口。详见[首批 18 项](focus.md)和[扩展 6 项](advanced.md)。不要把角色检测的线索计作已验证属性。The catalog lists 21 selection parameters for 24 Word properties. Standard discovery signals remain informational.

## 按属性名查规则 · Look up a Word property

`capabilities` 的 `parameter_counts` 对可写规则键分别计数。共 65 个键，其中角色与单元格 34 个，页面几何 10 个，独立选区 21 个。`word_properties` 给出 67 个对应的 Word 属性入口，按名称查询 `scope`、`keys` 和可选的 `mode`。原有 `focus_word_properties` 仍可用。

In `capabilities`, `parameter_counts` lists 34 role and cell keys, 10 page geometry keys and 21 selection keys. Use `word_properties` to map 67 named properties to `scope`, `keys` and an optional `mode`. The counts exclude read-only checks, discovery signals and native operations. They describe the controls implemented here. They do not imply coverage of every value, every scope or every viewer.

| Word | 规则及范围 / Rule and scope |
| --- | --- |
| `ParagraphFormat.LineSpacing` | 根据行距规则选 `line_pt` 或 `line_multiple`。Use points or multiples according to the spacing rule. |
| `Cell.Borders` | `cell_borders` 在选定单元格角色中使用。Use the cell role workflow. |
| `Cell.RightPadding` | `cell_padding_right_pt` 只作用于定位文件指定的物理格。Use a document-bound cell. |
| `PageSetup.PageHeight` | `height_mm` 走页面几何流程，显式启用。Opt in to page layout. |
| `PageSetup.VerticalAlignment` | `page_vertical_align` 走独立节选区，检查整节。Use an explicit section. |
| `Font.DoubleStrikeThrough` | `strike_mode` 的值取 `double`。Select the double mode for the specified text. |

角色与页面对应 43 个入口，行距占两个规则键。选区对应 24 个入口，三组互斥效果各共用一个键。只读项、风险提示和六个原生专项另列。所列映射说明相应功能可从何处设置，不能据此推断任意文档、属性值和设备都支持。

## 先确认检查范围

运行 `python scripts/main.py capabilities` 查看当前版本的可写样式、需单独授权的页面几何参数、只读设置、仅提示项和六个原生专项。清单按工具的规则键计数，不能换算成 Word 全部属性的覆盖率。普通 `inspect` 在 `inspection.json` 中显示相同的 catalog、模板特征 inventory 和段落证据。旧版模板库可以继续使用，要获得新增证据请从原模板学习到**新版本目录**。

~~~sh
python scripts/main.py learn template.docx --cells 1:1 --library library --name report --version v3
python scripts/main.py audit draft.docx --profile library/report/v3 --cells 1:1 --require-coverage cell_shading,cell_vertical_align --strict --out review
python scripts/main.py apply draft.docx --profile library/report/v3 --cells 1:1 --roles custom-t1-head --only cell_shading,cell_vertical_align --out copy
~~~

示例假定第 1 张表第 1 行为表头，且模板有明确的单元格底纹和垂直对齐。每次使用新输出目录。请先核对表号与表头行数。未选表、空单元格、嵌套表和复杂合并结构不能由相邻格推断。表格的文字格式按段落检查，每个物理格的格级规则只执行一次。三线表与同表的单元格边框或制表位写入应拆开执行，重新检查最终效果。

`audit` 和 `apply` 在中英文报告及 `coverage.json` 中说明已比对、未完整核验、范围外、冲突和必查缺证据。已比对包含一致与不一致。某项在不同角色上可能有的已比对，有的证据不完整。请核对 measured_by_role 和 excluded_by_role。范围外 excluded 不重复计算已核验或缺证据的属性。显式指定 `--only` 后，未选择的提示项归到范围外。若另行列为必查且未检测，则归到 missing_required 和 unverified。模板或稿件中直接出现的字符突出显示、删除线、双删除线、隐藏、上下标标记、字符底纹与表格样式引用只作线索。不会推导条件表格样式的最终颜色或改写这些标记。发现未核验的模板特征时，摘要带有 `coverage.partial`，其他已选规则仍可在范围内通过。完整报告只在本地使用。

**自动化兼容提示**　报告、命令行和匿名摘要会同步显示“范围内通过（部分属性未核验）”或“范围内通过（旧模板缺少属性清单）”。前者附带 `coverage.partial`，后者附带 `coverage.legacy`。两者都表示已选检查通过，严格模式返回 0。请检查 warning_codes 并对必查属性使用 `--require-coverage`，避免只对比旧版结论字符串。旧模板缺少清单时，无法从旧规则推断原模板中还存在哪些效果。单独运行原生专项不触发旧模板提示。

用 `--require-coverage` 声明必须有证据的属性。它不会扩大编辑范围。缺少规则、未选表、只有线索或证据不完整时会追加“未实测”。有更严重的问题时保留“未通过”或“需复核”。加 `--strict` 后，未达到范围内通过时退出码为 2，批处理为 3。按角色严格验收时同时指定 `--roles` 和 `--only`。对多个角色要求不同条件时分别执行。强制验收请先跑 audit，apply 的严格退出码不会撤销已输出的副本。

## 六项可写规则

下列 JSON 可通过 `revise --rules` 明确设置。底纹是六位 RGB 纯色。段落或单元格边框按指定边比较，保留其余边。宽度用 0.125 磅步长，范围 0.25 至 12 磅。边距为 0 至 31 整磅。制表位使用磅，步长 0.05，按位置升序且不得重复。垂直对齐支持 top、center、bottom。

~~~json
{
  "roles": {
    "body": {
      "paragraph_shading": "FFF2CC",
      "paragraph_borders": {"bottom": {"style": "single", "width_pt": 1, "color": "123456", "space_pt": 0}},
      "tab_stops": [{"position_pt": 108, "align": "right", "leader": "dot"}]
    },
    "custom-t1-head": {
      "cell_shading": "DDEEFF",
      "cell_borders": {"top": {"style": "double", "width_pt": 1.5, "color": "auto", "space_pt": 0}},
      "cell_vertical_align": "center"
    }
  }
}
~~~

复杂底纹、主题色、特殊边框、未解析的继承或清除型制表位请人工复核。只修改目标边，不删除原有的其他制表位或正文制表字符。模板未设置某项不代表要求清除稿件。精确属性模式与原生写入分开使用。

## 中文排版与文档设置只读检查

| 规则键 | 检查对象 | Word XML |
| --- | --- | --- |
| auto_space_de / auto_space_dn | 中文与西文、数字的自动间距 | autoSpaceDE / autoSpaceDN |
| snap_to_grid / adjust_right_ind | 段落对齐网格、调整右缩进 | snapToGrid / adjustRightInd |
| kinsoku / word_wrap | 行首行尾禁则、西文单词换行 | kinsoku / wordWrap |
| overflow_punct / top_line_punct | 标点溢出、行首标点压缩 | overflowPunct / topLinePunct |
| doc_grid | 分节文档网格，保留 XML 原值 | docGrid 的 type、linePitch、charSpace |
| mirror_margins | 镜像页边距 | mirrorMargins |

前八项是段落布尔规则，可用 `--only auto_space_de,auto_space_dn` 只查间距。段落直接值优先于样式及文档默认值。最后两项属于文档层，在没有指定 `--roles` 或 `--only` 时检查。多节网格需确认顺序后使用 `--match-sections`。不猜测缺失值，不自动增删空格，不改变行首行尾标点或网格。默认单节 360 行距原始值相同的网格记在覆盖清单，指定为必查时另列检查行。上述设置无法代替在 Word 中复核实际断行。

## English guide

Use `python scripts/main.py capabilities` for the finite key catalog. Relearn a legacy template under a new version to capture its inventory. Run the three commands above on a document with one header row in table 1. Check the table number before applying. Each output directory must be new. The JSON example is a revision patch. Shading uses plain RGB. Borders compare only the named edges, in eighths of a point from 0.25 to 12 pt, with integer spacing from 0 to 31 pt. Tab positions must be unique and ascending in steps of 0.05 pt. Supported vertical alignments are top, center and bottom. Empty cells are skipped. Review merged cells, theme colors, extra tab stops, fields and inherited borders manually. Run three-line layout separately when it would write the same cells' borders or tabs.

The eight paragraph flags in the table follow explicit paragraph and style settings, including document defaults. Section grids and mirrored margins are checked in document scope. Confirm section order with `--match-sections` when necessary. These ten checks never rewrite the settings or insert spaces. Missing values remain unknown. A matching default single-section pitch of 360 is recorded in coverage and gets a separate check row when required.

Automation can receive two qualified verdicts, “Passed in scope (some properties unverified)” and “Passed in scope (legacy profile without inventory)”. Both return 0 under `--strict` when the selected checks pass. Read `warning_codes` for `coverage.partial` or `coverage.legacy` and require mandatory evidence explicitly. The excluded list omits measured or unverified keys. Use `excluded_by_role` to see omitted roles. If an omitted key is required but lacks evidence, it is reported as missing.

Each audit or apply job includes `coverage.json` and bilingual reports. Compared keys include both matches and mismatches. See `measured_by_role` for partial coverage. Direct run effects and table style references are discovery signals only. Unverified template properties trigger `coverage.partial` without automatically failing unrelated rules. Use `--require-coverage` for mandatory evidence. It never expands editing scope. Missing evidence prevents a pass. With `--strict` this returns 2 or 3 in batch mode. Run audit first. Strict mode does not roll back a saved copy. For role-specific checks use `--roles` with `--only`. Keep full reports private and verify pagination in the target application.
