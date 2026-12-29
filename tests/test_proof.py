"""No Word or customer files needed. Tiny, valid synthetic PDF fixtures."""
import importlib.util
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill import proof


def write_pdf(path, streams, width=500, font="Helvetica", suffix=""):
    kids = " ".join(f"{4+i*2} 0 R" for i in range(len(streams)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(streams)} /Kids [{kids}] >>",
        f"<< /Type /Font /Subtype /Type1 /BaseFont /{font} >>",
    ]
    for i, stream in enumerate(streams):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} 700] "
                       f"/Resources << /Font << /F 3 0 R >> >> /Contents {5+i*2} 0 R >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    data = "%PDF-1.4\n"
    table = ["0000000000 65535 f "]
    for i, val in enumerate(objects, 1):
        table.append(f"{len(data):010d} 00000 n ")
        data += f"{i} 0 obj\n{val}\nendobj\n"
    start = len(data)
    data += f"xref\n0 {len(table)}\n" + "\n".join(table) + "\n"
    data += f"trailer\n<< /Size {len(table)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n{suffix}"
    path.write_bytes(data.encode("ascii"))
    return path


def sample(text="private-test", offset=80):
    return f"BT /F 12 Tf {offset} 580 Td ({text}) Tj 0 -24 Td (next line) Tj ET"


@unittest.skipUnless(all(importlib.util.find_spec(k) for k in ("PIL","numpy","pypdfium2")),
                     "optional PDF packages are not installed")
class ProofTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.a, self.b = Path(t.name)/"a.pdf", Path(t.name)/"b.pdf"
        write_pdf(self.a, [sample()])

    def test_split_reference_at_line_end_is_a_page_risk(self):
        for label in ("Figure", "Table", "Equation", "Abb.", "Tabelle", "Figura", "Tableau"):
            with self.subTest(label=label):
                write_pdf(self.a,[f"BT /F 12 Tf 330 580 Td (See {label} 5-) Tj -260 -22 Td (1 for details.) Tj ET"])
                split=[r for r in proof.scan_pdf(self.a) if r["code"]=="VIS.reference_wrap"]
                self.assertEqual(len(split),1)
                self.assertEqual((split[0]["page"],split[0]["status"]),(1,"待复核"))
                self.assertNotIn("details",str(split))

    def test_unrelated_number_or_column_does_not_trigger_wrap(self):
        for words,dx,dy,line in (("Year 2023-",-260,-22,"2024"),
                                  ("See Figure 5-1",-260,-22,"1 test"),
                                  ("See Figure 5-",-260,-98,"1 test"),
                                  ("See Figure 5-",0,-22,"1 test"),
                                  ("See Figure 5-",-260,-22,"Next item"),
                                  ("See Table 5.",-260,-22,"1 test")):
            with self.subTest(words=words,dx=dx,dy=dy,line=line):
                write_pdf(self.a,[f"BT /F 12 Tf 330 580 Td ({words}) Tj {dx} {dy} Td ({line}) Tj ET"])
                self.assertNotIn("VIS.reference_wrap",{r["code"] for r in proof.scan_pdf(self.a)})

    def test_punctuation_on_same_baseline_is_not_an_orphan(self):
        write_pdf(self.a,["BT /F 16 Tf 70 90 Td (Finished.) Tj ET"])
        self.assertNotIn("VIS.tail",{r["code"] for r in proof.scan_pdf(self.a)})

    def test_actual_short_last_line_is_still_flagged(self):
        write_pdf(self.a,["BT /F 16 Tf 70 130 Td (Finished) Tj 0 -40 Td (A.) Tj ET"])
        self.assertIn("VIS.tail",{r["code"] for r in proof.scan_pdf(self.a)})

    def test_ordinary(self):
        self.assertEqual([x["status"] for x in proof.scan_pdf(self.a)], ["通过"])

    def test_field_blank_vector_and_edge(self):
        write_pdf(self.b, ["", sample("Error! Bookmark not defined."), "100 120 64 24 re f", sample(offset=-10)])
        rows = proof.scan_pdf(self.b)
        codes = {x["code"] for x in rows}
        self.assertTrue({"VIS.blank","VIS.field","VIS.nontext","VIS.edge"} <= codes)
        self.assertNotIn("private-test", str(rows))
        self.assertEqual({x["page"] for x in rows}, {1,2,3,4})

    def test_not_independent(self):
        self.b.write_bytes(self.a.read_bytes())
        self.assertEqual(proof.compare_pdf(self.a, self.b)[0]["status"], "未实测")

    def test_bytes_differ_stable_output(self):
        write_pdf(self.b, [sample()], suffix="%test\n")
        self.assertEqual(proof.compare_pdf(self.a, self.b)[0]["status"], "通过")

    def test_shift_font_and_pages(self):
        write_pdf(self.b, [sample(offset=110), sample()], font="Courier")
        rows = proof.compare_pdf(self.a, self.b)
        self.assertEqual([x["status"] for x in rows], ["待复核", "待复核"])
        for key in ("字体","偏移","墨迹"):
            self.assertIn(key, rows[0]["actual"])
        self.assertIn("增页", rows[1]["actual"])

    def test_text_and_size(self):
        write_pdf(self.b, [sample("different")], width=600)
        row = proof.compare_pdf(self.a, self.b)[0]
        self.assertIn("纸张", row["actual"])
        self.assertIn("字符", row["actual"])
        self.assertNotIn("different", str(row))

    def test_corrupt(self):
        self.b.write_bytes(b"not pdf")
        with self.assertRaises(ValueError):
            proof.scan_pdf(self.b)


class NativeBridgeTest(unittest.TestCase):
    def test_field_preflight(self):
        from lxml import etree as ET
        from wordskill.package import W
        root = ET.Element(W+"document")
        left = ET.SubElement(root,W+"instrText")
        right = ET.SubElement(root,W+"instrText")
        parts = {"word/document.xml":b""}
        left.text = "HYPERLINK "
        right.text = '"https://link.example.test"'
        proof._preflight(parts, root)
        left.text = " INCLU"
        right.text = "DETEXT example.txt"
        with self.assertRaises(ValueError):
            proof._preflight(parts,root)
        left.text = right.text = ""
        field = ET.SubElement(root,W+"fldSimple")
        field.set(W+"instr"," DATABASE ")
        with self.assertRaises(ValueError):
            proof._preflight(parts,root)

    def test_reopen_record(self):
        state = dict(pages=3,stable=True,version="16",fields=dict(errors=1,unresolved=1,locked=0),
                     spans=[dict(number=1,first=1,last=3,rows=[5,11])])
        rows = proof._word_records(state, 4)
        self.assertEqual([r["status"] for r in rows], ["待复核"]*3)
        self.assertIn("5、11", rows[2]["actual"])

    def test_dont_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            x = Path(folder) / "source.docx"
            x.write_bytes(b"original")
            with self.assertRaises(FileExistsError):
                proof.convert_word(x,x)
            self.assertEqual(x.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
