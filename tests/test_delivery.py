"""Fault injection, preservation of OOXML payloads and repeated CLI runs."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import BytesIO, TextIOWrapper
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from docx import Document
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import main, parser, run
from wordskill import storage, engine
from wordskill.package import W,M,R,guard,parse,read_package


class Preservation(unittest.TestCase):
    def setUp(self):
        self.doc = parse(f"""<w:document xmlns:w="{W[1:-1]}" xmlns:m="{M[1:-1]}" xmlns:r="{R[1:-1]}">
        <w:body><w:p>
        <w:bookmarkStart w:id="8" w:name="Keep"/>
        <w:r><w:t>Sample</w:t></w:r><w:bookmarkEnd w:id="8"/>
        <w:hyperlink w:anchor="Keep"><w:r><w:t>Jump</w:t></w:r></w:hyperlink>
        <w:r><w:drawing><img r:embed="rId1"/></w:drawing></w:r>
        <m:oMath><m:f><m:num><m:r><m:t>x</m:t></m:r></m:num>
        <m:den><m:r><m:t>y</m:t></m:r></m:den></m:f></m:oMath>
        </w:p></w:body></w:document>""".encode())

    def test_formula_operator_and_structure(self):
        result=deepcopy(self.doc)
        result.find(".//"+M+"f").tag=M+"rad"
        with self.assertRaises(ValueError):
            guard({}, {}, self.doc,result,True)

    def test_anchors_and_drawing_targets(self):
        for tag,attr,val in [(W+"hyperlink",W+"anchor","Other"),("img",R+"embed","rId2"),
                             (W+"bookmarkStart",W+"id","22")]:
            with self.subTest(tag=tag):
                result=deepcopy(self.doc)
                result.find(".//"+tag).set(attr,val)
                with self.assertRaises(ValueError):
                    guard({}, {}, self.doc,result,False)

    def test_original_relationship_cannot_be_redirected(self):
        name="word/_rels/document.xml.rels"
        rel=b'<Relationships><Relationship Id="rId1" Target="media/a.png" Type="image"/></Relationships>'
        with self.assertRaises(ValueError):
            guard({name:rel},{name:rel.replace(b"a.png",b"b.png")},self.doc,self.doc,True)

    def test_additional_relationship_is_permitted(self):
        name="word/_rels/document.xml.rels"
        rel=b'<Relationships><Relationship Id="rId1" Target="media/a.png" Type="image"/></Relationships>'
        extra=b'<Relationship Id="rId2" Target="footer1.xml" Type="footer"/>'
        guard({name:rel},{name:rel.replace(b"</Relationships>",extra+b"</Relationships>")},self.doc,self.doc,True)


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.src=self.base/"Résumé 中文.docx"
        d=Document()
        d.add_heading("Chapter 1 Introduction",1)
        d.add_paragraph("A naïve café – Größe, 中文.")
        d.add_table(2,2)
        d.save(self.src)
        self.dest=self.base/"result"

    def command(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def test_legacy_console_json(self):
        raw=BytesIO()
        stream=TextIOWrapper(raw,encoding="cp1252",errors="strict")
        with redirect_stdout(stream):
            status=main(["inspect",str(self.src),"--out",str(self.dest)])
            stream.flush()
        self.assertEqual(status,0)
        self.assertEqual(json.loads(raw.getvalue().decode("cp1252"))["folder"],str(self.dest))

    def test_redirected_legacy_help(self):
        cli=Path(__file__).resolve().parents[1]/"scripts/main.py"
        result=subprocess.run([sys.executable,str(cli),"apply","--help"],capture_output=True,
                              env=dict(os.environ,PYTHONIOENCODING="cp1252"))
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn("--profile",result.stdout.decode("utf-8"))

    def test_redirected_json_is_utf8_even_on_gbk_host(self):
        cli=Path(__file__).resolve().parents[1]/"scripts/main.py"
        target=self.base/"结果"
        result=subprocess.run([sys.executable,str(cli),"inspect",str(self.src),"--out",str(target)],
                              capture_output=True,env=dict(os.environ,PYTHONIOENCODING="gbk"))
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["folder"],str(target))

    def test_short_copy_does_not_commit(self):
        def truncate(src,dst,*args):
            dst.write(src.read(1))
        with patch.object(storage.shutil,"copyfileobj",truncate):
            with self.assertRaises(OSError):
                self.command("inspect",self.src,"--out",self.dest)
        self.assertFalse(self.dest.exists())

    def test_regional_paper_and_unicode_roundtrip(self):
        from docx.shared import Mm
        for name,w,h,heading in [("English US",215.9,279.4,"Chapter 1 Scope"),
                                 ("Deutsch",210,297,"Kapitel 1 Einführung"),
                                 ("Singapore",210,297,"范围与方法 Methods")]:
            with self.subTest(name=name):
                d=Document()
                d.sections[0].page_width=Mm(w)
                d.sections[0].page_height=Mm(h)
                d.add_heading(heading,1)
                d.add_paragraph("Café – Straße €1.234,56 • S$1,234.56 中文")
                path=self.base/(name+".docx")
                d.save(path)
                self.command("learn",path,"--library",self.base/"lib","--name",name,"--version","v1")
                profile=self.base/"lib"/name/"v1"
                source=self.src
                for i in range(3):
                    target=self.base/(name+str(i))
                    result=self.command("apply",source,"--profile",profile,"--layout","--out",target)
                    saved=target/"formatted.docx"
                    doc=Document(saved)
                    self.assertAlmostEqual(doc.sections[0].page_width.mm,w,delta=0.03)
                    self.assertAlmostEqual(doc.sections[0].page_height.mm,h,delta=0.03)
                    self.assertEqual([p.text for p in doc.paragraphs],[p.text for p in Document(self.src).paragraphs])
                    if i:
                        self.assertEqual(result["change_count"],0)
                        self.assertEqual(read_package(source)[0],read_package(saved)[0])
                    source=saved

    def test_publish_interruption_and_retry(self):
        for failure in (KeyboardInterrupt(),OSError("disk full")):
            with self.subTest(reason=type(failure).__name__):
                target=self.base/type(failure).__name__
                def fail_copy(src,dst,*args,**kwargs):
                    dst.write(src.read(2))
                    raise failure
                with patch.object(storage.shutil,"copyfileobj",fail_copy):
                    with self.assertRaises(type(failure)):
                        self.command("inspect",self.src,"--out",target)
                self.assertFalse(target.exists())
                self.assertFalse(list(self.base.glob(".wordskill-*")))
                self.command("inspect",self.src,"--out",target)
                self.assertTrue((target/"inspection.json").is_file())

    def test_destination_created_by_another_job(self):
        with self.assertRaises((ValueError,FileExistsError)):
            with storage.fresh_dir(self.dest) as folder:
                (folder/"hello").write_bytes(b"new")
                self.dest.mkdir()
                (self.dest/"other").write_bytes(b"keep")
        self.assertEqual((self.dest/"other").read_bytes(),b"keep")
        self.assertFalse((self.dest/"hello").exists())

    def test_corrupt_reopened_native_output_cannot_ship(self):
        plan=self.base/"plan.json"
        storage.dump(plan,{"tables":{"apply":True,"tables":{"1":{"headers":1}}}})
        original=self.src.read_bytes()
        def damaged(path,parts,root):
            changed=deepcopy(root)
            changed.find(".//"+W+"t").text="lost"
            from wordskill.package import write_package
            write_package(path,dict(parts),changed)
        with patch.object(engine,"write_package",damaged):
            with self.assertRaises(ValueError):
                self.command("apply",self.src,"--native",plan,"--enable-native","--out",self.dest)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.src.read_bytes(),original)

    def test_flags_cannot_rewrite_body_text_even_before_save(self):
        plan=self.base/"plan.json"
        storage.dump(plan,{"tables":{"apply":True,"tables":{"1":{"headers":1}}}})
        original=engine.native.run
        def accidental(parts,root,rows,options,apply=False):
            if apply: root.find(".//"+W+"t").text="lost"
            return original(parts,root,rows,options,apply)
        with patch.object(engine.native,"run",accidental):
            with self.assertRaises(ValueError):
                self.command("apply",self.src,"--native",plan,"--enable-native","--out",self.dest)
        self.assertFalse(self.dest.exists())

    def test_english_chapter_not_double_numbered(self):
        plan=self.base/"plan.json"
        storage.dump(plan,{"numbering":{"apply":True,"mode":"decimal","include_unnumbered":True}})
        self.command("apply",self.src,"--native",plan,"--enable-native","--out",self.dest)
        root=read_package(self.dest/"formatted.docx")[1]
        self.assertIsNone(root.find(".//"+W+"numPr"))
        self.assertTrue(any(r["status"]=="待复核" for r in storage.load_json(self.dest/"report.json")["checks"]))

    def test_no_op_preserves_package_identity_even_after_time_or_compression_changes(self):
        from zipfile import ZipFile,ZipInfo
        plan=self.base/"table.json"
        storage.dump(plan,{"tables":{"apply":True,"tables":{"1":{"headers":1,"cant_split":True}}}})
        self.command("apply",self.src,"--native",plan,"--enable-native","--out",self.dest)
        repacked=self.base/"uncompressed.docx"
        with ZipFile(repacked,"x") as archive:
            for key,value in read_package(self.dest/"formatted.docx")[0].items():
                archive.writestr(ZipInfo(key,(2001,1,1,0,0,0)),value)
        for n in range(2):
            dest=self.base/("again"+str(n))
            result=self.command("apply",repacked,"--native",plan,"--enable-native","--out",dest)
            self.assertEqual(result["change_count"],0)
            self.assertEqual(read_package(repacked)[2],read_package(dest/"formatted.docx")[2])
            repacked=dest/"formatted.docx"

    def test_three_identical_runs_native(self):
        plan=self.base/"plan.json"
        storage.dump(plan,{"sections":{"apply":True,"sections":{"1":{"footer_page":True,"start":1}}},
                           "tables":{"apply":True,"tables":{"1":{"headers":1,"cant_split":True}}}})
        source=self.src
        for i in range(3):
            dest=self.base/str(i)
            result=self.command("apply",source,"--native",plan,"--enable-native","--out",dest)
            saved=dest/"formatted.docx"
            if i:
                self.assertEqual(result["change_count"],0)
                self.assertEqual(read_package(source)[0],read_package(saved)[0])
            else:self.assertGreater(result["change_count"],0)
            source=saved
