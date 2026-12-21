"""Structural learning, scope checks, and exact table flag round trips."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from docx import Document
from docx.oxml import OxmlElement
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import run,parser
from wordskill.package import W,read_package
from wordskill.storage import load_bundle
from wordskill.structure import profile_structure


class Structures(unittest.TestCase):
    def fixture(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        d = Document()
        d.add_paragraph("示例")
        t = d.add_table(rows=3,cols=2)
        for i,r in enumerate(t.rows):
            props = r._tr.get_or_add_trPr()
            props.append(OxmlElement("w:cantSplit"))
            if i==0:
                props.append(OxmlElement("w:tblHeader"))
        n = OxmlElement("w:pgNumType")
        n.set(W+"fmt","upperRoman")
        n.set(W+"start","1")
        d.sections[0]._sectPr.append(n)
        d.save(root/"master.docx")
        return root

    def test_capture(self):
        root = self.fixture()
        run(parser().parse_args(["learn",str(root/"master.docx"),"--library",str(root),
                                 "--name","demo","--version","a","--capture-structure"]))
        p,e,_ = load_bundle(root/"demo/a")
        self.assertEqual(e["_structure"]["tables"][0]["header_rows"],1)
        self.assertEqual(p["native"]["tables"]["tables"],{"1":{"headers":1,"cant_split":True}})
        self.assertEqual(p["native"]["sections"]["sections"]["1"],{"page_format":"upperRoman","start":1})
        self.assertFalse(any(x.get("apply") for x in p["native"].values()))

    def test_header_gap(self):
        parts,root,_ = read_package(self.fixture()/"master.docx")
        t = root.find(W+"body/"+W+"tbl")
        t.findall(W+"tr")[2].find(W+"trPr").append(OxmlElement("w:tblHeader"))
        plan = profile_structure(parts,root)["suggested_native"]
        self.assertNotIn("headers",plan["tables"]["tables"]["1"])

    def test_cell_formatting(self):
        root = self.fixture()
        d = Document(root/"master.docx")
        d.tables[0].cell(0,0).paragraphs[0].add_run("月份").bold = True
        d.save(root/"template.docx")
        d.tables[0].cell(0,0).paragraphs[0].runs[0].bold = False
        d.save(root/"draft.docx")
        run(parser().parse_args(["learn",str(root/"template.docx"),"--library",str(root),
                                 "--name","demo","--version","a","--cells","1:1"]))
        run(parser().parse_args(["apply",str(root/"draft.docx"),"--out",str(root/"out"),
            "--profile",str(root/"demo/a"),"--cells","1:1","--roles","custom-t1-head","--only","bold"]))
        self.assertTrue(Document(root/"out/formatted.docx").tables[0].cell(0,0).paragraphs[0].runs[0].bold)
