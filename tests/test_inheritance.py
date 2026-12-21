"""Inheritance and formatting isolation, using only synthetic OOXML."""
from pathlib import Path
import sys
import unittest
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill.package import W
from wordskill.styles import Styles
from wordskill.roles import classify
from wordskill.native.field_utils import list_info, settings


def element(tag, body):
    return ET.fromstring(f'<w:{tag} xmlns:w="{W[1:-1]}">{body}</w:{tag}>')


def cascade(base, direct="", middle="", leaf="", name="Leaf"):
    styles = element("styles",f"""
        <w:style w:type="paragraph" w:styleId="A">{base}</w:style>
        <w:style w:type="paragraph" w:styleId="B"><w:basedOn w:val="A"/>{middle}</w:style>
        <w:style w:type="paragraph" w:styleId="C"><w:name w:val="{name}"/>
        <w:basedOn w:val="B"/>{leaf}</w:style>""")
    doc = element("document",f"""<w:body><w:p><w:pPr><w:pStyle w:val="C"/>{direct}</w:pPr>
        <w:r><w:t>Sample</w:t></w:r></w:p></w:body>""")
    parts = {"word/styles.xml":ET.tostring(styles)}
    return parts, doc, doc[0][0]


NUMBER = '<w:pPr><w:numPr><w:ilvl w:val="2"/><w:numId w:val="4"/></w:numPr></w:pPr>'


class Cascade(unittest.TestCase):
    def test_inherited_list_through_propertyless_style(self):
        parts, root, p = cascade(NUMBER)
        self.assertEqual(list_info(p,settings(parts)), ("4","2"))

    def test_ordinary_inherited_list_is_not_body(self):
        parts, root, p = cascade(NUMBER)
        self.assertEqual(classify(root,Styles(parts))[0][0][2], "skip")

    def test_direct_level_with_inherited_number(self):
        parts, root, p = cascade(NUMBER,'<w:numPr><w:ilvl w:val="1"/></w:numPr>',middle="<w:pPr/>")
        self.assertEqual(list_info(p,settings(parts)), ("4","1"))

    def test_cancelled_list_is_ordinary(self):
        parts, root, p = cascade(NUMBER,'<w:numPr><w:numId w:val="0"/></w:numPr>')
        self.assertIsNone(list_info(p,settings(parts)))
        self.assertEqual(classify(root,Styles(parts))[0][0][2], "body")

    def test_explicit_body_level_overrides_heading_name(self):
        parts, root, p = cascade('<w:pPr><w:outlineLvl w:val="0"/></w:pPr>',
                                 '<w:outlineLvl w:val="9"/>',name="Heading 1")
        self.assertIsNone(Styles(parts).level(p))
        self.assertEqual(classify(root,Styles(parts))[0][0][2], "body")

    def test_cyclic_and_missing_ancestry_are_not_consensus(self):
        for ancestor in ("C","Missing"):
            with self.subTest(ancestor=ancestor):
                parts, root, p = cascade(f'<w:basedOn w:val="{ancestor}"/><w:rPr><w:b/></w:rPr>')
                st = Styles(parts)
                before = ET.tostring(p)
                self.assertNotIn("bold",st.sample(p))
                self.assertEqual(st.check(p,{"bold":False},True)[0]["status"], "待复核")
                self.assertEqual(ET.tostring(p),before)

    def test_toggle_then_direct_override(self):
        parts, root, p = cascade('<w:rPr><w:b/><w:i/></w:rPr>',middle='<w:rPr><w:b/></w:rPr>',
                                leaf='<w:rPr><w:i w:val="0"/></w:rPr>')
        st = Styles(parts)
        self.assertEqual(st.sample(p),{"bold":False,"italic":True})
        p[-1].insert(0,element("rPr",'<w:b/><w:i w:val="0"/>'))
        self.assertEqual(st.sample(p),{"bold":True,"italic":False})


class MixedRuns(unittest.TestCase):
    def test_distinct_theme_colours_are_not_both_missing(self):
        p = element("p","".join(f'<w:r><w:rPr><w:color w:val="000000" w:themeColor="{c}"/></w:rPr>'
                                f'<w:t>{c}</w:t></w:r>' for c in ("accent1","accent2")))
        before = ET.tostring(p)
        result = Styles({}).check(p,{"color":"112233"},True)
        self.assertEqual(ET.tostring(p),before)
        self.assertEqual(result[0]["status"],"待复核")

    def test_unresolved_theme_font_does_not_look_unset(self):
        p = element("p",'<w:r><w:rPr><w:rFonts w:asciiTheme="majorAscii"/></w:rPr><w:t>A</w:t></w:r>'
                        '<w:r><w:t>B</w:t></w:r>')
        before = ET.tostring(p)
        Styles({}).check(p,{"font_latin":"New"},True)
        self.assertEqual(ET.tostring(p),before)

    def test_unresolved_high_ansi_is_not_synced(self):
        p = element("p",'<w:r><w:rPr><w:rFonts w:ascii="A" w:hAnsiTheme="majorHAnsi"/></w:rPr><w:t>X</w:t></w:r>')
        Styles({}).check(p,{"font_latin":"New"},True)
        self.assertEqual(p[0][0][0].get(W+"hAnsiTheme"),"majorHAnsi")
        self.assertEqual(p[0][0][0].get(W+"ascii"),"New")

    def test_mixed_fonts_spacing_and_width_preserved(self):
        for key,prop,attr,a,b,goal in (
                ("font_latin","rFonts","ascii","Times","Consolas","Arial"),
                ("font_high_ansi","rFonts","hAnsi","A","B","C"),
                ("font_east_asia","rFonts","eastAsia","宋体","楷体","黑体"),
                ("char_spacing_pt","spacing","val","0","20",2),
                ("scale_pct","w","val","100","75",95)):
            with self.subTest(key=key):
                p = element("p","".join(f'<w:r><w:rPr><w:{prop} w:{attr}="{v}"/></w:rPr><w:t>{v}</w:t></w:r>'
                                        for v in (a,b)))
                st = Styles({})
                src = ET.tostring(p)
                self.assertNotIn(key,st.sample(p))
                result = st.check(p,{key:goal},True)
                self.assertEqual(ET.tostring(p),src)
                self.assertEqual(result[0]["status"],"待复核")

    def test_ascii_sync_does_not_disturb_mixed_high_ansi(self):
        p = element("p","".join(f'<w:r><w:rPr><w:rFonts w:ascii="A" w:hAnsi="{v}"/></w:rPr><w:t>{v}</w:t></w:r>'
                                for v in ("A","B")))
        st = Styles({})
        st.check(p,{"font_latin":"New"},True)
        self.assertEqual([n.get(W+"hAnsi") for n in p.iter(W+"rFonts")],["A","B"])
        self.assertEqual(st.sample(p)["font_latin"],"New")

    def test_mixed_weight_does_not_block_independent_size(self):
        p = element("p",'<w:r><w:rPr><w:b/></w:rPr><w:t>A</w:t></w:r><w:r><w:t>B</w:t></w:r>')
        result = Styles({}).check(p,{"bold":False,"size_pt":12},True)
        self.assertEqual([x["status"] for x in result],["待复核","已修复"])
        self.assertEqual(len(list(p.iter(W+"b"))),1)
        self.assertEqual(len(list(p.iter(W+"sz"))),2)
