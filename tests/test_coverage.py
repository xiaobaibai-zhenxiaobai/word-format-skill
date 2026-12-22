"""Regression fixtures built locally, with independent readback of the Word XML."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement
from docx.enum.style import WD_STYLE_TYPE
from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from main import parser, run
from wordskill.package import W, MAIN
from wordskill.storage import load_bundle, load_json, override

SIX = "paragraph_shading,paragraph_borders,tab_stops,cell_shading,cell_borders,cell_vertical_align"


def call(*argv):
    return run(parser().parse_args(list(map(str, argv))))


def tag(node, name, **attrs):
    child = OxmlElement("w:" + name)
    node.append(child)
    for k, v in attrs.items():
        child.set(W + k, str(v))
    return child


def sample(full=False):
    d = Document()
    p = d.add_paragraph("Body text.")
    t = d.add_table(2, 1)
    c = t.cell(0, 0)
    c.text = "Header"
    c.add_paragraph("Subtitle")
    t.cell(1, 0).text = "Data"
    if full:
        pp = p._p.get_or_add_pPr()
        tag(tag(pp, "pBdr"), "bottom", val="single", sz=8, color="123456")
        tag(pp, "shd", val="clear", fill="FFF2CC")
        tag(tag(pp, "tabs"), "tab", val="right", pos=2160, leader="dot")
        tc = c._tc.get_or_add_tcPr()
        tag(tag(tc, "tcBorders"), "top", val="double", sz=12, color="auto")
        tag(tc, "shd", val="clear", fill="DDEEFF")
        tag(tc, "vAlign", val="center")
    return d


def parts(path):
    with ZipFile(path) as z:
        return {name:z.read(name) for name in z.namelist()}


class CoverageTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.src = self.base / "input.docx"
        self.template = self.base / "template.docx"
        self.profile = self.base / "lib/v1"
        sample().save(self.src)

    def learn(self, d):
        d.save(self.template)
        call("learn", self.template, "--library", self.base, "--name", "lib",
             "--version", "v1", "--cells", "1:1")
        return load_bundle(self.profile)[0]

    def job(self, cmd, name, *args, src=None):
        out = self.base / name
        call(cmd, src or self.src, "--profile", self.profile, "--out", out, *args)
        return load_json(out / "report.json")

    def test_six_three_rounds(self):
        self.learn(sample(True))
        initial = parts(self.src)
        source = self.src
        args = ("--cells", "1:1")
        before = self.job("audit", "audit", *args)
        self.assertEqual({r["code"] for r in before["checks"] if r["status"]=="不符合"},
                         {"style."+k for k in SIX.split(",")})
        snapshots = []
        for i, count in enumerate((6, 0, 0)):
            report = self.job("apply", str(i), *args, "--only", SIX, src=source)
            self.assertEqual(report["change_count"], count)
            self.assertEqual(report["verdict"], "范围内通过")
            source = self.base / str(i) / "formatted.docx"
            snapshots.append(parts(source))
        self.assertEqual(initial, parts(self.src))
        self.assertEqual(snapshots[0], snapshots[1])
        self.assertEqual(snapshots[0], snapshots[2])
        self.assertEqual([k for k,v in initial.items() if snapshots[0][k]!=v], [MAIN])
        tree = ET.fromstring(snapshots[2][MAIN])
        pp = tree.find(f"{W}body/{W}p/{W}pPr")
        tc = tree.find(f".//{W}tcPr")
        self.assertEqual(pp.find(W+"shd").get(W+"fill"), "FFF2CC")
        self.assertEqual(pp.find(f"{W}pBdr/{W}bottom").get(W+"sz"), "8")
        self.assertEqual(pp.find(f"{W}tabs/{W}tab").get(W+"pos"), "2160")
        self.assertEqual(tc.find(W+"shd").get(W+"fill"), "DDEEFF")
        self.assertEqual(tc.find(f"{W}tcBorders/{W}top").get(W+"val"), "double")
        self.assertEqual(tc.find(W+"vAlign").get(W+"val"), "center")
        self.assertEqual(len(list(tree.iter(W+"vAlign"))), 1)
        self.assertEqual(list(tree.itertext()), list(ET.fromstring(initial[MAIN]).itertext()))

    def test_cjk_and_settings_are_read_only(self):
        doc = sample()
        pp = doc.paragraphs[0]._p.get_or_add_pPr()
        for key in ("autoSpaceDE", "autoSpaceDN", "snapToGrid", "kinsoku",
                    "overflowPunct", "topLinePunct", "wordWrap", "adjustRightInd"):
            tag(pp, key, val="0")
        tag(doc.settings.element, "mirrorMargins")
        doc.sections[0]._sectPr.find(W+"docGrid").set(W+"linePitch", "400")
        self.learn(doc)
        for i in range(3):
            report = self.job("apply", str(i), "--cells", "1:1",
                              src=self.src if i==0 else self.base/str(i-1)/"formatted.docx")
            self.assertEqual(report["change_count"], 0)
            self.assertEqual(report["summary"]["未实测"], 9)
            self.assertEqual(report["summary"]["不符合"], 1)
            output = parts(self.base/str(i)/"formatted.docx")
            self.assertEqual(output["word/settings.xml"], parts(self.src)["word/settings.xml"])
            self.assertEqual(ET.tostring(ET.fromstring(output[MAIN])),
                             ET.tostring(ET.fromstring(parts(self.src)[MAIN])))

    def test_detection_and_mandatory_evidence(self):
        d = sample(True)
        run = d.paragraphs[0].runs[0]
        run.font.strike = True
        run.font.hidden = True
        tag(run._r.get_or_add_rPr(),"highlight",val="yellow")
        d.tables[0].style = "Table Grid"
        self.learn(d)
        original = self.src.read_bytes()
        args = ("--only","paragraph_shading")
        self.job("apply","local",*args)
        done = self.base/"local/formatted.docx"
        local = load_json(self.base/"local/report.json")
        self.assertEqual(local["change_count"],1)
        self.assertEqual(local["verdict"],"范围内通过")
        cov = load_json(self.base/"local/coverage.json")
        self.assertLessEqual({"strike","highlight","hidden","cell_shading","table_style"},set(cov["excluded"]))
        self.assertEqual(cov["unverified"],[])
        self.assertNotIn("coverage.partial",local.get("warning_codes",[]))
        self.assertIn("cell_shading",cov["excluded"])
        self.assertEqual(cov["measured"],["paragraph_shading"])
        for ext, title in (("", "属性覆盖范围"), (".en","Property coverage")):
            self.assertEqual(cov,load_json(self.base/f"local/report{ext}.json")["coverage"])
            html = (self.base/f"local/report{ext}.html").read_text(encoding="utf8")
            self.assertIn(title,html)
            self.assertIn("table_style",html)
        self.assertNotIn("coverage",load_json(self.base/"local/summary.json"))
        missing = self.job("audit","must",*args,"--require-coverage","cell_shading,highlight",src=done)
        self.assertEqual(missing["verdict"],"证据不足")
        self.assertEqual(missing["summary"]["未实测"],2)
        ok = self.job("audit","ok",*args,"--require-coverage","paragraph_shading",src=done)
        self.assertEqual(ok["verdict"],"范围内通过")
        with self.assertRaises(ValueError):
            self.job("apply","bad","--require-coverage","unknown")
        self.assertFalse((self.base/"bad").exists())
        self.assertEqual(original,self.src.read_bytes())

    def test_nested_conflict_and_explicit_patch(self):
        d = sample(True)
        pp = d.add_paragraph("Another body paragraph.")._p.get_or_add_pPr()
        tag(tag(pp,"pBdr"),"bottom",val="single",sz=16,color="123456")
        profile = self.learn(d)
        self.assertNotIn("paragraph_borders",profile["roles"]["body"])
        ev = load_json(self.profile/"evidence.json")
        examples = ev["body"]["conflict_examples"]["paragraph_borders"]
        self.assertEqual([e["ids"] for e in examples],[[1],[2]])
        with self.assertRaisesRegex(ValueError,"Conflicting samples"):
            self.job("apply","bad","--only","paragraph_borders","--roles","body")
        override(profile,{"roles":{"body":{"paragraph_borders":examples[0]["value"]}}})
        self.assertEqual(profile["roles"]["body"]["paragraph_borders"]["bottom"]["width_pt"],1)

    def test_preserve_nonselected_edges_tabs_and_cells(self):
        self.learn(sample(True))
        d = sample()
        pp = d.paragraphs[0]._p.get_or_add_pPr()
        tag(tag(pp,"pBdr"),"top",val="dotted",sz=4,color="ABCDEF")
        tag(tag(pp,"tabs"),"tab",val="left",pos=500)
        d.save(self.src)
        report = self.job("apply","out","--roles","body","--only","paragraph_borders,tab_stops")
        self.assertEqual(report["change_count"],1)
        self.assertEqual(report["verdict"],"需复核")
        tree = ET.fromstring(parts(self.base/"out/formatted.docx")[MAIN])
        self.assertEqual(tree.find(f".//{W}pBdr/{W}top").get(W+"color"),"ABCDEF")
        self.assertEqual(tree.find(f".//{W}tabs/{W}tab").get(W+"pos"),"500")
        self.assertEqual(len(list(tree.iter(W+"tab"))),1)
        self.assertIsNone(tree.find(".//"+W+"shd"))

    def test_protected_target_and_unsupported_template(self):
        d = sample(True)
        d.paragraphs[0]._p.find(f"{W}pPr/{W}shd").set(W+"themeFill","accent1")
        profile = self.learn(d)
        self.assertNotIn("paragraph_shading",profile["roles"]["body"])
        self.assertIn("paragraph_shading", profile["inventory"]["limited"]["body"])
        s = sample()
        tc = s.tables[0].cell(0,0)._tc.get_or_add_tcPr()
        tag(tc,"gridSpan",val=2)
        s.save(self.src)
        result = self.job("apply","out","--only","cell_shading,cell_vertical_align","--cells","1:1")
        self.assertEqual(result["verdict"],"需复核")
        self.assertEqual(result["change_count"],0)
        self.assertEqual(result["summary"]["待复核"],2)
        self.assertIn("cell_shading",result["coverage"]["unverified"])

    def test_cjk_inheritance_and_override(self):
        doc = sample()
        parent = doc.styles.add_style("BaseEast",WD_STYLE_TYPE.PARAGRAPH)
        tag(parent.element.get_or_add_pPr(),"autoSpaceDN",val="on")
        child = doc.styles.add_style("CustomEast",WD_STYLE_TYPE.PARAGRAPH)
        child.base_style = parent
        doc.paragraphs[0].style = child
        self.assertTrue(self.learn(doc)["roles"]["body"]["auto_space_dn"])
        tag(doc.paragraphs[0]._p.get_or_add_pPr(),"autoSpaceDN",val="0")
        doc.save(self.src)
        result = self.job("audit","out","--only","auto_space_dn")
        self.assertEqual(result["summary"],{"不符合":1})
        self.assertEqual(result["coverage"]["measured"],["auto_space_dn"])
        self.assertIn("doc_grid",result["coverage"]["excluded"])
        entry = load_json(self.base/"out/report.en.json")["checks"][0]
        self.assertIn("Read-only",entry["detail"])
        self.assertFalse(entry["actual"])

    def test_invalid_rules_fail_before_write(self):
        from wordskill.stylevalues import validate_rule
        for k,v in [("cell_vertical_align","both"),("auto_space_de",1),("cell_shading","accent1"),
                    ("tab_stops",[dict(position_pt=.03,align="right",leader="none")]),
                    ("paragraph_borders",{"top":dict(style="single",width_pt=1.02,color="auto",space_pt=0)}),
                    ("cell_borders",{"bar":dict(style="single",width_pt=1,color="auto",space_pt=0)})]:
            with self.subTest(key=k), self.assertRaises(ValueError):
                validate_rule({k:v})
        profile = self.learn(sample())
        with self.assertRaisesRegex(ValueError,"--cells"):
            override(profile,{"roles":{"body":{"cell_vertical_align":"top"}}})

    def test_native_table_double_writer_blocked(self):
        self.learn(sample(True))
        path = self.base/"native.json"
        path.write_text(json.dumps(dict(tables=dict(mode="three_line",apply=True,
                                                     tables={"1":{"headers":1}}))),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"三线表与单元格"):
            self.job("apply","blocked","--cells","1:1","--enable-native","--native",path)
        self.assertFalse((self.base/"blocked").exists())

    def test_grid_no_guess_across_sections(self):
        d = sample()
        d.add_section()
        self.learn(d)
        d.save(self.src)
        args = ("--require-coverage","doc_grid","--cells","1:1")
        report = self.job("audit","first",*args)
        self.assertIn("doc_grid",report["coverage"]["missing_required"])
        ok = self.job("audit","second",*args,"--match-sections")
        self.assertEqual(ok["coverage"]["missing_required"],[])
        self.assertIn("doc_grid",ok["coverage"]["measured"])

    def test_partial_verdict_surfaces_in_both_languages_and_strict_cli(self):
        import subprocess
        doc = sample()
        tag(doc.paragraphs[0].runs[0]._r.get_or_add_rPr(), "highlight", val="yellow")
        self.learn(doc)
        for name, batch, required, code in (("optional", False, False, 0),
                                             ("strict", False, True, 2), ("batch", True, True, 3)):
            folder = self.base/name
            cmd = [sys.executable, str(ROOT/"scripts/main.py")]
            if batch:
                cmd.append("--batch")
            cmd.extend(["audit", str(self.src), "--profile", str(self.profile), "--cells", "1:1",
                        "--strict", "--out", str(folder)])
            if required:
                cmd.extend(["--require-coverage","highlight"])
            result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode,code,result.stderr)
            summary = load_json(folder/"summary.json")
            self.assertEqual(summary["warning_codes"],["coverage.partial"])
            self.assertEqual(summary["zh"]["verdict"],json.loads(result.stdout)["verdict"])
            for lang, suffix, expected in (("zh","","证据不足" if required else "范围内通过（部分属性未核验）"),
                                           ("en",".en","Insufficient evidence" if required else
                                            "Passed in scope (some properties unverified)")):
                self.assertEqual(summary[lang]["verdict"],expected)
                self.assertEqual(load_json(folder/f"report{suffix}.json")["verdict"],expected)
                html = (folder/f"report{suffix}.html").read_text(encoding="utf8")
                self.assertIn(expected,html)
                self.assertIn('role="alert"',html)
                self.assertIn("highlight",html.split("<header>")[1].split("<dl>")[0])
            self.assertNotIn("highlight",json.dumps(summary))

    def test_legacy_inventory_warning_is_distinct_from_native_only(self):
        from wordskill import storage
        p = self.learn(sample())
        del p["inventory"]
        old = self.base/"old"
        storage.save(old,p,{})
        result = call("audit",self.src,"--profile",old,"--cells","1:1","--out",self.base/"legacy")
        self.assertEqual(result["verdict"],"范围内通过（旧模板缺少属性清单）")
        self.assertEqual(result["warning_codes"],["coverage.legacy"])
        self.assertIn("legacy profile",load_json(self.base/"legacy/report.en.json")["verdict"])
        required = call("audit",self.src,"--profile",old,"--cells","1:1","--out",self.base/"must",
                        "--require-coverage","paragraph_shading")
        self.assertEqual(required["verdict"],"证据不足")
        native = call("audit",self.src,"--all-checks","--out",self.base/"native")
        self.assertNotIn("coverage.legacy",native.get("warning_codes",[]))
        self.assertEqual(load_json(self.base/"native/coverage.json")["template_inventory"],"not_applicable")

    def test_scope_mandatory_and_exclusions_are_disjoint(self):
        self.learn(sample(True))
        args = ("--only","paragraph_shading","--roles","body")
        for i,extra in enumerate(((),("--require-coverage","cell_shading"))):
            result = self.job("audit",str(i),*args,*extra)
            info = result["coverage"]
            self.assertFalse(set(info["excluded"]) & (set(info["measured"])|set(info["unverified"])))
            self.assertIn("cell_shading",info["excluded_by_role"]["custom-t1-head"])
            self.assertEqual(info["missing_required"],["cell_shading"] if i else [])
            self.assertEqual(info["unverified"],info["missing_required"])
            self.assertEqual("cell_shading" in info["excluded"],i==0)
            self.assertEqual(result["verdict"],"未通过")

    def test_mirror_omitted_explicit_off_and_bad_value(self):
        d = sample()
        tag(d.settings.element,"mirrorMargins")
        self.learn(d)
        for name,val,status in (("absent",None,"未实测"),("off","off","不符合"),
                                ("invalid","?","未实测"),("on","1","通过")):
            d = sample()
            if val is not None:
                tag(d.settings.element,"mirrorMargins",val=val)
            d.save(self.src)
            previous = self.src
            for i in range(3):
                folder = name+str(i)
                result = self.job("apply",folder,"--cells","1:1",src=previous)
                row = next(x for x in result["checks"] if x["code"]=="document.mirror_margins")
                self.assertEqual(row["status"],status)
                self.assertIn("镜像页边距",row["detail"])
                self.assertEqual(result["change_count"],0)
                previous = self.base/folder/"formatted.docx"
                self.assertEqual(parts(previous)["word/settings.xml"],parts(self.src)["word/settings.xml"])

    def test_extra_tabs_remain_untouched_for_three_passes(self):
        self.learn(sample(True))
        d = sample()
        tag(tag(d.paragraphs[0]._p.get_or_add_pPr(),"tabs"),"tab",pos=940,val="left")
        d.save(self.src)
        previous = self.src
        for i in range(3):
            result = self.job("apply",str(i),"--only","tab_stops",src=previous)
            self.assertEqual(result["verdict"],"需复核")
            self.assertEqual(result["change_count"],0)
            self.assertIn("模板之外",result["checks"][0]["detail"])
            previous = self.base/str(i)/"formatted.docx"
            self.assertEqual(parts(self.src)[MAIN],parts(previous)[MAIN])
