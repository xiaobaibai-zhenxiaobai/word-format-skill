"""Synthetic tests. No Office installation, real templates or personal data required."""
import sys
import unittest
from pathlib import Path

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from wordskill.styles import Styles, validate_rule

NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W = '{' + NS + '}'


def paragraph(body):
    return ET.fromstring(f'<w:p xmlns:w="{NS}">{body}</w:p>')


def styles(body):
    return Styles({"word/styles.xml": f'<w:styles xmlns:w="{NS}">{body}</w:styles>'.encode()})


class TestStyles(unittest.TestCase):
    def test_effective(self):
        s = styles("""
          <w:docDefaults><w:rPrDefault><w:rPr><w:i/><w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults>
          <w:style w:type="paragraph" w:styleId="Base">
            <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr>
            <w:rPr><w:b/><w:rFonts w:eastAsia="宋体"/></w:rPr>
          </w:style>
          <w:style w:type="paragraph" w:styleId="H" w:default="1">
            <w:name w:val="章节"/><w:basedOn w:val="Base"/><w:rPr><w:sz w:val="28"/></w:rPr>
          </w:style>
          <w:style w:type="character" w:styleId="C"><w:rPr><w:rFonts w:ascii="Times"/><w:b/></w:rPr></w:style>""")
        p = paragraph('<w:pPr><w:rPr><w:sz w:val="80"/></w:rPr></w:pPr>'
                      '<w:r><w:rPr><w:rStyle w:val="C"/><w:sz w:val="22"/></w:rPr><w:t>A</w:t></w:r>')
        self.assertEqual(s.level(p), 2)
        self.assertEqual(s.name(p), "章节")
        self.assertEqual(s.sample(p), dict(keep_next=True, bold=False, italic=True,
                                           font_latin="Times", font_east_asia="宋体", size_pt=11))
        self.assertEqual(s.explain(p)["italic"][0]["source"], "docDefaults")
        self.assertEqual(s.check(p, {"bold": True}, True)[0]["status"], "待复核")

    def test_no_known_defaults(self):
        s = Styles({})
        p = paragraph('<w:r><w:t>A</w:t></w:r>')
        self.assertEqual(s.sample(p), {})
        self.assertEqual(s.check(p, {"bold": False})[0]["status"], "待复核")
        self.assertEqual(s.check(p, {"bold": False}, True)[0]["status"], "已修复")
        self.assertIs(s.sample(p)["bold"], False)

    def test_independent_style(self):
        p = paragraph('<w:r><w:rPr><w:b/><w:sz w:val="26"/><w:highlight w:val="red"/></w:rPr>'
                      '<w:t>A</w:t></w:r>')
        original = ET.tostring(p)
        s = Styles({})
        self.assertEqual(s.check(p, {"bold": False})[0]["status"], "待复核")
        self.assertEqual(ET.tostring(p), original)
        s.check(p, {"bold": False}, True)
        self.assertEqual(ET.tostring(p), original.replace(b'<w:b/>', b'<w:b w:val="0"/>'))
        changed = ET.tostring(p)
        s.check(p, {"size_pt": 9}, True)
        self.assertEqual(ET.tostring(p), changed.replace(b'"26"', b'"18"'))

    def test_char_mixture(self):
        p = paragraph('<w:r><w:t>A</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>B</w:t></w:r>')
        s = Styles({})
        saved = ET.tostring(p)
        self.assertNotIn("bold", s.sample(p))
        self.assertEqual(s.check(p, {"bold": False}, True)[0]["status"], "待复核")
        self.assertEqual(ET.tostring(p), saved)

    def test_native(self):
        root = ET.fromstring(f"""<w:body xmlns:w="{NS}" xmlns:m="urn:math">
          <w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r></w:p>
          <w:p>
           <w:r><w:t>Result</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>
           <w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:t>1</w:t></w:r>
           <w:r><w:drawing/></w:r><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>
           <w:hyperlink><w:r><w:t>link</w:t></w:r></w:hyperlink>
           <w:r><w:t>text</w:t></w:r>
          </w:p>
        </w:body>""")
        p = root[-1]
        protected = [ET.tostring(c) for c in p[:-1]]
        s = Styles({})
        r = s.check(p, {"bold": True, "size_pt": 12}, True)
        self.assertEqual([a['status'] for a in r], ["已修复"] * 2)
        self.assertEqual([ET.tostring(c) for c in p[:-1]], protected)

    def test_round_trip(self):
        s = Styles({})
        p = paragraph('<w:pPr><w:sectPr/></w:pPr><w:r><w:t>A</w:t></w:r>')
        for rule in (dict(line_rule="exact", line_pt=19.5, before_pt=3, after_pt=6, left_pt=2,
                          right_pt=4, first_line_pt=-3, align="both", keep_next=True, keep_lines=True,
                          widow_control=False, page_break_before=False, bold=True, italic=False, size_pt=10.5,
                          underline="single", color="00ABCD", char_spacing_pt=0.2, scale_pct=95,
                          font_east_asia="宋体", font_latin="Times"),
                     dict(before_lines=1, after_lines=0, first_line_chars=2, left_chars=1,
                          right_chars=-1, line_multiple=1.5, line_rule="auto")):
            first = s.check(p, rule, True)
            self.assertTrue(all(r['status'] == "已修复" for r in first), first)
            saved = ET.tostring(p)
            again = s.check(p, rule, True)
            self.assertTrue(all(r['status'] == "通过" for r in again), again)
            self.assertEqual(ET.tostring(p), saved)
            self.assertEqual(p[0][-1].tag, W + 'sectPr')

    def test_validation(self):
        for bad in ({"bold": 1}, {"unknown": 1}, {"color": "red"}, {"size_pt": 10.1},
                    {"line_pt": 18, "line_multiple": 1.5}, {"align": []}, {"size_pt": float('nan')}):
            with self.assertRaises(ValueError):
                validate_rule(bad)

    def test_style_cycle(self):
        s = styles('<w:style w:styleId="H"><w:name w:val="Heading 5"/><w:basedOn w:val="H"/></w:style>')
        p = paragraph('<w:pPr><w:pStyle w:val="H"/></w:pPr>')
        self.assertEqual(s.level(p), 5)
        ET.SubElement(p[0], W + "outlineLvl").set(W + "val", "9")
        self.assertIsNone(s.level(p))


if __name__ == "__main__":
    unittest.main()
