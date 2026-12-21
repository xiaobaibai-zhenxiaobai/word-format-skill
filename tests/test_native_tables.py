"""Round-trip real WordprocessingML table parts. Transient fixtures only, never calls Word."""
import io
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile, ZIP_DEFLATED
from docx import Document
from docx.shared import Cm
from docx.oxml import OxmlElement
from lxml import etree as E
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'scripts'))
from wordskill.native import numbering,captions,equations,tables
from wordskill.native.field_utils import W,M,F,find,value,txt,instr,CHAPTER,LEVEL
import re

def sample_roles(paragraphs):
    out=[]
    for i,(p,style) in enumerate(paragraphs,1):
        text=txt(p)
        role='body'
        if CHAPTER.match(text):role='h1'
        elif LEVEL.match(text):role='h'+str(LEVEL.match(text)[1].count('.')+1)
        elif text=='参考文献':role='back'
        elif re.match(r'^[图表]\s*\d',text):role='figure' if text[0]=='图' else 'table'
        elif next(p.iter(M+'oMath'),None) is not None and text:role='equation'
        elif next(p.iter(W+'drawing'),None) is not None:role='image'
        out.append((i,p,role,style))
    return out

def add_table(d,name='表1-1 经营数据',n=7):
    if name:d.add_paragraph(name)
    t=d.add_table(rows=n,cols=3);t.style='Table Grid'
    cases=['(1,234.70)','−458.37','26.0000','—','3,333.33','-12.02']
    for i,r in enumerate(t.rows):
        for c,v in zip(r.cells,['序号','财务金额','占比'] if not i else [str(i),cases[(i-1)%len(cases)],str(i)+'.2%']):
            c.text=v
    return t

def setup_doc():
    d=Document();sect=d.sections[0]
    sect.page_width=Cm(21);sect.left_margin=sect.right_margin=Cm(3)
    d.add_paragraph('第1章 经营');return d


class TableUpgrade(unittest.TestCase):
    def setUp(self):
        self.d=setup_doc()
    def load(self,d):
        stream=io.BytesIO()
        d.save(stream)
        with ZipFile(stream) as z:self.parts={name:z.read(name) for name in z.namelist()}
        self.root=F.parse(self.parts['word/document.xml'])
        self.rows=sample_roles([(p,'')for p in self.root.find(W+'body').findall(W+'p')])
        self.events=[]
    def reopen(self):
        stream=io.BytesIO()
        with ZipFile(stream,'w',ZIP_DEFLATED)as z:
            for k,v in self.parts.items():z.writestr(k,F.xml(self.root) if k=='word/document.xml' else v)
        return Document(stream)
    def process(self,apply=True,**kw):
        self.events=[]
        tables.run(self.parts,self.root,self.rows,dict(kw,apply=apply),self.log)
    def log(self,code,location,actual,expected,status,detail='',**kw):
        self.events.append(dict(code=code,location=location,actual=actual,expected=expected,status=status,detail=detail,**kw))
    def status(self,code):
        return [v['status'] for v in self.events if v['code']=='TBL.'+code]
    def test_inspect_only(self):
        add_table(self.d);self.load(self.d);before=F.xml(self.root)
        self.process(apply=False,split_before=[4])
        self.assertEqual(before,F.xml(self.root))
        self.assertEqual(self.status('borders'),['待复核'])
        self.assertNotIn('已修复',[r['status'] for r in self.events])
    def test_financial_data_and_decimal_tabs(self):
        t=add_table(self.d);old=[[c.text for c in r.cells] for r in t.rows]
        self.load(self.d);self.process(width_cm=15,widths=[2,5,3],font_pt=10.5)
        doc=self.reopen();t=doc.tables[0];self.assertEqual(old,[[c.text for c in r.cells]for r in t.rows])
        self.assertEqual(len(t._tbl.xpath('.//w:tblHeader')),1)
        self.assertEqual(len(t._tbl.xpath('.//w:cantSplit')),7)
        self.assertEqual(len(t._tbl.xpath('.//w:tab[@w:val="decimal"]')),11)
        self.assertEqual(len(t._tbl.xpath('.//w:r/w:tab')),0)
        for idx in (1,2):
            poss=t._tbl.xpath('.//w:tc[%d]/w:p/w:pPr/w:tabs/w:tab/@w:pos'%(idx+1))
            self.assertTrue(poss);self.assertEqual(len(set(poss)),1)
        self.assertEqual(sum(t.columns[i].width.twips for i in range(3)),8504)
        self.assertEqual(t._tbl.xpath('./w:tblPr/w:tblBorders/w:top/@w:sz'),['12'])
        self.assertEqual(t._tbl.xpath('./w:tr[1]/w:tc/w:tcPr/w:tcBorders/w:bottom/@w:sz'),['6']*3)
        self.assertEqual(t._tbl.xpath('./w:tr[last()]/w:tc/w:tcPr/w:tcBorders/w:bottom/@w:sz'),['12']*3)
        self.assertFalse(t._tbl.xpath('.//w:tcBorders/w:left[@w:val="single"]'))
        self.assertEqual(self.status('font'),['已修复'])
        self.process(width_cm=15,widths=[2,5,3],font_pt=10.5)
        self.assertNotIn('已修复',[r['status'] for r in self.events])
    def test_continuations_64(self):
        add_table(self.d,n=64);self.load(self.d);self.process(split_before=[13,42])
        doc=self.reopen();self.assertEqual([len(t.rows)for t in doc.tables],[12,30,24])
        self.assertEqual([p.text for p in doc.paragraphs[-2:]],['续表1-1']*2)
        self.assertTrue(all(p.paragraph_format.page_break_before and p.paragraph_format.keep_with_next for p in doc.paragraphs[-2:]))
        self.assertEqual([c.text for t in doc.tables for c in t.columns[0].cells[1:]],[str(i)for i in range(1,64)])
        self.assertTrue(all(t.cell(0,0).text=='序号' for t in doc.tables))
        self.load(doc);before=F.xml(self.root);self.process(split_before=[13,42])
        self.assertEqual(before,F.xml(self.root))
        self.assertEqual(len(self.reopen().tables),3)
    def test_header_count_and_override(self):
        t=add_table(self.d)
        for c in t.rows[1].cells:c.text='分组'
        self.load(self.d);self.process(headers=2,split_before=[4],right=[2],decimal=[3],continuation='续表1-1（单位万元）')
        d=self.reopen();self.assertEqual(d.paragraphs[-1].text,'续表1-1（单位万元）')
        self.assertEqual([len(t._tbl.xpath('.//w:tblHeader'))for t in d.tables],[2,2])
        self.assertEqual(d.tables[1].cell(1,0).text,'分组')
        self.assertEqual(d.tables[1].cell(2,1).paragraphs[0]._p.xpath('w:pPr/w:jc/@w:val'),['right'])
    def test_more_than_one_table_selected_by_original_index(self):
        for i in range(3):add_table(self.d,name='表1-%d 测试'%(i+1))
        self.load(self.d)
        original=F.xml(self.root.find(W+'body').findall(W+'tbl')[1])
        self.process(tables={'1':dict(split_before=[3,6]),'3':dict(headers=1,outer_pt=2)})
        after=self.root.find(W+'body').findall(W+'tbl')
        self.assertEqual(len(after),5)
        self.assertEqual(F.xml(after[3]),original)
        self.assertEqual(tables._val(after[4],'tblPr/tblBorders/top','sz'),'16')
        self.assertEqual({e['table']for e in self.events},{1,3})
        self.assertEqual({(e['table'],e['word_table'])for e in self.events},{(1,1),(3,5)})
    def test_word_measured_boundaries_and_balanced_groups(self):
        add_table(self.d,n=64);self.load(self.d)
        self.process(word_breaks=[12,38,64])
        self.assertEqual(self.status('split'),['已修复'])
        t=self.reopen().tables
        self.assertEqual([len(x.rows)-1 for x in t],[10,18,18,17])
        self.assertEqual([c.text for x in t for c in x.columns[0].cells[1:]],[str(i) for i in range(1,64)])
        self.assertEqual(tables.balanced_breaks(12,1,[12]),[11])
        self.assertEqual(tables.balanced_breaks(12,1,[4]),[4])
        for bad in [[],[6,7,8],[4,3],[12,12],[2],[-1],[True],[14]]:
            with self.assertRaises(ValueError):tables.balanced_breaks(12,1,bad)
    def test_complex_tables_preserved(self):
        add_table(self.d).cell(0,0).merge(self.d.tables[0].cell(0,1))
        add_table(self.d).cell(1,1).add_table(2,2)
        t=add_table(self.d);t.cell(1,1).paragraphs[0]._p.append(OxmlElement('w:fldSimple'))
        t=add_table(self.d);t.cell(2,1).paragraphs[0]._p.append(OxmlElement('w:bookmarkStart'))
        self.load(self.d);before=F.xml(self.root);self.process()
        self.assertEqual(before,F.xml(self.root));self.assertEqual(self.status('scope'),['待复核']*4)
    def test_invalid_dimensions_and_split_no_changes(self):
        add_table(self.d);self.load(self.d);before=F.xml(self.root)
        for options in [dict(split_before=[1]),dict(split_before=[3,3]),dict(headers=7),dict(width_cm=22),dict(widths=[1,-3,2]),dict(decimal=[5])]:
            self.process(**options);self.assertEqual(before,F.xml(self.root));self.assertEqual(self.status('scope'),['待复核'])
        with self.assertRaises(ValueError):self.process(tables={'2':{}})
    def test_unlabelled_explicit_and_cover(self):
        d=Document();add_table(d);d.add_paragraph('第1章 概述');add_table(d,name='')
        self.load(d);before=F.xml(self.root);self.process()
        self.assertEqual(before,F.xml(self.root))
        self.process(tables={'1':{},'2':{}})
        result=self.reopen()
        self.assertEqual([len(t._tbl.xpath('.//w:tblHeader'))for t in result.tables],[0,1])
    def test_table_reference_field_continuation(self):
        self.d.add_paragraph('统计见表1-9。');add_table(self.d,'表1-9 示范')
        self.load(self.d)
        captions.run(self.parts,self.root,self.rows,{'apply':True},self.log)
        self.process(split_before=[4]);result=self.reopen()
        key=result.paragraphs[2]._p.xpath('w:bookmarkStart/@w:name')[0]
        fields=[x.strip() for x in result._element.xpath('.//w:instrText/text()')]
        self.assertEqual(fields.count('REF '+key+r' \h'),2)
        self.assertEqual(result.paragraphs[-1].text,'续表1-1')
        self.assertEqual(len(result._element.xpath('.//w:bookmarkStart')),1)
    def test_untouched_text_and_narrow_fallback(self):
        t=add_table(self.d);t.cell(2,1).text='−10,000,000,000,000.01234'
        self.load(self.d);self.process(widths=[3,1,3],decimal=[2])
        self.assertEqual(self.status('decimal'),['待复核'])
        self.assertEqual(self.reopen().tables[0].cell(2,1).text,'−10,000,000,000,000.01234')
    def test_idempotent_reopen(self):
        add_table(self.d);self.load(self.d);self.process()
        self.load(self.reopen());before=F.xml(self.root);self.process()
        self.assertEqual(before,F.xml(self.root))
        self.assertEqual(self.status('numbers'),['通过'])
    def test_word_dropped_default_left_and_mixed_size(self):
        add_table(self.d);self.load(self.d);self.process(font_pt=12)
        self.load(self.reopen())
        for p in self.root.find(W+'body').find(W+'tbl').iter(W+'p'):
            if tables._val(p,'pPr/jc')=='left':tables._remove(p.find(W+'pPr'),'jc')
        before=F.xml(self.root);self.process(font_pt=12)
        self.assertEqual(self.status('numbers'),['通过'])
        self.assertEqual(before,F.xml(self.root))
    def test_bad_target_never_leaves_partial_work(self):
        add_table(self.d);self.load(self.d);before=F.xml(self.root)
        with self.assertRaises(ValueError):
            self.process(tables={'1':{'widths':[1,2,3]},'2':{}})
        self.assertEqual(before,F.xml(self.root))
    def test_second_table_split_is_refused(self):
        add_table(self.d);self.load(self.d);self.process(split_before=[4])
        self.load(self.reopen());before=F.xml(self.root);self.process(split_before=[3])
        self.assertEqual(before,F.xml(self.root))
        self.assertEqual(self.status('scope'),['待复核','待复核'])

if __name__=='__main__':unittest.main()
