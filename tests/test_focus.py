"""Selection-bound edits. Exercise the CLI, then inspect original ZIP members independently."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser,run
from wordskill import focus,selected_text,selected_tables
from wordskill.package import W,MAIN

TABLE = {"table_padding_top_pt":2,"table_padding_left_pt":4,"table_padding_bottom_pt":6,
         "table_padding_right_pt":8,"header_rows":1,"allow_break_across_pages":False}
CELL = {"cell_padding_top_pt":0,"cell_padding_left_pt":12,"cell_padding_bottom_pt":3,
        "cell_padding_right_pt":2.5}
ALPHA = dict(strike_mode="single",script_mode="superscript",caps_mode="all",
             underline_color="123456",text_shading="DDEEFF")
BETA = dict(strike_mode="double",script_mode="subscript",caps_mode="small")
TARGETS = {"a":{"paragraph":2,"start":4,"end":10},"b":{"paragraph":3,"start":4,"end":10},
           "t":{"table":1},"c":{"table":1,"row":2,"cell":2}}


def add(parent,tag,**options):
    n = OxmlElement("w:"+tag)
    for k,v in options.items():
        n.set(qn("w:"+k),str(v))
    parent.append(n)
    return n


def save_json(path,value):
    path.write_text(json.dumps(value),encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def get(root,tag):
    return root.find(".//"+W+tag)


def make(sample=False):
    d = Document()
    d.add_heading("1 Section",1)
    for i in range(2):
        p = d.add_paragraph()
        r = p.add_run("Pre sample end")
        rp = r._r.get_or_add_rPr()
        if sample:
            add(rp,"smallCaps" if i else "caps")
            add(rp,"dstrike" if i else "strike")
        if not i:
            u = add(rp,"u",val="double")
            if sample:
                u.set(W+"color","123456")
                add(rp,"shd",val="clear",fill="DDEEFF")
        if sample:
            add(rp,"vertAlign",val="subscript" if i else "superscript")
        p.add_run(" H").bold=True
        p.add_run("2").font.subscript=True
        p.add_run("O")
    t = d.add_table(4,2)
    for i,c in enumerate(t._cells):
        c.text = str(i+1)
    add(add(t.cell(0,0)._tc.get_or_add_tcPr(),"tcMar"),"left",type="dxa",w=0)
    if sample:
        for parent,tag,edges in ((t._tbl.tblPr,"tblCellMar",[2,4,6,8]),
                                 (t.cell(1,1)._tc.get_or_add_tcPr(),"tcMar",[0,12,3,2.5])):
            box = add(parent,tag)
            for side,v in zip(("top","left","bottom","right"),edges):
                add(box,side,type="dxa",w=round(v*20))
        for i,row in enumerate(t.rows):
            pr = row._tr.get_or_add_trPr()
            add(pr,"cantSplit")
            if not i:
                add(pr,"tblHeader")
    return d


class Focus(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.src=self.home/"source.docx"
        self.doc=make()
        self.doc.save(self.src)
        template=self.home/"template.docx"
        make(True).save(template)
        self.prof=self.learn(template,TARGETS,"one")
        self.plan=self.map(self.src,TARGETS)

    def call(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def map(self,src,targets):
        return save_json(src.with_suffix(".json"),dict(
            source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),targets=targets))

    def learn(self,src,targets,ver):
        return Path(self.call("learn",src,"--library",self.home,"--name","lib","--version",ver,
                              "--focus",self.map(src,targets))["profile"]).parent

    def revise(self,rules,ver="next"):
        patch_file=save_json(self.home/"patch.json",dict(focus=rules))
        return Path(self.call("revise",self.prof,"--name","lib","--library",self.home,
                              "--version",ver,"--rules",patch_file)["profile"]).parent

    def use(self,folder="out",*args,command="apply",src=None,plan=None,profile=None):
        return self.call(command,src or self.src,"--profile",profile or self.prof,
                         "--out",self.home/folder,"--focus",plan or self.plan,*args)

    def refresh(self,targets=TARGETS):
        self.doc.save(self.src)
        self.plan=self.map(self.src,targets)

    def test_all_24_settings_in_one_profile_share_text_paragraph_and_style_safely(self):
        local=self.doc.styles.add_style("LocalLabel",WD_STYLE_TYPE.CHARACTER)
        local.font.name="Arial"
        p=self.doc.paragraphs[1]
        p.runs[0].style=local
        sec=self.doc.sections[0]._sectPr
        ln=OxmlElement("w:lnNumType")
        ln.set(W+"countBy","1")
        sec.insert_element_before(ln,"w:cols","w:docGrid")
        destinations=dict(TARGETS,gap={"paragraph_format":2},page={"section":1},
                          proof={"style_id":"LocalLabel","confirm_paragraphs":[2]})
        self.refresh(destinations)
        box=dict(style="single",color="127B62",width_pt=1,space_pt=1)
        extra=dict(a=dict(text_border=box),gap=dict(before_auto=True,after_auto=True,suppress_line_numbers=True),
                   page=dict(page_vertical_align="center"),proof=dict(style_no_proof=True))
        profile=self.revise(extra)
        self.assertEqual(read(profile/"profile.json")["focus"]["a"],dict(ALPHA,text_border=box))
        original=self.src.read_bytes()
        original_text=[p.text for p in self.doc.paragraphs]
        cells=[c.text for c in self.doc.tables[0]._cells]
        self.assertEqual(self.use("check",command="audit",profile=profile)["summary"],{"不符合":24})
        source,plan=self.src,self.plan
        result_bytes=[]
        for i in range(3):
            name="combined"+str(i)
            status=self.use(name,"--require-coverage",",".join(sorted(focus.KEYS)),
                            src=source,plan=plan,profile=profile)
            self.assertEqual(status["change_count"],24 if i==0 else 0)
            self.assertEqual(status["summary"],{"通过":24})
            source=self.home/name/"formatted.docx"
            plan=self.home/name/"result-focus.json"
            result_bytes.append(source.read_bytes())
            self.assertEqual(read(self.home/name/"coverage.json")["measured"],sorted(focus.KEYS))
            after=Document(source)
            self.assertEqual([q.text for q in after.paragraphs],original_text)
            self.assertEqual([c.text for c in after.tables[0]._cells],cells)
            fragments=after.paragraphs[1].runs
            self.assertEqual([r.style.style_id for r in fragments[:3]],["LocalLabel"]*3)
            self.assertTrue(after.styles["LocalLabel"].font.no_proof)
            self.assertEqual([r.text for r in fragments if get(r._r,"bdr") is not None],["sample"])
            self.assertEqual([r.text for r in fragments if r.font.subscript],["2"])
        self.assertEqual(len(set(result_bytes)),1)
        self.assertEqual(original,self.src.read_bytes())

    def test_public_property_index_is_complete_and_separates_scopes(self):
        result=self.call("capabilities")
        rows=result["word_properties"]
        counts=result["parameter_counts"]
        self.assertEqual(counts,dict(writable=34,page=10,focus=21,total=65))
        self.assertEqual(len(rows),67)
        self.assertEqual(set(result["focus_word_properties"]),
                         {k for k,r in rows.items() if r["scope"]=="focus"})
        for scope in ("writable","page","focus"):
            keys={k for row in rows.values() if row["scope"]==scope for k in row["keys"]}
            self.assertEqual(keys,set(result["catalog"][scope]))
        self.assertEqual(rows["ParagraphFormat.LineSpacing"]["keys"],["line_pt","line_multiple"])
        self.assertEqual(rows["Font.StrikeThrough"]["mode"],"single")
        self.assertEqual(rows["Font.DoubleStrikeThrough"]["mode"],"double")
        self.assertEqual(rows["Cell.Borders"]["scope"],"writable")
        self.assertEqual(rows["Cell.RightPadding"]["scope"],"focus")
        self.assertEqual(rows["PageSetup.VerticalAlignment"]["scope"],"focus")
        self.assertEqual(rows["PageSetup.PageHeight"]["scope"],"page")
        for k,rule in result["focus_word_properties"].items():
            self.assertEqual(rows[k]["keys"],[rule[0]])
            self.assertEqual(rows[k].get("mode"),rule[1] if len(rule)>1 else None)

    def test_full_cycle_and_three_reopens(self):
        profile=read(self.prof/"profile.json")
        self.assertEqual(profile["focus"],dict(a=ALPHA,b=BETA,c=CELL,t=TABLE))
        self.assertFalse(profile["roles"] or profile["pages"] or profile["native"])
        self.assertEqual(len(self.call("capabilities")["catalog"]["focus"]),21)
        self.assertEqual(len(focus.BASE_KEYS),15)
        initial=self.src.read_bytes()
        self.assertEqual(self.use("before",command="audit")["summary"],{"不符合":18})
        self.assertFalse((self.home/"before/formatted.docx").exists())
        src,plan,shots = self.src,self.plan,[]
        for i in range(3):
            job="round"+str(i)
            result=self.use(job,"--require-coverage",",".join(sorted(focus.BASE_KEYS)),src=src,plan=plan)
            self.assertEqual(result["change_count"],0 if i else 18)
            self.assertEqual(result["summary"],{"通过":18})
            out=self.home/job
            self.assertEqual(read(out/"coverage.json")["missing_required"],[])
            self.assertEqual(read(out/"report.en.json")["summary"],{"Passed":18})
            src,plan=out/"formatted.docx",out/"result-focus.json"
            shots.append(src.read_bytes())
        self.assertEqual(len(set(shots)),1)
        self.assertEqual(self.src.read_bytes(),initial)
        with ZipFile(src) as after, ZipFile(self.src) as before:
            self.assertEqual(before.namelist(),after.namelist())
            self.assertEqual([n for n in after.namelist() if after.read(n)!=before.read(n)],[MAIN])
        before,after=Document(self.src),Document(src)
        self.assertEqual([p.text for p in before.paragraphs],[p.text for p in after.paragraphs])
        for original,p in zip(before.paragraphs[1:],after.paragraphs[1:]):
            self.assertEqual([r.text for r in p.runs[:3]],["Pre ","sample"," end"])
            self.assertEqual([r._r.xml for r in original.runs[1:]],[r._r.xml for r in p.runs[3:]])
            self.assertEqual(p.runs[0]._r.rPr.xml,original.runs[0]._r.rPr.xml)
            self.assertEqual(p.runs[2]._r.rPr.xml,original.runs[0]._r.rPr.xml)
        a,b=(p.runs[1]._r for p in after.paragraphs[1:])
        for k in ("strike","caps"):
            self.assertIsNotNone(get(a,k))
            self.assertIsNone(get(b,k))
        for k in ("dstrike","smallCaps"):
            self.assertIsNotNone(get(b,k))
            self.assertIsNone(get(a,k))
        self.assertEqual(get(a,"u").get(W+"val"),"double")
        self.assertEqual(get(a,"u").get(W+"color"),"123456")
        self.assertIsNone(get(a,"highlight"))
        tbl=after.tables[0]
        self.assertEqual([r._tr.trPr.find(W+"tblHeader") is not None for r in tbl.rows],[1,0,0,0])
        self.assertEqual([get(r._tr,"cantSplit").get(W+"val") for r in tbl.rows],["1"]*4)
        self.assertEqual([n.get(W+"w") for n in get(tbl._tbl,"tblCellMar")],["40","80","120","160"])
        self.assertEqual([n.get(W+"w") for n in get(tbl.cell(1,1)._tc,"tcMar")],["0","240","60","50"])
        self.assertEqual([n.get(W+"w") for n in get(tbl.cell(0,0)._tc,"tcMar")],["0"])
        self.assertIsNone(get(tbl.cell(1,0)._tc,"tcMar"))

    def test_only_one_edge_and_explicit_zero(self):
        self.plan=self.map(self.src,{"c":dict(table=1,row=1,cell=1)})
        self.use("single","--only","cell_padding_top_pt")
        table=Document(self.home/"single/formatted.docx").tables[0]
        self.assertIsNone(get(table._tbl,"tblCellMar"))
        self.assertEqual([(ET.QName(n).localname,n.get(W+"w")) for n in get(table._tbl,"tcMar")],
                         [("top","0"),("left","0")])
        self.assertIsNone(get(table._tbl,"trPr"))
        self.assertIsNone(get(table.cell(1,1)._tc,"tcMar"))

    def test_equal_inherited_margin_is_not_an_override(self):
        add(add(self.doc.tables[0]._tbl.tblPr,"tblCellMar"),"left",type="dxa",w=240)
        self.refresh({"c":TARGETS["c"]})
        self.use("edge","--only","cell_padding_left_pt")
        orig=read(self.home/"edge/report.json")["changes"][0]
        self.assertEqual(orig["origin"],["table"])
        self.assertIsNone(orig["actual"])
        self.assertEqual(get(Document(self.home/"edge/formatted.docx").tables[0].cell(1,1)._tc,"left").get(W+"w"),"240")

    def test_reverse_modes_and_row_flags(self):
        self.use("one")
        src=self.home/"one/formatted.docx"
        plan=self.home/"one/result-focus.json"
        switch=self.revise(dict(a={**BETA,"text_shading":"auto","underline_color":"auto"},
                                b=dict(strike_mode="none",script_mode="baseline",caps_mode="normal"),
                                t=dict(header_rows=0,allow_break_across_pages=True)))
        self.assertTrue(any(v["property"]=="focus/t/header_rows" for v in self.call("diff",self.prof,switch)))
        data=self.use("reverse",src=src,plan=plan,profile=switch)
        self.assertEqual(data["summary"],{"通过":18})
        doc=Document(self.home/"reverse/formatted.docx")
        a,b=(p.runs[1]._r for p in doc.paragraphs[1:])
        self.assertIsNone(get(a,"strike"))
        self.assertIsNone(get(a,"caps"))
        self.assertIsNotNone(get(a,"dstrike"))
        self.assertIsNotNone(get(a,"smallCaps"))
        self.assertIsNone(get(b,"dstrike"))
        self.assertIsNone(get(b,"smallCaps"))
        self.assertEqual(get(b,"vertAlign").get(W+"val"),"baseline")
        self.assertEqual(get(a,"u").get(W+"val"),"double")
        self.assertEqual(get(a,"shd").get(W+"fill"),"auto")
        rows=doc.tables[0].rows
        self.assertEqual(get(rows[0]._tr,"tblHeader").get(W+"val"),"0")
        self.assertTrue(all(get(r._tr,"cantSplit").get(W+"val")=="0" for r in rows))

    def test_scope_never_widens_or_silently_reuses_a_stale_map(self):
        for arg in (("--enable-native",),("--layout",),("--cells","1:1"),("--roles","body"),
                    ("--only","bold"),("--only","script_mode,typo"),("--render","--trusted")):
            with self.assertRaises(ValueError):
                self.use("bad",*arg)
        with self.assertRaises(ValueError):
            self.call("apply",self.src,"--profile",self.prof,"--out",self.home/"bad")
        self.doc.add_paragraph("extra")
        self.doc.save(self.src)
        with self.assertRaises(ValueError):
            self.use("stale")
        self.assertFalse((self.home/"stale").exists())

    def test_overlapping_and_invalid_targets(self):
        for t in (dict(a=TARGETS["a"],b=TARGETS["a"]),dict(a={"paragraph":2,"start":4,"end":4}),
                  dict(a={"paragraph":2,"start":-1,"end":4}),dict(a=dict(paragraph=2,start=0,end=999)),
                  dict(t={"table":True}),dict(c=dict(table=1,row=5,cell=1)),dict(t=dict(table=2)),
                  dict(t=TARGETS["c"]),dict(a={"paragraph":2,"start":4,"end":7,"extra":1})):
            with self.subTest(t=t),self.assertRaises(ValueError):
                self.use("bad",plan=self.map(self.src,t))
        self.assertFalse((self.home/"bad").exists())

    def test_adjacent_disjoint_targets_with_independent_properties(self):
        self.refresh(dict(a=dict(paragraph=2,start=0,end=3),b=dict(paragraph=2,start=4,end=10)))
        result=self.use("adjacent","--only","strike_mode")
        self.assertEqual(result["change_count"],2)
        p=Document(self.home/"adjacent/formatted.docx").paragraphs[1]
        self.assertEqual(p.text,self.doc.paragraphs[1].text)
        self.assertEqual([r.text for r in p.runs[:4]],["Pre"," ","sample"," end"])
        self.assertIsNotNone(get(p.runs[0]._r,"strike"))
        self.assertIsNotNone(get(p.runs[2]._r,"dstrike"))

    def test_invalid_rules_never_written(self):
        for key,val in (("strike_mode",True),("caps_mode","title"),("script_mode","upper"),
                        ("underline_color","#FF3344"),("text_shading","red"),("cell_padding_top_pt",.01),
                        ("table_padding_top_pt",-1),("table_padding_left_pt",True),("header_rows",1.5),
                        ("allow_break_across_pages",1),("script",True)):
            with self.subTest(k=key),self.assertRaises(ValueError):
                focus.validate(dict(k={key:val}))
        with self.assertRaises(ValueError):
            focus.validate(dict(k=dict(TABLE,**ALPHA)))
        self.assertFalse((self.home/"lib/next").exists())

    def test_header_limit_and_mixed_rows_need_review(self):
        add(self.doc.tables[0].rows[1]._tr.get_or_add_trPr(),"cantSplit")
        self.refresh(dict(t=TARGETS["t"]))
        invalid=self.revise(dict(t=dict(header_rows=4)))
        result=self.use("mixed","--only","allow_break_across_pages,header_rows",profile=invalid)
        self.assertEqual(result["summary"],{"待复核":2})
        self.assertEqual(self.src.read_bytes(),(self.home/"mixed/formatted.docx").read_bytes())

    def test_complete_directional_edges_can_be_audited_but_not_rewritten(self):
        self.doc=make(True)
        tbl=self.doc.tables[0]
        for box in (tbl._tbl.tblPr.find(W+"tblCellMar"),
                    tbl.cell(1,1)._tc.tcPr.find(W+"tcMar")):
            box.find(W+"left").tag=W+"start"
            box.find(W+"right").tag=W+"end"
        tbl._tbl.tblPr.find(W+"tblCellMar/"+W+"start").set(W+"w","0")
        self.refresh({key:TARGETS[key] for key in ("t","c")})
        original=self.src.read_bytes()
        result=self.use("read","--require-coverage","table_padding_left_pt,cell_padding_left_pt",command="audit")
        self.assertEqual(result["summary"],{"通过":9,"不符合":1})
        checks=read(self.home/"read/report.json")["checks"]
        failed=[r for r in checks if r["status"]=="不符合"]
        self.assertEqual(failed[0]["code"],"focus.table_padding_left_pt")
        self.assertEqual(float(failed[0]["actual"]),0.0)
        self.assertTrue(failed[0]["detail"])
        self.assertEqual(self.src.read_bytes(),original)
        self.assertEqual(self.use("protected")["summary"],{"通过":2,"待复核":8})
        self.assertEqual((self.home/"protected/formatted.docx").read_bytes(),original)

    def test_directional_edges_still_reject_bidi_mixing_and_partial_sets(self):
        for n,kind in enumerate(("bidiVisual","bidi","mixed","pct","incomplete","duplicate","vertical")):
            with self.subTest(kind=kind):
                self.doc=make(True)
                tbl=self.doc.tables[0]
                box=tbl.cell(1,1)._tc.tcPr.find(W+"tcMar")
                box.find(W+"left").tag=W+"start"
                box.find(W+"right").tag=W+"end"
                if kind=="bidiVisual":add(tbl._tbl.tblPr,"bidiVisual")
                elif kind=="bidi":add(self.doc.sections[0]._sectPr,"bidi")
                elif kind=="mixed":add(box,"left",type="dxa",w=240)
                elif kind=="pct":box.find(W+"end").set(W+"type","pct")
                elif kind=="incomplete":box.remove(box.find(W+"top"))
                elif kind=="duplicate":add(box,"start",type="dxa",w=240)
                else:add(self.doc.sections[0]._sectPr,"textDirection",val="tbRl")
                self.refresh({"c":TARGETS["c"]})
                self.assertEqual(self.use("edge"+str(n),command="audit")["summary"],{"待复核":4})

    def test_explicit_horizontal_section_direction_is_read_only(self):
        profile=self.revise({"page":{"page_vertical_align":"center"}})
        for n,mode in enumerate(("lrTb","tbRl","lrTbV","bidi","duplicate","invalid")):
            with self.subTest(mode=mode):
                self.doc=make(True)
                s=self.doc.sections[0]._sectPr
                add(s,"vAlign",val="center")
                d=add(s,"textDirection",val="lrTb" if mode in ("bidi","duplicate","invalid") else mode)
                if mode=="bidi":add(s,"bidi")
                if mode=="duplicate":add(s,"textDirection",val="lrTb")
                if mode=="invalid":d.set(W+"id","1")
                self.refresh({"page":{"section":1}})
                result=self.use("audit"+str(n),command="audit",profile=profile)
                self.assertEqual(result["summary"],{"通过":1} if mode=="lrTb" else {"待复核":1})
                self.assertEqual(self.use("protected"+str(n),profile=profile)["summary"],{"待复核":1})
                self.assertEqual(self.src.read_bytes(),(self.home/("protected"+str(n))/"formatted.docx").read_bytes())

    def test_bad_edges_and_non_rectangular_tables(self):
        for index,kind in enumerate(("merged","nested","start","duplicate","pct","bidiVisual","tblPrEx")):
            self.doc=make()
            tbl=self.doc.tables[0]
            if kind=="merged":
                tbl.cell(1,0).merge(tbl.cell(1,1))
            elif kind=="nested":
                tbl.cell(2,0).add_table(rows=1,cols=1)
            elif kind=="bidiVisual":
                add(tbl._tbl.tblPr,kind)
            elif kind=="tblPrEx":
                add(tbl.rows[1]._tr,kind)
            else:
                pr=add(tbl.cell(1,1)._tc.get_or_add_tcPr(),"tcMar")
                add(pr,"start" if kind=="start" else "left",type="pct" if kind=="pct" else "dxa",w=40)
                if kind=="duplicate":
                    add(pr,"left",type="dxa",w=50)
            self.refresh(dict(c=TARGETS["c"]))
            result=self.use(str(index))
            self.assertEqual(result["summary"],{"待复核":4},kind)
            self.assertEqual(self.src.read_bytes(),(self.home/str(index)/"formatted.docx").read_bytes())

    def test_mixed_selection_and_mandatory_coverage(self):
        p=self.doc.paragraphs[1]
        p.runs[0].text="Pre sam"
        p.runs[1].text="ple"
        p.runs[1].font.strike=True
        self.refresh(dict(a=TARGETS["a"]))
        result=self.use("mixed","--only","strike_mode","--require-coverage","strike_mode,header_rows")
        self.assertEqual(result["summary"],{"待复核":1,"未实测":2})
        self.assertEqual(read(self.home/"mixed/coverage.json")["missing_required"],["header_rows","strike_mode"])
        self.assertEqual(self.src.read_bytes(),(self.home/"mixed/formatted.docx").read_bytes())

    def test_inherited_underline_and_toggle(self):
        base=self.doc.styles.add_style("Base",WD_STYLE_TYPE.CHARACTER)
        base.font.strike=True
        child=self.doc.styles.add_style("Child",WD_STYLE_TYPE.CHARACTER)
        child.base_style=base
        child.font.strike=True
        add(child.element.get_or_add_rPr(),"u",val="wave",color="987654")
        r=self.doc.paragraphs[2].runs[0]
        r.style=child
        self.refresh(dict(a=TARGETS["b"]))
        out=self.use("style","--only","strike_mode,underline_color")
        self.assertEqual(out["change_count"],2)
        r=Document(self.home/"style/formatted.docx").paragraphs[2].runs[1]._r
        self.assertEqual(get(r,"u").get(W+"val"),"wave")
        self.assertEqual(get(r,"u").get(W+"color"),"123456")
        self.assertEqual(get(r,"strike").get(W+"val"),"1")

    def test_theme_highlight_and_missing_underline(self):
        rp=self.doc.paragraphs[1].runs[0]._r.rPr
        get(rp,"u").set(W+"themeColor","accent1")
        add(rp,"highlight",val="yellow")
        self.refresh(dict(a=TARGETS["a"]))
        out=self.use("theme","--only","text_shading,underline_color")
        self.assertEqual(out["summary"],{"待复核":2})
        self.assertEqual(self.src.read_bytes(),(self.home/"theme/formatted.docx").read_bytes())
        self.refresh(dict(a=TARGETS["b"]))
        self.assertEqual(self.use("line","--only","underline_color")["summary"],{"待复核":1})

    def test_special_text_is_not_a_rewrite_target(self):
        for i,kind in enumerate(("hyperlink","fldChar","fldSimple","footnoteReference","math","vanish",
                                 "citation","combining","emoji","bookmark","rStyle","tab")):
            self.doc=make()
            p=self.doc.paragraphs[1]
            r=p.runs[0]
            target=dict(TARGETS["a"])
            if kind in ("citation","combining","emoji"):
                r.text={"citation":"Pre [12] note","combining":"Pre e\u0301","emoji":"Pre 👩\u200d💻"}[kind]
                target.update(start=5 if kind=="citation" else 4,end=7 if kind=="citation" else 5)
            elif kind=="math":
                p._p.append(OxmlElement("m:oMath"))
            elif kind=="bookmark":
                add(p._p,"bookmarkStart",id="1",name="t")
            elif kind=="rStyle":
                add(r._r.rPr,"rStyle",val="Missing")
            elif kind=="vanish":
                add(r._r.rPr,"vanish")
            elif kind in ("fldChar","footnoteReference","tab"):
                add(r._r,kind,fldCharType="begin")
            else:
                add(p._p,kind)
            self.refresh(dict(a=target))
            self.use(str(i),"--only","script_mode")
            self.assertEqual(self.src.read_bytes(),(self.home/str(i)/"formatted.docx").read_bytes(),kind)

    def test_forced_unrelated_mutation_is_rejected(self):
        writer=selected_text.write
        def unsafe(edits,changes):
            p=edits[0][0].getparent()
            writer(edits,changes)
            get(p,"t").text="wrong"
        with patch.object(selected_text,"write",unsafe),self.assertRaises(ValueError):
            self.use("unsafe")
        self.assertFalse((self.home/"unsafe").exists())

    def test_unrelated_cell_change_aborts_before_publish(self):
        writer=selected_tables.write
        def unsafe(root,target,owner,changes):
            writer(root,target,owner,changes)
            last=list(root.iter(W+"tc"))[-1]
            add(last.find(W+"tcPr"),"shd",val="clear",fill="B5A7F8")
        with patch.object(selected_tables,"write",unsafe),self.assertRaisesRegex(ValueError,"outside selection"):
            self.use("other","--only","cell_padding_left_pt")
        self.assertFalse((self.home/"other").exists())

    def test_rule_only_profile_and_inspection_never_imply_global_edits(self):
        patch_file=save_json(self.home/"explicit.json",dict(focus={"a":{"script_mode":"superscript"}}))
        p=self.call("learn",self.src,"--rules",patch_file,"--name","local","--version","one","--library",self.home)
        self.assertEqual(p["roles"],[])
        self.assertEqual(p["focus"],["a"])
        self.assertFalse(read(Path(p["profile"]))["pages"])
        self.call("inspect",self.src,"--focus",self.plan,"--out",self.home/"peek")
        self.assertEqual(read(self.home/"peek/focus-map.json"),read(self.plan))
        self.assertEqual(read(self.home/"peek/inspection.json")["focus"]["learnable"]["c"],{})
        self.assertFalse((self.home/"peek/formatted.docx").exists())

    def test_cross_paragraph_ranges_even_without_local_markers(self):
        for index,tag in enumerate(("commentRange","bookmark","perm")):
            self.doc=make()
            a,b=self.doc.paragraphs[1:]
            c=self.doc.add_paragraph("Last paragraph")
            self.doc.add_paragraph("Pre sample end")
            add(a._p,tag+"Start",id=88)
            add(c._p,tag+"End",id=88)
            self.refresh(dict(a=TARGETS["b"],b=dict(paragraph=5,start=4,end=10)))
            result=self.use(str(index),"--only","script_mode","--require-coverage","script_mode")
            self.assertEqual(result["summary"],{"待复核":1,"通过":1,"未实测":1})
            self.assertEqual(result["change_count"],1)
            output=Document(self.home/str(index)/"formatted.docx")
            self.assertEqual(b._p.xml,output.paragraphs[2]._p.xml)

    def test_ranges_can_cross_without_nesting(self):
        p=self.doc.paragraphs[1]._p
        add(p,"bookmarkStart",id=1)
        add(p,"bookmarkStart",id=2)
        add(p,"bookmarkEnd",id=1)
        add(self.doc.add_paragraph("After")._p,"bookmarkEnd",id=2)
        self.refresh(dict(b=TARGETS["b"]))
        self.assertEqual(self.use("range")["summary"],{"待复核":3})

    def test_table_inside_field_result_or_bookmark_is_protected(self):
        for index,tag in enumerate(("field","bookmark")):
            self.doc=make()
            first=self.doc.paragraphs[-1]
            last=self.doc.add_paragraph("End")
            if tag=="field":
                add(first.add_run()._r,"fldChar",fldCharType="begin")
                add(first.add_run()._r,"instrText").text=" REF saved "
                add(first.add_run()._r,"fldChar",fldCharType="separate")
                add(last.add_run()._r,"fldChar",fldCharType="end")
            else:
                add(first._p,"bookmarkStart",id=4,name="saved")
                add(last._p,"bookmarkEnd",id=4)
            self.refresh(dict(c=TARGETS["c"],t=TARGETS["t"]))
            result=self.use("t"+str(index))
            self.assertEqual(result["summary"],{"待复核":10})
            self.assertEqual(self.src.read_bytes(),(self.home/("t"+str(index))/"formatted.docx").read_bytes())
