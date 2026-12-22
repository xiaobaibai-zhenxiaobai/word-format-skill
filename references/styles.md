# 段落和文字格式

段落底纹、边框、制表位、单元格属性和中文只读规则见[属性清单与示例](coverage.md)。

一个角色可以只指定部分属性。例如，给章标题规则写入下列属性，就只检查字号、加粗和与下段同页。

~~~json
{
  "size_pt": 16,
  "bold": true,
  "keep_next": true
}
~~~

### 可用属性

| 属性 | 取值 |
| --- | --- |
| font_east_asia、font_latin、font_high_ansi | 东亚、ASCII 和独立的高位西文字体名。ASCII 与 hAnsi 相同时只提取 font_latin，写回时同步两个槽。已有独立字体时可显式给出两个槽 |
| size_pt、char_spacing_pt、scale_pct | 字号以 0.5 磅为步长，字间距以 0.05 磅为步长，缩放为 1 至 600 的整数百分比 |
| bold、italic | 布尔值。明确要求取消时填 false |
| underline、color | 下划线样式如 single、double、none。颜色为六位十六进制 RGB 或 auto |
| align | 对齐方式。常用 left、center、right、both、distribute |
| line_rule、line_pt、line_multiple | 固定值用 exact 和 line_pt，最小值用 atLeast 和 line_pt。倍数用 auto 和 line_multiple，1.5 表示 1.5 倍 |
| before_pt、after_pt、before_lines、after_lines | 段前段后分别选磅或行。以行为单位时最小步长 0.01 |
| first_line_pt、first_line_chars | 正值为首行缩进，负值为悬挂缩进。以字符为单位时最小步长 0.01 |
| left_pt、right_pt、left_chars、right_chars | 每一侧分别选磅或字符 |
| keep_next、keep_lines、widow_control、page_break_before | 布尔值。依次为与下段同页、段中不分页、孤行控制和段前分页 |

磅值段距和缩进以 1/20 磅存储，倍数行距以 1/240 行存储。同一属性同时给出不同单位、数值无法精确存储或属性拼写错误时，校验会阻止写入。单独指定 line_pt 时保留已有最小值模式，其余采用固定值。切换倍数和磅值时请把模式和值一同写入。

### 证据与修复

命令行显式使用 `--only` 时关闭西文字体的自动同步。例如 `--only font_latin` 保留原有 hAnsi。要同时指定两个槽，需在模板中分别给出规则并同时选中。仅选择 `line_pt` 或 `line_multiple` 时保留已有兼容模式及其继承关系，遇到模式未知或单位不兼容会保留原值并提示复核。若希望切换模式，请同时选择 `line_rule` 和对应数值。缩进与段前段后的互斥单位仍按下述规则处理。

解析 word/styles.xml 中的文档默认值、段落样式继承链与字符样式继承链，再读取 word/document.xml 中的直接格式。样式层中的粗体、斜体按切换属性处理，直接格式按显式值处理。段落标记的字符格式不替代正文。样式名可用 Styles.name 查看，标题等级优先看大纲级别。字体主题可以从主题的字体方案以及 settings.xml 的东亚语言获取。明确设置的主题颜色不能用缓存 RGB 代替。

从 scripts 导入的最小示例中，parts 为包内部名称到字节的映射，p 是 lxml 解析出的一个 w:p 元素。

~~~python
from wordskill.styles import Styles

st = Styles(parts)
print(st.sample(p))
print(st.explain(p))
print(st.check(p, {"bold": False}))
print(st.check(p, {"bold": False}, apply=True))
~~~

sample 仅保留段内普通文字一致的属性，explain 给出值和来源。实际文档中未指定的属性可能由运行环境决定。这里不会将缺失的值当作已满足指定规则。check 默认只读，启用 apply 后只写直接格式，并重新解析验收。结果的 actual 保存修改前的值。未指定的属性保持原样，但切换缩进或行距的单位时会同步处理与该项互斥的旧值。

普通文字以段落直属、含可见文字的文本运行为限。独立字符样式、域结果、超链接、上下标、绘图、公式与修订内容受到保护。正文与独立字符样式共存时仅验收普通文字。仅有字符样式时可以采样，若不匹配则提示复核。字段结构变化后请重新实例化 Styles。

### 继承与混合格式

- 遇到段落或直属字符样式的继承循环、样式定义缺失时，普通样式不从该段学习属性，也不向该段写入。先核对模板中的样式来源。此保护仅限普通样式处理，原生专项另有授权范围。
- 检查自动列表会继续穿过没有段落属性的中间样式。段落上的级别可以与继承的列表号共同使用，直接指定 numId 为 0 时取消继承的列表。显式大纲级别为正文时，不会仅凭 Heading 名称再次判为标题。文本线索和明确映射仍参与角色识别。
- 段内不同字体、字号、缩放、字间距、加粗、斜体、下划线或颜色均按属性分别保留。例子中两段文字粗细不同、字号相同，要求统一粗细和字号时，只调整字号，粗细列为待复核。不同主题色、主题字体与未设置的字体可区分，未解析的 hAnsi 主题槽不会随 ASCII 自动写入。
- 三线表字号及脚尾注普通文本也采用上述混合格式检查。表格结构、分节、公式编号等原生操作有单独的适用范围，详见[原生专项](native.md)。

### 验收范围

该模块检查 XML 中可确定的属性。文字最终外观仍会受字体替代、主题、复杂文字、网格、条件表格样式、列表编号、文档兼容选项和 Word 排版引擎影响。隐藏内容、嵌套对象与特殊字符的格式，以及混合脚本的实际选字，不在普通文字通过结论内。模板中的示例内容与书面要求不一致时，应按正式要求逐条修正规则。
