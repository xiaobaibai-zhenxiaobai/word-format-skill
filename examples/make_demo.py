"""Create a fresh, synthetic template, unrelated manuscript and business form."""
import argparse
import json
from pathlib import Path

from docx import Document
from docx.shared import Pt, Mm
from docx.oxml.ns import qn


def style(doc, name, size, bold, face, latin="Times New Roman"):
    s = doc.styles[name]
    s.font.name = latin
    s.font.size = Pt(size)
    s.font.bold = bold
    fonts = s._element.get_or_add_rPr().rFonts
    for a in ("asciiTheme","hAnsiTheme","eastAsiaTheme"):
        fonts.attrib.pop(qn("w:"+a),None)
    fonts.set(qn("w:eastAsia"),face)
    fmt = s.paragraph_format
    fmt.line_spacing = Pt(22)
    fmt.space_after = Pt(0)
    fmt.first_line_indent = Pt(0 if bold else 2*size)


def demo(dest, language="zh"):
    if language not in ("zh","en"):
        raise ValueError("Expected zh or en")
    en = language == "en"
    dest = Path(dest)
    dest.mkdir(parents=True,exist_ok=False)
    for template in (True,False):
        d = Document()
        if en:
            style(d,"Heading 1",16 if template else 12,template,"Arial","Arial" if template else "Times New Roman")
            style(d,"Normal",12 if template else 10,False,"Arial","Times New Roman" if template else "Arial")
        else:
            style(d,"Heading 1",16 if template else 12,template,"黑体" if template else "仿宋")
            style(d,"Normal",12 if template else 10,False,"宋体" if template else "仿宋")
        d.sections[0].left_margin = Mm(30 if template else 20)
        if template:
            d.add_heading("Sample chapter" if en else "样例章节",1)
            d.add_paragraph("This paragraph provides a formatting sample." if en else "示例段落仅用于学习版式。")
            d.add_paragraph("A second sample helps identify shared settings." if en else "第二个样本用来交叉核对格式。")
        else:
            d.add_heading("Book exchange" if en else "旧书交换记录",1)
            d.add_paragraph("Readers collected books by subject using exchange cards." if en else "首批图书按学科上架，读者凭交换卡领取。")
            d.add_paragraph("The reading room received the remaining books." if en else "期末清点时将余书转交图书角。")
        d.save(dest/("template.docx" if template else "draft.docx"))
    d = Document()
    d.add_heading("{{project}} monthly report" if en else "{{项目}}月度简报",1)
    t = d.add_table(rows=2,cols=2)
    t.style = "Table Grid"
    t.cell(0,0).text = "Month" if en else "月份"
    t.cell(0,1).text = "Balance" if en else "结余"
    t.cell(1,0).text = "{{month}}" if en else "{{月份}}"
    p = t.cell(1,1).paragraphs[0]
    p.add_run("{{bal" if en else "{{结").bold = True
    p.add_run("ance}}" if en else "余}}")
    d.save(dest/"form.docx")
    d = Document()
    d.add_heading("Worked example" if en else "示例推导",1)
    d.add_paragraph("{{eq}}")
    d.save(dest/"math.docx")
    values = ({"project":"Reading room","month":"June","balance":"12 books"} if en
              else {"项目":"书角","月份":"六月","结余":"12 册"})
    (dest/"values.json").write_text(json.dumps(values,ensure_ascii=False),encoding="utf-8")


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("dest",type=Path)
    cli.add_argument("--language",choices=("zh","en"),default="zh")
    args=cli.parse_args()
    demo(args.dest,args.language)
