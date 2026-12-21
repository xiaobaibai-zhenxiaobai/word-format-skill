"""Public API regressions with in-memory packages. No Word or network needed."""
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import unittest
from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from wordskill.native import run,validate,recheck
from wordskill.native.xmlops import W,R,parse,xml,txt,find,value
from wordskill.native.tables import _flag

def fixture(doc,labels):
    stream=BytesIO()
    doc.save(stream)
    with ZipFile(stream) as src:parts={k:src.read(k) for k in src.namelist()}
    root=parse(parts['word/document.xml'])
    ps=root.find(W+'body').findall(W+'p')
    return parts,root,[(i,p,label,'') for i,(label,p) in enumerate(zip(labels,ps),1)]

def table_cfg(**cfg):
    return {'tables':dict(apply=True,mode='flags',tables={'1':cfg})}

class PublicNative(unittest.TestCase):
    def test_closed_schema(self):
        for cfg in [
                {'unknown':{}},{'numbering':{'apply':True}},{'numbering':{'mode':'unknown'}},
                {'tables':{'apply':True}},table_cfg(headers=True),table_cfg(cantSplit=1),
                {'tables':{'mode':'three_line','tables':{'1':{'widths':[0,1]}}}},
                {'equations':{'unwrap_display':1}},{'captions':{'move':[-1]}},
                {'sections':{'sections':{'1':{'padding':0}}}},
                {'bibliography':{'native':True,'spans':{'1':[[5,3,'[1]']]}}}]:
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):validate(cfg)

    def test_doubly_opt_in(self):
        d=Document()
        d.add_paragraph('1 Test')
        d.add_table(3,2)
        args=fixture(d,['h1'])
        before=dict(args[0]),xml(args[1])
        cfg=dict(numbering=dict(mode='decimal',apply=True),**table_cfg(cant_split=True))
        for opt,act in [(cfg,False),({k:dict(v,apply=False) for k,v in cfg.items()},True),({},True)]:
            reports=run(*args,opt,act)
            self.assertEqual(before,(args[0],xml(args[1])))
            self.assertFalse(any(x['status']=='已修复' for x in reports))
            self.assertTrue(all({'module','code','location','status','actual','expected','detail'}<=r.keys() for r in reports))

    def test_levels(self):
        for mode,label in [('decimal','%1'),('chapter','第%1章')]:
            d=Document()
            for n in range(1,10):d.add_paragraph('.'.join(['1']*n)+' Title '+str(n))
            args=fixture(d,['h'+str(n) for n in range(1,10)])
            cfg={'numbering':dict(mode=mode,apply=True)}
            reports=run(*args,cfg,True)
            self.assertEqual([e['status'] for e in reports],['已修复']*9)
            self.assertEqual([v.get(W+'val') for v in args[1].iter(W+'ilvl')],list('012345678'))
            levels=parse(args[0]['word/numbering.xml']).findall(W+'abstractNum')[-1].findall(W+'lvl')
            self.assertEqual(value(levels[0],'lvlText'),label)
            self.assertTrue(value(levels[8],'lvlText').endswith('%8.%9'))
            self.assertTrue(all(e['status']=='通过' for e in run(*args,cfg)))

    def test_no_extra_formatting(self):
        for choose in [dict(headers=2),dict(cant_split=True)]:
            d=Document()
            t=d.add_table(4,3)
            t.cell(0,0).merge(t.cell(0,1)).text='merge'
            t.cell(2,0).merge(t.cell(3,0))
            t.cell(2,2).add_table(rows=2,cols=2)
            d.add_table(2,1)
            args=fixture(d,[])
            tables=args[1].find(W+'body').findall(W+'tbl')
            attrs=[xml(n) for tr in tables[0].findall(W+'tr') for n in tr.findall(W+'tc')]
            rest=xml(tables[1])
            run(*args,table_cfg(**choose),True)
            rows=tables[0].findall(W+'tr')
            self.assertEqual([xml(n) for tr in rows for n in tr.findall(W+'tc')],attrs)
            self.assertEqual(xml(tables[1]),rest)
            self.assertEqual(sum(_flag(r,'trPr/tblHeader') for r in rows),choose.get('headers',0))
            self.assertEqual(sum(_flag(r,'trPr/cantSplit') for r in rows),4 if 'cant_split' in choose else 0)
            before=xml(args[1])
            run(*args,table_cfg(**choose),True)
            self.assertEqual(before,xml(args[1]))
            run(*args,table_cfg(headers=0,cant_split=False),True)
            self.assertTrue(all(not _flag(r,'trPr/tblHeader') and not _flag(r,'trPr/cantSplit') for r in rows))

    def test_vertical_header_cut(self):
        d=Document()
        tab=d.add_table(4,2)
        tab.cell(0,1).merge(tab.cell(1,1))
        args=fixture(d,[])
        before=xml(args[1])
        events=run(*args,table_cfg(headers=1),True)
        self.assertEqual(before,xml(args[1]))
        self.assertTrue(any(e['status']=='待复核' for e in events))

    def test_section_isolation(self):
        d=Document()
        d.sections[0].header.paragraphs[0].text='Old'
        d.add_paragraph('Intro')
        d.add_section(WD_SECTION.NEW_PAGE)
        d.add_paragraph('第1章 样本')
        d.add_section(WD_SECTION.NEW_PAGE)
        d.add_paragraph('Appendix')
        args=fixture(d,['title','skip','h1','skip','back'])
        cfg={'sections':dict(apply=True,sections={'2':dict(orientation='landscape',
                header='{chapter}',footer_page=True,page_format='decimal',start=1)})}
        before=xml(args[1])
        run(*args,cfg)
        self.assertEqual(before,xml(args[1]))
        run(*args,cfg,True)
        sections=list(args[1].iter(W+'sectPr'))
        def header_id(sec):return find(sec,'headerReference').get(R+'id')
        self.assertEqual(header_id(sections[0]),header_id(sections[2]))
        self.assertNotEqual(header_id(sections[0]),header_id(sections[1]))
        self.assertEqual(find(sections[1],'pgSz').get(W+'orient'),'landscape')
        self.assertEqual(find(sections[1],'pgNumType').get(W+'start'),'1')
        self.assertTrue(any('PAGE' in s.decode() for k,s in args[0].items() if k.startswith('word/footer')))
        current=xml(args[1]),dict(args[0])
        run(*args,cfg,True)
        self.assertEqual((xml(args[1]),args[0]),current)

    def test_explicit_break_and_notes(self):
        d=Document()
        d.add_paragraph('Cover')
        d.add_paragraph('Chapter')
        args=fixture(d,['title','h1'])
        args[0]['word/footnotes.xml']=('<w:footnotes xmlns:w="'+W[1:-1]+'"><w:footnote w:id="1"><w:p><w:r><w:t>Note</w:t></w:r></w:p></w:footnote></w:footnotes>').encode()
        cfg={'sections':dict(apply=True,break_before=[2],notes={'font_pt':9},sections={'2':dict(page_format='upperRoman',start=2)})}
        run(*args,cfg,True)
        self.assertEqual(len(list(args[1].iter(W+'sectPr'))),2)
        self.assertEqual(next(parse(args[0]['word/footnotes.xml']).iter(W+'sz')).get(W+'val'),'18')
        self.assertEqual(next(args[1].iter(W+'pgNumType')).get(W+'fmt'),'upperRoman')

    def test_english_captions(self):
        d=Document()
        for line in ['1 Start','See Figure 1.2 and Table 1.5.','Figure 1.2 Example','Table 1.5 Sample']:d.add_paragraph(line)
        d.add_table(2,2)
        args=fixture(d,['h1','body','figure','table'])
        run(*args,{'captions':{'apply':True,'separator':'.'}},True)
        self.assertEqual(txt(args[2][1][1]),'See Figure 1.1 and Table 1.1.')

    def test_audit_damaged_citation(self):
        d=Document()
        for line in ['支持[1]。','Bibliography','[1] A. Test[M]. City: Press, 2024.']:d.add_paragraph(line)
        args=fixture(d,['body','back','ref'])
        cfg={'bibliography':{'apply':True,'native':True,'paragraphs':[1]}}
        reports=run(*args,cfg,True)
        self.assertTrue(any(r['code']=='BIB.LIVE' and r['status']=='通过' for r in reports))
        for el in args[1].iter(W+'vertAlign'):el.set(W+'val','baseline')
        reports=run(*args,{'bibliography':{}})
        self.assertTrue(any(r['code']=='BIB.LIVE' and r['status']=='待复核' for r in reports))

    def test_recheck_updated_table_coordinates(self):
        d=Document()
        d.add_paragraph('第1章 验证')
        d.add_paragraph('表1-1 原始')
        d.add_table(7,3)
        d.add_paragraph('表1-2 第二')
        d.add_table(3,3)
        args=fixture(d,['h1','table','table'])
        options={'tables':dict(mode='three_line',apply=True,tables={'1':dict(split_before=[4,6]),'2':dict(headers=1)})}
        changes=run(*args,options,True)
        review=recheck(options,changes)
        self.assertEqual(sorted(review['tables']['tables']),['1','2','3','4'])
        self.assertIn('split_before',options['tables']['tables']['1'])
        self.assertFalse(any(r['status']=='待复核' for r in run(*args,review)))

    def test_skip_references_preserved(self):
        d=Document()
        for line in ['支持[1]。','参考文献','[1] A. Test[M]. City: Press, 2024。']:d.add_paragraph(line)
        args=fixture(d,['body','back','skip'])
        before=xml(args[1])
        reports=run(*args,{'bibliography':{'apply':True,'native':True,'paragraphs':[1],'punctuation':True}},True)
        self.assertTrue(any(r['code']=='BIB.SCOPE' for r in reports))
        self.assertEqual(before,xml(args[1]))

    def test_impossible_margins_preserved(self):
        d=Document()
        d.add_paragraph('Sample')
        args=fixture(d,['body'])
        before=xml(args[1])
        with self.assertRaisesRegex(ValueError,'超过页面'):
            run(*args,{'sections':dict(apply=True,sections={'1':dict(margins_cm={'left':30})})},True)
        self.assertEqual(before,xml(args[1]))

    def test_revision_guard(self):
        d=Document()
        d.add_table(3,3)
        d.add_paragraph()._p.append(OxmlElement('w:ins'))
        args=fixture(d,['skip'])
        before=xml(args[1])
        result=run(*args,table_cfg(headers=1),True)
        self.assertEqual(result[0]['code'],'native.protected')
        self.assertEqual(before,xml(args[1]))

if __name__=='__main__':unittest.main()
