"""Ordinary emphasis must not disable ordinary layout. Code must not inherit it."""
import sys,io,unittest
from pathlib import Path
from zipfile import ZipFile
from docx import Document
from docx.shared import Pt
from lxml import etree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from wordskill import engine,roles,storage
from wordskill.styles import Styles
from wordskill.package import MAIN,parse,W


def load(doc):
    stream=io.BytesIO()
    doc.save(stream)
    with ZipFile(stream)as z:parts={k:z.read(k)for k in z.namelist()}
    r=parse(parts[MAIN])
    s=Styles(parts)
    return r,s,*roles.classify(r,s)


class LayoutProtection(unittest.TestCase):
    def test_code_implicit_and_explicit(self):
        d=Document()
        d.add_heading('第1章 方法',1)
        d.add_paragraph('正文内容')
        p=d.add_paragraph('for (int i = 0; ')
        p.add_run('i < 10;').font.size=Pt(30)
        p.add_run(' i++) { sum += i; }')
        p.paragraph_format.line_spacing=Pt(38)
        d.add_paragraph('def normalize(value):')
        d.add_paragraph('const sum = values.reduce(add, 0);')
        r,s,rows,notes=load(d)
        self.assertEqual([row[2]for row in rows[2:]],['skip']*3)
        orig=[ET.tostring(p)for i,p,_,_ in rows[2:]]
        engine.style_check(s,rows,{'body':dict(line_pt=22,line_rule='exact',first_line_pt=24)},True)
        self.assertEqual([ET.tostring(p)for i,p,_,_ in rows[2:]],orig)
        self.assertEqual([i for i,_ in notes if i>=3],[3,4,5])
        self.assertEqual(roles.classify(r,s,dict(paragraphs={'3':'custom-example'}))[0][2][2],'custom-example')

    def test_ordinary_emphasis_allows_layout_but_keeps_bold(self):
        d=Document()
        p=d.add_paragraph('The class of 2020 ')
        p.add_run('and').bold=True
        p.add_run(' the next intake.')
        _,s,rows,_=load(d)
        self.assertEqual(rows[0][2],'body')
        engine.style_check(s,rows,{'body':dict(first_line_pt=24,bold=False)},True)
        p=rows[0][1]
        self.assertIsNotNone(p.find('.//'+W+'b'))
        self.assertEqual(s.sample(p)['first_line_pt'],24)

    def test_tall_mixture_keeps_paragraph_and_tabs(self):
        d=Document()
        d.add_heading('第1章 样例',1)
        p=d.add_paragraph()
        p.add_run('起始').font.size=Pt(10)
        p.add_run('大字').font.size=Pt(30)
        p.paragraph_format.line_spacing=Pt(38)
        root,s,rows,notes=load(d)
        p=rows[1][1]
        before=ET.tostring(p)
        records=engine.style_check(s,rows,{'body':dict(first_line_pt=24,line_pt=16,line_rule='exact',tab_stops=[dict(position_pt=42,align='left',leader='none')])},True)
        self.assertEqual(before,ET.tostring(p))
        self.assertTrue(any(c['status']=='待复核' for c in records))
        view=storage.inspect(root,s,rows,notes,'a'*64)
        self.assertNotIn('line_pt',view['paragraphs'][1]['properties'])

    def test_regular_prose_examples(self):
        for s in ('For a sample of size 10, the estimate is 3.', '若条件成立，则选择第一项。',
                  'A value of x = 2 gives 4.', 'Import restrictions vary.', 'Return on investment was 10%.'):
            self.assertEqual(load_doc_role(s),'body')


def load_doc_role(s):
    d=Document();d.add_paragraph(s)
    return load(d)[2][0][2]
