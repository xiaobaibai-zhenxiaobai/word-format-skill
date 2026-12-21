"""Small regressions for scoped edits and evidence. No Office automation."""
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_LINE_SPACING

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from main import main, run, parser
from wordskill import storage, report


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.doc = self.base/"sample.docx"
        self.out = self.base/"out"
        self.profile = self.base/"demo/v1"
        d = Document()
        d.add_heading("Chapter", 1)
        p = d.add_paragraph("sample")
        p.runs[0].font.name = "Old"
        p.paragraph_format.line_spacing = 1.5
        d.save(self.doc)

    def command(self, *args):
        return run(parser().parse_args(list(map(str, args))))

    def rules(self, roles, **kwargs):
        profile, ev = storage.learn(dict(paragraphs=[], sections=[], review=[], source_sha256=""),
                                    "demo", "v1", "generic")
        storage.override(profile, dict(roles=roles, **kwargs))
        storage.save(self.profile, profile, ev)

    def apply(self, *args):
        return self.command("apply", self.doc, "--profile", self.profile, "--out", self.out, *args)

    def test_explicit_latin_only_keeps_high_ansi(self):
        self.rules({"body":{"font_latin":"New"}})
        self.apply("--only", "font_latin")
        fonts = Document(self.out/"formatted.docx").paragraphs[1].runs[0]._r.rPr.rFonts
        self.assertEqual(fonts.get(qn("w:ascii")), "New")
        self.assertEqual(fonts.get(qn("w:hAnsi")), "Old")

    def test_scoped_line_value_cannot_change_mode(self):
        self.rules({"body":{"line_pt":20, "line_rule":"atLeast"}})
        self.apply("--only", "line_pt")
        self.assertEqual(Document(self.out/"formatted.docx").paragraphs[1].paragraph_format.line_spacing, 1.5)
        self.assertEqual(storage.load_json(self.out/"report.json")["verdict"], "需复核")

    def test_line_mode_conflict_does_not_infer_exact(self):
        template = Document()
        for mode in (WD_LINE_SPACING.EXACTLY, WD_LINE_SPACING.AT_LEAST):
            p = template.add_paragraph("sentence")
            p.paragraph_format.line_spacing = Pt(20)
            p.paragraph_format.line_spacing_rule = mode
        template.save(self.base/"t.docx")
        self.command("learn", self.base/"t.docx", "--library", self.base, "--name", "demo", "--version", "v1")
        self.apply()
        self.assertEqual(Document(self.out/"formatted.docx").paragraphs[1].paragraph_format.line_spacing, 1.5)
        self.assertNotIn("line_pt", storage.load_bundle(self.profile)[0]["roles"].get("body", {}))

    def test_conflicting_page_writers_do_not_publish(self):
        self.rules({}, pages={"all":{"left_mm":30}})
        plan = self.base/"plan.json"
        storage.dump(plan, {"sections":{"apply":True,"sections":{"1":{"margins_cm":{"left":1}}}}})
        with self.assertRaises(ValueError):
            self.apply("--layout", "--enable-native", "--native", plan)
        self.assertFalse(self.out.exists())

    def test_role_cannot_disappear_after_filter(self):
        self.rules({"body":{"italic":True},"h1":{"bold":True}})
        with self.assertRaises(ValueError):
            self.apply("--roles", "h1,body", "--only", "bold")
        self.assertFalse(self.out.exists())

    def test_unmeasured_requested_attribute_fails_strict(self):
        self.rules({"body":{"font_latin":"Old"},"h2":{"bold":True}})
        args = ["audit", self.doc, "--profile", self.profile, "--out", self.out, "--only", "font_latin,bold", "--strict"]
        with redirect_stdout(StringIO()):
            code = main(list(map(str, args)))
        self.assertEqual(code, 2)
        self.assertEqual(storage.load_json(self.out/"report.json")["verdict"], "证据不足")

    def test_changes_alone_do_not_verify_saved_result(self):
        row = report.record("styles","style.bold","1","已修复")
        self.assertEqual(report.write(self.base, {}, [], [row])["verdict"], "证据不足")

    def test_conflict_removal_visible_in_diff(self):
        profile, _ = storage.learn(dict(paragraphs=[
            dict(role="body",properties={"bold":v}) for v in [True,False]],
            sections=[], review=[], source_sha256=""), "demo", "v1", "generic")
        amended = dict(profile)
        storage.override(amended, {"roles":{"body":{"bold":None}}})
        self.assertIn("conflicts/body/bold", [r["property"] for r in storage.diff(profile,amended)])

    def test_table_inventory_is_not_a_rule_check(self):
        d = Document(self.doc)
        d.add_table(rows=2, cols=1)
        d.save(self.doc)
        self.rules({"body":{"font_latin":"Old"},"h1":{"bold":True}}, native={"tables":{}})
        result = self.command("audit", self.doc, "--profile", self.profile, "--out", self.out)
        self.assertEqual(result["verdict"], "证据不足")

    def test_reopening_alone_does_not_prove_table_pagination(self):
        d = Document(self.doc)
        for _ in range(2):
            d.add_table(rows=2, cols=1)
        d.save(self.doc)
        storage.dump(self.base/"tables.json", {"tables":{"tables":{"1":{"headers":0},"2":{"headers":0}}}})
        def render(src, pdf):
            pdf.write_bytes(b"synthetic")
            return [dict(report.record("compatibility","WORD.reopen","Word","通过"),measured_tables=[1])]
        with patch("wordskill.proof.render_word",render),patch("wordskill.proof.scan_pdf",return_value=[]):
            result = self.command("audit",self.doc,"--native",self.base/"tables.json",
                                  "--out",self.out,"--render","--trusted")
        checks = storage.load_json(self.out/"report.json")["checks"]
        self.assertEqual([c["table"] for c in checks if c["code"]=="TBL.span"], [2])
        self.assertEqual(result["verdict"], "证据不足")

    def test_equal_page_rules_across_units(self):
        self.rules({},pages={"1":{"left_mm":30,"width_mm":210,"height_mm":297}})
        plan = self.base/"plan.json"
        storage.dump(plan, {"sections":{"apply":True,"sections":{"1":{"margins_cm":{"left":3},"size_cm":[21,29.7]}}}})
        result = self.apply("--layout","--enable-native","--native",plan)
        self.assertTrue((self.out/"formatted.docx").is_file())
        self.assertNotEqual(result["verdict"], "未通过")

    def test_scoped_line_value_preserves_inherited_mode(self):
        d = Document(self.doc)
        d.styles["Normal"].paragraph_format.line_spacing = Pt(12)
        d.paragraphs[1].paragraph_format.line_spacing = None
        d.save(self.doc)
        self.rules({"body":{"line_pt":20}})
        self.assertEqual(self.apply("--only","line_pt")["verdict"], "范围内通过")
        p = Document(self.out/"formatted.docx").paragraphs[1]
        self.assertIsNone(p._p.pPr.spacing.get(qn("w:lineRule")))
        self.assertEqual(p._p.pPr.spacing.get(qn("w:line")), "400")

    def test_legacy_bundle_does_not_bypass_line_conflict(self):
        profile, ev = storage.learn(dict(paragraphs=[dict(role="body", properties={"line_rule":mode,"line_pt":20})
            for mode in ("exact","atLeast")],sections=[],review=[],source_sha256=""),"demo","v1","generic")
        profile["roles"]["body"] = {"line_pt":20}
        storage.save(self.profile,profile,ev)
        old = (self.profile/"profile.json").read_bytes()
        self.assertNotIn("line_pt",storage.load_bundle(self.profile)[0]["roles"].get("body",{}))
        self.assertEqual((self.profile/"profile.json").read_bytes(),old)

    def test_line_value_patch_must_resolve_disputed_mode(self):
        profile, _ = storage.learn(dict(paragraphs=[dict(role="body", properties={"line_rule":mode,"line_pt":20})
            for mode in ("exact","atLeast")],sections=[],review=[],source_sha256=""),"demo","v1","generic")
        with self.assertRaises(ValueError):
            storage.override(profile,{"roles":{"body":{"line_pt":22}}})
        storage.override(profile,{"roles":{"body":{"line_pt":22,"line_rule":"atLeast"}}})
        self.assertEqual(profile["conflicts"],[])

    def test_native_formula_clearance_cannot_be_undone_by_template(self):
        d = Document(self.doc)
        p = d.add_paragraph()
        p.paragraph_format.line_spacing = Pt(20)
        eq = OxmlElement("m:oMath")
        eq.append(OxmlElement("m:f"))
        p._p.append(eq)
        p.add_run("（1-1）")
        d.save(self.doc)
        self.rules({"equation":{"line_rule":"exact","line_pt":20}},native={"equations":{"apply":True}})
        with self.assertRaisesRegex(ValueError,"公式"):
            self.apply("--enable-native")
        self.assertFalse(self.out.exists())
