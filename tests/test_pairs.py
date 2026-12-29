"""Portable tests use real PDF bytes. The desktop/UNO calls alone are simulated."""
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from contextlib import redirect_stdout

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"scripts"))
sys.path.insert(0,str(HERE))
from test_proof import write_pdf,sample
from main import main,parser,run
from wordskill import pairs,proof,portability,report


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8")


class Pairs(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.doc=Document()
        self.doc.styles["Normal"].font.name="Helvetica"
        self.doc.add_paragraph("Word evidence sample A")
        self.src=self.home/"one.docx"
        self.doc.save(self.src)
        self.original=self.src.read_bytes()

    def call(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def make(self,folder="delivery",renderer="word",pages=1,src=None,suffix=None):
        def render(source,path,delivery,**kwargs):
            self.assertNotEqual(source,self.src)
            self.assertEqual(source.read_bytes(),(src or self.src).read_bytes())
            write_pdf(path,[sample("local-PDF-text")]*pages,suffix=renderer if suffix is None else suffix)
            delivery.update(toc_lines=[],positions=[],tables=[])
            key="WORD.reopen" if renderer=="word" else "LO.layout"
            return [report.record("visual-qa",key,"test","通过",pages,pages)]
        renderer_path="wordskill.proof.render_word" if renderer=="word" else "wordskill.libreoffice.render"
        out=self.home/folder
        with patch(renderer_path,render),patch("wordskill.pairs.platform.system",return_value=pairs.RENDERERS[renderer]):
            return out,self.call("finish",src or self.src,"--renderer",renderer,"--render","--trusted",
                                 "--deliver","--strict","--out",out)

    def test_deliver_requires_trust_and_explicit_render(self):
        for opts in ((),("--trusted",),("--render",)):
            with self.assertRaises(ValueError):
                self.call("finish",self.src,"--out",self.home/"test","--deliver",*opts)
        self.assertFalse((self.home/"test").exists())

    def test_no_edit_copy_hash_binding_and_unembedded_warning(self):
        out,result=self.make()
        self.assertEqual((out/"formatted.docx").read_bytes(),self.original)
        self.assertEqual(self.src.read_bytes(),self.original)
        self.assertEqual(result["change_count"],0)
        self.assertEqual(result["delivery"],"draft_review_required")
        self.assertEqual(result["verdict"],"需复核")
        m=read(out/"delivery.json")
        self.assertEqual(m["mobile"],"not_tested")
        self.assertEqual(m["cross_platform"],"not_tested")
        self.assertEqual(m["source_sha256"],digest(self.src))
        self.assertEqual(m["files"],{k:digest(out/k) for k in pairs.FILES})
        for name in ("compatibility.json","pagination.json"):
            data=read(out/name)
            self.assertEqual(data["source_sha256"],digest(self.src))
            self.assertEqual(data["pdf_sha256"],digest(out/"proof.pdf"))
        env=read(out/"compatibility.json")
        self.assertIn("Helvetica",env["pdf"]["unembedded"])
        self.assertEqual(env["absent_families"],[])
        self.assertEqual(env["pdf"]["pages"],1)
        self.assertEqual(self.call("verify-pair",out)["integrity"],"verified")
        self.assertIn("draft", (out/"delivery.txt").read_text(encoding="utf-8"))
        self.assertNotIn("See report.json for the original note",str(read(out/"report.en.json")))
        for name in ("compatibility.json","delivery.json","summary.json","report.json","report.en.json"):
            content=(out/name).read_text(encoding="utf-8")
            for marker in ("local-PDF-text","Word evidence sample A",self.home.name):
                self.assertNotIn(marker,content)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["verify-pair",str(out),"--strict"]),2)
            self.assertEqual(main(["--batch","verify-pair",str(out),"--strict"]),3)

    def test_pair_verification_rejects_any_swapped_member(self):
        out,_=self.make()
        for filename in pairs.FILES:
            path=out/filename
            raw=path.read_bytes()
            path.write_bytes(raw+b" ")
            with self.subTest(filename=filename),self.assertRaises(ValueError):
                pairs.verify(out)
            path.write_bytes(raw)
        (out/"proof.pdf").unlink()
        with self.assertRaises((ValueError,OSError)):
            pairs.verify(out)

    def test_extra_office_files_are_ambiguous_but_notes_do_not_affect_verification(self):
        out,_=self.make()
        (out/"notes.txt").write_text("private notes",encoding="utf8")
        self.assertEqual(pairs.verify(out)["integrity"],"verified")
        for name in ("earlier.PDF","before.docx","temp.DOC","other.DocM","source.dotx"):
            extra=out/name
            extra.write_bytes(b"earlier")
            with self.subTest(name=name),self.assertRaises(ValueError):
                pairs.verify(out)
            self.assertEqual(extra.read_bytes(),b"earlier")
            extra.unlink()

    def test_corrupt_pair_even_if_manifest_file_digest_updated(self):
        out,_=self.make()
        write_pdf(out/"proof.pdf",[sample("stale")])
        manifest=read(out/"delivery.json")
        manifest["files"]["proof.pdf"]=digest(out/"proof.pdf")
        save(out/"delivery.json",manifest)
        with self.assertRaises(ValueError):
            pairs.verify(out)

    def test_edited_verdict_or_renderer_is_rejected(self):
        out,_=self.make()
        m=read(out/"delivery.json")
        for replacement in [dict(verdict="范围内通过",status="checked_in_scope"),
                            dict(renderer="libreoffice",platform="Linux"),dict(mobile="tested"),
                            dict(source_sha256="0"*64),dict(schema="other")]:
            save(out/"delivery.json",dict(m,**replacement))
            with self.assertRaises(ValueError):
                pairs.verify(out)

    def test_missing_or_interrupted_pdf_never_leaves_a_delivery(self):
        def fail(src,pdf,delivery):
            pdf.write_bytes(b"%PDF")
            raise KeyboardInterrupt()
        out=self.home/"retry"
        with patch("wordskill.proof.render_word",fail), self.assertRaises(KeyboardInterrupt):
            self.call("finish",self.src,"--render","--trusted","--deliver","--out",out)
        self.assertFalse(out.exists())
        self.assertEqual(self.original,self.src.read_bytes())
        self.assertFalse(list(self.home.glob(".wordskill-*")))
        self.make("retry")
        with self.assertRaises(ValueError):
            self.make("retry")

    def test_late_pdf_change_aborts_delivery(self):
        original=portability.inspect
        def drift(parts,root,pdf,*args):
            observed=original(parts,root,pdf,*args)
            pdf.write_bytes(b"changed")
            return observed
        with patch.object(portability,"inspect",drift), self.assertRaises(ValueError):
            self.make()
        self.assertFalse((self.home/"delivery").exists())

    def test_same_engine_and_mutated_source_do_not_prove_compatibility(self):
        left,_=self.make("w")
        copy,_=self.make("w2")
        self.doc.add_paragraph("different")
        src=self.home/"changed.docx"
        self.doc.save(src)
        right,_=self.make("l","libreoffice",src=src)
        for other in (left,copy,right):
            with self.assertRaises(ValueError):
                self.call("compat",left,other,"--out",self.home/"check")
        self.assertFalse((self.home/"check").exists())

    def test_compare_does_not_promote_drafts_or_identical_pdf(self):
        a,_=self.make("word")
        b,_=self.make("writer","libreoffice",suffix="word")
        out=self.home/"compare"
        result=self.call("compat",a,b,"--out",out)
        self.assertNotIn(result["verdict"],report.PASS_VERDICTS)
        codes={r["code"]:r["status"] for r in read(out/"report.json")["checks"]}
        self.assertEqual(codes["COMP.same"],"未实测")
        self.assertEqual(codes["PAIR.inputs"],"待复核")
        self.assertEqual(read(out/"comparison.json")["mobile"],"not_tested")

    def test_comparison_separates_physical_pages_printed_labels_and_missing_evidence(self):
        word,_=self.make("word")
        writer,_=self.make("writer","libreoffice")
        def table_data(offset,labels):
            def entry(i,value):
                return dict(index=i,toc_page=1+offset,physical_page=i+1+offset,label=value,
                            number=i,status="verified" if value else "unverified")
            return {"toc":[entry(i,label) for i,label in enumerate(labels,1)],
                    "tables":[dict(number=1,first=4+offset,last=5+offset)],"sources":[]}
        word_rows=table_data(0,["i","2","3","4","5"])
        writer_rows=table_data(1,["i","1","3",None])
        for n,(a,b,first,second) in enumerate(((word,writer,word_rows,writer_rows),
                                               (writer,word,writer_rows,word_rows))):
            out=self.home/("compare"+str(n))
            with patch.object(pairs,"_series",side_effect=[first,second]):
                self.call("compat",a,b,"--out",out)
            data=read(out/"comparison.json")
            self.assertEqual(data["toc"]["different"],[1,2,3,4,5])
            self.assertEqual(data["toc_labels"]["changed"],[dict(index=2,word="2",libreoffice="1")])
            self.assertEqual(data["toc_labels"]["compared"],3)
            self.assertEqual(data["toc_labels"]["unverified"],[4,5])
            self.assertEqual(data["toc"]["different_by_field"]["physical_page"],[1,2,3,4,5])
            for name in ("report.json","report.en.json"):
                row=next(r for r in read(out/name)["checks"] if r["code"]=="PAIR.toc_labels")
                self.assertIn(row["status"],("待复核","Manual review"))
                self.assertTrue(row["detail"])
                self.assertNotIn("See report.json",row["detail"])

    def test_page_drift_is_a_mismatch(self):
        a,_=self.make("w")
        b,_=self.make("l","libreoffice",pages=2)
        out=self.home/"compare"
        result=self.call("compat",a,b,"--out",out)
        self.assertEqual(result["verdict"],"未通过")
        self.assertEqual(read(out/"comparison.json")["pages"],[1,2])
        self.assertTrue(any(c["code"]=="PAIR.pages" and c["status"]=="Mismatch"
                            for c in read(out/"report.en.json")["checks"]))

    def test_two_identical_missing_fonts_do_not_count_as_font_success(self):
        self.doc.styles["Normal"].font.name="Example Missing Font"
        self.doc.save(self.src)
        a,_=self.make("word")
        b,_=self.make("writer","libreoffice")
        out=self.home/"compare"
        self.call("compat",a,b,"--out",out)
        data=read(out/"comparison.json")
        for engine in ("word","libreoffice"):
            self.assertIn("Example Missing Font",data["font_review"][engine]["absent"])
        codes={c["code"]:c["status"] for c in read(out/"report.json")["checks"]}
        self.assertEqual(codes["PAIR.fonts"],"待复核")
        self.assertNotIn("See report.json",str(read(out/"report.en.json")))

    def test_toc_same_unverified_rows_are_never_green(self):
        a,_=self.make("word")
        b,_=self.make("writer","libreoffice")
        out=self.home/"compare"
        with patch.object(pairs,"_series",return_value={"toc":[dict(index=1,status="unverified")]}):
            self.call("compat",a,b,"--out",out)
        codes={c["code"]:c["status"] for c in read(out/"report.json")["checks"]}
        self.assertEqual(codes["PAIR.toc"],"待复核")

    def test_html_draft_status_both_languages(self):
        out,_=self.make()
        for name,label in (("report.html","仅供复核"),("report.en.html","DRAFT")):
            self.assertIn(label,(out/name).read_text("utf8").split("<dl>")[0])

    def test_expected_pdf_font_is_checked_during_delivery(self):
        def render(source,path,delivery,**kwargs):
            write_pdf(path,[sample("local-PDF-text")])
            delivery.update(toc_lines=[],positions=[],tables=[])
            return [report.record("visual-qa","WORD.reopen","test","通过",1,1)]
        out=self.home/"checked"
        with patch("wordskill.proof.render_word",render),patch("wordskill.pairs.platform.system",return_value="Windows"):
            self.call("finish",self.src,"--render","--trusted","--deliver","--out",out,
                      "--expect-font","Helvetica","--expect-font","NotInstalled")
        self.assertEqual([r["status"] for r in read(out/"report.json")["checks"] if r["code"]=="VIS.font"],
                         ["通过","待复核"])
        with self.assertRaises(ValueError):
            self.call("finish",self.src,"--expect-font","Helvetica","--out",self.home/"bad")

    def test_recheck_pair_separates_reference_risk_from_file_hashes(self):
        from wordskill.native.field_utils import field,new
        self.doc.add_paragraph("See Table 9.")
        p=self.doc.add_paragraph("Table ")
        p._p.append(new("bookmarkStart",name="ThTable3",id=7))
        p.add_run("1-")
        p._p.extend(field("SEQ ThTableC1","1"))
        p._p.append(new("bookmarkEnd",id=7))
        p.add_run(" Values")
        self.doc.add_table(2,1)
        self.doc.save(self.src)
        with patch("wordskill.quality.references",return_value=[]):
            a,_=self.make("old")
            b,_=self.make("old2","libreoffice")
        old=digest(a/"delivery.json")
        result=self.call("verify-pair",a)
        self.assertEqual(result["integrity"],"verified")
        self.assertIn("QA.unbound_references",result["reference_alerts"])
        self.assertEqual(result["delivery"],"draft_review_required")
        self.assertEqual(old,digest(a/"delivery.json"))
        out=self.home/"compare"
        self.call("compat",a,b,"--out",out)
        codes={c["code"]:c["status"] for c in read(out/"report.json")["checks"]}
        self.assertEqual(codes["PAIR.references"],"待复核")

    def test_font_aliases_are_not_substring_matches(self):
        for a,b in (("宋体","ABCDEF+SimSun"),("Microsoft YaHei","微软雅黑"),("Arial","Arial-BoldMT"),
                    ("Times New Roman","TimesNewRomanPS-ItalicMT"),("SimHei","黑体")):
            self.assertEqual(portability.family(a),portability.family(b))
        self.assertNotEqual(portability.family("Arial"),portability.family("ArialNarrow"))
        self.assertNotEqual(portability.family("SimSun"),portability.family("NSimSun"))

    def test_localized_chinese_family_and_distinct_substitutes(self):
        for chinese,ps in (("华文行楷","STXingkai"),("华文细黑","STXihei"),("华文宋体","STSong"),
                           ("华文中宋","STZhongsong"),("华文楷体","STKaiti"),("华文仿宋","STFangsong"),
                           ("华文彩云","STCaiyun"),("华文琥珀","STHupo"),("华文隶书","STLiti"),
                           ("华文新魏","STXinwei")):
            self.assertEqual(portability.family(chinese),portability.family("ABCDEF+"+ps))
        for chinese,other in (("华文宋体","SimSun"),("华文行楷","KaiTi"),("华文楷体","KaiTi"),
                              ("华文仿宋","FangSong"),("华文行楷","MicrosoftYaHei-Bold")):
            self.assertNotEqual(portability.family(chinese),portability.family(other))

    def test_east_asian_font_names_keep_proportional_and_fixed_variants_distinct(self):
        for a,b in (("ＭＳ 明朝","MS Mincho"),("ＭＳ ゴシック","MS-Gothic"),
                    ("MS ゴシック","MS Gothic"),("ＭＳ Ｐゴシック","MS-PGothic"),
                    ("ＭＳ Ｐ明朝","MS PMincho"),("맑은 고딕","MalgunGothic-Bold"),
                    ("幼圆","YouYuan"),("隶书","LiSu")):
            self.assertEqual(portability.family(a),portability.family(b))
        for a,b in (("ＭＳ ゴシック","MS-PGothic"),("ＭＳ 明朝","MS-PMincho"),
                    ("ＭＳ 明朝","MicrosoftYaHei"),("ＭＳ ゴシック","MS UI Gothic"),
                    ("맑은 고딕","MS Gothic"),("隶书","STLiti")):
            self.assertNotEqual(portability.family(a),portability.family(b))

    def test_embedded_postscript_name_and_actual_font_substitution(self):
        from wordskill.package import read_package
        run=self.doc.add_paragraph().add_run("题名")
        run._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"),"华文行楷")
        self.doc.save(self.src)
        parts,root,_=read_package(self.src)
        for observed,missing in (("STXingkai",[]),("MicrosoftYaHei-Bold",["华文行楷"])):
            checks=[]
            actual=dict(pages=1,east_asian_pages=1,embedded=["Helvetica",observed],
                        unembedded=[],unknown_pages=[])
            with patch.object(portability,"_pdf_fonts",return_value=actual):
                result=portability.inspect(parts,root,None,"word",checks)
            self.assertEqual(result["absent_families"],missing)
            row=next(c for c in checks if c["code"]=="PORT.families")
            self.assertEqual(row["status"],"待复核" if missing else "通过")

    def test_writer_table_defaults_need_a_separate_resave_check(self):
        from wordskill.package import read_package
        t=self.doc.add_table(2,2)
        mar=OxmlElement("w:tblCellMar")
        node=OxmlElement("w:left")
        node.set(qn("w:type"),"dxa")
        node.set(qn("w:w"),"100")
        mar.append(node)
        t._tbl.tblPr.append(mar)
        self.doc.save(self.src)
        parts,root,_=read_package(self.src)
        for renderer in ("word","libreoffice"):
            checks=[]
            with patch.object(portability,"_pdf_fonts",return_value=dict(
                    pages=1,east_asian_pages=0,embedded=["Helvetica"],unembedded=[],unknown_pages=[])):
                data=portability.inspect(parts,root,None,renderer,checks)
            if renderer=="libreoffice":
                self.assertEqual(data["table_defaults_requiring_resave_review"],[1])
                self.assertEqual([e["status"] for e in checks if e["code"]=="PORT.table_defaults"],["待复核"])
            else:
                self.assertNotIn("table_defaults_requiring_resave_review",data)

    def test_writer_non_top_section_needs_visual_check_even_with_matching_page_count(self):
        from wordskill.package import read_package
        from docx.enum.section import WD_SECTION
        self.doc.add_paragraph("First section")
        section=self.doc.add_section(WD_SECTION.NEW_PAGE)
        self.doc.add_paragraph("Release decision")
        node=OxmlElement("w:vAlign")
        section._sectPr.insert_element_before(node,"w:docGrid")
        actual=dict(pages=2,east_asian_pages=0,embedded=["Helvetica"],unembedded=[],unknown_pages=[])
        for align in ("center","bottom","top","both"):
            node.set(qn("w:val"),align)
            self.doc.save(self.src)
            parts,root,_=read_package(self.src)
            for engine in ("word","libreoffice"):
                checks=[]
                with patch.object(portability,"_pdf_fonts",return_value=actual):
                    data=portability.inspect(parts,root,None,engine,checks)
                risks=[r for r in checks if r["code"]=="PORT.vertical_alignment"]
                if align!="top" and engine=="libreoffice":
                    self.assertEqual([r["status"] for r in risks],["待复核"])
                    self.assertEqual(risks[0]["actual"],[2])
                    self.assertEqual(data["sections_requiring_alignment_review"],[2])
                else:
                    self.assertFalse(risks)

    def test_writer_section_line_numbering_transitions_without_warning_on_uniform_settings(self):
        from wordskill.package import read_package
        from docx.enum.section import WD_SECTION
        self.doc.add_paragraph("Numbered text")
        self.doc.add_section(WD_SECTION.NEW_PAGE)
        self.doc.add_paragraph("Second section")
        actual=dict(pages=2,east_asian_pages=0,embedded=["Helvetica"],unembedded=[],unknown_pages=[])
        def check(expected):
            self.doc.save(self.src)
            parts,root,_=read_package(self.src)
            for engine in ("word","libreoffice"):
                checks=[]
                with patch.object(portability,"_pdf_fonts",return_value=actual):
                    data=portability.inspect(parts,root,None,engine,checks)
                rows=[r for r in checks if r["code"]=="PORT.line_numbers"]
                if expected and engine=="libreoffice":
                    self.assertEqual([r["status"] for r in rows],["待复核"])
                    self.assertEqual(data["line_numbering_transitions"],[2])
                else:
                    self.assertFalse(rows)
        check(False)
        for i in range(2):
            n=OxmlElement("w:lnNumType")
            n.set(qn("w:countBy"),"1")
            self.doc.sections[i]._sectPr.insert_element_before(n,"w:cols","w:docGrid")
            check(i==0)
        n.set(qn("w:countBy"),"5")
        check(True)

    def test_custom_proofing_is_not_verified_by_pdf(self):
        from wordskill.package import read_package
        from docx.enum.style import WD_STYLE_TYPE
        s=self.doc.styles.add_style("Scoped",WD_STYLE_TYPE.CHARACTER)
        r=self.doc.add_paragraph().add_run("Batch reference")
        s.font.no_proof=True
        actual=dict(pages=1,east_asian_pages=0,embedded=["Helvetica"],unembedded=[],unknown_pages=[])
        for in_use,enabled in ((False,True),(True,True),(True,False)):
            if in_use:
                r.style=s
            s.font.no_proof=enabled
            self.doc.save(self.src)
            parts,root,_=read_package(self.src)
            checks=[]
            with patch.object(portability,"_pdf_fonts",return_value=actual):
                data=portability.inspect(parts,root,None,"libreoffice",checks)
            rows=[c for c in checks if c["code"]=="PORT.proofing"]
            if in_use and enabled:
                self.assertEqual([c["status"] for c in rows],["待复核"])
                self.assertEqual(data["custom_styles_with_disabled_proofing"],1)
            else:
                self.assertFalse(rows)

    def test_east_asian_text_lost_and_partial_font_match(self):
        r=self.doc.add_paragraph().add_run("中文字体")
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"),"宋体")
        self.doc.save(self.src)
        out,_=self.make()
        env=read(out/"compatibility.json")
        self.assertIn("宋体",env["absent_families"])
        self.assertEqual(env["docx"]["east_asian_runs"],1)
        checks=read(out/"report.json")["checks"]
        self.assertTrue(any(c["code"]=="PORT.east_asian" and c["status"]=="待复核" for c in checks))

    def test_layout_flags_float_fixed_height_and_columns(self):
        t=self.doc.add_table(2,2)
        t._tbl.tblPr.append(OxmlElement("w:tblpPr"))
        h=OxmlElement("w:trHeight")
        h.set(qn("w:hRule"),"exact")
        t.rows[0]._tr.get_or_add_trPr().append(h)
        self.doc.sections[0]._sectPr.find(qn("w:cols")).set(qn("w:num"),"2")
        self.doc.save(self.src)
        out,_=self.make()
        self.assertEqual(read(out/"compatibility.json")["layout_risks"],
                         {"fixed_row_height":1,"columns":1,"floating_tables":1})

    def test_identical_han_shapes_count_distinct_codepoints_only(self):
        image=np.full((60,60,3),255,dtype=np.uint8)
        image[10:30,10:30,:]=0
        image[12:28,12:28,:]=255
        buckets={}
        for i in range(30):
            proof._sample_glyph(image,(10,30,30,50),(0,0,60,60),0x4e00+i%6,buckets,np)
        self.assertEqual([len(v) for v in buckets.values()],[6])
        original=proof._inspect
        def probe(*args,**kwargs):
            return dict(original(*args,**kwargs),identical_glyphs=6)
        path=write_pdf(self.home/"sample.pdf",[sample()])
        with patch.object(proof,"_inspect",probe):
            self.assertEqual([(r["code"],r["status"]) for r in proof.scan_pdf(path)],[("VIS.glyphs","待复核")])
        self.assertFalse(any(r["code"]=="VIS.glyphs" for r in proof.scan_pdf(path)))
