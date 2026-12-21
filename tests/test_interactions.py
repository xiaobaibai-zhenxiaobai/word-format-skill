"""Cross-module regressions on a generated manuscript, including reopen."""
from pathlib import Path
from itertools import combinations
import sys
import tempfile
import unittest
from docx import Document
from docx.shared import Pt
from docx.oxml import OxmlElement

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser, run
from wordskill import storage
from wordskill.package import W, read_package, xml
from wordskill.native.field_utils import instr, raw
from wordskill.styles import Styles


def manuscript(path):
    d = Document()
    d.add_paragraph("练习封面")
    d.add_heading("第1章 测试",1)
    p = d.add_paragraph("见表1-10，见式（1-10），相关研究")
    p.add_run("[1]。")
    p.add_run("保留强调").italic = True
    offset = p.text.index("[1]")
    q = d.add_paragraph()
    math = OxmlElement("m:oMath")
    r = OxmlElement("m:r")
    t = OxmlElement("m:t")
    t.text = "x+y"
    r.append(t)
    math.append(r)
    q._p.append(math)
    q.add_run("（1-10）")
    d.add_paragraph("表1-10 样本")
    tbl = d.add_table(6,2)
    for i,row in enumerate(tbl.rows):
        row.cells[0].text = "对象" if not i else "A"+str(i)
        row.cells[1].text = "值" if not i else str(i*10)
    d.add_paragraph("参考文献")
    d.add_paragraph("[1] 张甲. 测试方法[J]. 示例学报, 2024, 1(1): 1-5.")
    d.save(path)
    return dict(
        numbering=dict(apply=True,mode="chapter"),
        sections=dict(apply=True,break_before=[2],sections={"2":dict(header="{chapter}",footer_page=True,
                      start=1,margins_cm={"left":3,"right":2})}),
        captions=dict(apply=True),
        equations=dict(apply=True),
        tables=dict(apply=True,mode="three_line",tables={"1":{"headers":1,"split_before":[4]}}),
        bibliography=dict(apply=True,native=True,spans={"3":[[offset,offset+3,"[1]"]]}))


class Interactions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base/"input.docx"
        self.plan = manuscript(self.src)
        self.out = self.base/"out"

    def apply(self, plan, *extra):
        storage.dump(self.base/"plan.json",plan)
        before = self.src.read_bytes()
        cmd = ["apply",self.src,"--native",self.base/"plan.json","--enable-native","--out",self.out,*extra]
        run(parser().parse_args(list(map(str,cmd))))
        self.assertEqual(self.src.read_bytes(),before)
        self.report = storage.load_json(self.out/"report.json")
        self.parts,self.root,_ = read_package(self.out/"formatted.docx")
        self.ps = self.root.find(W+"body").findall(W+"p")
        self.tables = self.root.find(W+"body").findall(W+"tbl")

    def test_all_six_with_precise_citation(self):
        self.apply(self.plan)
        self.assertFalse([r for r in self.report["checks"] if r["code"]=="BIB.GUARD"])
        body = next(p for p in self.ps if raw(p).startswith("见表"))
        self.assertIn("REF Bib_",instr(body))
        self.assertIn("REF ThTable",instr(body))
        self.assertIn("REF ThEq",instr(body))
        self.assertEqual(raw(body),"见表1-1，见式（1-1），相关研究[1]。保留强调")
        self.assertIsNotNone(body[-1].find(W+"rPr/"+W+"i"))
        self.assertEqual(len(self.tables),2)
        self.assertEqual(len(list(self.root.iter(W+"sectPr"))),2)
        self.assertIn("REF ThTable",instr(next(p for p in self.ps if raw(p).startswith("续表"))))
        ids = [n.get(W+"id") for n in self.root.iter(W+"bookmarkStart")]
        self.assertEqual(len(ids),3)
        self.assertEqual(len(set(ids)),3)
        nums = [n.get(W+"val") for n in self.root.iter(W+"numId")]
        self.assertEqual(len(set(nums)),2)
        self.assertTrue(any("STYLEREF" in v.decode() for k,v in self.parts.items() if k.startswith("word/header")))
        self.assertTrue(any("PAGE" in v.decode() for k,v in self.parts.items() if k.startswith("word/footer")))
        sec = self.root.find(W+"body/"+W+"sectPr")
        margin = sec.find(W+"pgMar")
        width = int(sec.find(W+"pgSz").get(W+"w"))-sum(int(margin.get(W+s)) for s in ("left","right","gutter"))
        self.assertEqual(int(self.root.find(".//"+W+"tabs/"+W+"tab").get(W+"pos")),width//2)
        self.assertIn("BIB.LIVE",[r["code"] for r in self.report["checks"] if r["status"]=="通过"])
        self.assertFalse([r for r in self.report["checks"] if r["status"]=="不符合"])

    def test_pairwise_native_and_readonly_recheck(self):
        from wordskill import native
        from wordskill.roles import classify
        for pair in combinations(self.plan,2):
            with self.subTest(pair=pair):
                parts,root,_=read_package(self.src)
                rows,_=classify(root,Styles(parts))
                selected={k:self.plan[k] for k in pair}
                before=xml(root),parts.copy()
                native.run(parts,root,rows,selected,apply=False)
                self.assertEqual(before,(xml(root),parts))
                changes=native.run(parts,root,rows,selected,apply=True)
                self.assertEqual({r["module"] for r in changes if r["status"]=="已修复"},set(pair))
                self.assertFalse([r for r in changes if r["code"]=="BIB.GUARD"])
                plan=native.recheck(selected,changes)
                self.assertFalse(any(x["apply"] for x in plan.values()))
                before=xml(root),parts.copy()
                rows,_=classify(root,Styles(parts))
                results=native.run(parts,root,rows,plan,apply=False)
                self.assertEqual(before,(xml(root),parts))
                self.assertFalse([r for r in results if r["status"] in ("不符合","待复核")])

    def test_custom_heading_dependency_is_checked_before_removing_manual_chapter(self):
        from docx.enum.style import WD_STYLE_TYPE
        d=Document(self.src)
        s=d.styles.add_style("Custom chapter",WD_STYLE_TYPE.PARAGRAPH)
        s.base_style=d.styles["Heading 1"]
        d.paragraphs[1].style=s
        d.save(self.src)
        with self.assertRaisesRegex(ValueError,"bind_heading"):
            self.apply(self.plan)
        self.assertFalse(self.out.exists())

    def test_custom_heading_binding_explicitly_enabled(self):
        from docx.enum.style import WD_STYLE_TYPE
        d=Document(self.src)
        s=d.styles.add_style("Custom chapter",WD_STYLE_TYPE.PARAGRAPH)
        s.base_style=d.styles["Heading 1"]
        d.paragraphs[1].style=s
        d.save(self.src)
        self.plan["numbering"]["bind_heading"]=True
        self.apply(self.plan)
        self.assertTrue(any("REF ThEq" in instr(p) for p in self.ps))
        self.assertTrue(any("REF ThTable" in instr(p) for p in self.ps))

    def test_generated_recheck_is_stable_and_read_only(self):
        self.apply(self.plan)
        doc=self.out/"formatted.docx"
        before=doc.read_bytes()
        dest=self.base/"audit"
        args=["audit",doc,"--native",self.out/"recheck-native.json","--map",self.out/"result-map.json","--out",dest]
        run(parser().parse_args(list(map(str,args))))
        self.assertEqual(before,doc.read_bytes())
        self.assertEqual(storage.load_json(dest/"report.json")["checks"],self.report["checks"])
        self.assertFalse((dest/"formatted.docx").exists())

    def test_three_line_replacement_keeps_cell_rules(self):
        profile, evidence = storage.learn(dict(paragraphs=[], sections=[], review=[], source_sha256=""),
                                          "example","v1","generic")
        storage.override(profile,{"roles":{"custom-t1-head":{"bold":True}}})
        storage.save(self.base/"profile",profile,evidence)
        plan = {"tables":self.plan["tables"]}
        plan["tables"]["tables"]["1"].pop("split_before")
        self.apply(plan,"--profile",self.base/"profile","--cells","1:1")
        cells = self.tables[0].find(W+"tr").findall(W+"tc")
        self.assertTrue(all(Styles(self.parts).sample(c.find(W+"p")).get("bold") for c in cells))
        self.assertFalse(any(r["code"]=="style.bold" and r["status"]!="通过" for r in self.report["checks"]))

    def test_protect_mixed_sizes_in_three_line_table(self):
        d = Document(self.src)
        p = d.tables[0].cell(1,0).paragraphs[0]
        p.runs[0].font.size = Pt(11)
        p.add_run("备注").font.size = Pt(8)
        d.save(self.src)
        self.apply({"tables":dict(apply=True,mode="three_line",tables={"1":{"font_pt":10}})})
        p = self.tables[0].findall(W+"tr")[1].find(W+"tc/"+W+"p")
        self.assertEqual([s.get(W+"val") for s in p.iter(W+"sz")],["22","16"])
        self.assertTrue(any(r["module"]=="tables" and r["status"]=="待复核" for r in self.report["checks"]))

    def test_no_ref_rewrite_inside_multi_paragraph_field(self):
        d = Document(self.src)
        p = d.paragraphs[2]
        for kind in ("begin","separate"):
            field = OxmlElement("w:fldChar")
            field.set(W+"fldCharType",kind)
            d.paragraphs[1].add_run()._r.append(field)
        field = OxmlElement("w:fldChar")
        field.set(W+"fldCharType","end")
        p.add_run()._r.append(field)
        d.save(self.src)
        self.apply({k:self.plan[k] for k in ("captions","equations")})
        self.assertNotIn("REF Th",instr(self.ps[2]))
        self.assertTrue(any(r["status"]=="待复核" for r in self.report["checks"]))

    def test_existing_list_in_ancestor_is_not_replaced(self):
        from docx.enum.style import WD_STYLE_TYPE
        d = Document(self.src)
        middle = d.styles.add_style("Middle",WD_STYLE_TYPE.PARAGRAPH)
        middle.base_style = d.styles["List Number"]
        leaf = d.styles.add_style("Leaf",WD_STYLE_TYPE.PARAGRAPH)
        leaf.base_style = middle
        d.paragraphs[1].style = leaf
        d.save(self.src)
        self.apply({"numbering":self.plan["numbering"]})
        self.assertEqual(raw(self.ps[1]),"第1章 测试")
        self.assertFalse(list(self.ps[1].iter(W+"numPr")))

    def test_inherited_bibliography_numbering_is_not_replaced(self):
        d = Document(self.src)
        d.paragraphs[-1].style = "List Number"
        d.save(self.src)
        self.apply({"bibliography":self.plan["bibliography"]})
        self.assertTrue(raw(self.ps[-1]).startswith("[1]"))
        self.assertFalse(list(self.ps[-1].iter(W+"numPr")))
        self.assertTrue(any(x["code"]=="BIB.GUARD" for x in self.report["checks"]))

    def test_split_must_not_retarget_a_later_cell_selection(self):
        d = Document(self.src)
        d.add_table(2,1).cell(0,0).text = "second"
        d.save(self.src)
        profile, evidence = storage.learn(dict(paragraphs=[], sections=[], review=[], source_sha256=""),
                                          "example","v1","generic")
        storage.override(profile,{"roles":{"custom-t2-head":{"bold":True}}})
        storage.save(self.base/"profile",profile,evidence)
        with self.assertRaisesRegex(ValueError,"表号"):
            self.apply({"tables":self.plan["tables"]},"--profile",self.base/"profile","--cells","2:1")
        self.assertFalse(self.out.exists())

    def test_keep_mixed_sizes_in_notes(self):
        from wordskill.native import run as native_run
        from wordskill.package import parse
        parts,root,_=read_package(self.src)
        for kind in ("footnote","endnote"):
            parts["word/"+kind+"s.xml"]=f"""<w:{kind}s xmlns:w="{W[1:-1]}">
                <w:{kind} w:id="1"><w:p>
                <w:r><w:rPr><w:sz w:val="24"/></w:rPr><w:t>A</w:t></w:r>
                <w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:t>B</w:t></w:r>
                </w:p><w:p><w:r><w:t>C</w:t></w:r></w:p></w:{kind}></w:{kind}s>""".encode()
        result = native_run(parts,root,[],{"sections":{"apply":True,"notes":{"font_pt":9}}},True)
        for name in ("word/footnotes.xml","word/endnotes.xml"):
            tree=parse(parts[name])
            self.assertEqual([s.get(W+"val") for s in tree.iter(W+"sz")],["24","16","18"])
            self.assertTrue(any(x["location"]==name and x["status"]=="待复核" for x in result))

    def test_cell_alignment_cannot_undo_table_header(self):
        profile, evidence = storage.learn(dict(paragraphs=[], sections=[], review=[], source_sha256=""),
                                          "example","v1","generic")
        storage.override(profile,{"roles":{"custom-t1-head":{"align":"right"}}})
        storage.save(self.base/"profile",profile,evidence)
        plan = {"tables":self.plan["tables"]}
        plan["tables"]["tables"]["1"].pop("split_before")
        with self.assertRaisesRegex(ValueError,"三线表"):
            self.apply(plan,"--profile",self.base/"profile","--cells","1:1")
        self.assertFalse(self.out.exists())
