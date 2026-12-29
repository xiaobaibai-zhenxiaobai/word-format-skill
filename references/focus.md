# 只改选区 · Document-bound selections

## 先用合成稿走一遍

以下命令在安装完整依赖的环境中从技能根目录运行。每次用新目录。示例先生成一份有格式的样本和一份同文未排版的稿件，附上各自的定位文件。第一次严格检查应报告 18 处差异并返回 2。审核结果后再运行写入命令。

Run in the full environment from the skill root, with fresh output paths. The demo creates two DOCX files with separate maps. The initial strict audit deliberately finds 18 differences and exits with 2. Inspect the findings before applying.

~~~sh
python examples/focus_demo.py demo-selection
python scripts/main.py inspect demo-selection/sample.docx --focus demo-selection/sample-map.json --out preview
python scripts/main.py learn demo-selection/sample.docx --focus demo-selection/sample-map.json --library library --name local --version v1
python scripts/main.py audit demo-selection/draft.docx --focus demo-selection/draft-map.json --profile library/local/v1 --out before --strict
~~~

~~~sh
python scripts/main.py apply demo-selection/draft.docx --focus demo-selection/draft-map.json --profile library/local/v1 --out edited --strict
python scripts/main.py audit edited/formatted.docx --focus edited/result-focus.json --profile library/local/v1 --out rechecked --strict
~~~

检查 `inspection.json` 的 `focus.learnable` 和 `focus.evidence`、版本目录的 `evidence.json`、结果中的 `changes`、`checks` 和 `coverage.json`。第一次写入应改 18 处。重复使用输出副本和配套的 `result-focus.json` 应无新改动。稿件变化后不能继续使用旧选区。

Inspect the selection evidence and coverage. After 18 edits, a second application should be a no-op. Use the new `formatted.docx` and `result-focus.json` together. If a role map was used, recheck the accompanying `result-map.json` as well.

## 给自己的稿件定位 · Map a real document

1. 对模板与目标稿分别运行 `inspect FILE --out DIR`。需要预览时在本地加 `--preview`。复制各自的 `focus-map.json`，保留 `source_sha256`，只填写 `targets`。名称用于跨文档匹配，不共享段号。用 `inspect FILE --focus MAP --out REVIEW` 预检。
2. 段号只按正文顶层段落从 1 数起。`start` 从 0 数，`end` 不含末位，按原段落 Unicode 码点计数，空格计入。`H2O` 单独的 2 是 `[1,2)`。不要切开组合字形。表号按顶层表格从 1 数，行号和物理格号也从 1 数。把一个表的设置放在同一个名字下。不要重叠选区。
3. 用模板自己的选区学习，或在 `learn FILE --rules RULES` 中使用独立的 `focus` 规则补丁。没有可用样本时请写明规则。只提供打算检查的目标名。`--only` 进一步限制参数，`--require-coverage` 会阻止缺少必要证据的检查通过。缺少操作对象、选区越界、摘要不符或混合使用原生写入时停止。
4. 表格拆分或三线表操作可能重建表格或改写边距。先完成结构改动并重新定位。保留旧报告。选区模式不能与 `--cells`、`--roles`、`--layout`、`--native`、`--all-checks` 或 `--render` 合并运行。前置页、原生目录和复杂段落不作为普通正文选区。

Run `inspect` on each file. Fill only the targets in its own map, retaining its digest. Names match the rules across files. Number top-level body paragraphs, top-level tables, rows and physical cells from one. Use zero-based Unicode code point offsets with an exclusive end and include all spaces. Select whole graphemes. Never overlap ranges. Reinspect after structural edits. Review the local preview before use. Choose a subset of names in the map and narrow it further with `--only`. Use `--require-coverage` to make missing evidence fail strict checks. Keep focus profiles and operations separate from whole-document rules, page settings, structural operations and rendering.

下例只展示 `targets` 对象。文档摘要由 `inspect` 提供。The following object replaces only the value of `targets` in a generated map.

~~~json
{
  "unit": {"paragraph": 5, "start": 1, "end": 2},
  "register": {"table": 1},
  "exception": {"table": 1, "row": 3, "cell": 3}
}
~~~

同名规则示例，可作为 `learn` 或 `revise` 的 `--rules` 输入。只写明确要求的边。Sample rules for those names, omitting all other edges.

~~~json
{
  "focus": {
    "unit": {"script_mode": "subscript"},
    "register": {"table_padding_left_pt": 5, "header_rows": 1, "allow_break_across_pages": false},
    "exception": {"cell_padding_left_pt": 0}
  }
}
~~~

## 编辑器另存后的只读核对 · Auditing editor resaves

对比另存副本前，按新文件摘要、现有段落、表格、分节和样式使用位置重新确认选区。只有 `audit --focus` 在可确认的水平普通表格中识别同一组完整的 `top/start/bottom/end` 边距。四边都必须是直接的 `dxa` 数值。双向表、边距混写、重复、缺边或复杂条件样式继续要求复核。水平节显式标记 `lrTb` 时可核对保存的垂直对齐值。上述兼容读取不扩展模板学习或 `apply` 的写入范围。

表格默认内边距与每格直接值分别核对。Writer 回存后可能改变表级默认值，同时保留已有单元格的显示效果。另存副本需检查新增行和自定义样式的免校对开关。页面垂直对齐还需核对实际校样。

Reconfirm the selection against the resaved file. Read-only `audit --focus` can check a complete `top/start/bottom/end` set in a regular horizontal table and the vertical alignment setting of a section marked `lrTb`. Ambiguous, incomplete or conflicting edges need review. Learning and writing keep their existing restrictions. Check table defaults separately from individual cell overrides. Verify new rows, custom proofing options and actual page positions after an editor resave.

参考 Microsoft Open XML 对[表格起始侧](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.tablecellleftmargin?view=openxml-3.0.1)、[结束侧](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.tablecellrightmargin?view=openxml-3.0.1)和[文字方向](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.textdirectionvalues?view=openxml-3.0.1)的定义。

## 首批 15 个参数和 18 个 Word 入口 · First 18 properties

本页示例只处理下表所列项目。另有 [6 项设置](advanced.md)，包括字符边框、段距、行号、节和校对。For character borders, spacing, numbering, sections and proofing, see the [six additional controls](advanced.md).

跨段批注、书签、权限标记及复杂域的保护范围包括起止标记之间的段落与表格，即使中间段没有本地标记。需单独确认结构后再处理，不要为绕过检查而删除标记。

Cross-paragraph comments, bookmarks, permission ranges and complex fields protect the intervening text and tables, including blocks without local markers. Preserve the range boundaries.

| 参数 / Key | 取值与边界 / Values and limits |
| --- | --- |
| `strike_mode` | `none`, `single`, `double`。仅视觉效果，不是修订删除。Display only. |
| `script_mode` | `baseline`, `superscript`, `subscript`。原生文献引文另用书目专项。Handle citations separately. |
| `caps_mode` | `normal`, `all`, `small`。保留底层字符。Original text stays unchanged. |
| `text_shading` | 六位 RGB 或 `auto`。只支持普通字符纯色底纹，保留高亮、段落和单元格底纹。Simple solid run shading only. |
| `underline_color` | 六位 RGB 或 `auto`。需有已知可见线型。Preserves the existing visible underline pattern. |
| `table_padding_top_pt`, `table_padding_bottom_pt`, `table_padding_left_pt`, `table_padding_right_pt` | 表级默认值，以磅为单位。Direct table defaults, in points. |
| `cell_padding_top_pt`, `cell_padding_bottom_pt`, `cell_padding_left_pt`, `cell_padding_right_pt` | 仅点名物理格的直接覆盖。Explicit cell overrides, including zero. |
| `header_rows` | 从首行起连续重复，0 取消，至少留一行数据。Repeat a contiguous prefix and retain a data row. |
| `allow_break_across_pages` | `true` 允许拆行，`false` 禁止。Applies to all rows in this table. Inspect actual pagination. |

边距为 0 至 1584 磅，步长 0.05 磅。缺省边不写入。零是明确值。没有格级覆盖时，即使继承值相同也不会当成已有格级覆盖。规则补丁中的 `null` 移除规则，不能用它删除稿件属性。存在合并、嵌套、浮动、双向边距、复杂条件样式或不支持的单位时先复核。连续前缀和断行控制复用表格专项，不负责让超高行容纳到一页。

Margins use 0–1584 pt in 0.05 pt steps. Omitted edges stay untouched. An inherited value is distinct from a cell override. A `null` patch removes a rule only. Regular grids are required. Review merged, nested, floating or bidirectional tables, conditional margins, ambiguous units and mixed split settings. Row flags do not guarantee that a tall row fits.

只处理可可靠分割的普通文字。每个文字运行应有一个文本节点。复杂域、链接、引用标志、公式、制表符、书签、混合目标效果、缺失样式链及受保护文字会被保留或要求复核。普通检查中的 `strike` 等提示仍是线索，不能作为 `strike_mode` 已核验的证据。修改完成后按[双文件流程](pairs.md)验证外观。

Use simple runs with one text node each. Review fields, hyperlinks, citation markers, formulas, tabs, bookmarks, mixed target effects, unresolved styles and protected text. Discovery signals from a standard inspection do not count as measured selection parameters. Check the result using [paired proofs](pairs.md).
