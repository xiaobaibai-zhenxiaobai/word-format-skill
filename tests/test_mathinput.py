import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill.package import W, M, read_package, write_package
from wordskill import mathinput as mi

NS = "http://www.w3.org/1998/Math/MathML"
INTEGRAL = f"""<math xmlns="{NS}" display="block">
<mrow><msubsup><mo>∫</mo><mn>0</mn><mi>∞</mi></msubsup>
<mfrac><msqrt><mi>α</mi></msqrt><msup><mi>x</mi><mn>2</mn></msup></mfrac>
<mi>d</mi><mi>x</mi></mrow></math>"""


def have_sheet():
    try:
        mi._stylesheet()
    except (ValueError, RuntimeError):
        return False
    return True


def text(p,s):
    ET.SubElement(ET.SubElement(p,W+"r"),W+"t").text = s


class MathInputTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.source = Path(t.name) / "example.mml"
        self.source.write_text(INTEGRAL,encoding="utf-8")
        self.root = ET.Element(W+"document")
        self.body = ET.SubElement(self.root,W+"body")
        self.para = ET.SubElement(self.body,W+"p")
        self.pr = ET.SubElement(self.para,W+"pPr")
        text(self.para,"{{e")
        text(self.para,"q}}")

    def call(self):
        return mi.insert_math({}, self.root, "{{eq}}", self.source)

    @unittest.skipUnless(have_sheet(), "Office MML2OMML.XSL required")
    def test_integral(self):
        record = self.call()
        self.assertEqual(record[0]["status"],"已修复")
        self.assertEqual(record[1]["status"],"待复核")
        self.assertIs(self.para[0], self.pr)
        self.assertEqual(self.para[1].tag, M+"oMath")
        self.assertFalse(self.para.findall(W+"r"))
        for k in ("rad","f","sSup","nary"):
            self.assertIsNotNone(self.para.find(".//"+M+k))

    @unittest.skipUnless(have_sheet(), "Office MML2OMML.XSL required")
    def test_package_round_trip(self):
        import docx
        a = self.source.with_suffix(".docx")
        b = self.source.with_name("out.docx")
        d = docx.Document()
        d.add_paragraph("original")
        d.add_paragraph("{{eq}}")
        d.save(a)
        parts, root, digest = read_package(a)
        mi.insert_math(parts,root,"{{eq}}",self.source)
        write_package(b, parts, root)
        self.assertEqual(read_package(a)[2], digest)
        self.assertEqual(docx.Document(b).paragraphs[0].text,"original")
        p = read_package(b)[1]
        self.assertEqual(len(list(p.iter(M+"oMath"))),1)

    def test_ambiguous_target(self):
        text(ET.SubElement(self.body,W+"p"),"{{eq}}")
        with self.assertRaises(ValueError):
            self.call()

    def test_protected_target(self):
        ET.SubElement(self.para,W+"bookmarkStart")
        with self.assertRaises(ValueError):
            self.call()

    def test_inside_field(self):
        f = ET.Element(W+"p")
        self.body.insert(0,f)
        ET.SubElement(ET.SubElement(f,W+"r"),W+"fldChar").set(W+"fldCharType","begin")
        with self.assertRaises(ValueError):
            self.call()

    def test_reject_external_data_and_malformed(self):
        for body in ("<mfrac><mi>x</mi></mfrac>", '<mi href="http://invalid">2</mi>',
                     "<bad>x</bad>", "<annotation>source</annotation>"):
            self.source.write_text(f'<math xmlns="{NS}">{body}</math>',encoding="utf-8")
            with self.assertRaises(ValueError):
                self.call()
        self.source.write_text(f'<!DOCTYPE math><math xmlns="{NS}"><mi>x</mi></math>',encoding="utf-8")
        with self.assertRaises(ValueError):
            self.call()

    def test_missing_tool_does_not_change_source(self):
        before = ET.tostring(self.root)
        with patch.dict("os.environ", {}, clear=True), self.assertRaises(RuntimeError):
            self.call()
        self.assertEqual(before,ET.tostring(self.root))

    def test_tex_safety_and_dependency(self):
        self.source = self.source.with_suffix(".tex")
        for expr in (r"\input{foo}",r"\write18{test}",r"\newcommand{x}{abc}","$a+b$"):
            self.source.write_text(expr,encoding="utf-8")
            with self.assertRaises(ValueError):
                self.call()
        self.source.write_text(r"\frac{1}{2}",encoding="utf-8")
        with patch.dict(sys.modules,{"latex2mathml.converter": None}), self.assertRaises(RuntimeError):
            self.call()


if __name__ == "__main__":
    unittest.main()
