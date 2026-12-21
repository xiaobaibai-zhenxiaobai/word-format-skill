import sys
import unittest
from pathlib import Path

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from wordskill.review import review, A, R, WP, W


def xml(body):
    return ET.fromstring(f"""<w:document xmlns:w="{W[1:-1]}" xmlns:wp="{WP[1:-1]}"
        xmlns:a="{A[1:-1]}" xmlns:r="{R[1:-1]}"><w:body>{body}
        <w:sectPr><w:pgSz w:w="12000" w:h="16000"/>
        <w:pgMar w:left="1000" w:right="1000" w:top="1000" w:bottom="1000"/></w:sectPr>
        </w:body></w:document>""")


def run(body, parts=None):
    doc = xml(body)
    saved = ET.tostring(doc)
    rows = [(i, p, "body", "") for i, p in enumerate(doc.find(W + "body").findall(W + "p"), 1)]
    records = review(parts or {}, doc, rows)
    assert saved == ET.tostring(doc)
    assert "SECRET" not in str(records)
    return records


class ReviewTests(unittest.TestCase):
    def test_anchors(self):
        anchor = """<wp:anchor><wp:positionH relativeFrom="page"><wp:posOffset>7300000</wp:posOffset>
          </wp:positionH><wp:positionV relativeFrom="margin"><wp:posOffset>36000</wp:posOffset>
          </wp:positionV><wp:extent cx="720000" cy="360000"/></wp:anchor>"""
        records = run("<w:p>" + anchor * 2 + "</w:p><w:p>" + anchor + "</w:p>")
        self.assertIn("超出纸面", records[0]["detail"])
        self.assertIn("投影相交", records[1]["detail"])
        self.assertNotIn("投影相交", records[2]["detail"])
        self.assertTrue(all(n["status"] == "待复核" for n in records))

    def test_inline(self):
        records = run("""<w:p><wp:inline><wp:extent cx="720000" cy="360000"/></wp:inline>
                         <wp:inline><wp:extent cx="7200000" cy="360000"/></wp:inline>
                         <w:txbxContent><w:p><w:r><w:t>SECRET</w:t></w:r></w:p></w:txbxContent></w:p>""")
        self.assertEqual([r["status"] for r in records], ["通过", "待复核", "待复核"])

    def test_section_size(self):
        records = run("""<w:p><w:pPr><w:sectPr><w:pgSz w:w="7000" w:h="12000"/>
          <w:pgMar w:left="1000" w:right="1000" w:top="1000" w:bottom="1000"/></w:sectPr></w:pPr>
          <wp:inline><wp:extent cx="3600000" cy="360000"/></wp:inline></w:p>
          <w:p><wp:inline><wp:extent cx="3600000" cy="360000"/></wp:inline></w:p>""")
        self.assertEqual([r["status"] for r in records], ["待复核", "通过"])

    def test_links(self):
        bad = run('<w:p><w:hyperlink w:anchor="SECRET"/></w:p>')
        self.assertEqual(bad[0]["status"], "不符合")
        good = run('<w:p><w:hyperlink w:anchor="SECRET"/><w:bookmarkStart w:id="1" w:name="SECRET"/>'
                   '<w:bookmarkEnd w:id="1"/></w:p>')
        self.assertEqual(good[0]["status"], "通过")

    def test_notes(self):
        part = {"word/footnotes.xml": f"""<w:footnotes xmlns:w="{W[1:-1]}">
          <w:footnote w:id="-1" w:type="separator"/><w:footnote w:id="1"/></w:footnotes>""".encode()}
        body = '<w:p><w:footnoteReference w:id="1"/></w:p>'
        self.assertEqual(run(body, part)[0]["status"], "通过")
        self.assertEqual(run(body)[0]["status"], "不符合")

    def test_picture_rels(self):
        parts = {"word/_rels/document.xml.rels": b"""<Relationships>
          <Relationship Type="urn:demo/image" Target="media/SECRET.jpg" Id="pic1"/>
          <Relationship Type="urn:demo/image" Target="https://SECRET/" TargetMode="External" Id="pic2"/>
        </Relationships>""", "word/media/SECRET.jpg": b"fixture"}
        body = '<w:p><a:blip r:embed="pic1"/><a:blip r:embed="pic2"/><a:blip r:embed="gone"/></w:p>'
        self.assertEqual([r["status"] for r in run(body, parts)], ["通过", "待复核", "不符合"])


if __name__ == "__main__":
    unittest.main()
