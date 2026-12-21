"""Field upgrades: real DOCX fixtures kept in memory; no Word or network required."""
import io,sys,unittest
from pathlib import Path
from zipfile import ZipFile
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm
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

class FieldUpgrades(unittest.TestCase):
    def load(self,d):
        stream=io.BytesIO()
        d.save(stream)
        with ZipFile(stream) as z:self.parts={k:z.read(k) for k in z.namelist()}
        self.root=F.parse(self.parts['word/document.xml'])
        sty={x.get(W+'styleId'):value(x,'name') for x in F.parse(self.parts['word/styles.xml']).findall(W+'style')}
        self.rows=sample_roles([(p,sty.get(value(find(p,'pPr'),'pStyle'),'')) for p in find(self.root,'body').findall(W+'p')])
        self.events=[]
    def run_mod(self,mod,apply=True,**config):
        def emit(code,loc,actual,expected,status,detail='',**kw):
            self.events.append((code,loc,actual,expected,status,detail,kw))
        if mod is numbering:config.update(mode='chapter',bind_heading=True)
        mod.run(self.parts,self.root,self.rows,dict(config,apply=apply),emit)
    def doc(self,*text):
        d=Document()
        for t in text:d.add_paragraph(t)
        self.load(d)
    def p(self,n):return self.rows[n-1][1]
    def nfields(self,prefix):
        return sum(t.text.strip().startswith(prefix) for t in self.root.iter(W+'instrText'))
    def mathdoc(self,numbered=True,eqtype='oMath'):
        d=Document()
        sect=d.sections[0];sect.page_width=Cm(21);sect.left_margin=sect.right_margin=Cm(3)
        d.add_paragraph('第1章 试验')
        d.add_paragraph('见公式（1-8）和式(1-8)。')
        p=d.add_paragraph()
        target=p._p
        if eqtype!='oMath':
            m=OxmlElement('m:'+eqtype);target.append(m);target=m
        math=OxmlElement('m:oMath');target.append(math)
        r=OxmlElement('m:r');math.append(r)
        t=OxmlElement('m:t');t.text='x+1';r.append(t)
        if numbered:p.add_run('（1-8）')
        self.load(d)

    def test_readonly(self):
        self.doc('第1章 开始','1.1 范围','1.3 重号','1.3 重号','图1-9 标题','图1-9 标题','见图1-9。')
        orig=dict(self.parts);before=E.tostring(self.root)
        for mod in (numbering,captions,equations):self.run_mod(mod,False)
        self.assertEqual(before,E.tostring(self.root));self.assertEqual(orig,self.parts)
        self.assertTrue(any('重号' in e[5] and e[4]=='待复核' for e in self.events))
        self.assertTrue(any(e[0]=='captions.ref' and e[4]=='待复核' for e in self.events))

    def test_outline(self):
        self.doc('第1章 开始','1.1 范围','1.3 方法','1.3 分析','1.3.1 表达','1.3.1.1 假设','第3章 结论','参考文献')
        prior=F.parse(self.parts['word/numbering.xml'])
        self.run_mod(numbering)
        after=F.parse(self.parts['word/numbering.xml'])
        for e in prior:
            self.assertIn(E.tostring(e,method='c14n'),[E.tostring(m,method='c14n') for m in after])
        self.assertEqual([txt(r[1]) for r in self.rows],['开始','范围','方法','分析','表达','假设','结论','参考文献'])
        self.assertEqual([int(v.get(W+'val')) for v in self.root.iter(W+'ilvl')],[0,1,1,1,2,3,0])
        self.assertEqual(len(set(v.get(W+'val') for v in self.root.iter(W+'numId'))),1)
        self.assertTrue(any(e[3]=='1.2' and e[4]=='已修复' for e in self.events))
        self.assertTrue(any(e[3]=='第2章' and e[4]=='已修复' for e in self.events))
        orig=E.tostring(self.root);self.run_mod(numbering);self.assertEqual(orig,E.tostring(self.root))

    def test_level_gap_does_not_fabricate_parent(self):
        self.doc('第1章 开始','1.1.1 层级跳跃')
        orig=E.tostring(self.root);self.run_mod(numbering);self.assertEqual(orig,E.tostring(self.root))
        self.assertTrue(any(e[0]=='numbering.level' for e in self.events))

    def test_reopened_list_with_hidden_number_is_flagged(self):
        self.doc('第1章 模拟重开','1.1 消失的节号')
        self.run_mod(numbering)
        nums=F.parse(self.parts['word/numbering.xml'])
        levels=nums.findall(W+'abstractNum')[-1].findall(W+'lvl')
        self.assertTrue(all(find(item,'rPr') is None for item in levels))
        find(levels[1],'numFmt').set(W+'val','none')
        find(levels[1],'lvlText').set(W+'val','')
        self.parts['word/numbering.xml']=F.xml(nums)
        self.run_mod(numbering,False)
        self.assertTrue(any(e[0]=='numbering.native' and e[1]=='原段 2' and e[4]=='待复核' for e in self.events))

    def test_split_runs_and_multiple_refs(self):
        d=Document();p=d.add_paragraph('第');p.add_run('一章');p.add_run(' 样例').bold=True
        p=d.add_paragraph('见图1');p.add_run('-3及表1-2，再见图1-3。').italic=True
        p=d.add_paragraph('图1-');p.add_run('3 收入').bold=True
        d.add_paragraph('表1-2 金额');d.add_table(2,2)
        d.add_paragraph('第2章 复核');d.add_paragraph('图2-3 资产')
        self.load(d);self.run_mod(numbering);self.run_mod(captions)
        self.assertEqual(txt(self.p(2)),'见图1-1及表1-1，再见图1-1。')
        self.assertTrue(self.p(3).findall(W+'r')[-1].find(W+'rPr/'+W+'b') is not None)
        self.assertEqual(txt(self.p(6)),'图2-1 资产')
        self.assertEqual((self.nfields('SEQ '),self.nfields('STYLEREF '),self.nfields('REF ')),(3,3,3))
        self.assertTrue(all(e[4]=='通过' for e in self.events if e[0]=='captions.link'))
        bef=E.tostring(self.root);self.run_mod(captions);self.assertEqual(bef,E.tostring(self.root))

    def test_caption_movements_are_opt_in(self):
        d=Document();d.add_paragraph('第1章 试验')
        d.add_table(1,1).cell(0,0).text='样本'
        d.add_paragraph('表1-1 数字')
        d.add_paragraph('图1-1 插图')
        img=d.add_paragraph();img.add_run()._r.append(OxmlElement('w:drawing'))
        self.load(d);self.run_mod(captions)
        self.assertEqual(self.p(2).getprevious().tag,W+'tbl')
        self.assertEqual(self.p(3).getnext(),self.p(4))
        self.load(d);self.run_mod(captions,move=[2,3])
        self.assertEqual(self.p(2).getnext().tag,W+'tbl')
        self.assertEqual(self.p(3).getprevious(),self.p(4))
        self.assertEqual(sum(e[4]=='已修复' and e[0]=='captions.position' for e in self.events),2)

    def test_manual_chapter_separate_series(self):
        self.doc('第1章 分析','图1-1 甲','第2章 数据','图2-1 乙')
        self.run_mod(captions)
        self.assertIn('ThFigC1',instr(self.p(2)));self.assertIn('ThFigC2',instr(self.p(4)))
        self.assertEqual(self.nfields('STYLEREF'),0)

    def test_date_money_and_nouns_are_not_references(self):
        d=Document();d.add_paragraph('第1章 分析')
        examples=['资产负债表1-2月份金额超过上年。','该企业利润表1-2月累计发生额为 10 万元。',
                  '编制资产负债表1.2万元。','统计表1.2个百分点。','例图1-2。','据表1-2 亿元。']
        for text in examples:d.add_paragraph(text)
        d.add_paragraph('见图1-2，表1-2所示。')
        d.add_paragraph('图1-2 样本');d.add_paragraph('表1-2 营收')
        self.load(d);self.run_mod(captions)
        self.assertEqual([txt(self.p(i)) for i in range(2,2+len(examples))],examples)
        self.assertEqual(sum(e[0]=='captions.ambiguous' and e[4]=='待复核' for e in self.events),len(examples))
        self.assertEqual(self.nfields('REF '),2)
        self.assertEqual(txt(self.p(2+len(examples))),'见图1-1，表1-1所示。')
        self.doc('第1章 论述','1.2万元累计金额','表1.2 万元利息')
        self.run_mod(numbering);self.run_mod(captions)
        self.assertEqual(txt(self.p(2)),'1.2万元累计金额')
        self.assertEqual(txt(self.p(3)),'表1.2 万元利息')
        self.assertEqual(self.nfields('SEQ '),0)

    def test_mixed_figure_group_protects_only_its_own_sequence(self):
        d=Document();d.add_paragraph('第1章 报表')
        d.add_paragraph('图1-1 含换行\n');d.add_paragraph('图1-2 金额')
        d.add_paragraph('表1-1 金额');d.add_paragraph('如图1-2所示。')
        d.add_paragraph('第2章 附件');d.add_paragraph('图2-1 附件')
        self.load(d);self.run_mod(numbering);self.run_mod(captions)
        self.assertFalse(instr(self.p(2)));self.assertFalse(instr(self.p(3)))
        self.assertIn('SEQ ThTable',instr(self.p(4)));self.assertFalse(instr(self.p(5)))
        self.assertIn('SEQ ThFig',instr(self.p(7)))
        self.assertEqual(sum(e[0]=='captions.sequence' and e[4]=='待复核' for e in self.events),2)

    def test_mixed_equation_group_protects_both_directions(self):
        for protected in (0,1):
            d=Document();d.add_paragraph('第1章 报表')
            for j in range(2):
                p=d.add_paragraph();target=p._p
                if j==protected:
                    wrapper=OxmlElement('m:oMathPara');target.append(wrapper);target=wrapper
                math=OxmlElement('m:oMath');target.append(math)
                r=OxmlElement('m:r');math.append(r)
                t=OxmlElement('m:t');t.text='a+b';r.append(t)
                p.add_run('（1-%s）'%(j+1))
            d.add_paragraph('参见式（1-1）及式（1-2）。')
            self.load(d);self.run_mod(numbering);before=E.tostring(self.root)
            self.run_mod(equations)
            self.assertEqual(E.tostring(self.root),before)
            self.assertEqual(self.nfields('SEQ '),0)
            self.assertEqual(sum(e[0]=='equations.sequence' and e[4]=='待复核' for e in self.events),2)
            self.run_mod(equations,unwrap_display=True)
            self.assertEqual(self.nfields('SEQ '),2)
            self.assertEqual(self.nfields('REF '),2)

    def test_ambiguous_target(self):
        orig=['第1章 方法','图1-3 测试甲','图1-3 测试乙','详见图1-3。']
        self.doc(*orig);self.run_mod(captions)
        self.assertEqual(self.nfields('REF '),0);self.assertEqual(txt(self.p(4)),orig[3])
        self.doc(*orig);self.run_mod(captions,targets={'4:图1-3':3})
        self.assertIn('REF ThFig3',instr(self.p(4)));self.assertEqual(txt(self.p(4)),'详见图1-2。')
        self.doc(*orig)
        with self.assertRaises(ValueError):self.run_mod(captions,targets={'4:图1-3':4})

    def test_existing_bookmark_and_broken_ref(self):
        self.doc('第1章 数据','图1-8 甲','参见图1-8。')
        p=self.p(1)
        p.append(E.Element(W+'bookmarkStart',{W+'name':'ThFig2',W+'id':'9'}));p.append(E.Element(W+'bookmarkEnd',{W+'id':'9'}))
        self.run_mod(captions)
        self.assertIn('ThFig2x',instr(self.p(3)))
        self.p(2).find(W+'bookmarkStart').set(W+'name','Foreign')
        self.run_mod(captions,False)
        self.assertTrue(any(e[0]=='captions.link' and e[4]=='待复核' for e in self.events))

    def test_math_object_and_tab_alignment(self):
        self.mathdoc()
        before=E.tostring(next(self.root.iter(M+'oMath')))
        self.run_mod(numbering);self.run_mod(equations)
        p=self.p(3)
        self.assertEqual(E.tostring(next(self.root.iter(M+'oMath'))),before)
        self.assertEqual(txt(p),'（1-1）');self.assertEqual(txt(self.p(2)),'见公式（1-1）和式(1-1)。')
        self.assertEqual(self.nfields('REF '),2);self.assertEqual(self.nfields('SEQ '),1)
        tabs=p.findall(W+'pPr/'+W+'tabs/'+W+'tab')
        self.assertEqual([(t.get(W+'val'),int(t.get(W+'pos'))) for t in tabs],[('center',4252),('right',8504)])
        before=E.tostring(self.root);self.run_mod(equations);self.assertEqual(E.tostring(self.root),before)
    def test_math_preserves_unknown_wrapper(self):
        self.mathdoc(eqtype='oMathPara')
        orig=E.tostring(self.root);self.run_mod(equations)
        self.assertEqual(E.tostring(self.root),orig)
        self.assertTrue(any(e[0]=='equations.layout' and e[4]=='待复核' for e in self.events))
    def test_single_wrapper_optin_and_multiline_guard(self):
        self.mathdoc(eqtype='oMathPara')
        before=E.tostring(next(self.root.iter(M+'oMath')))
        self.run_mod(equations,unwrap_display=True)
        self.assertEqual(before,E.tostring(next(self.root.iter(M+'oMath'))))
        self.assertFalse(list(self.root.iter(M+'oMathPara')))
        self.assertEqual(self.nfields('REF '),2)
        self.mathdoc(eqtype='oMathPara')
        next(self.root.iter(M+'oMath')).append(OxmlElement('m:eqArr'))
        before=E.tostring(self.root)
        self.run_mod(equations,unwrap_display=True)
        self.assertEqual(before,E.tostring(self.root))

    def test_no_claim_about_unlabelled_math(self):
        self.mathdoc(False)
        orig=E.tostring(self.root);self.run_mod(equations)
        self.assertEqual(E.tostring(self.root),orig)
        self.assertTrue(any(e[0]=='equations.unclassified' for e in self.events))

if __name__=='__main__':unittest.main()
