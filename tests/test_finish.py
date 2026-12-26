"""Portable delivery regressions. All inputs are synthetic; no Office required."""
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from contextlib import redirect_stdout
from unittest.mock import patch

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt
from PIL import Image
from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser, run, main
from wordskill.package import W, read_package, xml
from wordskill import delivery, proof, toc
from wordskill.styles import Styles
from wordskill.roles import classify


def parts(file):
    with ZipFile(file) as z:
        return {k:z.read(k) for k in z.namelist()}


def picture(document, *, mixed=False, mode=WD_LINE_SPACING.EXACTLY):
    data=io.BytesIO()
    Image.new("RGB",(300,120),"navy").save(data,"PNG")
    base=document.styles.add_style("Gallery base",WD_STYLE_TYPE.PARAGRAPH)
    base.paragraph_format.line_spacing=Pt(19)
    base.paragraph_format.line_spacing_rule=mode
    child=document.styles.add_style("Gallery photo",WD_STYLE_TYPE.PARAGRAPH)
    child.base_style=base
    p=document.add_paragraph("Keep me" if mixed else "",style=child)
    p.add_run().add_picture(data,width=Pt(250))
    document.add_paragraph("Figure 1 Sample")
    document.add_paragraph("Source: Example")
    return p


def contents(document):
    titles=["Chapter 1 Sample","1.1 Method","1.1.1 Details","附录一 示例"]
    document.add_paragraph("目录")
    entries=[]
    for k,t in enumerate(titles):
        p=document.add_paragraph()
        pf=p.paragraph_format
        pf.left_indent=Pt(15*k)
        pf.tab_stops.add_tab_stop(Pt(390-15*k),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
        p.add_run(t+"\t"+str(k+1))
        entries.append(p)
    for k,t in zip([1,2,3,2],titles):
        document.add_heading(t,k)
    return entries


class DeliveryChecks(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.src=self.base/"source.docx"
        self.d=Document()

    def call(self, name, *options, source=None):
        return run(parser().parse_args(["finish",str(source or self.src),"--out",str(self.base/name),*options]))

    def report(self,name):
        return json.loads((self.base/name/"report.json").read_text(encoding="utf8"))

    def test_three_pass_combination(self):
        contents(self.d)
        picture(self.d)
        t=self.d.add_table(rows=3,cols=2)
        t.cell(2,1).text="unchanged"
        self.d.add_paragraph("资料来源：样本")
        self.d.save(self.src)
        original=self.src.read_bytes()
        self.call("before")
        data=self.report("before")
        self.assertEqual(data["verdict"],"未通过")
        self.assertFalse((self.base/"before/formatted.docx").exists())
        self.assertTrue(any(r["code"]=="review.inline" and r["status"]=="不符合" for r in data["checks"]))
        self.assertTrue(any(r["code"]=="TOC.alignment" and r["status"]=="不符合" for r in data["checks"]))
        previous=self.src
        for index in range(3):
            name=f"run{index}"
            old=previous.read_bytes()
            result=self.call(name,"--native-toc","--align-toc","--bind-sources","--fix-images",
                             "--keep-tables","1","--require-toc",source=previous)
            self.assertEqual(previous.read_bytes(),old)
            previous=self.base/name/"formatted.docx"
            self.assertEqual(result["change_count"]>0,index==0)
            self.assertEqual(result["verdict"],"证据不足")
            if index==0:
                stable=parts(previous)
                initial=parts(self.src)
                self.assertEqual({k for k in initial if initial[k]!=stable[k]},
                                 {"word/document.xml","word/styles.xml"})
                sheet=ET.fromstring(stable["word/styles.xml"])
                self.assertTrue({"TOC1","TOC2","TOC3"}<={s.get(W+"styleId") for s in sheet.findall(W+"style")})
            self.assertEqual(stable,parts(previous))
        self.assertEqual(self.src.read_bytes(),original)
        pkg,root,_=read_package(previous)
        st=Styles(pkg)
        rows=classify(root,st)[0]
        self.assertEqual(toc._field_count(root),1)
        ps=[p for _,p,r,_ in rows if r=="toc"]
        self.assertEqual(len(ps),4)
        self.assertEqual({toc._right(p,st) for p in ps},{7800})
        self.assertEqual([p.find(W+"pPr/"+W+"ind").get(W+"left") for p in ps],["0","300","600","900"])
        self.assertEqual(len(list(root.iter(W+"keepNext"))),8)
        self.assertEqual(len(list(root.iter(W+"drawing"))),1)
        self.assertEqual(Document(previous).tables[0].cell(2,1).text,"unchanged")

    def test_only_image_and_preserve_table(self):
        contents(self.d)
        picture(self.d)
        self.d.save(self.src)
        self.call("copy","--fix-images")
        report=self.report("copy")
        self.assertEqual([v["code"] for v in report["changes"]],["IMG.line"])
        new=parts(self.base/"copy/formatted.docx")
        self.assertEqual(new["word/styles.xml"],parts(self.src)["word/styles.xml"])
        self.assertTrue(any(x["code"]=="TOC.alignment" and x["status"]=="不符合" for x in report["checks"]))

    def test_minimum_height_and_mixed_content(self):
        for k,(mode,mixed,status) in enumerate(((WD_LINE_SPACING.AT_LEAST,False,"通过"),
                                                (WD_LINE_SPACING.EXACTLY,True,"不符合"))):
            d=Document()
            d.add_heading("Chapter 1 Test",1)
            picture(d,mixed=mixed,mode=mode)
            d.save(self.src)
            name=f"out{k}"
            self.call(name,"--fix-images")
            self.assertEqual(self.src.read_bytes(),(self.base/name/"formatted.docx").read_bytes())
            self.assertEqual(next(x["status"] for x in self.report(name)["checks"] if x["code"]=="review.inline"),status)

    def test_mismatched_title_and_complex_entry_stop(self):
        ps=contents(self.d)
        ps[0].runs[0].text="Different\t1"
        self.d.save(self.src)
        with self.assertRaises(ValueError):
            self.call("bad","--native-toc","--align-toc")
        self.assertFalse((self.base/"bad").exists())
        ps[0].runs[0].text="Chapter 1 Sample\t1"
        ET.SubElement(ps[0]._p,W+"bookmarkStart",{W+"name":"Keep",W+"id":"1"})
        self.d.save(self.src)
        with self.assertRaises(ValueError):
            self.call("bookmarked","--native-toc","--align-toc")

    def test_no_fill_on_ambiguous_geometry(self):
        contents(self.d)
        self.d.save(self.src)
        with self.assertRaises(ValueError):
            self.call("wide","--align-toc","--toc-right-cm","40")
        with self.assertRaises(ValueError):
            self.call("missing","--native-toc")
        with self.assertRaises(ValueError):
            self.call("trust","--render")

    def test_word_refresh_sync_or_abort(self):
        contents(self.d)
        self.d.save(self.src)
        self.call("out","--align-toc","--native-toc")
        pkg,root,_=read_package(self.base/"out/formatted.docx")
        rows=classify(root,Styles(pkg))[0]
        lines=[toc._entry_text(p) for _,p,r,_ in rows if r=="toc"]
        lines[-1]=lines[-1][:-1]+"14"
        self.assertEqual(toc.refreshed_labels(root,rows,lines)[0][0]["status"],"不符合")
        self.assertTrue(toc.refreshed_labels(root,rows,lines,replace=True)[1])
        self.assertEqual(toc.refreshed_labels(root,rows,lines)[0][0]["status"],"通过")
        before=xml(root)
        with self.assertRaises(ValueError):
            toc.refreshed_labels(root,rows,lines[:-1],replace=True)
        self.assertEqual(xml(root),before)

    def test_guard_complex_and_invalid_table(self):
        table=self.d.add_table(rows=3,cols=2)
        table.cell(0,0).merge(table.cell(0,1))
        self.d.add_paragraph("Data source: test")
        self.d.save(self.src)
        self.call("copy","--bind-sources")
        self.assertEqual(self.src.read_bytes(),(self.base/"copy/formatted.docx").read_bytes())
        for spec in ("1","2","0","1,"):
            with self.assertRaises(ValueError):
                self.call("stop","--keep-tables",spec)

    def test_source_actual_pages_and_missing_evidence(self):
        self.d.add_table(rows=2,cols=2)
        self.d.add_paragraph("资料来源：自制")
        root=self.d._element
        self.assertEqual(delivery.source_checks(root)[0]["status"],"未实测")
        self.assertEqual(delivery.source_checks(root,{1:(3,4)})[0]["status"],"不符合")
        self.assertEqual(delivery.source_checks(root,{1:(4,4)})[0]["status"],"通过")

    def test_unverified_delivery_is_not_a_strict_pass(self):
        self.d.add_paragraph("Text")
        self.d.save(self.src)
        for options,expected in [([],2),(["--batch"],3)]:
            with redirect_stdout(io.StringIO()):
                result=main(options+["finish",str(self.src),"--strict","--out",str(self.base/str(expected))])
            self.assertEqual(result,expected)
        self.call("required","--require-toc")
        self.assertEqual(self.report("required")["verdict"],"未通过")

    def test_dotted_leaders_but_not_body_decimals(self):
        def item(x):return (100,[(i,c,90) for i,c in enumerate("A......")]+[(x,"1",90)])
        self.assertIsNone(proof._toc_columns([item(390),item(390),item(389)],500))
        self.assertIsNone(proof._toc_columns([item(380),item(400)],500))
        self.assertEqual(proof._toc_columns([item(380),item(400),item(420)],500)["spread_pt"],40)

    def test_pdf_image_clip_vs_normal(self):
        from test_proof import write_pdf
        # An inline, ASCII-hex encoded image, with and without a narrow clipping path.
        image="120 0 0 90 100 200 cm BI /W 1 /H 1 /BPC 8 /CS /RGB /F /AHx ID 000000> EI"
        f=write_pdf(self.base/"clip.pdf",["q 100 200 120 12 re W n "+image+" Q","q "+image+" Q"])
        flags=[r["page"] for r in proof.scan_pdf(f) if r["code"]=="VIS.image_clip"]
        self.assertEqual(flags,[1])

    def test_insert_after_verified_title_only(self):
        self.d.add_paragraph("Contents")
        self.d.add_page_break()
        self.d.add_heading("Chapter 1 Birds",1)
        self.d.add_heading("1.1 Garden",2)
        self.d.save(self.src)
        options=("--native-toc","--insert-toc-after","1")
        with self.assertRaises(ValueError):
            self.call("no-word",*options)
        def render(src,pdf,*,delivery):
            Path(pdf).write_bytes(b"fixture")
            delivery.update(toc_lines=["Chapter 1 Birds\t2","1.1 Garden\t2"],tables=[],positions=[])
            return []
        with patch.object(proof,"render_word",render),patch.object(proof,"scan_pdf",return_value=[]):
            self.call("seed",*options,"--render","--trusted")
            with self.assertRaises(ValueError):
                self.call("bad","--native-toc","--insert-toc-after","2","--render","--trusted")
        out=self.base/"seed/formatted.docx"
        self.assertEqual(toc._field_count(read_package(out)[1]),1)
        self.assertEqual(Document(out).paragraphs[1].text,"Chapter 1 Birds\t2")
        self.assertEqual(Document(out).paragraphs[2].text,"1.1 Garden\t2")
        self.call("again","--native-toc",source=out)
        self.assertEqual(out.read_bytes(),(self.base/"again/formatted.docx").read_bytes())

    def test_refuse_unstable_proof_and_never_publish_partial_job(self):
        contents(self.d)
        self.d.save(self.src)
        def render(src,pdf,*,delivery):
            return [{"code":"WORD.reopen","status":"待复核"}]
        with patch.object(proof,"render_word",render),self.assertRaises(ValueError):
            self.call("unstable","--native-toc","--align-toc","--render","--trusted")
        self.assertFalse((self.base/"unstable").exists())

    def test_real_pdf_leaders_and_orphan_source(self):
        from test_proof import write_pdf
        def line(y,x):
            return (f"BT /F 11 Tf 60 {y} Td (Section...................) Tj ET "
                    f"BT /F 11 Tf {x} {y} Td (2) Tj ET ")
        bad="".join(line(575-i*30,420-i*15) for i in range(4))
        good="".join(line(575-i*30,420) for i in range(4))
        note="BT /F 10 Tf 60 610 Td (Source: Example) Tj ET "
        f=write_pdf(self.base/"pages.pdf",[bad,good,note])
        flags=[(r["code"],r["page"]) for r in proof.scan_pdf(f)]
        self.assertIn(("VIS.toc_alignment",1),flags)
        self.assertNotIn(("VIS.toc_alignment",2),flags)
        self.assertIn(("VIS.source_break",3),flags)

    def test_static_toc_not_sorted_by_styles_or_words(self):
        contents(self.d)
        self.d.save(self.src)
        pkg,root,_=read_package(self.src)
        rows=classify(root,Styles(pkg))[0]
        self.assertEqual([r for i,p,r,_ in rows if i in (2,3,4,5)],["toc"]*4)
        self.assertEqual(rows[-1][2],"back")
        self.call("before","--require-toc")
        self.assertTrue(any(r["code"]=="TOC.required" for r in self.report("before")["checks"]))

    def test_table_does_not_lose_other_cells_or_text(self):
        t=self.d.add_table(rows=4,cols=2)
        for j,row in enumerate(t.rows):
            for k,c in enumerate(row.cells):
                c.text=f"Cell {j} {k}"
        self.d.add_paragraph("Source: Synthetic")
        self.d.save(self.src)
        self.call("out","--bind-sources","--keep-tables","1")
        out=self.base/"out/formatted.docx"
        self.assertEqual([c.text for row in Document(out).tables[0].rows for c in row.cells],
                         [c.text for row in t.rows for c in row.cells])
        self.assertEqual(self.call("again","--bind-sources","--keep-tables","1",source=out)["change_count"],0)

    def test_broken_toc_fields_never_count(self):
        contents(self.d)
        self.d.save(self.src)
        self.call("good","--native-toc","--align-toc")
        for kind in ("begin","separate","end"):
            doc=Document(self.base/"good/formatted.docx")
            node=next(e for e in doc._element.iter(W+"fldChar") if e.get(W+"fldCharType")==kind)
            node.getparent().remove(node)
            self.assertEqual(toc._field_count(doc._element),0)
            damaged=self.base/(kind+".docx")
            doc.save(damaged)
            self.call(kind,"--require-toc",source=damaged)
            issues={r["code"] for r in self.report(kind)["checks"] if r["status"]=="不符合"}
            self.assertTrue({"TOC.required","TOC.structure"}<=issues)
            with self.assertRaises(ValueError):
                self.call("blocked","--native-toc",source=damaged)

    def test_nested_pageref_and_split_instruction(self):
        p=self.d.add_paragraph()._p
        def fld(kind):
            p.append(toc._run("fldChar",fldCharType=kind))
        def code(value):
            r=toc._run("instrText")
            r[0].text=value
            p.append(r)
        fld("begin")
        code(" TO")
        code("C \\u ")
        fld("separate")
        fld("begin")
        code(" PAGEREF Target ")
        fld("separate")
        fld("end")
        self.assertEqual(toc._field_count(self.d._element),0)
        fld("end")
        self.assertEqual(toc._field_count(self.d._element),1)
