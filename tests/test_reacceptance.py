"""Regressions for offline cover recognition, chapter syntax and chained rewrites."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from docx import Document
from docx.shared import Pt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"), str(ROOT/"tests"), str(ROOT/"examples")]
import math_probe
from wordskill.mathinput import libreoffice_math
from main import parser, run
from wordskill import proof, storage
from wordskill.package import W, M, sha, read_package
from wordskill.native.field_utils import instr, raw
from wordskill.roles import classify
from wordskill.styles import Styles
from test_interactions import manuscript
from test_proof import write_pdf


class RepeatTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.src = self.d/"input.docx"

    def call(self, *args):
        return run(parser().parse_args(list(map(str,args))))

    def roles(self, doc, mapping=None):
        doc.save(self.src)
        parts, root, _ = read_package(self.src)
        rows, notes = classify(root, Styles(parts), mapping)
        return [role for _,_,role,_ in rows], notes

    def cover(self):
        d = Document()
        for label in ("课程名称：练习","学生姓名：样例","学　号123","课程说明","评语区","教师签字"):
            d.add_paragraph(label).runs[0].font.size = Pt(14)
        return d

    def test_three_pass_body_does_not_touch_cover_or_mixed_runs(self):
        d = self.cover()
        d.add_paragraph("1. 项目说明")
        p = d.add_paragraph("普通内容")
        p.runs[0].font.size = Pt(10)
        p.add_run("强调").bold = True
        p.runs[-1].font.size = Pt(10)
        p.add_run("2").font.superscript = True
        d.save(self.src)
        template = Document()
        template.add_paragraph("学习样例").runs[0].font.size = Pt(12)
        template.save(self.d/"template.docx")
        self.call("learn",self.d/"template.docx","--library",self.d,"--name","base","--version","1")
        original = [p._p.xml for p in Document(self.src).paragraphs[:7]]
        for n in range(3):
            old = sha(self.src.read_bytes())
            out = self.d/str(n)
            self.call("apply",self.src,"--profile",self.d/"base/1","--roles","body","--only","size_pt","--out",out)
            self.assertEqual(sha(self.src.read_bytes()),old)
            self.src = out/"formatted.docx"
            result = Document(self.src)
            self.assertEqual([p._p.xml for p in result.paragraphs[:7]],original)
            a,b,c = result.paragraphs[-1].runs
            self.assertEqual(a.font.size.pt,12)
            self.assertEqual(b.font.size.pt,12)
            self.assertTrue(b.bold and c.font.superscript)
            self.assertIsNone(c.font.size)
            parts = read_package(self.src)[0]
            if n:
                self.assertEqual(storage.load_json(out/"report.json")["change_count"],0)
                self.assertEqual(parts,first)
            else:
                first = parts

    def test_ambiguous_cover_requires_boundary_and_respects_explicit_map(self):
        d = self.cover()
        d.add_paragraph("未标明起点")
        roles, notes = self.roles(d)
        self.assertNotIn("body",roles)
        self.assertTrue(any("protect_through" in msg for _,msg in notes))
        self.assertEqual(self.roles(d,{"protect_through":6})[0],["skip"]*6+["body"])
        self.assertEqual(self.roles(d,{"paragraphs":{"7":"body"}})[0][-1],"body")
        self.assertEqual(self.roles(d,{"protect_through":6,"paragraphs":{"3":"body"}})[0][2],"skip")

    def test_caption_or_numbered_condition_in_front_is_not_a_body_boundary(self):
        d = self.cover()
        d.add_paragraph("1. 填写要求")
        d.add_paragraph("评阅意见")
        d.add_paragraph("评阅人签字")
        d.add_paragraph("1． 研究方法")
        d.add_paragraph("正文内容")
        self.assertEqual(self.roles(d)[0],["skip"]*10+["body"])
        d.add_heading("2. Conclusion",1)
        self.assertEqual(self.roles(d,{"paragraphs":{"10":"h1"}})[0][-3:],["h1","body","h1"])

    def test_english_cover_table_does_not_change_top_level_indexing(self):
        d = Document()
        t = d.add_table(3,2)
        for j,key in enumerate(("Student ID","Student Name","Supervisor")):
            t.cell(j,0).text = key
            t.cell(j,1).text = "Example"
        d.add_paragraph("Evaluation")
        d.add_paragraph("Signature")
        d.add_paragraph("1. Introduction")
        d.add_paragraph("Content.")
        self.assertEqual(self.roles(d)[0],["skip","skip","skip","body"])

    def test_plain_business_text_and_ordinary_list(self):
        d = Document()
        for s in ("Name the issue.","Class size matters.","Date of review.","1. First task","Comment."):
            d.add_paragraph(s)
        self.assertEqual(self.roles(d)[0],["body"]*3+["skip","body"])

    def test_styled_cover_and_later_body_table_labels(self):
        d = self.cover()
        d.paragraphs[3].style = "Heading 1"
        d.add_paragraph("1. Intro")
        d.add_paragraph("Body.")
        self.assertEqual(self.roles(d)[0],["skip"]*7+["body"])
        d.paragraphs[6].style = "Heading 1"
        d.add_table(1,1).cell(0,0).text = "姓名"
        self.assertEqual(self.roles(d)[0],["skip"]*6+["h1","body"])

    def test_two_labels_and_signature_are_cover_evidence(self):
        d = Document()
        for s in ("学号：示例","课程名称：示例","评阅人签字","1. 第一部分","测试内容"):
            d.add_paragraph(s)
        self.assertEqual(self.roles(d)[0],["skip"]*4+["body"])

    def test_environment_probe_never_executes_a_launcher(self):
        launcher = self.d/"soffice"
        launcher.touch()
        with patch("shutil.which",return_value=str(launcher)):
            self.assertEqual(libreoffice_math(),"unknown")
            (self.d/"soffice.bin").touch()
            (self.d/"libswlo.so").touch()
            self.assertEqual(libreoffice_math(),"component_missing")
            (self.d/"libsmlo.so").touch()
            self.assertEqual(libreoffice_math(),"component_found")
        with patch("shutil.which",return_value=None):
            self.assertEqual(libreoffice_math(),"not_found")

    def test_portable_math_warns_about_missing_component_in_both_languages(self):
        d = Document()
        d.add_paragraph("{{eq}}")
        d.save(self.src)
        with patch("wordskill.mathinput.libreoffice_math",return_value="component_missing"):
            self.call("math",self.src,"--slot","{{eq}}","--formula",ROOT/"examples/fraction.mml",
                      "--math-engine","portable","--out",self.d/"out")
        for name,status in (("report.json","未实测"),("report.en.json","Not tested")):
            rep = storage.load_json(self.d/"out"/name)
            row, = [i for i in rep["checks"] if i["code"]=="equations.render"]
            self.assertEqual(row["status"],status)
            self.assertIn("LibreOffice Math",row["detail"])

    def test_pdf_probe_rejects_absent_math_and_changes_outside_formula(self):
        math_probe.make(self.d/"cases")
        self.assertEqual(len(list((self.d/"cases").glob("*.docx"))),7)
        for key in math_probe.CASES:
            root = read_package(self.d/"cases"/(key+".docx"))[1]
            self.assertEqual(len(list(root.iter(M+"oMath"))),1)
        heading = "BT /F 12 Tf 80 570 Td (Sample calculation) Tj ET"
        write_pdf(self.d/"blank.pdf",[heading])
        for addition,visible in [("",False),(" 90 520 34 1 re f",True),(" 80 50 34 1 re f",False),
                                 (" 480 520 15 1 re f",False)]:
            for key in math_probe.CASES:
                write_pdf(self.d/(key+".pdf"),[heading+addition])
            self.assertEqual({r["ink_detected"] for r in math_probe.check(self.d).values()},{visible})

    def test_word_can_center_the_display_equation(self):
        heading = "BT /F 12 Tf 90 590 Td (Sample calculation) Tj ET"
        write_pdf(self.d/"blank.pdf",[heading],width=612)
        for key in math_probe.CASES:
            write_pdf(self.d/(key+".pdf"),[heading+" 302 540 14 2 re f"],width=612)
        self.assertTrue(all(r["ink_detected"] for r in math_probe.check(self.d).values()))

    def test_typed_chapter_variants_and_guarded_non_chapters(self):
        positives = ("1. Scope","1． 说明","１．　范围","1.项目说明","1 Scope","一、内容",
                     "Chapter 1: Scope","Kapitel 1 Einleitung","Chapitre 1. Résumé",
                     "Capítulo 1 Inicio","Capitolo 1 Inizio")
        negatives = ("1.2 Data","1.2.3 Version","1. 25 kg","1. USD per item","1. million people",
                     "2026. Results","1. ","1.0元","1.ABC","1. 2.3 Scope")
        for k,s in enumerate(positives+negatives+("1. Not a heading",)):
            with self.subTest(s=s):
                d = Document()
                if s=="1. Not a heading":
                    d.add_paragraph(s)
                else:
                    d.add_heading(s,1)
                d.add_paragraph("See Table 1-1.")
                d.add_paragraph("Table 1-1 Data")
                d.add_table(1,1)
                d.save(self.src)
                cfg = self.d/f"example{k}.json"
                storage.dump(cfg,dict(source_sha256=sha(self.src.read_bytes()),modules={"captions":{"apply":True}}))
                out = self.d/str(k)
                self.call("apply",self.src,"--native",cfg,"--enable-native","--require-bound-plan","--out",out)
                root = read_package(out/"formatted.docx")[1]
                self.assertEqual(("SEQ ThTableC1" in instr(root),"REF ThTable" in instr(root)),(s in positives,)*2)

    def test_three_pass_all_six_with_real_split_and_ref_targets(self):
        modules = manuscript(self.src)
        d = Document(self.src)
        d.paragraphs[1].text = "1. Scope"
        d.save(self.src)
        modules["numbering"]["mode"] = "decimal"
        mapping = {}
        for n in range(3):
            old = sha(self.src.read_bytes())
            plan = self.d/f"pass{n}.json"
            for opt in modules.values():
                opt["apply"] = True
            storage.dump(plan,dict(source_sha256=old,modules=modules))
            out = self.d/str(n)
            self.call("apply",self.src,"--native",plan,"--require-bound-plan","--enable-native",
                      "--out",out,*(["--map",mapping] if mapping else []))
            self.assertEqual(old,sha(self.src.read_bytes()))
            self.src = out/"formatted.docx"
            parts, root, digest = read_package(self.src)
            self.assertEqual(len(list(root.iter(W+"tbl"))),2)
            self.assertEqual(len(list(root.iter(W+"sectPr"))),2)
            self.assertEqual(len(list(root.iter(M+"oMath"))),1)
            self.assertIn("Scope",[raw(p) for p in root.find(W+"body").findall(W+"p")])
            self.assertIsNotNone(root.find(".//"+W+"numPr"))
            names = [b.get(W+"name") for b in root.iter(W+"bookmarkStart")]
            refs = [s.text.split()[1] for s in root.iter(W+"instrText") if (s.text or "").strip().startswith("REF ")]
            self.assertEqual(len(set(names)),3)
            self.assertEqual(len(refs),4)
            self.assertEqual(set(refs),set(names))
            self.assertIn("见表1-1，见式（1-1），相关研究[1]。保留强调",raw(root))
            self.assertEqual([r.cells[0].text for t in Document(self.src).tables for r in t.rows[1:]],
                             ["A1","A2","A3","A4","A5"])
            if n:
                self.assertEqual([k for k in set(parts)|set(first) if parts.get(k)!=first.get(k)],[])
            else:
                first = parts
            mapping = out/"result-map.json"
            config = storage.load_json(out/"recheck-native.json")
            self.assertEqual(config["source_sha256"],digest)
            self.assertEqual(storage.load_json(mapping)["source_sha256"],digest)
            modules = config["modules"]
            self.assertFalse(any(opt["apply"] for opt in modules.values()))

    def test_filled_cover_split_and_privacy(self):
        stream = "BT /F 12 Tf 80 555 Td (%s) Tj 0 -48 Td (%s) Tj ET"
        a = stream % ("Student Name Alice","Student ID 1234")
        b = stream % ("Class A","Instructor Demo")
        rows = proof.scan_pdf(write_pdf(self.d/"filled.pdf",[a,b]),expect_cover_lines=True)
        codes = {r["code"] for r in rows}
        self.assertTrue({"VIS.cover_split","VIS.cover_lines"} <= codes)
        self.assertNotIn("VIS.cover_unknown",codes)
        self.assertNotIn("Alice",str(rows))
        self.assertNotIn("1234",str(rows))

    def test_label_and_value_normalization_does_not_keep_personal_data(self):
        data = dict(rotation=0,size=(500,700),lines=[(115,"分   院工程系"),(160,"学　号1234"),
                                                     (205,"专业班级样例一班"),(250,"年级2026")])
        labels,n = proof._cover_rows(data,np.zeros((700,500),dtype=bool))
        self.assertEqual((labels,n),({"分院","学号","专业班级","年级"},0))

    def test_no_cover_claim_for_prose(self):
        a = "BT /F 12 Tf 80 555 Td (Classical work) Tj 0 -48 Td (Names and dates) Tj ET"
        b = "BT /F 12 Tf 80 555 Td (Departmental study) Tj 0 -48 Td (Faculty policies) Tj ET"
        codes = {r["code"] for r in proof.scan_pdf(write_pdf(self.d/"other.pdf",[a,b]),expect_cover_lines=True)}
        self.assertIn("VIS.cover_unknown",codes)
        self.assertNotIn("VIS.cover_split",codes)

    def test_single_spilled_supervisor_needs_strong_cover_evidence(self):
        a = "BT /F 12 Tf 80 555 Td (Student Name Alice) Tj 0 -48 Td (Student ID 1234) Tj 0 -48 Td (Grade 2026) Tj ET"
        for label,expected in (("Instructor Demo",True),("Student ID 1234",False),("Class A",False)):
            with self.subTest(label=label):
                b = f"BT /F 12 Tf 80 555 Td ({label}) Tj ET"
                pdf = write_pdf(self.d/"split.pdf",[a,b])
                rows = proof.scan_pdf(pdf,expect_cover_lines=True)
                self.assertEqual(any(r["code"]=="VIS.cover_split" for r in rows),expected)
                self.assertNotIn("VIS.cover_split",{r["code"] for r in proof.scan_pdf(pdf)})


