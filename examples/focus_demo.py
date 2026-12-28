"""Produce two synthetic DOCX files and per-file maps. No Office or external files."""
from pathlib import Path
import argparse
import sys
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt,RGBColor

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from wordskill import storage
from wordskill.package import sha


def prop(pr,tag,**attrs):
    node=OxmlElement("w:"+tag)
    for key,value in attrs.items():
        node.set(qn("w:"+key),str(value))
    pr.append(node)
    return node


def margins(pr,tag,values):
    box=prop(pr,tag)
    for side,v in zip(("top","left","bottom","right"),values):
        if v is not None:
            prop(box,side,type="dxa",w=round(v*20))


def make(folder,template):
    stem="sample" if template else "draft"
    d=Document()
    d.styles["Normal"].font.name="Arial"
    d.styles["Normal"].font.size=Pt(12)
    d.styles["Normal"].paragraph_format.space_after=Pt(8)
    d.add_heading("1  Materials review",1)
    targets={}
    examples=[
        ("old","Previous label","original","strike",{}),
        ("void","Retired label","withdrawn","dstrike",{}),
        ("area","Floor area in m","2","vertAlign",dict(val="superscript")),
        ("water","Water sample   H","2","vertAlign",dict(val="subscript")),
        ("region","Region","north","caps",{}),
        ("unit","Team","design studio","smallCaps",{}),
        ("revision","Change","new material","shd",dict(val="clear",fill="FFE7AE")),
        ("link_style","Review","approval pending","u",dict(val="double",color="117565"))]
    for i,(name,prefix,label,tag,values) in enumerate(examples,2):
        p=d.add_paragraph()
        left=prefix+("" if name in ("area","water") else "    ")
        lead=p.add_run(left)
        lead.font.color.rgb=RGBColor.from_string("36516F")
        r=p.add_run(label)
        if template:
            prop(r._r.get_or_add_rPr(),tag,**values)
        elif tag=="u":
            prop(r._r.get_or_add_rPr(),tag,val="double")
        if name=="water":
            p.add_run("O")
        targets[name]=dict(paragraph=i,start=len(left),end=len(left)+len(label))
    d.add_heading("2  Sample register",1)
    table=d.add_table(rows=4,cols=3)
    headers=("Material","Batch","Review")
    for i,values in enumerate((headers,("Glass","A17","Approved"),("Wood","B48","Pending"),
                               ("Steel","C02","Approved"))):
        for cell,value in zip(table.rows[i].cells,values):
            p=cell.paragraphs[0]
            p.paragraph_format.space_after=Pt(0)
            r=p.add_run(value)
            if not i:
                r.bold=True
                r.font.color.rgb=RGBColor.from_string("117565")
    margins(table.cell(0,0)._tc.get_or_add_tcPr(),"tcMar",[None,0,None,None])
    if template:
        tp=table._tbl.tblPr
        look=tp.find(qn("w:tblLook"))
        if look is not None:
            tp.remove(look)
        margins(tp,"tblCellMar",[3,5,4,6])
        if look is not None:
            tp.append(look)
        margins(table.cell(2,2)._tc.get_or_add_tcPr(),"tcMar",[0,10,2,4.5])
        for i,row in enumerate(table.rows):
            tr=row._tr.get_or_add_trPr()
            prop(tr,"cantSplit")
            if not i:
                prop(tr,"tblHeader")
    targets.update(register=dict(table=1),exception=dict(table=1,row=3,cell=3))
    path=folder/(stem+".docx")
    d.save(path)
    storage.dump(folder/(stem+"-map.json"),dict(source_sha256=sha(path.read_bytes()),targets=targets))


def demo(dest):
    with storage.fresh_dir(dest) as out:
        make(out,True)
        make(out,False)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination",type=Path)
    demo(cli.parse_args().destination)
