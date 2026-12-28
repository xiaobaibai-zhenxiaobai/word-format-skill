"""Generate local examples for six additional controls. No external input."""
import argparse
import hashlib
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

TARGETS = {"label":{"paragraph":2,"start":7,"end":18},
           "observation":{"paragraph_format":4},
           "decision":{"section":2},
           "identifier":{"style_id":"LocalCode","confirm_paragraphs":[6]}}
PROPERTIES = ("text_border","before_auto","after_auto","suppress_line_numbers",
              "page_vertical_align","style_no_proof")


def _add(parent,kind,insert_before=None,**values):
    child=OxmlElement("w:"+kind)
    for key,val in values.items():
        child.set(qn("w:"+key),str(val))
    following=parent.find(qn("w:"+insert_before)) if insert_before else None
    if following is None:
        parent.append(child)
    else:
        following.addprevious(child)
    return child


def _document(mode):
    doc=Document()
    normal=doc.styles["Normal"]
    normal.font.name="Arial"
    normal.font.size=Pt(11)
    normal.font.color.rgb=RGBColor.from_string("203750")
    heading=doc.styles["Heading 1"]
    heading.font.name="Calibri"
    heading.font.color.rgb=RGBColor.from_string("087568")
    code=doc.styles.add_style("LocalCode",WD_STYLE_TYPE.CHARACTER)
    code.font.name="Arial"
    code.font.bold=True
    code.font.color.rgb=RGBColor.from_string("096959")
    enabled=mode=="sample"
    if mode!="draft":
        _add(code.element.get_or_add_rPr(),"noProof",val=int(enabled))
    doc.add_heading("1 Calibration log",1)
    p=doc.add_paragraph("Review ")
    for part in ("batch"," label"):
        run=p.add_run(part)
        if enabled:
            _add(run._r.get_or_add_rPr(),"bdr",val="single",color="127B62",sz=8,space=1)
        elif mode=="reset":
            _add(run._r.get_or_add_rPr(),"bdr",val="none")
    p.add_run(" before releasing the unit.")
    doc.add_paragraph("The sample reached room temperature after twenty minutes.")
    p=doc.add_paragraph("The reference reading stayed within the expected range.")
    pp=p._p.get_or_add_pPr()
    if mode!="draft":
        _add(pp,"suppressLineNumbers",val=int(enabled))
    _add(pp,"spacing",before=120,after=180,beforeAutospacing=int(enabled),
         afterAutospacing=int(enabled),line=300,lineRule="auto")
    doc.add_paragraph("The second reading matched the reference.")
    doc.add_paragraph("Batch identifier  ").add_run("CT-08-B4",style=code)
    doc.add_paragraph("Retain the signed record with the instrument.")
    doc.add_section(WD_SECTION.NEW_PAGE)
    doc.add_heading("2 Release decision",1)
    doc.add_paragraph("The unit passed both checks and is ready for dispatch.")
    _add(doc.sections[0]._sectPr,"lnNumType","cols",countBy=1,start=1,distance=320,restart="newPage")
    if mode!="draft":
        _add(doc.sections[1]._sectPr,"vAlign","docGrid",val="center" if enabled else "top")
    return doc


def demo(folder):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    for mode in ("sample","draft","reset"):
        source=folder/(mode+".docx")
        _document(mode).save(source)
        plan=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),targets=TARGETS)
        (folder/(mode+"-map.json")).write_text(json.dumps(plan,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    demo(cli.parse_args().folder)

