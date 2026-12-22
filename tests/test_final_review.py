"""Final beta checks use synthetic documents and independent outputs for every pass."""
from pathlib import Path
import importlib.util
import sys
import tempfile
import unittest

from docx import Document
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/k) for k in ("scripts","tests","tools")]
import feedback
from main import parser, run
from test_international import example
from test_proof import write_pdf
from wordskill import proof, storage
from wordskill.package import read_package, sha
from wordskill.roles import classify
from wordskill.styles import Styles

pdf_required = unittest.skipUnless(
    all(importlib.util.find_spec(k) for k in ("PIL","numpy","pypdfium2")),
    "optional PDF packages are not installed")


class FinalReview(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)

    def call(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def sample(self,filename,lines,size=14):
        doc = Document()
        for t in lines:
            doc.add_paragraph(t).runs[0].font.size = Pt(size)
        src = self.d/filename
        doc.save(src)
        return src

    def template(self):
        src = self.sample("template.docx",["Sample."],12)
        self.call("learn",src,"--name","base","--version","v1","--library",self.d)
        return self.d/"base/v1"

    def check_codes(self,out,result,codes):
        self.assertEqual(result["warning_codes"],codes)
        safe = feedback.load_summary(out/"summary.json")
        self.assertEqual(safe["warning_codes"],codes)
        self.assertNotIn("Sensitive",str(safe))
        self.assertNotIn("SHA",str(safe))
        for suffix in ("",".en"):
            full = storage.load_json(out/f"report{suffix}.json")
            self.assertEqual(full["warning_codes"],codes)
            page = (out/f"report{suffix}.html").read_text(encoding="utf8")
            for code in codes:
                self.assertIn(code,page)

    def test_incomplete_english_and_chinese_covers_three_passes(self):
        profile = self.template()
        cases = [
            ("报告题目","编制单位"),("报告题目","日期"),
            ("年度报告","编制部门：项目部","编制日期：2026"),
            ("Report Title: Sensitive","Prepared by: Ops"),
            ("Review","ReportTitle","ReportDate: 2026"),
            ("Prepared By","Date"),
        ]
        for k,fields in enumerate(cases):
            with self.subTest(k=k):
                src = self.sample(f"case{k}.docx",[*fields,"Ordinary text."])
                cover = [p._p.xml for p in Document(src).paragraphs[:-1]]
                for j in range(3):
                    digest = sha(src.read_bytes())
                    out = self.d/f"case{k}-{j}"
                    result = self.call("apply",src,"--profile",profile,"--roles","body",
                                       "--only","size_pt","--out",out)
                    self.assertEqual(sha(src.read_bytes()),digest)
                    src = out/"formatted.docx"
                    ps = Document(src).paragraphs
                    self.assertEqual([p._p.xml for p in ps[:-1]],cover)
                    self.assertEqual(ps[-1].runs[0].font.size.pt,12)
                    self.assertEqual(result["change_count"],int(j==0))
                    self.assertEqual(result["verdict"],"需复核")
                    self.check_codes(out,result,["mapping.uncertain"])
                    notes = storage.load_json(out/"report.json")["checks"]
                    self.assertEqual([r["actual"] for r in notes if r["code"]=="uncertain"],["body"])
                    parts = read_package(src)[0]
                    if j:
                        self.assertEqual(parts,first)
                    else:
                        first = parts

    def test_two_categories_not_ordinary_prose_or_repeated_dates(self):
        def roles(lines,mapping=None):
            src = self.sample("roles.docx",lines)
            parts,root,_ = read_package(src)
            rows,notes = classify(root,Styles(parts),mapping)
            return [r[2] for r in rows],notes
        for lines in (["报告题目应当简明。","编制单位另行通知。"],
                      ["Report title guidelines","Prepared by management"],
                      ["Date: today","Report Date: today","正文。"],
                      ["报告标题","报告名称","正文。"],
                      ["正文。"]*10+["报告题目","日期","正文。"]):
            self.assertEqual(roles(lines)[0],["body"]*len(lines))
        self.assertEqual(roles(["Chapter 1 Results","报告题目","编制单位","正文。"])[0],
                         ["h1","body","body","body"])
        fields = ["报告名称","编制部门","报告日期","正文。"]
        self.assertEqual(roles(fields)[0],["skip"]*3+["body"])
        self.assertEqual(roles(fields,{"protect_through":1})[0],["skip"]+["body"]*3)
        self.assertEqual(roles(["报告题目","日期","第1章 方法","正文。"]),
                         (["skip","skip","h1","body"],[]))

    def test_summary_and_unbound_warning_with_map(self):
        src = self.d/"native.docx"
        example(src)
        digest = sha(src.read_bytes())
        cfg,roles = self.d/"flat.json",self.d/"roles.json"
        storage.dump(cfg,{"captions":{"apply":True}})
        storage.dump(roles,{"source_sha256":digest})
        for command in ("audit","apply"):
            opts = ["--enable-native"] if command=="apply" else []
            out = self.d/command
            result = self.call(command,src,"--native",cfg,"--map",roles,"--out",out,*opts)
            self.assertIn("Unbound",result["warning"])
            self.check_codes(out,result,["plan.unbound"])
        cfg = self.d/"bound.json"
        storage.dump(cfg,{"modules":{"captions":{}},"source_sha256":digest})
        r = self.call("audit",src,"--native",cfg,"--out",self.d/"bound")
        self.assertNotIn("plan.unbound",r.get("warning_codes",[]))
        self.assertEqual(sha(src.read_bytes()),digest)

    def test_two_warnings_safe_for_feedback_and_legacy_summaries(self):
        src = self.sample("doc.docx",["报告题目：Sensitive","编制部门","日期","Body."])
        cfg = self.d/"flat.json"
        storage.dump(cfg,{"captions":{}})
        out = self.d/"audit"
        result = self.call("audit",src,"--native",cfg,"--out",out)
        self.check_codes(out,result,["mapping.uncertain","plan.unbound"])
        summary = out/"summary.json"
        for lang in ("zh","en"):
            draft = feedback.draft(lang,"report",summary)
            self.assertNotIn("Sensitive",draft)
        data = storage.load_json(summary)
        for i,bad in enumerate((["Sensitive"],"plan.unbound",["plan.unbound"]*2,[{}],None)):
            other = self.d/str(i)/"summary.json"
            other.parent.mkdir()
            storage.dump(other,dict(data,warning_codes=bad))
            with self.assertRaises(ValueError):
                feedback.load_summary(other)
        del data["warning_codes"]
        summary = self.d/"summary.json"
        storage.dump(summary,data)
        self.assertEqual(feedback.load_summary(summary),data)

    def pdf_checks(self,last,previous=""):
        src = self.d/"proof.pdf"
        write_pdf(src,["BT /F 12 Tf 70 580 Td (Sample) Tj 0 -310 Td (Text.) Tj ET "+
                       previous+" BT /F 12 Tf "+last+" Tj ET"])
        before = sha(src.read_bytes())
        rows = proof.scan_pdf(src)
        self.assertEqual(sha(src.read_bytes()),before)
        return {r["code"] for r in rows}

    @pdf_required
    def test_numeric_footer_in_bottom_band(self):
        for line in ("246 60 Td (0)","246 60 Td (1)","244 60 Td (12)",
                     "65 60 Td (7)","430 60 Td (19)"):
            with self.subTest(line=line):
                self.assertEqual(self.pdf_checks(line),{"VIS.page"})

    @pdf_required
    def test_footer_does_not_hide_an_actual_short_line(self):
        self.assertIn("VIS.tail",self.pdf_checks("246 60 Td (1)","BT /F 12 Tf 70 120 Td (A.) Tj ET"))
        for line in ("70 90 Td (1)","246 60 Td (A.)","150 60 Td (7)"):
            self.assertIn("VIS.tail",self.pdf_checks(line))
        self.assertIn("VIS.tail",self.pdf_checks("246 60 Td (5)","BT /F 12 Tf 200 75 Td (Count) Tj ET"))

    @pdf_required
    def test_raised_folios_require_sequence_and_keep_real_short_line(self):
        def scan(name,coords):
            pages = []
            for i,(x,y,n) in enumerate(coords):
                stream = "BT /F 12 Tf 70 580 Td (Sample) Tj 0 -310 Td (Body) Tj ET "
                if i==1:
                    stream += "BT /F 12 Tf 70 125 Td (A.) Tj ET "
                pages.append(stream + f"BT /F 12 Tf {x} {y} Td ({n}) Tj ET")
            path = write_pdf(self.d/(name+".pdf"),pages)
            before = sha(path.read_bytes())
            checks = proof.scan_pdf(path)
            self.assertEqual(sha(path.read_bytes()),before)
            self.assertEqual(sorted({r["page"] for r in checks}),list(range(1,len(pages)+1)))
            return [r["page"] for r in checks if r["code"]=="VIS.tail"]
        self.assertEqual(scan("consecutive",[(246,92,i) for i in range(3)]),[2])
        self.assertEqual(scan("same",[(246,92,0)]*3),[1,2,3])
        self.assertEqual(scan("single",[(246,92,0)]),[1])
        self.assertEqual(scan("shift",[(246,92,0),(70,92,1)]),[1,2])
        self.assertEqual(scan("height",[(246,92,0),(246,102,1)]),[1,2])
        self.assertEqual(scan("interior",[(150,92,i) for i in range(3)]),[1,2,3])
        self.assertEqual(scan("close",[(246,102,i) for i in range(3)]),[1,2,3])
