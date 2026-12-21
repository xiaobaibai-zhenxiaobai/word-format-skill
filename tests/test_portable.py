"""Cross-platform regressions using only synthetic inputs. Never launch Word."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from docx.shared import Pt
from docx.oxml import OxmlElement

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"tests")]
from main import parser,run
from wordskill import proof,storage
from wordskill.package import read_package, W, M, sha
from test_proof import write_pdf


class Portable(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        self.src=self.d/"doc.docx"
        self.out=self.d/"new"

    def call(self,cmd,*args):
        return run(parser().parse_args([cmd,str(self.src),*map(str,args)]))

    def config(self,obj):
        path=self.d/"config.json"
        path.write_text(json.dumps(obj),encoding="utf-8")
        return path

    def inspect(self,*args):
        self.call("inspect","--out",self.d/"index",*args)
        return storage.load_json(self.d/"index"/"inspection.json")

    def learn(self,*args):
        self.call("learn","--library",self.d,"--name","test","--version","v1",*args)
        return self.d/"test"/"v1"

    def mixed(self):
        doc=Document()
        for size in (12,12,10):
            doc.add_paragraph("Body").runs[0].font.size=Pt(size)
        doc.add_paragraph("图3-1 示例图").runs[0].font.size=Pt(8)
        doc.add_table(1,1).cell(0,0).paragraphs[0].add_run("Cell").font.size=Pt(7)
        doc.save(self.src)

    def test_default_conflict_has_evidence_and_never_votes(self):
        self.mixed()
        p,e,_=storage.load_bundle(self.learn())
        self.assertNotIn("size_pt",p["roles"].get("body",{}))
        self.assertEqual(e["body"]["conflict_examples"]["size_pt"],
                         [dict(value=12,ids=[1,2]),dict(value=10,ids=[3])])
        with self.assertRaisesRegex(ValueError,"body.size_pt"):
            self.call("apply","--profile",self.d/"test/v1","--only","size_pt","--roles","body","--out",self.out)
        self.assertFalse(self.out.exists())

    def test_learn_from_selected_samples_retains_other_roles(self):
        self.mixed()
        info=self.inspect()
        cfg=storage.load_json(self.d/"index/samples.json")
        cfg["roles"]={"body":[1,2]}
        p=self.learn("--samples",self.config(cfg))
        profile,ev,_=storage.load_bundle(p)
        self.assertEqual(profile["roles"]["body"]["size_pt"],12)
        self.assertEqual(profile["roles"]["figure"]["size_pt"],8)
        self.assertEqual(ev["body"]["selected_ids"],[1,2])
        result=self.call("apply","--profile",p,"--roles","body","--only","size_pt","--out",self.out)
        self.assertEqual(result["change_count"],1)
        self.assertEqual(info["source_sha256"],sha(self.src.read_bytes()))
        self.assertEqual(Document(self.out/"formatted.docx").tables[0].cell(0,0).paragraphs[0].runs[0].font.size.pt,7)

    def test_sample_selection_rejects_changed_source_locked_or_wrong_role(self):
        self.mixed()
        digest=self.inspect()["source_sha256"]
        for s,ids in [("bad",[1]),(digest,[True]),(digest,[1,1]),(digest,[4]),(digest,[5]),(digest,[])]:
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.learn("--samples",self.config(dict(source_sha256=s,roles={"body":ids})))

    def table_plan(self):
        doc=Document()
        doc.add_paragraph("Private text")
        doc.add_table(2,1).cell(0,0).text="Target"
        doc.save(self.src)
        info=self.inspect("--preview")
        self.assertEqual(info["tables"][0]["preview"],"Target")
        plan=storage.load_json(self.d/"index/native-plan.json")
        plan["modules"]={"tables":{"apply":True,"mode":"flags","tables":{"1":{"headers":1}}}}
        return plan

    def test_stale_plan_blocks_cover_table_writes(self):
        plan=self.table_plan()
        doc=Document(self.src)
        cover=doc.add_table(1,1)
        cover.cell(0,0).text="Cover"
        doc.tables[0]._tbl.addprevious(cover._tbl)
        doc.save(self.src)
        digest=sha(self.src.read_bytes())
        for cfg in (plan,plan["modules"]):
            with self.assertRaises(ValueError):
                self.call("apply","--native",self.config(cfg),"--enable-native","--require-bound-plan","--out",self.out)
        self.assertEqual(digest,sha(self.src.read_bytes()))
        self.assertFalse(self.out.exists())

    def test_plan_hash_survives_recheck(self):
        plan=self.table_plan()
        self.call("apply","--native",self.config(plan),"--enable-native","--require-bound-plan","--out",self.out)
        self.src=self.out/"formatted.docx"
        path=self.out/"recheck-native.json"
        check=storage.load_json(path)
        self.assertEqual(check["source_sha256"],sha(self.src.read_bytes()))
        self.assertFalse(check["modules"]["tables"]["apply"])
        self.call("audit","--native",path,"--require-bound-plan","--out",self.d/"again")

    def captions(self,heading,mapped=False,duplicate=False):
        doc=Document()
        doc.add_paragraph(heading)
        doc.add_paragraph("参见表1-1。")
        doc.add_paragraph("表1-1 数据")
        doc.add_table(1,1)
        if duplicate:
            doc.add_paragraph("第1章 方法")
            doc.add_paragraph("表1-1 另一张表")
            doc.add_table(1,1)
        doc.save(self.src)
        self.inspect()
        plan=storage.load_json(self.d/"index/native-plan.json")
        plan["modules"]={"captions":{"apply":True}}
        mapping=self.d/"map.json"
        storage.dump(mapping,dict(source_sha256=plan["source_sha256"],paragraphs={"1":"h1"} if mapped else {}))
        self.call("apply","--native",self.config(plan),"--map",mapping,"--enable-native","--out",self.out)
        return [i.text for i in read_package(self.out/"formatted.docx")[1].iter(W+"instrText")]

    def test_unconfirmed_caption_has_specific_guidance(self):
        self.assertFalse(self.captions("一、方法"))
        rows=storage.load_json(self.out/"report.json")["checks"]
        self.assertTrue(any(r["code"]=="captions.ref" and "已匹配" in r["detail"] and r["status"]=="待复核" for r in rows))

    def test_confirmed_chinese_heading_allows_native_conversion(self):
        fields=self.captions("一、方法",mapped=True)
        self.assertTrue(any("SEQ ThTableC1" in s for s in fields))
        self.assertTrue(any("REF ThTable" in s for s in fields))

    def test_unconfirmed_duplicate_never_redirects_automatically(self):
        fields=self.captions("一、方法",duplicate=True)
        self.assertFalse(any("REF ThTable" in s for s in fields))

    def test_header_footer_slots_are_opt_in_and_values_private(self):
        doc=Document()
        p=doc.sections[0].header.paragraphs[0]
        p.add_run("{{co")
        p.add_run("urse}}")
        doc.sections[0].footer.add_table(1,1,Pt(240)).cell(0,0).text="{{year}}"
        doc.add_paragraph("{{course}}")
        doc.save(self.src)
        info=self.inspect()
        self.assertEqual(sum(s["slots"] for s in info["stories"]),2)
        self.assertFalse(any("preview" in item for item in info["stories"]+info["paragraphs"]))
        vals=self.config(dict(course="Private course",year="2026"))
        with self.assertRaises(ValueError):
            self.call("fill","--values",vals,"--out",self.out)
        self.call("fill","--values",vals,"--parts","header,footer","--out",self.out)
        new=Document(self.out/"filled.docx")
        self.assertEqual(new.paragraphs[0].text,"{{course}}")
        self.assertEqual(new.sections[0].header.paragraphs[0].text,"Private course")
        self.assertEqual(new.sections[0].footer.tables[0].cell(0,0).text,"2026")
        self.assertNotIn("Private course",(self.out/"report.json").read_text(encoding="utf8"))

    def test_literal_counts_and_shared_headers(self):
        doc=Document()
        doc.sections[0].header.paragraphs[0].text="Acme Scholl"
        doc.add_section()
        doc.add_paragraph("Acme Scholl")
        doc.save(self.src)
        args=["--literal","--values",self.config({"Acme Scholl":"Acme School"}),"--out",self.out]
        for part,n in [("body",1),("header",2)]:
            with self.assertRaises(ValueError):
                self.call("fill",*args,"--parts",part,"--expected-count",n)
            self.assertFalse(self.out.exists())
        self.call("fill",*args,"--parts","header","--expected-count",1)
        new=Document(self.out/"filled.docx")
        self.assertEqual(new.sections[1].header.paragraphs[0].text,"Acme School")
        self.assertEqual(new.paragraphs[-1].text,"Acme Scholl")

    def test_field_and_slot_in_same_header_abort(self):
        doc=Document()
        p=doc.sections[0].header.paragraphs[0]
        p.text="{{a}}"
        p._p.append(OxmlElement("w:fldSimple"))
        doc.save(self.src)
        with self.assertRaises(ValueError):
            self.call("fill","--parts","header","--values",self.config(dict(a="Secret")),"--out",self.out)
        self.assertFalse(self.out.exists())

    def math(self,expression):
        doc=Document()
        doc.add_paragraph("{{eq}}")
        doc.save(self.src)
        path=self.d/"demo.mml"
        path.write_text('<math xmlns="http://www.w3.org/1998/Math/MathML">'+expression+'</math>',encoding="utf8")
        self.call("math","--formula",path,"--slot","{{eq}}","--math-engine","portable","--out",self.out)

    def test_native_math_without_office(self):
        self.math("<mfrac><msubsup><mi>x</mi><mn>1</mn><mn>2</mn></msubsup>"
                  "<msqrt><mi>y</mi></msqrt></mfrac><mo>+</mo><mroot><mi>a</mi><mn>3</mn></mroot>")
        root=read_package(self.out/"filled.docx")[1]
        for tag,n in [("oMath",1),("f",1),("rad",2),("sSubSup",1)]:
            self.assertEqual(len(list(root.iter(M+tag))),n)
        self.assertEqual([n.text for n in root.iter(M+"t")],["x","1","2","y","+","3","a"])
        self.assertEqual(storage.load_json(self.out/"report.json")["verdict"],"需复核")

    def test_unsupported_math_fails_closed(self):
        for expr in ('<mi mathvariant="bold">x</mi>','<mfrac><mi>x</mi></mfrac>',
                     '<mtable/>','<mi/>','<msqrt/>','<mo href="file:demo">x</mo>'):
            with self.subTest(expr=expr),self.assertRaises(ValueError):
                self.math(expr)
            self.assertFalse(self.out.exists())

    def test_preflight_and_batch_exit_codes(self):
        base=[sys.executable,str(ROOT/"scripts/main.py")]
        def cli(*args):
            return subprocess.run([*base,*map(str,args)],capture_output=True)
        self.assertTrue(json.loads(cli("--check-env").stdout)["core"])
        usage=cli("--batch","inspect")
        self.assertEqual((usage.returncode,json.loads(usage.stderr)["error"]),(2,"usage"))
        op=cli("--batch","inspect",self.src,"--out",self.out)
        self.assertEqual((op.returncode,json.loads(op.stderr)["error"]),(1,"operation"))
        self.mixed()
        p=self.learn()
        review=cli("--batch","audit",self.src,"--profile",p,"--out",self.out,"--strict")
        self.assertEqual(review.returncode,3)
        self.assertEqual(json.loads(review.stdout)["verdict"],"需复核")

    def test_cover_diagnostics_without_leaking_labels(self):
        a="BT /F 12 Tf 70 570 Td (Student Name:) Tj 0 -55 Td (Student ID:) Tj 0 -55 Td (Grade:) Tj ET"
        b="BT /F 12 Tf 70 570 Td (Class:) Tj 0 -55 Td (Instructor:) Tj 0 -55 Td (Date:) Tj ET"
        lines=" 170 569 190 1 re f 170 514 190 1 re f 170 459 190 1 re f"
        def scan(streams,**kw):
            path=write_pdf(self.d/"proof.pdf",streams)
            rows=proof.scan_pdf(path,**kw)
            self.assertNotIn("Instructor",str(rows))
            return {r["code"] for r in rows}
        self.assertTrue({"VIS.cover_split","VIS.cover_lines"}<=scan([a+lines,b]))
        self.assertNotIn("VIS.cover_lines",scan([a+lines,b+lines]))
        self.assertNotIn("VIS.cover_split",scan([a+lines,a+lines]))
        self.assertNotIn("VIS.cover_lines",scan([a]))
        self.assertIn("VIS.cover_lines",scan([a],expect_cover_lines=True))
        self.assertIn("VIS.cover_unknown",scan(["BT /F 12 Tf 70 510 Td (Title) Tj ET"],expect_cover_lines=True))
        self.assertEqual(proof._cover_rows(dict(rotation=0,size=(500,700),lines=[(118,"年级"),(220,"专业班级")]),
                         __import__("numpy").zeros((700,500),dtype=bool))[0],{"年级","专业班级"})

