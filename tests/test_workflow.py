"""End-to-end checks using newly generated, anonymous documents."""
import json
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

from docx import Document
from docx.shared import Pt
from docx.oxml import OxmlElement
from docx.enum.section import WD_SECTION
from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"),str(ROOT/"examples")]
from main import run, parser, main
from make_demo import demo
from wordskill.package import W, M, MAIN, read_package, xml, parse
from wordskill.storage import load_bundle, load_json
from wordskill.styles import Styles
from wordskill.roles import classify


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)/"材料"
        demo(self.dir)
        self.draft = self.dir/"draft.docx"
        self.template = self.dir/"template.docx"
        self.lib = self.dir/"lib"
        self.v1 = self.lib/"甲"/"v1"
        self.command("learn",self.template,"--name","甲","--library",self.lib,"--version","v1")

    def command(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def data(self,name,value):
        p = self.dir/name
        p.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")
        return p

    def test_full_cycle_and_idempotence(self):
        original = self.draft.read_bytes()
        first = self.dir/"first"
        second = self.dir/"second"
        before = self.command("audit",self.draft,"--out",self.dir/"before","--profile",self.v1)
        self.assertEqual(before["verdict"],"未通过")
        result = self.command("apply",self.draft,"--profile",self.v1,"--layout","--out",first)
        self.assertEqual(result["verdict"],"范围内通过")
        self.assertGreater(result["change_count"],0)
        r2 = self.command("apply",first/"formatted.docx","--profile",self.v1,"--layout","--out",second)
        self.assertEqual(r2["change_count"],0)
        self.assertEqual(self.draft.read_bytes(),original)
        self.assertEqual(read_package(first/"formatted.docx")[0][MAIN],read_package(second/"formatted.docx")[0][MAIN])
        self.assertFalse((self.dir/"before"/"formatted.docx").exists())

    def test_scope_isolation(self):
        dest = self.dir/"bold"
        self.command("apply",self.draft,"--profile",self.v1,"--only","bold","--roles","h1","--out",dest)
        a,x,_ = read_package(self.draft)
        b,y,_ = read_package(dest/"formatted.docx")
        for k in a.keys()-{MAIN}:
            self.assertEqual(a[k],b[k])
        for n in y.findall(".//"+W+"b"):
            n.getparent().remove(n)
        for n in y.findall(".//"+W+"rPr"):
            if not len(n):
                n.getparent().remove(n)
        self.assertEqual(xml(x),xml(y))

    def test_version_integrity(self):
        with self.assertRaises(ValueError):
            self.command("learn",self.template,"--name","甲","--library",self.lib,"--version","v1")
        self.command("revise",self.v1,"--library",self.lib,"--name","乙","--version","v2",
                     "--rules",ROOT/"examples/revision.json")
        self.assertEqual(len(self.command("list","--library",self.lib)),2)
        changes = self.command("diff",self.v1,self.lib/"乙/v2")
        self.assertTrue(any(x["property"]=="roles/h1/size_pt" for x in changes))
        (self.v1/"profile.json").write_text("{}",encoding="utf-8")
        with self.assertRaises(ValueError):
            load_bundle(self.v1)

    def test_no_template_text_in_library(self):
        for k in self.v1.iterdir():
            self.assertNotIn("示例段落",k.read_text(encoding="utf-8"))

    def test_inconsistent_samples(self):
        d = Document(self.template)
        d.paragraphs[2].runs[0].font.size = Pt(17)
        d.save(self.template)
        self.command("learn",self.template,"--name","甲","--library",self.lib,"--version","v3")
        p = load_bundle(self.lib/"甲/v3")[0]
        self.assertNotIn("size_pt",p["roles"]["body"])
        self.assertIn("size_pt",[c["attribute"] for c in p["conflicts"]])
        patch = self.data("rule.json",{"roles":{"body":{"size_pt":13}}})
        self.command("revise",self.lib/"甲/v3","--library",self.lib,"--name","甲","--version","v4","--rules",patch)
        self.assertEqual(load_bundle(self.lib/"甲/v4")[0]["roles"]["body"]["size_pt"],13)

    def test_strict_exit_and_no_overwrite(self):
        args = ["audit",str(self.draft),"--out",str(self.dir/"error"),"--profile",str(self.v1),"--strict"]
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(args),2)
            self.assertEqual(main(args),1)

    def test_invalid_rules(self):
        for patch in [{"roles":{"h1":{"bold":"false"}}},{"roles":{"body":{"size_pt":12.4}}},
                      {"pages":{"all":{"left_mm":-1}}},{"native":{"typo":{}}},{"required":["h10"]}]:
            with self.assertRaises(ValueError):
                self.command("revise",self.v1,"--library",self.lib,"--name","甲","--version","bad",
                             "--rules",self.data("bad.json",patch))
        with self.assertRaises(ValueError):
            self.command("learn",self.template,"--name","../escape","--version","v1","--library",self.lib)

    def test_map_hash_and_disambiguation(self):
        d = Document()
        d.add_paragraph("1.2 版本更新")
        d.add_paragraph("1.2 万元")
        d.add_heading("结果",5)
        d.add_heading("证据",9)
        d.save(self.draft)
        a,b,_ = read_package(self.draft)
        rows, _ = classify(b,Styles(a))
        self.assertEqual([r[2] for r in rows],["skip","body","h5","h9"])
        self.command("inspect",self.draft,"--out",self.dir/"probe")
        with self.assertRaises(ValueError):
            self.command("audit",self.template,"--map",self.dir/"probe/map.json","--out",self.dir/"reject","--profile",self.v1)

    def test_cells_and_placeholder(self):
        self.command("fill",self.dir/"form.docx","--values",self.dir/"values.json","--out",self.dir/"fill")
        saved = self.dir/"fill/filled.docx"
        self.assertEqual(Document(saved).tables[0].cell(1,1).text,"12 册")
        self.command("learn",saved,"--library",self.lib,"--name","表单","--version","a","--cells","1:1")
        p,ev,_ = load_bundle(self.lib/"表单/a")
        self.assertEqual(ev["custom-t1-head"]["samples"],2)
        self.assertEqual(ev["custom-t1-body"]["samples"],2)
        with self.assertRaises(ValueError):
            self.command("fill",saved,"--values",self.dir/"values.json","--out",self.dir/"bad")
        self.assertFalse((self.dir/"bad").exists())

    def test_protect_and_reject(self):
        d = Document(self.draft)
        d.settings.element.append(OxmlElement("w:trackRevisions"))
        d.save(self.draft)
        with self.assertRaises(ValueError):
            self.command("apply",self.draft,"--profile",self.v1,"--out",self.dir/"bad")
        with ZipFile(self.dir/"unsafe.docx","w") as z:
            z.writestr("../file",b"x")
        with self.assertRaises(ValueError):
            read_package(self.dir/"unsafe.docx")
        with self.assertRaises(ValueError):
            parse(b'<!DOCTYPE foo [<!ENTITY x "xx">]><foo>&x;</foo>')

    def test_multisection_safety(self):
        d = Document(self.draft)
        d.add_section(WD_SECTION.NEW_PAGE)
        d.add_paragraph("新节")
        d.save(self.draft)
        self.command("apply",self.draft,"--profile",self.v1,"--layout","--out",self.dir/"safe")
        rep = load_json(self.dir/"safe/report.json")
        self.assertTrue(any(c["code"]=="section-map" for c in rep["checks"]))
        a,b = Document(self.draft),Document(self.dir/"safe/formatted.docx")
        self.assertEqual([s.left_margin for s in a.sections],[s.left_margin for s in b.sections])

    def test_native_roundtrip(self):
        p = self.data("plan.json",{"numbering":{"apply":True,"mode":"decimal","include_unnumbered":True}})
        dest = self.dir/"number"
        self.command("apply",self.draft,"--native",p,"--enable-native","--out",dest)
        a,b,_ = read_package(dest/"formatted.docx")
        self.assertIsNotNone(b.find(".//"+W+"numPr"))
        self.command("audit",dest/"formatted.docx","--map",dest/"result-map.json",
                     "--native",dest/"recheck-native.json","--out",self.dir/"again")

    def test_formula_line_clearance(self):
        d = Document()
        d.add_heading("第1章 样本",1)
        p = d.add_paragraph()
        p.paragraph_format.line_spacing = Pt(20)
        eq = OxmlElement("m:oMath")
        eq.append(OxmlElement("m:f"))
        p._p.append(eq)
        p.add_run("（1-1）")
        d.save(self.draft)
        plan = self.data("formula.json",{"equations":{"apply":True}})
        self.command("apply",self.draft,"--native",plan,"--enable-native","--out",self.dir/"math")
        a,b,_ = read_package(self.dir/"math/formatted.docx")
        eqp = b.find(W+"body").findall(W+"p")[1]
        self.assertEqual(Styles(a).sample(eqp)["line_rule"],"atLeast")
        self.assertEqual(eqp.find(W+"pPr/"+W+"spacing").get(W+"line"),"400")
        self.assertEqual(eqp.find(W+"pPr/"+W+"snapToGrid").get(W+"val"),"0")

    def test_cross_domain_profiles(self):
        for kind in ("course","thesis","business","paper","generic"):
            self.command("learn",self.template,"--library",self.lib,"--name",kind,"--kind",kind,"--version","v1")
            self.assertEqual(load_bundle(self.lib/kind/"v1")[0]["kind"],kind)

    def test_unknown_attribute_and_empty(self):
        for key in ("style","size_pt,unknown","nonsense"):
            with self.assertRaises(ValueError):
                self.command("audit",self.draft,"--profile",self.v1,"--only",key,"--out",self.dir/"invalid")


if __name__=="__main__":
    unittest.main()
