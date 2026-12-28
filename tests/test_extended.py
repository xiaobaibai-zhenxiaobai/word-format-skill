"""Targeted paragraph, section, character border and opt-in proofing controls."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.section import WD_SECTION
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from main import parser,run
from wordskill import focus
from wordskill.package import MAIN,W


BORDER={"style":"single","width_pt":1,"space_pt":1,"color":"127B62"}
RULES={"box":{"text_border":BORDER},
       "space":{"before_auto":True,"after_auto":True,"suppress_line_numbers":True},
       "last":{"page_vertical_align":"center"},"proof":{"style_no_proof":True}}
KEYS=sorted({k for group in RULES.values() for k in group})
TARGETS={"box":dict(paragraph=2,start=7,end=18),"space":dict(paragraph_format=4),
         "last":dict(section=2),"proof":dict(style_id="LocalCode",confirm_paragraphs=[6])}


def add(parent,kind,*,before=None,**attrs):
    n=OxmlElement("w:"+kind)
    for k,v in attrs.items():
        n.set(W+k,str(v))
    ref=parent.find(W+before) if before else None
    if ref is None:
        parent.append(n)
    else:
        parent.insert(parent.index(ref),n)
    return n


def doc(mode="base"):
    d=Document()
    custom=d.styles.add_style("LocalCode",WD_STYLE_TYPE.CHARACTER)
    custom.font.name="Arial"
    if mode!="base":
        add(custom.element.get_or_add_rPr(),"noProof",val=int(mode=="on"))
    d.add_heading("1 Sample",level=1)
    a=d.add_paragraph()
    for v in ("Prefix ","marked"," text"," next"):
        r=a.add_run(v)
        if v in ("marked"," text") and mode!="base":
            if mode=="on":
                add(r._r.get_or_add_rPr(),"bdr",val="single",sz=8,space=1,color="127B62")
            else:
                add(r._r.get_or_add_rPr(),"bdr",val="none")
    d.add_paragraph("Before spacing")
    p=d.add_paragraph("Sample with paragraph spacing and numbering")
    pr=p._p.get_or_add_pPr()
    if mode!="base":
        add(pr,"suppressLineNumbers",val=int(mode=="on"))
    space=add(pr,"spacing",beforeAutospacing=int(mode=="on"),afterAutospacing=int(mode=="on"),
              lineRule="auto",line=300)
    space.set(W+"before","120")
    space.set(W+"after","180")
    d.add_paragraph("After spacing")
    d.add_paragraph("Proofing for ").add_run("XProdMark",style="LocalCode")
    d.add_paragraph("Another paragraph")
    d.add_section(WD_SECTION.NEW_PAGE)
    d.add_heading("2 Another page",level=1)
    d.add_paragraph("This paragraph has a different section.")
    add(d.sections[0]._sectPr,"lnNumType",before="cols",countBy=1,distance=320,start=1,restart="newPage")
    if mode!="base":
        add(d.sections[1]._sectPr,"vAlign",before="docGrid",val="center" if mode=="on" else "top")
    return d


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(f,x):
    f.write_text(json.dumps(x),encoding="utf8")
    return f


def read(f):
    return json.loads(f.read_text(encoding="utf8"))


def parts(f):
    with ZipFile(f) as a:
        return {n:a.read(n) for n in a.namelist()}


class Extended(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.src=self.home/"target.docx"
        self.template=self.home/"template.docx"
        self.d=doc()
        self.d.save(self.src)
        doc("on").save(self.template)

    def cli(self,*args):
        return run(parser().parse_args(list(map(str,args))))

    def mapping(self,src,targets):
        return dump(self.home/"map.json",dict(source_sha256=digest(src),targets=targets))

    def learn(self,targets=TARGETS,version="v1"):
        return Path(self.cli("learn",self.template,"--library",self.home,"--name","local",
                "--version",version,"--focus",self.mapping(self.template,targets))["profile"]).parent

    def patch(self,rules=RULES,version="p1"):
        f=dump(self.home/"rules.json",dict(focus=rules))
        return Path(self.cli("learn",self.template,"--library",self.home,"--name","local",
                "--version",version,"--rules",f)["profile"]).parent

    def job(self,folder,profile,targets=TARGETS,*extra,src=None,command="apply"):
        src=src or self.src
        return self.cli(command,src,"--focus",self.mapping(src,targets),"--profile",profile,
                        "--out",self.home/folder,*extra)

    def test_six_explicit_properties_learn_and_three_passes(self):
        profile=self.learn()
        self.assertEqual(read(profile/"profile.json")["focus"],RULES)
        self.assertEqual(len(self.cli("capabilities")["focus_word_properties"]),24)
        self.assertEqual(len(self.cli("capabilities")["catalog"]["focus"]),21)
        self.assertEqual(self.job("audit",profile,command="audit")["summary"],{"不符合":6})
        self.assertFalse((self.home/"audit/formatted.docx").exists())
        source=self.src
        original=digest(source)
        data=parts(source)
        seen=[]
        for i in range(3):
            name=f"pass{i}"
            res=self.job(name,profile,TARGETS,"--require-coverage",",".join(KEYS),src=source)
            self.assertEqual(res["change_count"],6 if i==0 else 0)
            self.assertEqual(res["summary"],{"通过":6})
            self.assertEqual(read(self.home/name/"report.en.json")["summary"],{"Passed":6})
            self.assertEqual(read(self.home/name/"coverage.json")["measured"],KEYS)
            source=self.home/name/"formatted.docx"
            seen.append(digest(source))
            out=parts(source)
            self.assertEqual(out.keys(),data.keys())
            self.assertEqual({k for k in out if data[k]!=out[k]},{MAIN,"word/styles.xml"})
            self.assertEqual([p.text for p in self.d.paragraphs],[p.text for p in Document(source).paragraphs])
            self.assertEqual(read(self.home/name/"result-focus.json")["source_sha256"],seen[-1])
        self.assertEqual(len(set(seen)),1)
        self.assertEqual(digest(self.src),original)
        d=Document(source)
        self.assertEqual([bool(r._r.findall(W+"rPr/"+W+"bdr")) for r in d.paragraphs[1].runs],
                         [False,True,True,False])
        pp=d.paragraphs[3]._p.find(W+"pPr")
        self.assertEqual(pp.find(W+"suppressLineNumbers").get(W+"val"),"1")
        sp=pp.find(W+"spacing")
        for k,v in {"before":"120","after":"180","beforeAutospacing":"1","afterAutospacing":"1",
                    "lineRule":"auto","line":"300"}.items():
            self.assertEqual(sp.get(W+k),v)
        self.assertIsNone(d.sections[0]._sectPr.find(W+"vAlign"))
        self.assertEqual(d.sections[1]._sectPr.find(W+"vAlign").get(W+"val"),"center")
        self.assertEqual(d.styles["LocalCode"].element.find(W+"rPr/"+W+"noProof").get(W+"val"),"1")

    def test_explicit_off_and_manual_fallback(self):
        self.d=doc("on")
        self.d.save(self.src)
        doc("off").save(self.template)
        profile=self.learn()
        self.assertEqual(self.job("off",profile)["change_count"],6)
        d=Document(self.home/"off/formatted.docx")
        self.assertEqual(d.paragraphs[3].paragraph_format.space_before.pt,6)
        self.assertEqual(d.paragraphs[3].paragraph_format.space_after.pt,9)
        self.assertEqual(d.paragraphs[3]._p.find(W+"pPr/"+W+"spacing").get(W+"beforeAutospacing"),"0")
        self.assertEqual(d.paragraphs[1].runs[1]._r.find(W+"rPr/"+W+"bdr").get(W+"val"),"none")
        self.assertEqual(d.sections[1]._sectPr.find(W+"vAlign").get(W+"val"),"top")

    def test_proofing_preview_confirmation_and_part_scope(self):
        targets={"proof":{"style_id":"LocalCode"}}
        self.cli("inspect",self.src,"--focus",self.mapping(self.src,targets),"--out",self.home/"preview")
        ev=read(self.home/"preview/inspection.json")["focus"]["evidence"]["proof"]
        self.assertEqual(ev["affected_paragraphs"],[6])
        p=self.learn()
        for i,ids in enumerate((None,[],[5],[6,6],[6,7],[True])):
            t={"proof":{"style_id":"LocalCode"}}
            if ids is not None:
                t["proof"]["confirm_paragraphs"]=ids
            with self.subTest(ids=ids),self.assertRaises(ValueError):
                self.job("bad"+str(i),p,t)
            self.assertFalse((self.home/("bad"+str(i))).exists())
        res=self.job("ok",p,TARGETS,"--only","style_no_proof")
        self.assertEqual(res["change_count"],1)
        a,b=parts(self.src),parts(self.home/"ok/formatted.docx")
        self.assertEqual([k for k in a if a[k]!=b[k]],["word/styles.xml"])

    def test_derived_style_hidden_use_and_overrides_are_protected(self):
        p=self.learn()
        for kind in ("table","header","inherited","override","unused","locked"):
            d=doc()
            if kind=="table":d.add_table(1,1).cell(0,0).paragraphs[0].add_run("x",style="LocalCode")
            if kind=="header":d.sections[0].header.paragraphs[0].add_run("x",style="LocalCode")
            if kind=="inherited":
                d.styles.add_style("Child",WD_STYLE_TYPE.CHARACTER).base_style=d.styles["LocalCode"]
            if kind=="override":add(d.paragraphs[5].runs[-1]._r.get_or_add_rPr(),"noProof",val=0)
            if kind=="unused":d.paragraphs[5].runs[-1].style=None
            if kind=="locked":add(d.paragraphs[5]._p,"bookmarkStart",id=20,name="Protected")
            d.save(self.src)
            with self.subTest(kind=kind):
                r=self.job(kind,p,{"proof":TARGETS["proof"]})
                self.assertEqual(r["change_count"],0)
                self.assertEqual(r["summary"],{"待复核":1})
                self.assertEqual(digest(self.src),digest(self.home/kind/"formatted.docx"))

    def test_suppression_requires_numbered_section_and_nonempty_body(self):
        p=self.learn()
        sec=self.d.sections[0]._sectPr
        sec.remove(sec.find(W+"lnNumType"))
        self.d.save(self.src)
        self.assertEqual(self.job("none",p,TARGETS,"--only","suppress_line_numbers")["summary"],{"待复核":1})
        for index in (8,):
            self.assertEqual(self.job("empty",p,{"space":dict(paragraph_format=index)})["change_count"],0)
        self.assertEqual(self.job("next",p,{"space":dict(paragraph_format=10)},"--only",
                                  "suppress_line_numbers")["change_count"],0)

    def test_section_guard_continuous_adjacent_and_unknown(self):
        p=self.learn()
        self.d.sections[1].start_type=WD_SECTION.CONTINUOUS
        self.d.save(self.src)
        for i in (1,2):
            self.assertEqual(self.job(f"sect{i}",p,{"last":dict(section=i)})["summary"],{"待复核":1})
        for j,t in enumerate((dict(section=20),dict(section=0),dict(section=True),dict(paragraph_format=42),
                              dict(style_id="../fake"),dict(style_id="Normal"),dict(paragraph_format=1.0))):
            key="last" if "section" in t else "space" if "paragraph_format" in t else "proof"
            with self.subTest(target=t),self.assertRaises(ValueError):
                self.job("err"+str(j),p,{key:t})

    def test_border_crosses_runs_and_preserves_original_text(self):
        p=self.learn()
        r=self.job("box",p,{"box":dict(paragraph=2,start=9,end=16)})
        self.assertEqual(r["summary"],{"通过":1})
        d=Document(self.home/"box/formatted.docx")
        self.assertEqual(d.paragraphs[1].text,self.d.paragraphs[1].text)
        runs=d.paragraphs[1].runs
        self.assertEqual("".join(r.text for r in runs if r._r.find(W+"rPr/"+W+"bdr") is not None),"rked te")
        self.assertIsNone(d.paragraphs[1]._p.find(W+"pPr/"+W+"pBdr"))

    def test_mixed_border_theme_and_invalid_rules(self):
        p=self.learn()
        r=self.d.paragraphs[1].runs[1]._r.get_or_add_rPr()
        b=add(r,"bdr",val="single",sz=8,color="223344")
        for i,extra in enumerate(({},{"themeColor":"accent1"},{"shadow":"1"},{"val":"double"})):
            for k,v in extra.items():
                b.set(W+k,v)
            self.d.save(self.src)
            self.assertEqual(self.job("mixed"+str(i),p,{"box":TARGETS["box"]})["summary"],{"待复核":1})
        for i,rule in enumerate([dict(text_border=v) for v in (True,{},dict(BORDER,width_pt=.6),
                   dict(BORDER,space_pt=True),dict(BORDER,color="bad"),dict(BORDER,shadow=True))]+[
                   dict(before_auto=1),dict(after_auto="0"),dict(suppress_line_numbers=1),
                   dict(page_vertical_align="left"),dict(style_no_proof=0)]):
            with self.subTest(rule=rule),self.assertRaises(ValueError):
                self.patch({"item":rule},f"bad{i}")

    def test_paragraph_and_character_in_same_block(self):
        p=self.learn()
        selected={"box":TARGETS["box"],"space":{"paragraph_format":2}}
        res=self.job("same",p,selected)
        self.assertEqual(res["change_count"],4)
        self.assertEqual(res["summary"],{"通过":4})

    def test_two_sides_strictly_independent(self):
        p=self.learn()
        self.job("only",p,TARGETS,"--only","after_auto")
        b=Document(self.home/"only/formatted.docx")
        pr=b.paragraphs[3]._p.find(W+"pPr")
        self.assertEqual(pr.find(W+"spacing").get(W+"beforeAutospacing"),"0")
        self.assertEqual(pr.find(W+"spacing").get(W+"afterAutospacing"),"1")
        self.assertIsNone(pr.find(W+"suppressLineNumbers"))
        self.assertIsNone(b.sections[1]._sectPr.find(W+"vAlign"))


    def test_custom_style_without_properties_keeps_schema_order(self):
        p=self.learn()
        sty=self.d.styles["LocalCode"].element
        sty.remove(sty.find(W+"rPr"))
        self.d.save(self.src)
        self.job("simple",p,{"proof":TARGETS["proof"]})
        order=[ET.QName(e).localname for e in Document(self.home/"simple/formatted.docx").styles["LocalCode"].element]
        self.assertLess(order.index("name"),order.index("rPr"))

    def test_default_proofing_on_unselected_style_not_mistaken_for_direct_value(self):
        p=self.patch({"proof":{"style_no_proof":False}})
        defaults=self.d.styles.element.find(W+"docDefaults/"+W+"rPrDefault/"+W+"rPr")
        add(defaults,"noProof",val=1)
        self.d.save(self.src)
        r=self.job("default",p,{"proof":TARGETS["proof"]})
        self.assertEqual(r["summary"],{"待复核":1})
        self.assertEqual(digest(self.src),digest(self.home/"default/formatted.docx"))

    def test_indirect_proofing_on_paragraph_must_be_reviewed(self):
        f=self.d.styles["Normal"].element.get_or_add_rPr()
        add(f,"noProof",val=1)
        self.d.save(self.src)
        p=self.learn()
        res=self.job("hold",p,{"proof":TARGETS["proof"]})
        self.assertEqual(res["summary"],{"待复核":1})
        self.assertEqual(res["change_count"],0)

    def test_style_and_paragraph_guards_catch_unrelated_changes(self):
        from wordskill import selected_options as opts
        p=self.learn()
        original=opts.Scope.write
        for label in ("style","before"):
            def faulty(instance,t,owner,values):
                original(instance,t,owner,values)
                if label=="style" and "style_id" in t:
                    instance.style_doc.find(W+"style").set(W+"hidden","1")
                if label=="before" and "paragraph_format" in t:
                    owner.find(W+"pPr/"+W+"spacing").set(W+"before","500")
            with patch.object(opts.Scope,"write",faulty),self.assertRaises(ValueError):
                self.job(label,p)
            self.assertFalse((self.home/label).exists())

    def test_preserved_underline_type_is_checked_independently_of_colour(self):
        from wordskill import selected_text
        r=self.d.paragraphs[1].runs[1]
        add(r._r.get_or_add_rPr(),"u",val="wave",color="263850")
        self.d.save(self.src)
        p=self.patch({"box":{"underline_color":"BB8822"}})
        original=selected_text.write
        def faulty(edits,changes):
            original(edits,changes)
            edits[0][0].find(W+"rPr/"+W+"u").set(W+"val","single")
        with patch.object(selected_text,"write",faulty),self.assertRaises(ValueError):
            self.job("wrong",p,{"box":{"paragraph":2,"start":7,"end":13}})
        self.assertFalse((self.home/"wrong").exists())

    def test_no_new_visible_spaces_in_ambiguous_xml(self):
        r=self.d.paragraphs[1].runs[1]
        r.text=" marked "
        r._r.find(W+"t").attrib.pop("{http://www.w3.org/XML/1998/namespace}space")
        self.d.save(self.src)
        p=self.learn()
        out=self.job("guard",p,{"box":{"paragraph":2,"start":9,"end":12}})
        self.assertEqual(out["summary"],{"待复核":1})
        self.assertEqual(digest(self.src),digest(self.home/"guard/formatted.docx"))

    def test_alignment_has_page_module_in_both_reports(self):
        self.job("page",self.learn(),{"last":dict(section=2)})
        for part in ("report.json","report.en.json"):
            row=read(self.home/"page"/part)["checks"][0]
            self.assertEqual(row["module"],"page")

    def test_review_hints_explain_the_actual_scope_in_both_languages(self):
        section=self.d.sections[0]._sectPr
        section.remove(section.find(W+"lnNumType"))
        self.d.sections[1].start_type=WD_SECTION.CONTINUOUS
        self.d.styles["LocalCode"].base_style=self.d.styles["Default Paragraph Font"]
        self.d.save(self.src)
        keys={"suppress_line_numbers":("行号","line numbering"),
              "style_no_proof":("样式","style"),"page_vertical_align":("分节","section")}
        res=self.job("reason",self.learn(),TARGETS,"--only",",".join(keys),
                     "--require-coverage",",".join(keys))
        self.assertEqual(res["change_count"],0)
        self.assertEqual(read(self.home/"reason/coverage.json")["missing_required"],sorted(keys))
        for i,part in enumerate(("report.json","report.en.json")):
            checks={c["code"]:c["detail"] for c in read(self.home/"reason"/part)["checks"]}
            for key,tokens in keys.items():
                self.assertIn(tokens[i],checks["focus."+key].lower())
        self.assertEqual(digest(self.src),digest(self.home/"reason/formatted.docx"))

    def test_auto_spacing_inherited_from_two_style_levels(self):
        p=self.d.paragraphs[3]
        base=self.d.styles.add_style("SourceGap",WD_STYLE_TYPE.PARAGRAPH)
        derived=self.d.styles.add_style("ChildGap",WD_STYLE_TYPE.PARAGRAPH)
        derived.base_style=base
        add(base.element.get_or_add_pPr(),"spacing",beforeAutospacing=1,afterAutospacing=1)
        p.style=derived
        sp=p._p.find(W+"pPr/"+W+"spacing")
        del sp.attrib[W+"beforeAutospacing"]
        self.d.save(self.src)
        res=self.job("inherited",self.learn(),{"space":TARGETS["space"]},"--only","before_auto,after_auto")
        self.assertEqual(res["change_count"],1)
        path=self.home/"inherited/formatted.docx"
        self.assertEqual(parts(self.src)["word/styles.xml"],parts(path)["word/styles.xml"])
        updated=Document(path).paragraphs[3]._p.find(W+"pPr/"+W+"spacing")
        self.assertNotIn(W+"beforeAutospacing",updated.attrib)
        self.assertEqual(updated.get(W+"afterAutospacing"),"1")
        self.assertEqual(updated.get(W+"line"),"300")

