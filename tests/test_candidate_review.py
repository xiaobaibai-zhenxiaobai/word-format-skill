"""Recheck user-visible behavior with generated documents and tiny PDF fixtures."""
from pathlib import Path
import sys
import tempfile
import unittest
from docx import Document
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"),str(ROOT/"tests")]
from main import parser, run
from wordskill import proof, storage
from wordskill.package import read_package, sha, W
from wordskill.roles import classify
from wordskill.styles import Styles
from test_international import example
from test_proof import write_pdf


class CandidateReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.src = self.d/"draft.docx"

    def call(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def config(self,name,**data):
        path = self.d/(name+".json")
        storage.dump(path,data)
        return path

    def test_three_rounds_no_chapters_keep_business_cover(self):
        template = Document()
        template.add_paragraph("Plain.").runs[0].font.size = Pt(12)
        template.save(self.d/"template.docx")
        self.call("learn",self.d/"template.docx","--name","base","--version","v1","--library",self.d)
        for k,labels in enumerate([
            ("某某公司年度报告","报告题目","编制单位","日期"),
            ("年度报告","报告题目：汇总","编制单位：示例","日期：2026"),
            ("Review","Report Title: Review","Prepared by: Team","Date: 2026"),
        ]):
            with self.subTest(labels=labels):
                doc = Document()
                for t in (*labels,"Standard body."):
                    doc.add_paragraph(t).runs[0].font.size = Pt(14)
                doc.save(self.src)
                path = self.src
                front = [p._p.xml for p in Document(path).paragraphs[:4]]
                for j in range(3):
                    before = sha(path.read_bytes())
                    out = self.d/f"case{k}-{j}"
                    r = self.call("apply",path,"--roles","body","--only","size_pt",
                                  "--profile",self.d/"base/v1","--out",out)
                    self.assertEqual(before,sha(path.read_bytes()))
                    path = out/"formatted.docx"
                    ps = Document(path).paragraphs
                    self.assertEqual([p._p.xml for p in ps[:4]],front)
                    self.assertEqual(ps[4].runs[0].font.size.pt,12)
                    self.assertEqual(r["change_count"],int(j==0))
                    self.assertEqual(r["verdict"],"需复核")
                    parts = read_package(path)[0]
                    if j:
                        self.assertEqual(parts,first)
                    else:
                        first = parts

    def classified(self,lines,mapping=None):
        doc = Document()
        for text in lines:
            doc.add_paragraph(text)
        doc.save(self.src)
        parts,root,_ = read_package(self.src)
        rows,notes = classify(root,Styles(parts),mapping)
        return [r[2] for r in rows],notes

    def test_business_explicit_boundary_and_dated_prose(self):
        fields = ["某公司","报告题目","编制单位","日期","备注","正文内容。"]
        self.assertEqual(self.classified(fields,{"protect_through":5})[0],["skip"]*5+["body"])
        for lines in (["Date: Today","We prepared the report.","Conclusion."],
                      ["报告题目需要清晰。","编制单位应核对日期。","日期不能缺少。"],
                      ["Report title guidelines","Prepared by management","Date: today","Text."],
                      ["开篇。"]*14+["报告题目","编制单位","日期","正文。"]):
            self.assertEqual(self.classified(lines)[0],["body"]*len(lines))
        roles,notes = self.classified(fields[:4]+["第1章 说明","正文。"])
        self.assertEqual(roles,["skip"]*4+["h1","body"])
        self.assertFalse(notes)

    def test_plan_formats_and_map_do_not_imply_plan_binding(self):
        example(self.src)
        digest = sha(self.src.read_bytes())
        flat = self.config("flat",captions={"apply":True})
        m = self.config("map",source_sha256=digest)
        r = self.call("apply",self.src,"--native",flat,"--map",m,"--enable-native","--out",self.d/"legacy")
        self.assertIn("Unbound",r["warning"])
        self.assertIn("Unbound",str(storage.load_json(self.d/"legacy/report.en.json")["meta"]))
        with self.assertRaisesRegex(ValueError,"绑定计划"):
            self.call("audit",self.src,"--native",flat,"--require-bound-plan","--out",self.d/"strict")
        for k,(extra,message) in enumerate([({},"source_sha256"),({"source_sha256":""},"source_sha256"),
                ({"source_sha256":"0"*64},"不匹配"),({"source_sha256":digest,"extra":1},"结构")]):
            cfg = self.config(str(k),modules={"captions":{}},**extra)
            for flags in ([],["--require-bound-plan"]):
                with self.subTest(k=k,flags=flags), self.assertRaisesRegex(ValueError,message):
                    self.call("audit",self.src,"--native",cfg,*flags,"--out",self.d/"bad")
                self.assertFalse((self.d/"bad").exists())
        ok = self.config("bound",source_sha256=digest,modules={"captions":{}})
        self.call("audit",self.src,"--native",ok,"--require-bound-plan","--out",self.d/"current")
        self.assertEqual(sha(self.src.read_bytes()),digest)

    def test_audit_never_promises_an_equation_bookmark(self):
        example(self.src,"1. Scope")
        digest = sha(self.src.read_bytes())
        plan = self.config("joint",source_sha256=digest,modules={
            "numbering":dict(mode="decimal",apply=True),
            "captions":dict(separator=".",apply=True),"equations":dict(separator=".",apply=True)})
        opts = [self.src,"--native",plan,"--require-bound-plan"]
        self.call("audit",*opts,"--out",self.d/"read")
        self.assertEqual(sha(self.src.read_bytes()),digest)
        for name,text in (("report.json","只读"),("report.en.json","Read-only")):
            seq, = [r for r in storage.load_json(self.d/"read"/name)["checks"] if r["code"]=="equations.sequence"]
            self.assertIn(text,seq["detail"])
        self.call("apply",*opts,"--enable-native","--out",self.d/"write")
        root = read_package(self.d/"write/formatted.docx")[1]
        self.assertEqual(sum(n.get(W+"name","").startswith("ThEq") for n in root.iter(W+"bookmarkStart")),1)
        self.assertEqual(sum("REF ThEq" in (n.text or "") for n in root.iter(W+"instrText")),1)

    TEXT = "BT /F 12 Tf 80 545 Td (Private title) Tj 0 -48 Td (Other rows) Tj 0 -48 Td (More entries) Tj ET "
    IMAGE = " q 164 0 0 38 70 529 cm BI /W 1 /H 1 /CS /RGB /BPC 8 /F /AHx ID FFFFFF> EI Q "
    def scan(self,*streams,**kw):
        p = write_pdf(self.d/"example.pdf",streams)
        old = sha(p.read_bytes())
        rows = proof.scan_pdf(p,**kw)
        self.assertEqual(sha(p.read_bytes()),old)
        self.assertNotIn("Private",str(rows))
        return rows

    def test_foreground_image_and_solid_mask_only(self):
        mask = " 1 g 70 529 164 38 re f "
        rows = self.scan(self.TEXT+self.IMAGE,self.IMAGE+self.TEXT,self.TEXT+mask,
                         self.TEXT+" 70 529 164 38 re S ",self.TEXT+self.IMAGE.replace("529","325"))
        self.assertEqual([r["page"] for r in rows if r["code"]=="VIS.overlap"],[1,3])

    def test_grid_edges_require_repeated_distinct_rules(self):
        grid = " ".join(f"60 {y} 505 1 re f" for y in (420,460,500))
        single = " 60 420 505 1 re f "
        vertical = " 120 460 1 300 re f 210 460 1 300 re f "
        rows = self.scan(self.TEXT+grid,self.TEXT+grid.replace("505","400"),
                         self.TEXT+single*3,self.TEXT+vertical,self.TEXT+single)
        self.assertEqual([r["page"] for r in rows if r["code"]=="VIS.grid_edge"],[1,4])

    def test_hidden_text_layer_does_not_count_as_visible_text_under_an_image(self):
        invisible = self.TEXT.replace("BT ","BT 3 Tr ")
        self.assertNotIn("VIS.overlap",{r["code"] for r in self.scan(invisible+self.IMAGE)})

    def test_font_subset_prefix_and_document_wide_matching(self):
        self.assertEqual(proof._font_key("ABCDEF+TimesNewRomanPSMT"),proof._font_key("Times New Roman PSMT"))
        rows = self.scan(" 60 420 55 1 re f ",self.TEXT,expect_fonts=["helvetica"])
        self.assertEqual([r["status"] for r in rows if r["code"]=="VIS.font"],["通过"])

    def test_missing_font_is_document_scoped_and_strict(self):
        path = write_pdf(self.d/"source.pdf",[self.TEXT,self.TEXT])
        result = self.call("scan",path,"--expect-font","Helvetica","--expect-font","Courier",
                           "--strict","--out",self.d/"proof")
        self.assertEqual(result["verdict"],"需复核")
        zh = storage.load_json(self.d/"proof/report.json")
        en = storage.load_json(self.d/"proof/report.en.json")
        self.assertEqual([r["status"] for r in zh["checks"] if r["code"]=="VIS.font"],["通过","待复核"])
        self.assertNotIn("Private",str(en))
        self.assertEqual([r["expected"] for r in en["checks"] if r["code"]=="VIS.font"],
                         ["Expected font #1","Expected font #2"])
        self.assertEqual([r["status"] for r in self.scan(" 100 50 80 80 re f ",expect_fonts=["Helvetica"])
                          if r["code"]=="VIS.font"],["未实测"])
        with self.assertRaises(ValueError):
            self.scan(self.TEXT,expect_fonts=["  "])

