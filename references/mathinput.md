# 将单条公式导入为 Word 原生对象

准备一个可信 DOCX。让占位符单独占据正文顶层的一个普通段落，例如 `{{eq1}}`。该段不能包含书签、域、超链接、图片、批注或换行。允许占位符由几个相邻的文字片段组成。保留原段落属性，段落中的文字替换为一个可编辑的 `m:oMath`。插入与编号分开处理，需要章内编号时再按公式专项设置。

## 基础 MathML 离线模式

没有 Office 时可在 `math` 命令上加 `--math-engine portable`。支持 math、mrow、mi、mn、mo、mtext、mfrac、msqrt、mroot、msub、msup 和 msubsup，仅允许根元素的可选 display="block" 属性。无法识别的结构拒绝转换。请在目标编辑器核查数学含义、字形与布局。以下 Office 样式表要求适用于默认模式。

## 转换要求

- MathML 接受 .mml、.mathml、.xml，采用显示型 MathML，命名空间必须正确。不处理网页、内容型 MathML、混合注释、外部资源、脚本、实体声明或多条公式。文件上限 64 KiB，最多 2000 个元素，层级上限 64。
- 需要用户已合法安装的 Office `MML2OMML.XSL`。工具在 Windows 本机常见 Office 目录查找，也可用环境变量 `WORDSKILL_MML2OMML_XSL` 指向可信安装中的同名文件绝对路径。不要随项目发布第三方样式表，也不要使用来历不明的 XSL。转换时禁止导入其他样式表和读写文件、网络。
- .tex、.latex 是可选输入。需额外安装 `latex2mathml`，再由同一 Office 样式表转换。用 UTF-8 写单条数学表达式，例如 `\frac{1}{x^2}`，去掉外层美元符号、公式定界符、宏、导言区和文件引入，最多 4096 个字符。不会调用 TeX 引擎或运行输入中的命令。解析库只覆盖部分 LaTeX 语法，遇到不支持的构造请改用 MathML。缺少依赖会停止，不会将原始代码或图片插入文档冒充公式。

## 最小 MathML 示例

```xml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block">
  <mfrac>
    <mn>1</mn>
    <msup><mi>x</mi><mn>2</mn></msup>
  </mfrac>
</math>
```

保存为 `fraction.mml`。从项目根目录运行以下命令，将副本写入全新的输出目录。

```text
python scripts/main.py math source.docx --slot "{{eq1}}" --formula fraction.mml --out equation-result
```

如需在 Python 中集成，可调用以下接口。

```python
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from wordskill.package import read_package, write_package
from wordskill.mathinput import insert_math

parts, root, digest = read_package("source.docx")
records = insert_math(parts, root, "{{eq1}}", Path("fraction.mml"))
write_package("with-equation.docx", parts, root)
print(records)
```

在桌面 Word 中重开副本，选中公式确认可以编辑，对照原式核实符号、上下标层级、根号覆盖范围、积分限及矩阵行列。自动检查只验证部分结构，不能证明数学等价。长公式的分页、编号与视觉位置另行核对。
