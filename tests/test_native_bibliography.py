"""Offline, synthetic references only. Exercise editable Word fields, not just text."""
from pathlib import Path
import copy,sys,unittest,tempfile,zipfile
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from wordskill.native import bibliography as bib, ref_audit as audit, native_refs as nr

def read_fixture(source):
    with zipfile.ZipFile(source) as doc:
        parts={k:doc.read(k) for k in doc.namelist()}
    return parts,nr.parse(parts['word/document.xml'])

def scan_fixture(source):
    return audit.scan_tree(*read_fixture(source))

def convert_fixture(source,target,paragraphs,**options):
    parts,root=read_fixture(source)
    nr.convert_tree(parts,root,paragraphs,**options)
    parts['word/document.xml']=nr.xml(root)
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
        for name,blob in parts.items():
            z.writestr(name,blob)

class BibliographyUpgrade(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/'原稿.docx';self.dst=self.src.with_name('副本.docx')
        d=self.d=Document()
        d.add_paragraph('第1章 文献举例')
        p=d.add_paragraph('样本数组A[1]，论文[')
        p.add_run('2').bold=True
        p.add_run(']，再引[1]。')
        d.add_paragraph('复引[2]。')
        d.add_paragraph('参考文献')
        d.add_paragraph('[1] 张某。模拟测试[J]。会计研究，2020，42（3）：10-15。')
        d.add_paragraph('[2] X Smith. Synthetic title[M]. London: Test Press, 2024')
        d.add_paragraph('附录')
        d.add_paragraph('后置内容')
        d.save(self.src)
    def execute(self,**options):
        parts,root=read_fixture(self.src)
        roles=['h1','body','body','back','ref','ref','back','skip']
        rows=[(i,p,s,'') for i,(p,s) in enumerate(zip(root.find(nr.W+'body').findall(nr.W+'p'),roles),1)]
        issues=[]
        bib.run(parts,root,rows,options,lambda *a,**kw:issues.append((a,kw)))
        return parts,root,issues
    def test_legacy_auto_and_split(self):
        before=self.src.read_bytes()
        convert_fixture(self.src,self.dst,[2,3],order='first')
        self.assertEqual(self.src.read_bytes(),before)
        d=Document(self.dst)
        self.assertEqual(d.paragraphs[1].text,'样本数组A[1]，论文[1]，再引[2]。')
        self.assertFalse(d.paragraphs[1].runs[0].font.superscript)
        self.assertTrue(d.paragraphs[4].text.startswith('X Smith'))
        s=scan_fixture(self.dst)
        self.assertEqual([a['n'] for a in s['occurrences']],[1,2,1])
        self.assertEqual((s['mapping'],s['native']),([],[]))
        self.assertEqual(len(s['fields']),3)
    def test_character_selection(self):
        self.d.paragraphs[1].text='A[9] Smith[2] 后文[1]。'
        t=self.d.paragraphs[1].text
        self.d.save(self.src)
        chosen=[[t.index(x),t.index(x)+len(x),x] for x in ('[2]','[1]')]
        convert_fixture(self.src,self.dst,[3],spans={'2':chosen},order='first')
        self.assertEqual(Document(self.dst).paragraphs[1].text,'A[9] Smith[1] 后文[2]。')
        a=scan_fixture(self.dst)
        self.assertFalse(a['mapping']+a['native'])
    def test_stale_or_overlapping_spans(self):
        for sel in ([[-1,3,'[1]']],[[1,4,'[2]']],[[1,4,'[2]'],[2,5,'[1]']],[]):
            with self.assertRaises(ValueError):convert_fixture(self.src,self.dst,[3],spans={'2':sel})
            self.assertFalse(self.dst.exists())
    def test_partial_guard(self):
        self.d.paragraphs[2].text='A[1]'
        self.d.paragraphs[1].text='仅引文[2]。'
        self.d.save(self.src)
        with self.assertRaises(ValueError):convert_fixture(self.src,self.dst,[2])
        self.assertFalse(self.dst.exists())
    def test_plugin_and_footnote_protection(self):
        instr=OxmlElement('w:instrText');instr.text=' ADDIN ZOTERO_ITEM CSL_CITATION '
        self.d.paragraphs[1].add_run()._r.append(instr)
        self.d.save(self.src)
        parts,root,issues=self.execute(apply=True,ascii=True,punctuation=True,native=True,paragraphs=[2,3])
        self.assertEqual(issues[0][0][0],'BIB.PLUGIN')
        self.assertIn('2020，',nr.text(root))
        with self.assertRaises(ValueError):convert_fixture(self.src,self.dst,[2,3])
        self.assertFalse(self.dst.exists())
    def test_hidden_table_and_atomicity(self):
        self.d.add_table(1,1).cell(0,0).text='资料[2]';self.d.save(self.src)
        parts,root=read_fixture(self.src);snapshot=(nr.xml(root),dict(parts))
        with self.assertRaises(ValueError):nr.convert_tree(parts,root,[2,3],order='first')
        self.assertEqual(snapshot,(nr.xml(root),parts))
    def test_crossing_bookmark(self):
        p=self.d.paragraphs[1];start=OxmlElement('w:bookmarkStart')
        start.set(qn('w:id'),'7');start.set(qn('w:name'),'Protected')
        p.runs[1]._r.addprevious(start);self.d.save(self.src)
        parts,root=read_fixture(self.src);snapshot=(nr.xml(root),dict(parts))
        with self.assertRaises(ValueError):nr.convert_tree(parts,root,[2,3],order='keep')
        self.assertEqual(snapshot,(nr.xml(root),parts))
    def test_audit_no_writes(self):
        before=self.src.read_bytes()
        parts,root,issues=self.execute(native=True,paragraphs=[2,3],order='first',ascii=True,punctuation=True)
        other,doc=read_fixture(self.src)
        self.assertEqual((parts,nr.xml(root)),(other,nr.xml(doc)))
        self.assertEqual(before,self.src.read_bytes())
        self.assertTrue({'BIB.ORDER','BIB.AMBIG','BIB.STOP'}<={a[0] for a,k in issues})
        self.assertNotIn('已修复',[a[4] for a,k in issues])
    def test_optin_repair(self):
        parts,root,issues=self.execute(apply=True,native=True,paragraphs=[2,3],order='first',ascii=True,punctuation=True)
        parts['word/document.xml']=nr.xml(root)
        with zipfile.ZipFile(self.dst,'x') as z:
            for name,data in parts.items():z.writestr(name,data)
        d=Document(self.dst)
        self.assertEqual(d.paragraphs[5].text,'张某.模拟测试[J].会计研究,2020,42(3):10-15.')
        self.assertTrue(d.paragraphs[4].text.endswith('2024.'))
        self.assertEqual(d.paragraphs[-1].text,'后置内容')
        hist=scan_fixture(self.dst)
        self.assertEqual((hist['native'],hist['mapping']),([],[]))
        self.assertIn(('BIB.REF','已修复'),[(a[0],a[4]) for a,k in issues])
    def test_shapes(self):
        samples=['作者. 题名[J]. 刊名, 2023, 12(1):3-5.',
            'Smith, A. Title[M]. Chengdu: Press, 2024.',
            '作者. 学位论文[D]. 成都: 某大学, 2024.',
            '作者. A[C]//论文集. 上海: 机构, 2021.',
            '作者. 产品[P]. CN12345678, 2024.',
            '作者. GB/T 999-2023[S]. 北京: 出版社, 2023.',
            '作者. 报道[N]. 报刊, 2024-12-03(08).',
            '作者. 报告[R]. 北京: 研究院, 2024.',
            '作者. 网页[EB/OL]. (2024-03-31)[2024-12-01]. https://example.org/.']
        for title in samples:
            with self.subTest(title=title):self.assertFalse(bib.inspect_entry(title)[1])
        for title in ['[1] 作者. 引文[D]. 成都.', '作者. 单篇[J]. 刊名, 2024.', '作者. 题名[M].',
                      '作者. 题名[EB/OL]. [2024-03-31].','作者. 缺少类型.']:
            with self.subTest(title=title):self.assertTrue(bib.inspect_entry(title)[1])
    def test_punctuation_links_and_runs(self):
        raw='作者. 题名：重要，案例[J]。测试，2023，3：45。'
        self.assertEqual(bib.punctuation(raw,True,True),'作者. 题名：重要，案例[J].测试,2023,3:45.')
        self.assertEqual(bib.punctuation('X. T[EB/OL]. https://x.test/中，文',True,True),'X. T[EB/OL]. https://x.test/中，文')
        p=self.d.add_paragraph('A');p.add_run('B').bold=True;p.add_run('  ')
        bib.patch_text(p._p,'AB.  ')
        self.assertEqual(p.text,'AB.  ');self.assertTrue(p.runs[1].bold)
    def remove_list(self,parts):
        parts.pop('word/numbering.xml')
        for name,attr,key in [('word/_rels/document.xml.rels','Type',nr.NUMREL),('[Content_Types].xml','PartName','/word/numbering.xml')]:
            e=nr.E.fromstring(parts[name])
            for t in list(e):
                if t.get(attr)==key:e.remove(t)
            parts[name]=nr.xml(e)

    def check_list(self,parts):
        rs=nr.E.fromstring(parts['word/_rels/document.xml.rels'])
        ct=nr.E.fromstring(parts['[Content_Types].xml'])
        self.assertEqual([x.get('Target') for x in rs if x.get('Type')==nr.NUMREL],['numbering.xml'])
        self.assertEqual([x.get('ContentType') for x in ct if x.get('PartName')=='/word/numbering.xml'],[nr.NUMTYPE])
        self.assertEqual(len({x.get('Id') for x in rs}),len(rs))
        self.assertEqual(nr.E.fromstring(parts['word/numbering.xml']).tag,nr.W+'numbering')

    def test_missing_numbering(self):
        parts,root=read_fixture(self.src);self.remove_list(parts)
        nr.convert_tree(parts,root,[2,3],order='first')
        self.check_list(parts)
        nums=nr.E.fromstring(parts['word/numbering.xml'])
        self.assertEqual(len(nums.findall(nr.W+'num')),1)
        styleids={nr.val(y) for y in nr.E.fromstring(parts['word/styles.xml']).iter(nr.W+'numId')}
        self.assertNotIn(nums.find(nr.W+'num').get(nr.W+'numId'),styleids)

    def test_dangling_rel_requires_manual_review(self):
        parts,root=read_fixture(self.src);parts.pop('word/numbering.xml')
        original=(nr.xml(root),dict(parts))
        with self.assertRaises(ValueError):nr.convert_tree(parts,root,[2,3],order='first')
        self.assertEqual(original,(nr.xml(root),parts))

    def test_caption_and_bib_ref_same_paragraph(self):
        from wordskill.native import numbering,captions
        d=Document()
        d.add_paragraph('第1章 示例')
        d.add_paragraph('见表1-4，并参照证据[2]与原文[1]。')
        d.add_paragraph('表1-4 销量')
        d.add_table(2,2).cell(0,0).text='样本'
        d.add_paragraph('参考文献')
        d.add_paragraph('[1] 甲. 题名[J]. 刊名, 2024, 10(3):1-4.')
        d.add_paragraph('[2] 乙. 书名[M]. 成都: 测试机构, 2022.')
        d.save(self.src)
        parts,root=read_fixture(self.src);self.remove_list(parts)
        rows=[(i,p,s,'') for i,(p,s) in enumerate(zip(root.find(nr.W+'body').findall(nr.W+'p'),
                                                        ['h1','body','table','back','ref','ref']),1)]
        def emit(*args,**kwargs):pass
        numbering.run(parts,root,rows,dict(apply=True,mode='chapter',bind_heading=True),emit)
        captions.run(parts,root,rows,dict(apply=True),emit)
        def codes():
            return [i.text.strip() for i in rows[1][1].iter(nr.W+'instrText')]
        original=codes()
        self.assertEqual(len(original),1)
        self.assertIn('ThTable',original[0])
        bib.run(parts,root,rows,dict(apply=True,native=True,order='first',paragraphs=[2]),emit)
        self.check_list(parts)
        self.assertEqual(len(codes()),3)
        self.assertEqual(codes()[0],original[0])
        self.assertTrue(all('REF Bib_' in item for item in codes()[1:]))
        nums=nr.E.fromstring(parts['word/numbering.xml'])
        self.assertEqual(len({num.get(nr.W+'numId') for num in nums.findall(nr.W+'num')}),2)
        marks=[m.get(nr.W+'id') for m in root.iter(nr.W+'bookmarkStart')]
        self.assertEqual((len(marks),len(set(marks))),(3,3))
        parts['word/document.xml']=nr.xml(root)
        with zipfile.ZipFile(self.dst,'x') as z:
            for k,v in parts.items():z.writestr(k,v)
        doc=Document(self.dst)
        self.assertEqual(doc.paragraphs[1].text,'见表1-1，并参照证据[1]与原文[2]。')
        s=scan_fixture(self.dst)
        self.assertFalse(s['native']+s['mapping'])

    def test_partial_selection_cannot_leave_stale_manual_number(self):
        self.d.paragraphs[1].text='乙[2]，甲[1]，又乙[2]。';self.d.save(self.src)
        spans={'2':[[1,4,'[2]'],[6,9,'[1]']]}
        with self.assertRaisesRegex(ValueError,'旧编号'):
            convert_fixture(self.src,self.dst,[3],spans=spans,order='first')
        self.assertFalse(self.dst.exists())

    def test_split_entry_and_array_consistency(self):
        for p in self.d.paragraphs[4:6]:
            s=p.text;p.clear()
            for i,char in enumerate(s):p.add_run(char).bold=bool(i%2)
        self.d.save(self.src)
        occurrences=scan_fixture(self.src)['occurrences']
        self.assertEqual(['R'+str(x['n']) for x in occurrences],['R2','R1','R2'])
        convert_fixture(self.src,self.dst,[2,3],order='first')
        s=scan_fixture(self.dst)
        self.assertEqual((s['native'],s['mapping']),([],[]))
        occurrences=scan_fixture(self.dst)['occurrences']
        self.assertEqual(['R'+str(x['n']) for x in occurrences],['R1','R2','R1'])

    def test_unselected_author_blocks_reorder(self):
        self.d.paragraphs[2].text='Smith[2]进一步说明。';self.d.save(self.src)
        raw,doc=read_fixture(self.src)
        parts,root,issues=self.execute(apply=True,native=True,paragraphs=[2],order='first')
        self.assertEqual((nr.xml(root),parts),(nr.xml(doc),raw))
        self.assertTrue(any(a[0]=='BIB.GUARD' and "(3, 5, 8, '[2]')" in a[2] for a,_ in issues))
        self.assertTrue(any('偏移 5' in m for m in scan_fixture(self.src)['mapping']))
        convert_fixture(self.src,self.dst,[2],order='first',spans={'3':[[5,8,'[2]']]})
        self.assertTrue(Document(self.dst).paragraphs[2].text.startswith('Smith[1]'))
        s=scan_fixture(self.dst)
        self.assertEqual([x['n'] for x in s['occurrences']],[1,2,1])
        self.assertFalse(s['native']+s['mapping'])

    def test_confirmation_of_nonreference_array(self):
        self.d.paragraphs[2].text='items[2] 保留数组。';self.d.save(self.src)
        with self.assertRaisesRegex(ValueError,'旧编号'):
            convert_fixture(self.src,self.dst,[2],order='first')
        convert_fixture(self.src,self.dst,[2],order='first',exclude_spans={'3':[[5,8,'[2]']]})
        out=Document(self.dst)
        self.assertTrue(out.paragraphs[2].text.startswith('items[2]'))
        self.assertTrue(out.paragraphs[4].text.startswith('X Smith'))
        self.assertEqual(len(scan_fixture(self.dst)['fields']),2)

    def test_same_paragraph_skipped_english_token(self):
        self.d.paragraphs[2].text='复引[2]，Smith[1]。';self.d.save(self.src)
        with self.assertRaisesRegex(ValueError,'旧编号'):
            convert_fixture(self.src,self.dst,[2,3],order='first')
        self.assertFalse(self.dst.exists())

    def test_stale_exclusion_or_double_selection(self):
        for args in [dict(exclude_spans={'3':[[2,5,'[1]']]}),
                     dict(exclude_spans={'99':[[2,5,'[2]']]}),
                     dict(exclude_spans={'3':[[2,5,'[2]']]},spans={'3':[[2,5,'[2]']]})]:
            with self.assertRaises(ValueError):convert_fixture(self.src,self.dst,[2],order='first',**args)
            self.assertFalse(self.dst.exists())

    def test_fifty_sources(self):
        d=Document()
        for j in range(12):
            d.add_paragraph(''.join('引用[%d]。'%((i+10*j+13)%50+1) for i in range(10)))
        d.add_paragraph('参考文献')
        for i in range(1,51):d.add_paragraph('[%d] 模拟测试 %02d.'%(i,i))
        d.save(self.src);convert_fixture(self.src,self.dst,list(range(1,13)),order='first')
        state=scan_fixture(self.dst)
        self.assertEqual((len(state['fields']),len(state['references'])),(120,50))
        self.assertFalse(state['native']+state['mapping'])

if __name__=='__main__':unittest.main()

