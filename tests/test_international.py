"""Synthetic release checks. No external templates, Word or network required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from docx import Document
from docx.oxml import OxmlElement
from lxml import html

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser, run
from wordskill import report, storage, native
from wordskill.native.field_utils import W, instr, raw
from wordskill.package import read_package, parse
from wordskill.roles import classify
from wordskill.styles import Styles


def example(path,heading="Chapter 1 Methods",table="Table",equation="Eq.",refs="References"):
    doc=Document()
    doc.add_heading(heading,1)
    doc.add_heading("1.1 Data",2)
    p=doc.add_paragraph(f"See {table} 1.9 and {equation} (1.9) [1].")
    p.add_run(" Keep this.").italic=True
    p=doc.add_paragraph()
    math=OxmlElement("m:oMath")
    r=OxmlElement("m:r")
    t=OxmlElement("m:t")
    t.text="x+y"
    r.append(t)
    math.append(r)
    p._p.append(math)
    p.add_run("(1.9)")
    doc.add_paragraph(f"{table} 1.9 Results")
    table=doc.add_table(3,2)
    for row,values in zip(table.rows,[("Site","Count"),("North","20"),("South","35")]):
        for cell,val in zip(row.cells,values):cell.text=val
    doc.add_paragraph(refs)
    doc.add_paragraph("[1] A. Author. A study. Journal (2025).")
    doc.save(path)
    return dict(numbering=dict(apply=True,mode="chapter",language="en"),
                captions=dict(apply=True,separator="."),
                equations=dict(apply=True,separator="."),
                tables=dict(apply=True,tables={"1":{"headers":1}}),
                sections=dict(apply=True,sections={"1":{"footer_page":True,"header":"{chapter}"}}),
                bibliography=dict(apply=True,style="numeric",native=True,paragraphs=[3]))


class International(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.src=self.base/"source.docx"

    def step(self,plan,num=1,source=None):
        out=self.base/str(num)
        cfg=self.base/(str(num)+".json")
        storage.dump(cfg,plan)
        source=source or self.src
        before=source.read_bytes()
        args=["apply",source,"--native",cfg,"--enable-native","--out",out]
        run(parser().parse_args(list(map(str,args))))
        self.assertEqual(before,source.read_bytes())
        return out

    def test_protect_quantity_and_manual_prefixes(self):
        for n,s in enumerate(("10 million users","25 kg samples","10 USD per item","1.2 million jobs",
                             "IV. Results","Appendix A Results","A. Summary","Chapter One Growth",
                             "Chapter 1 Methods","Kapitel II Test","Annex B Data","Part II Background")):
            with self.subTest(s=s):
                d=Document()
                d.add_heading(s,2 if s.startswith("1.2") else 1)
                d.save(self.src)
                out=self.step(dict(numbering=dict(apply=True,mode="decimal",include_unnumbered=True)),n)
                parts,root,_=read_package(out/"formatted.docx")
                self.assertEqual(raw(root),s)
                self.assertIsNone(root.find(".//"+W+"numPr"))

    def test_no_implicit_language_switch(self):
        for i,s in enumerate(("Kapitel 1 Einführung","Chapter IV Tests","第1章 标题","Chapter 1: Methods",
                              "Chapter 1.2 Data","Chapter One Summary","Chapter 1")):
            with self.subTest(s=s):
                d=Document()
                d.add_heading(s,1)
                d.save(self.src)
                out=self.step(dict(numbering=dict(mode="chapter",language="en",apply=True,include_unnumbered=True)),i)
                self.assertIsNone(read_package(out/"formatted.docx")[1].find(".//"+W+"numPr"))

    def test_explicit_language_and_repeat(self):
        for i,(language,label) in enumerate(zip(("en","de","fr","es","it"),("Chapter","Kapitel","Chapitre","Capítulo","Capitolo"))):
            d=Document()
            p=d.add_heading("",1)
            p.add_run(label+" 1 ")
            p.add_run("Résumé").italic=True
            d.add_heading("1.1 Data",2)
            d.save(self.src)
            plan=dict(numbering=dict(mode="chapter",language=language,apply=True))
            out=self.step(plan,f"first{i}")
            parts,root,_=read_package(out/"formatted.docx")
            self.assertEqual(raw(root),"RésuméData")
            self.assertIsNotNone(root.find(".//"+W+"i"))
            levels=list(parse(parts["word/numbering.xml"]).iter(W+"lvlText"))
            self.assertEqual([v.get(W+"val") for v in levels[-9:-7]],[label+" %1","%1.%2"])
            out2=self.step(plan,f"second{i}",out/"formatted.docx")
            self.assertEqual(parts,read_package(out2/"formatted.docx")[0])
            a=storage.load_json(out2/"report.json")
            self.assertEqual([r["status"] for r in a["checks"] if r["module"]=="numbering"],["通过"]*2)

    def test_chapter_colon_and_mismatch_audit(self):
        d=Document()
        d.add_heading("Chapter 1: Résumé",1)
        d.save(self.src)
        out=self.step(dict(numbering=dict(mode="chapter",language="en",suffix=":",apply=True)))
        parts,root,_=read_package(out/"formatted.docx")
        self.assertEqual(raw(root),"Résumé")
        self.assertIn(b"Chapter %1:",parts["word/numbering.xml"])
        rows=classify(root,Styles(parts))[0]
        r=native.run(parts,root,rows,dict(numbering=dict(mode="chapter",language="de")))
        self.assertEqual(r[0]["status"],"待复核")
        self.assertEqual(native.run(parts,root,rows,dict(numbering={}))[0]["status"],"通过")

    def test_closed_options(self):
        for option in (dict(mode="decimal",language="en"),dict(language="de"),
                       dict(mode="chapter",language="zz"),dict(mode="chapter",language=["en"]),
                       dict(mode="chapter",suffix="%2"),dict(mode="chapter",language="en",suffix=None)):
            with self.assertRaises(ValueError):
                native.validate(dict(numbering=option))
        for opt in (dict(style="apa"),dict(style="numeric",punctuation=True),dict(style="numeric",ascii=True)):
            with self.assertRaises(ValueError):
                native.validate(dict(bibliography=opt))

    def test_manual_chapter_keeps_number_and_binds_references(self):
        for idx,(label,table,eq) in enumerate([("Chapter","Table","Equation"),("Kapitel","Tabelle","Gl."),
                                               ("Chapitre","Tableau","Équation")]):
            example(self.src,label+" 1 Title",table,eq)
            out=self.step(dict(captions=dict(apply=True,separator="."),equations=dict(apply=True,separator=".")),idx)
            parts,root,_=read_package(out/"formatted.docx")
            self.assertTrue(raw(root).startswith(label+" 1 Title"))
            self.assertIn("REF ThTable",instr(root))
            self.assertIn("REF ThEq",instr(root))
            self.assertIn(f"See {table} 1.1 and {eq} (1.1)",raw(root))

    def test_six_modules(self):
        plan=example(self.src)
        out=self.step(plan)
        parts,root,_=read_package(out/"formatted.docx")
        self.assertIn("REF ThEq",instr(root))
        self.assertIn("REF ThTable",instr(root))
        self.assertIn("REF Bib_",instr(root))
        self.assertIn("Chapter %1",parts["word/numbering.xml"].decode())
        self.assertIn("Keep this.",raw(root))
        self.assertEqual(raw(next(p for p in root.iter(W+"p") if "SEQ ThEq" in instr(p))),"(1.1)")
        self.assertIsNotNone(root.find(".//"+W+"i"))
        self.assertIsNotNone(root.find(".//"+W+"tblHeader"))
        self.assertTrue(any(k.startswith("word/footer") and " PAGE " in instr(parse(v)) for k,v in parts.items()))
        self.assertIn("style",storage.load_json(out/"recheck-native.json")["bibliography"])

    def test_english_continuation_keeps_live_number(self):
        plan=example(self.src)
        plan["tables"]=dict(apply=True,mode="three_line",tables={"1":{"headers":1,"split_before":[3]}})
        out=self.step(plan)
        parts,root,_=read_package(out/"formatted.docx")
        self.assertEqual(len(root.findall(".//"+W+"tbl")),2)
        p=next(p for p in root.iter(W+"p") if "(continued)" in raw(p))
        self.assertEqual(raw(p),"Table 1.1 (continued)")
        self.assertIn("REF ThTable",instr(p))
        self.assertNotIn("续表",raw(root))
        rows=classify(root,Styles(parts))[0]
        a=native.run(parts,root,rows,dict(captions=dict(separator=".")))
        self.assertEqual(sum(x["code"]=="captions.sequence" for x in a),1)

    def test_numeric_bibliography_scope(self):
        for i,heading in enumerate(("References","Literaturverzeichnis","Bibliographie","Referencias","Bibliografia")):
            example(self.src,refs=heading)
            out=self.step(dict(bibliography=dict(apply=True,style="numeric")),i)
            checks=storage.load_json(out/"report.json")["checks"]
            self.assertTrue(any(x["code"]=="BIB.ORDER" for x in checks))
            self.assertFalse(any(x["code"] in ("BIB.FIELDS","BIB.STOP","BIB.LIST") for x in checks))

    def test_english_and_private_summary(self):
        key='X-private-123 <script>alert(7)</script>'
        row=report.record("styles","style.bold","段 2 · body","不符合",False,True,"与规则不符")
        change=report.record("numbering","numbering.sequence","原段 1","已修复",key,"Chapter 1")
        summary=report.write(self.base,{"任务":"apply","模板":key},[row],[change])
        self.assertEqual(summary["verdict"],"未通过")
        en=storage.load_json(self.base/"report.en.json")
        self.assertEqual(en["verdict"],"Failed")
        self.assertEqual(en["summary"],{"Mismatch":1})
        self.assertEqual(en["checks"][0]["location"],"Paragraph 2 · body")
        self.assertEqual(en["checks"][0]["actual"],False)
        self.assertEqual(en["changes"][0]["actual"],key)
        for name in ("report.html","report.en.html"):
            page=(self.base/name).read_text(encoding="utf8")
            self.assertNotIn("<script>alert",page)
            self.assertIn("X-private-123",page)
            self.assertFalse(html.fromstring(page).xpath("//script[@src]"))
        self.assertIn("Manual review", (self.base/"report.en.html").read_text(encoding="utf8"))
        safe=storage.load_json(self.base/"summary.json")
        self.assertNotIn("private",str(safe))
        self.assertEqual(safe["en"]["verdict"],en["verdict"])
        self.assertEqual(safe["zh"]["change_count"],1)

    def test_english_review_and_filter(self):
        for i,(state,verdict) in enumerate((("待复核","Review required"),("未实测","Insufficient evidence"),
                                          ("未适用","Insufficient evidence"),("通过","Passed in scope"))):
            out=self.base/str(i)
            out.mkdir()
            report.write(out,{},[report.record("review","review.bookmark","段落 2 / 内链 3",state,
                         "书签不存在","唯一且配对的书签","请在 Word 中检查跳转目标")])
            en=storage.load_json(out/"report.en.json")
            self.assertEqual(en["verdict"],verdict)
            self.assertIn("bookmark",en["checks"][0]["actual"].lower())
            self.assertNotRegex(str(en),r"[一-龥]")
            page=html.fromstring((out/"report.en.html").read_text(encoding="utf8"))
            self.assertEqual(page.get("lang"),"en")
            self.assertEqual(page.xpath("//button/@data-filter")[-1],page.xpath("//tbody/tr/@data-s")[0])

    def test_english_proof_warnings(self):
        rows=[report.record("visual-qa","VIS.title","第 1 页","待复核",
              "末行疑似标题或表题","核对是否与下段或表格同页"),
              report.record("compatibility","COMP.page","第 2 页","待复核",
              "纸张尺寸或方向不同。对应字符中心最大单轴偏移 2.50 pt","同源校样文字、方向、位置和可见内容一致")]
        report.write(self.base,{},rows)
        en=storage.load_json(self.base/"report.en.json")
        self.assertNotRegex(str(en),r"[一-龥]")
        self.assertIn("2.50 pt",en["checks"][1]["actual"])
        self.assertIn("caption",en["checks"][0]["actual"])
