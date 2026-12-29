"""Regression cases for prose, captions and unbound cross-references."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from docx import Document
from docx.oxml import OxmlElement
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from main import parser, run
from wordskill import native, roles
from wordskill.native.field_utils import W, instr, raw
from wordskill.package import read_package
from wordskill.styles import Styles


class CaptionSafety(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)

    def transform(self,doc,options=None):
        f=self.folder/'sample.docx'
        doc.save(f)
        parts,root,_=read_package(f)
        rows,_=roles.classify(root,Styles(parts))
        plan={'captions':dict(apply=True,**(options or {}))}
        findings=native.run(parts,root,rows,plan,apply=True)
        return parts,root,rows,findings

    def example(self,prose,label):
        doc=Document()
        doc.add_heading('第1章 设计',1)
        doc.add_paragraph(prose)
        doc.add_paragraph(label)
        doc.add_table(2,2)
        return doc

    def test_single_reference_converts_only_number_and_survives_reopen(self):
        doc=self.example('见表 9，详见表 9。','表 9 主要数据')
        doc.paragraphs[1].add_run('保留强调').bold=True
        parts,root,rows,_=self.transform(doc)
        self.assertEqual(raw(rows[1][1]),'见表 1-1，详见表 1-1。保留强调')
        self.assertEqual(instr(rows[1][1]).count('REF ThTable3'),2)
        self.assertIsNotNone(rows[1][1].find('.//'+W+'b'))
        before=ET.tostring(root)
        native.run(parts,root,roles.classify(root,Styles(parts))[0],{'captions':{'apply':True}},apply=True)
        self.assertEqual(ET.tostring(root),before)

    def test_figure_description_is_a_reference(self):
        doc=Document()
        doc.add_heading('第1章 方法',1)
        doc.add_paragraph('图 4 为流程示意图。')
        doc.add_paragraph().add_run()._r.append(OxmlElement('w:drawing'))
        doc.add_paragraph('图 4 系统流程')
        _,root,rows,_=self.transform(doc)
        self.assertEqual([r[2] for r in rows],['h1','body','image','figure'])
        self.assertIn('REF ThFig4',instr(rows[1][1]))
        self.assertEqual(raw(rows[3][1]),'图 1-1 系统流程')
        self.assertEqual(instr(root).count('SEQ '),1)

    def test_sentence_at_start_is_not_a_second_caption(self):
        for intro,label in [('表 1 为本次实验的汇总数据。','表 1 规范表'),
                            ('表 1-2 列出了结果。','表 1-2 规范表'),
                            ('Table 1 shows the main results.','Table 1  Results'),
                            ('Tabelle 1 zeigt die Ergebnisse.','Tabelle 1 Kosten'),
                            ('Tableau 1 présente les résultats.','Tableau 1 Mesures')]:
            with self.subTest(intro=intro):
                _,root,rows,_=self.transform(self.example(intro,label))
                self.assertEqual(rows[1][2],'body')
                self.assertEqual(instr(root).count('SEQ '),1)
                self.assertIn('REF ThTable3',instr(rows[1][1]))
                self.assertIn('1-1',raw(rows[2][1]))

    def test_noun_phrases_and_code_numbers_never_gain_fields(self):
        samples=['收益表 1 万元','见表 1.25%','利润表1月份','资产负债表 1','图 1 千米',
                 '参见表 1.1.2','图 1 个示例','版本号见表1a','参见表1–3','See Table 1A.']
        for sample in samples:
            with self.subTest(sample=sample):
                _,_,rows,_=self.transform(self.example(sample,'表 1 摘要'))
                self.assertEqual(raw(rows[1][1]),sample)
                self.assertNotIn('REF ',instr(rows[1][1]))
                self.assertNotIn('SEQ ',instr(rows[1][1]))

    def test_number_coincidence_after_renumbering_never_creates_a_target(self):
        doc=self.example('见表 1-1。','表 1-7 规范表')
        parts,root,rows,findings=self.transform(doc)
        self.assertTrue(any(r['code']=='captions.ref' and r['status']=='待复核' for r in findings))
        self.assertNotIn('REF ',instr(rows[1][1]))
        original=ET.tostring(root)
        for _ in range(2):
            check=native.run(parts,root,rows,{'captions':{'apply':True}},apply=True)
            self.assertNotIn('REF ',instr(rows[1][1]))
            self.assertEqual(ET.tostring(root),original)
            self.assertTrue(any(r['code']=='captions.ref' and r['status']=='待复核' for r in check))
        native.run(parts,root,rows,{'captions':{'apply':True,'targets':{'2:表 1-1':3}}},apply=True)
        self.assertIn('REF ThTable3',instr(rows[1][1]))

    def test_do_not_convert_only_half_a_grouped_reference(self):
        for text in ('见表 1至3。','见表 1、2。','See Table 1 and 2.','See Table 1 to 3.'):
            with self.subTest(text=text):
                _,_,rows,items=self.transform(self.example(text,'表 1 示例'))
                self.assertEqual(raw(rows[1][1]),text)
                self.assertNotIn('REF ',instr(rows[1][1]))
                self.assertTrue(any(r['code']=='captions.ambiguous' for r in items))

    def test_respect_mixed_emphasis_inside_the_number(self):
        d=self.example('见表 ','表 1-14 数据')
        p=d.paragraphs[1]
        p.add_run('1-')
        p.add_run('14').bold=True
        p.add_run('。')
        _,_,rows,items=self.transform(d)
        self.assertEqual(raw(rows[1][1]),'见表 1-14。')
        self.assertIsNotNone(rows[1][1].find('.//'+W+'b'))
        self.assertTrue(any(r['code']=='captions.ambiguous' for r in items))

    def test_manual_single_number_is_not_applied_to_a_date_or_units(self):
        for title in ('表 1 亿元','表 1 个月','表 1 份','图 1 kg','表 1 世纪'):
            with self.subTest(text=title):
                _,_,rows,items=self.transform(self.example('其他正文',title))
                self.assertNotIn('SEQ ',instr(rows[2][1]))

    def test_same_length_number_keeps_emphasis_when_binding(self):
        d=self.example('见表 ','表 ')
        p=d.paragraphs[1]
        p.add_run('1-')
        p.add_run('4').bold=True
        p.add_run('。')
        q=d.paragraphs[2]
        q.add_run('1-')
        q.add_run('4').italic=True
        q.add_run(' 数据')
        _,_,rows,items=self.transform(d)
        self.assertIn('REF ThTable3',instr(rows[1][1]))
        self.assertEqual(raw(rows[1][1]),'见表 1-1。')
        self.assertEqual([raw(r) for r in rows[1][1].findall(W+'r') if raw(r) and r.find(W+'rPr/'+W+'b') is not None],['1'])
        self.assertEqual([raw(r) for r in rows[2][1].findall(W+'r') if raw(r) and r.find(W+'rPr/'+W+'i') is not None],['1'])

    def test_duplicate_requires_explicit_target(self):
        doc=self.example('详见表 1。','表 1 甲')
        doc.add_paragraph('表 1 乙')
        doc.add_table(2,2)
        _,_,rows,findings=self.transform(doc)
        self.assertEqual(raw(rows[1][1]),'详见表 1。')
        self.assertTrue(any(e['code']=='captions.ref' and e['status']=='待复核'for e in findings))
        _,_,rows,_=self.transform(doc,{'targets':{'2:表 1':4}})
        self.assertIn('REF ThTable4',instr(rows[1][1]))

    def test_no_guess_between_single_and_chapter_number(self):
        _,_,rows,findings=self.transform(self.example('见表 1。','表 1-1 规范表'))
        self.assertEqual(raw(rows[1][1]),'见表 1。')
        self.assertTrue(any(c['code']=='captions.ref' and c['status']=='待复核' for c in findings))

    def test_title_verb_and_caption_style_are_not_blanket_suppressed(self):
        doc=self.example('其他正文','表 1 数据变化。')
        doc.paragraphs[2].style='Caption'
        _,_,rows,_=self.transform(doc)
        self.assertEqual(rows[2][2],'table')
        self.assertIn('SEQ ThTable',instr(rows[2][1]))

    def test_equation_mentions_require_a_complete_label_in_context(self):
        from wordskill.quality import references
        doc=Document()
        doc.add_heading('第1章 模型',1)
        p=doc.add_paragraph('格式（8）、样式（8）、仪式（8）、方')
        start=OxmlElement('w:bookmarkStart')
        start.set(W+'id','297');start.set(W+'name','LocalMarker')
        end=OxmlElement('w:bookmarkEnd');end.set(W+'id','297')
        p._p.append(start)
        p.add_run('式（8）').italic=True
        p._p.append(end)
        p.add_run('。参见式（8）、公式（8）和表达式（8）。')
        eq=doc.add_paragraph()
        math=OxmlElement('m:oMath')
        mr=OxmlElement('m:r');mt=OxmlElement('m:t')
        mt.text='x+y';mr.append(mt);math.append(mr);eq._p.append(math)
        eq.add_run('（8）')
        f=self.folder/'equation.docx'
        doc.save(f)
        parts,root,_=read_package(f)
        rows,_=roles.classify(root,Styles(parts))
        native.run(parts,root,rows,{'equations':{'apply':True}},apply=True)
        self.assertEqual(raw(rows[1][1]),'格式（8）、样式（8）、仪式（8）、方式（8）。参见式（1-1）、公式（1-1）和表达式（1-1）。')
        self.assertEqual(instr(rows[1][1]).count('REF ThEq3'),3)
        self.assertFalse(references(root,rows))
        self.assertEqual(len(list(rows[1][1].iter(W+'i'))),1)

    def test_single_equation_and_homonyms(self):
        doc=Document()
        doc.add_heading('第1章 模型',1)
        doc.add_paragraph('方式（8）与公式（8），参见式（8）。')
        p=doc.add_paragraph()
        math=OxmlElement('m:oMath')
        mr=OxmlElement('m:r')
        mt=OxmlElement('m:t');mt.text='x+y';mr.append(mt);math.append(mr)
        p._p.append(math)
        p.add_run('（8）')
        _,_,rows,_=self.transform(doc)
        parts,root,_=read_package(self.folder/'sample.docx')
        rows,_=roles.classify(root,Styles(parts))
        native.run(parts,root,rows,{'equations':{'apply':True}},apply=True)
        self.assertEqual(raw(rows[1][1]),'方式（8）与公式（1-1），参见式（1-1）。')
        self.assertEqual(instr(rows[1][1]).count('REF ThEq3'),2)
        self.assertEqual(raw(rows[2][1]),'（1-1）')

    def test_international_suffix_moves_outside_counter(self):
        for language,label,separator in [('en','Chapter',':'),('de','Kapitel','.'),('es','Capítulo',':')]:
            doc=self.example('Refer to Table 6.','Table 6 Data')
            doc.paragraphs[0].text=label+' 1'+separator+' Methods'
            f=self.folder/'input.docx'
            doc.save(f)
            parts,root,_=read_package(f)
            plan={'numbering':{'mode':'chapter','language':language,'suffix':separator,'apply':True},
                  'captions':{'apply':True}}
            rows,_=roles.classify(root,Styles(parts))
            native.run(parts,root,rows,plan,apply=True)
            self.assertEqual(raw(rows[0][1]),separator+' Methods')
            self.assertNotIn((label+' %1'+separator).encode(),parts['word/numbering.xml'])
            self.assertIn('STYLEREF',instr(rows[2][1]))
            self.assertEqual(raw(rows[1][1]),'Refer to Table 1-1.')
            before=ET.tostring(root)
            checks=native.run(parts,root,roles.classify(root,Styles(parts))[0],plan,apply=True)
            self.assertEqual(before,ET.tostring(root))
            self.assertEqual([r['status'] for r in checks if r['code']=='numbering.native'],['通过'])

    def test_range_separators_warn_without_converting_either_end(self):
        from wordskill.quality import references
        for line in ('参见表1–3。','参照表 1 — 3。','见表1/3。','表 1 – 3 为结果',
                     '参见表1–表3。','参见表 1 至表 3。','See Table 1–3.',
                     'Results in Tables 1-3.','Tables 1 and 3 show results.',
                     'Table 1 through Table 3.','见表1-1—1-3。','参见表 1.1~1.3。'):
            with self.subTest(line=line):
                d=self.example(line,'表 1 首组')
                d.add_paragraph('表 3 末组')
                d.add_table(1,1)
                parts,root,rows,checks=self.transform(d)
                self.assertEqual(rows[1][2],'body')
                self.assertEqual(raw(rows[1][1]),line)
                self.assertNotIn('REF ',instr(rows[1][1]))
                self.assertTrue(any(r['code']=='captions.ambiguous' for r in checks))
                self.assertEqual([r['code'] for r in references(root,rows)],['QA.unbound_references'])
                previous=ET.tostring(root)
                for _ in range(2):
                    fresh,_=roles.classify(root,Styles(parts))
                    native.run(parts,root,fresh,{'captions':{'apply':True}},apply=True)
                    self.assertEqual(ET.tostring(root),previous)
                    self.assertEqual([r['code'] for r in references(root,fresh)],['QA.unbound_references'])

    def test_figure_range_with_styled_endpoint_and_separate_reference(self):
        from wordskill.quality import references
        d=Document()
        d.add_heading('第1章 报告',1)
        p=d.add_paragraph('Figures 1')
        p.add_run('–').bold=True
        p.add_run('3. See Figure 1.')
        d.add_paragraph().add_run()._r.append(OxmlElement('w:drawing'))
        d.add_paragraph('Figure 1 Workflow')
        _,root,rows,items=self.transform(d)
        self.assertEqual(raw(rows[1][1]),'Figures 1–3. See Figure 1-1.')
        self.assertEqual(instr(rows[1][1]).count('REF ThFig4'),1)
        self.assertEqual(len(list(rows[1][1].iter(W+'b'))),1)
        self.assertTrue(any(r['code']=='captions.ambiguous' for r in items))
        self.assertEqual(references(root,rows)[0]['actual'],1)

    def test_range_across_bookmark_is_not_half_changed(self):
        from wordskill.quality import references
        d=self.example('参见表 1','表 1 方案')
        p=d.paragraphs[1]
        for tag in ('bookmarkStart','bookmarkEnd'):
            mark=OxmlElement('w:'+tag)
            mark.set(W+'id','44')
            if tag=='bookmarkStart':mark.set(W+'name','LocalRange')
            p._p.append(mark)
            if tag=='bookmarkStart':p.add_run('–')
        p.add_run('表 3。另见表 1。')
        _,root,rows,_=self.transform(d)
        self.assertEqual(raw(rows[1][1]),'参见表 1–表 3。另见表 1-1。')
        self.assertEqual(instr(rows[1][1]).count('REF '),1)
        self.assertEqual(references(root,rows)[0]['code'],'QA.unbound_references')

    def test_fully_labeled_mentions_and_chapter_hyphens_still_bind(self):
        from wordskill.quality import references
        for line,label,refs in [('见表 1-3。','表 1-3 成果',1),
                                ('见表 1 - 3。','表 1-3 成果',1),
                                ('见表1。另见表1。','表 1 成果',2),
                                ('如表1及表1所示。','表 1 成果',2),
                                ('See Table 1 and Table 1.','Table 1 Results',2)]:
            with self.subTest(line=line):
                _,root,rows,checks=self.transform(self.example(line,label))
                self.assertEqual(instr(rows[1][1]).count('REF '),refs)
                self.assertFalse(references(root,rows))
                self.assertFalse(any(r['code']=='captions.ambiguous'for r in checks))

    def test_equation_ranges_keep_both_endpoints_and_independent_link(self):
        from wordskill.quality import references
        for line in ('公式（1）至（3）','参见式（1）、（3）','式（1）–式（3）',
                     'See Equation (1)–(3)','See Eqs. (1) through (3)'):
            with self.subTest(line=line):
                d=Document()
                d.add_heading('第1章 方法',1)
                p=d.add_paragraph(line+'。另见式（1）。方式（1）至（3）。')
                for n in ('1','3'):
                    eq=d.add_paragraph()
                    math=OxmlElement('m:oMath')
                    r=OxmlElement('m:r');t=OxmlElement('m:t')
                    t.text='x+y';r.append(t);math.append(r);eq._p.append(math)
                    eq.add_run('（'+n+'）')
                f=self.folder/'sample.docx'
                d.save(f)
                parts,root,_=read_package(f)
                rows,_=roles.classify(root,Styles(parts))
                checks=native.run(parts,root,rows,{'equations':{'apply':True}},apply=True)
                self.assertEqual(raw(rows[1][1]),line+'。另见式（1-1）。方式（1）至（3）。')
                self.assertEqual(instr(rows[1][1]).count('REF '),1)
                self.assertTrue(any(r['code']=='equations.ambiguous' for r in checks))
                self.assertEqual(references(root,rows)[0]['actual'],1)

    def test_both_previously_linked_range_endpoints_are_valid(self):
        from wordskill.quality import references
        d=self.example('参见表1和表3。','表 1 对照')
        d.add_paragraph('表 3 样本')
        d.add_table(2,2)
        parts,root,rows,_=self.transform(d)
        p=rows[1][1]
        self.assertEqual(instr(p).count('REF '),2)
        join=next(t for t in p.iter(W+'t') if '和' in (t.text or ''))
        join.text=join.text.replace('和','–')
        self.assertEqual(raw(p),'参见表1-1–表1-2。')
        self.assertFalse(references(root,rows))
        old=ET.tostring(p)
        checks=native.run(parts,root,rows,{'captions':{'apply':True}},apply=True)
        self.assertFalse(any(r['code']=='captions.ambiguous' for r in checks))
        self.assertEqual(ET.tostring(p),old)

    def test_english_caption_gap_note_preserves_the_reason(self):
        from wordskill import report_en
        d=self.example('仅作说明。','表 7 方案')
        f=self.folder/'source.docx'
        d.save(f)
        parts,root,_=read_package(f)
        rows,_=roles.classify(root,Styles(parts))
        checks=native.run(parts,root,rows,{'captions':{'apply':False}},apply=False)
        row=next(x for x in checks if x['code']=='captions.sequence')
        self.assertEqual(row['detail'],'题注跳号或章号不符，手打题注')
        explanation=report_en.finding(row)['detail'].lower()
        self.assertIn('chapter',explanation)
        self.assertIn('typed caption',explanation)
        self.assertIn('gap',explanation)
        self.assertNotIn('original note',explanation)

    def test_split_number_and_unit_context(self):
        doc=self.example('参见表','表 9 数据')
        doc.paragraphs[1].add_run(' 9。').italic=True
        _,_,rows,_=self.transform(doc)
        self.assertIn('REF ThTable3',instr(rows[1][1]))
        self.assertEqual(raw(rows[1][1]),'参见表 1-1。')
