"""No office installation needed. Exercise real packages and adverse evidence."""
import json
from pathlib import Path
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch
from docx import Document
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser, run
from wordskill import toc,folio,libreoffice,proof,roles
from wordskill.package import W, read_package, xml
from wordskill.styles import Styles
from test_finish import contents
from test_proof import write_pdf


class Interop(TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base=Path(work.name)
        self.src=self.base/"doc.docx"

    def cli(self,action,name,*opts):
        return run(parser().parse_args([action,str(self.src),"--out",str(self.base/name),*opts]))

    def paper(self,full=True):
        d=Document()
        table=d.add_table(rows=1,cols=3)
        for c,t in zip(table.rows[0].cells,["姓名","学号","课程名称"]):
            c.text=t
        d.add_paragraph("评分表")
        for text in ["1  需求分析","1.1 方法说明","这一行是正文。","1.2 范围","2 实验过程" if full else "其他"]:
            d.add_paragraph(text)
        t=d.add_table(rows=1,cols=2)
        t.cell(0,0).text="学号"
        t.cell(0,1).text="姓名"
        d.add_paragraph("测量结果。")
        d.save(self.src)

    def mapped(self,name):
        info=json.loads((self.base/name/"inspection.json").read_text(encoding="utf8"))
        return [e["role"] for e in info["paragraphs"]]

    def test_data_table_and_reviewed_map(self):
        self.paper()
        self.cli("inspect","first")
        self.assertIn("body",self.mapped("first"))
        f=self.base/"first/suggested-map.json"
        self.cli("inspect","next","--map",str(f))
        self.assertEqual(self.mapped("next"),["skip","h1","h2","body","h2","h1","body"])
        d=Document(self.src)
        d.add_paragraph("New")
        d.save(self.src)
        with self.assertRaises(ValueError):
            self.cli("inspect","old","--map",str(f))

    def test_weak_numeric_sample_does_not_unlock(self):
        self.paper(False)
        self.cli("inspect","safe")
        self.assertEqual(set(self.mapped("safe")),{"skip"})
        self.assertFalse((self.base/"safe/suggested-map.json").exists())

    def test_form_without_samples(self):
        self.paper(False)
        v=run(parser().parse_args(["learn",str(self.src),"--library",str(self.base/"library"),
                                    "--name","course","--version","v1"]))
        self.assertFalse(v["roles"])
        self.cli("audit","check","--profile",v["profile"])
        rows=json.loads((self.base/"check/report.json").read_text(encoding="utf8"))["checks"]
        self.assertIn("scope.no_samples",{r["code"] for r in rows if r["status"]=="未实测"})

    def nested(self):
        d=Document()
        contents(d)
        d.save(self.src)
        self.cli("finish","made","--align-toc","--native-toc")
        parts,root,_=read_package(self.base/"made/formatted.docx")
        body=root.find(W+"body")
        group=ET.Element(W+"sdt")
        content=ET.SubElement(group,W+"sdtContent")
        paras=body.findall(W+"p")[1:5]
        for p in paras:
            content.append(p)
        body.insert(1,group)
        # Unrelated text in this control must stay outside the TOC result.
        extra=ET.SubElement(content,W+"p")
        ET.SubElement(ET.SubElement(extra,W+"r"),W+"t").text="Unrelated"
        return parts,root,group

    def test_control_entries_do_not_change_paragraph_ids(self):
        pkg,root,_=self.nested()
        rows=roles.classify(root,Styles(pkg))[0]
        before=xml(root)
        self.assertEqual(len(rows),5)
        self.assertEqual(len(toc.entry_paragraphs(root,rows)),4)
        checks,_=toc.analyze(root,rows,Styles(pkg))
        self.assertIn(("TOC.entries","通过",4),[(x["code"],x["status"],x["actual"]) for x in checks])
        self.assertEqual(before,xml(root))

    def test_read_only_nested_tabs(self):
        pkg,root,_=self.nested()
        with self.assertRaises(ValueError):
            toc.analyze(root,roles.classify(root,Styles(pkg))[0],Styles(pkg),align=True)

    def test_locked_nested_cache(self):
        pkg,root,group=self.nested()
        rows=roles.classify(root,Styles(pkg))[0]
        entries=toc.entry_paragraphs(root,rows)
        ET.SubElement(ET.SubElement(group,W+"sdtPr"),W+"lock")
        before=xml(root)
        labels=[toc._entry_text(p).split("\t")[0]+"\t7" for p in entries]
        with self.assertRaises(ValueError):
            toc.refreshed_labels(root,rows,labels,replace=True)
        self.assertEqual(xml(root),before)

    def test_incomplete_nested_field(self):
        pkg,root,group=self.nested()
        last=list(group.iter(W+"fldChar"))[-1]
        last.getparent().remove(last)
        checks,_=toc.analyze(root,roles.classify(root,Styles(pkg))[0],Styles(pkg))
        self.assertTrue(any(r["code"]=="TOC.structure" and r["status"]=="不符合" for r in checks))

    def test_explicit_trust_and_no_fallback(self):
        self.paper()
        for args in (["--renderer","libreoffice"],["--renderer","libreoffice","--render"],
                     ["--uno-python","python"],["--insert-toc-after","2","--native-toc"]):
            with self.assertRaises(ValueError):
                self.cli("finish","rejected",*args)
        self.assertFalse((self.base/"rejected").exists())

    def test_missing_writer(self):
        with patch.object(sys,"platform","linux"),patch("shutil.which",return_value=None):
            with self.assertRaisesRegex(ValueError,"Writer"):
                libreoffice._runtime(None)

    def test_completed_writer_worker_exports_nonempty_copy(self):
        from test_proof import sample
        self.paper()
        def finished(work,office,python):
            write_pdf(work/"rendered.pdf",[sample("Writer proof")])
            (work/"result.json").write_text(json.dumps(dict(pages=1,index_count=0,tables=[])),encoding="utf8")
        evidence={}
        with patch.object(libreoffice,"_runtime",return_value=("writer","python")), \
             patch.object(libreoffice,"_worker",side_effect=finished):
            pdf=self.base/"rendered.pdf"
            libreoffice.render(self.src,pdf,delivery=evidence)
            self.assertEqual(evidence["pages"],1)
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))

    def test_failed_writer_no_partial_output(self):
        self.paper()
        with patch.object(libreoffice,"_runtime",return_value=("writer","python")), \
             patch.object(libreoffice,"_worker",side_effect=ValueError("unavailable")):
            with self.assertRaisesRegex(ValueError,"unavailable"):
                self.cli("finish","broken","--renderer","libreoffice","--trusted","--render")
        self.assertFalse((self.base/"broken").exists())

    def test_unbound_pdf_is_not_proof(self):
        head="BT /F 12 Tf 60 590 Td (Contents) Tj ET "
        body="".join(f"BT /F 11 Tf 60 {560-i*24} Td (Topic {i}..................1) Tj ET " for i in range(16))
        src=write_pdf(self.base/"proof.pdf",[head+body])
        rows=proof.scan_pdf(src)
        self.assertTrue(any(r["code"]=="TOC.pages" and r["status"]=="未实测" for r in rows))

    def check(self,lines=("First\t1","Second\t1"),numbers=(1,),physical=False,
              shown=("First....1","Second....1"),body=("First","Second")):
        state=dict(targets={"First","Second"},toc_lines=lines,physical_numbering=physical)
        c=folio.Contents(state)
        c.add(1,dict(raw_lines=["Contents",*shown]))
        c.add(2,dict(contents=dict(body=body,labels=numbers)))
        return c.findings()[0],state["verification"]

    def test_printed_not_physical_and_shared_page(self):
        item,rows=self.check()
        self.assertEqual(item["status"],"通过")
        self.assertTrue(all(r["basis"]=="printed" and r["physical_page"]==2 for r in rows))

    def test_aligned_but_stale(self):
        item,rows=self.check(numbers=[2])
        self.assertEqual(item["status"],"不符合")
        self.assertEqual(item["actual"]["mismatch"],2)

    def test_wrong_export_label(self):
        item,rows=self.check(shown=["First...1","Second...7"])
        self.assertEqual(rows[1]["status"],"mismatch")
        self.assertEqual(rows[0]["status"],"verified")

    def test_ambiguous_or_missing_title_and_footer(self):
        for kw in (dict(numbers=[]),dict(body=["First","Second","First"]),
                   dict(body=["First"]),dict(shown=["First....1"]),dict(numbers=[1,2]),
                   dict(shown=["Second....1","First....1"])):
            self.assertEqual(self.check(**kw)[0]["status"],"未实测")

    def test_fallback_is_explicit(self):
        self.assertEqual(self.check(numbers=[],physical=True)[0]["status"],"不符合")
        d=Document()
        d.add_heading("First",1)
        d.save(self.src)
        pkg,root,_=read_package(self.src)
        fmt=ET.SubElement(root.find(".//"+W+"sectPr"),W+"pgNumType",{W+"fmt":"decimal"})
        s={"toc_lines":["First\t1"]}
        for start,expected in ((None,True),("1",True),("4",False)):
            if start:fmt.set(W+"start",start)
            folio.bind(s,pkg,root,roles.classify(root,Styles(pkg))[0])
            self.assertEqual(s["physical_numbering"],expected)
        self.assertEqual(s["targets"],{"First"})

    def test_appendix_scope_after_bibliography(self):
        d=Document()
        for t in ["参考文献","[1] Example","附录 A  数据","Table contents","附录 B  源码","Sample output"]:
            d.add_paragraph(t)
        d.save(self.src)
        self.cli("inspect","sections")
        self.assertEqual(self.mapped("sections"),["back","ref","back","skip","back","skip"])
        template=Document()
        template.add_paragraph("参考文献")
        template.add_paragraph("[1] Reference").runs[0].bold=True
        path=self.base/"styles.docx"
        template.save(path)
        v=run(parser().parse_args(["learn",str(path),"--library",str(self.base/"lib"),
                                    "--name","refs","--version","v1"]))
        self.cli("apply","edited","--profile",v["profile"],"--roles","ref","--only","bold")
        result=Document(self.base/"edited/formatted.docx")
        self.assertTrue(result.paragraphs[1].runs[0].bold)
        for i in [2,3,4,5]:
            self.assertEqual(result.paragraphs[i]._p.xml,d.paragraphs[i]._p.xml)

    def test_report_has_no_heading_text(self):
        item,rows=self.check()
        self.assertNotIn("First",str((item,rows)))
