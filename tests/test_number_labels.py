"""Local synthetic controls for native chapter labels and editor readback."""
from pathlib import Path
import json,sys,tempfile,unittest
from copy import deepcopy

from docx import Document
from docx.oxml import OxmlElement
from lxml import etree as E
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from main import parser,run
from wordskill import native,report_en
from wordskill.native.field_utils import W,field,raw
from wordskill.package import read_package,sha


class NativeNumbers(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.src=self.base/'chapters.docx'

    def make(self,english=False):
        doc=Document()
        for n in (1,2):
            doc.add_heading(f'Chapter {n}: Title' if english else f'第{n}章 标题',1)
            for k in (3,4):
                doc.add_paragraph(f'见表{n}-{k}，见式（{n}-{k}）。')
                p=doc.add_paragraph()
                math=OxmlElement('m:oMath')
                r=OxmlElement('m:r')
                t=OxmlElement('m:t')
                t.text='x+y'
                r.append(t)
                math.append(r)
                p._p.append(math)
                p.add_run(f'（{n}-{k}）')
                doc.add_paragraph(f'表{n}-{k} 结果')
                doc.add_table(1,2).cell(0,0).text='Data'
        doc.save(self.src)
        self.plan=dict(numbering=dict(mode='chapter',apply=True),
                       captions=dict(apply=True),equations=dict(apply=True))
        if english:self.plan['numbering'].update(language='en',suffix=':')

    def apply(self,n='proof'):
        before=self.src.read_bytes()
        plan=self.base/'plan.json'
        plan.write_text(json.dumps(dict(source_sha256=sha(before),modules=self.plan)),encoding='utf8')
        self.out=self.base/n
        run(parser().parse_args(list(map(str,['apply',self.src,'--native',plan,'--enable-native',
                                             '--require-bound-plan','--out',self.out]))))
        self.assertEqual(before,self.src.read_bytes())
        parts,root,_=read_package(self.out/'formatted.docx')
        return parts,root

    def test_chapter_fields_use_numeric_switch_and_restart_per_chapter(self):
        self.make()
        _,root=self.apply()
        commands=[x.text.strip()for x in root.iter(W+'instrText')]
        self.assertEqual([s for s in commands if s.startswith('STYLEREF')],[r'STYLEREF 1 \n \t \* ARABIC']*8)
        self.assertEqual([s for s in commands if s.startswith('SEQ ')],
            [fr'SEQ Th{kind}C{n} \* ARABIC'for n in (1,2) for k in (1,2) for kind in ('Eq','Table')])
        self.assertEqual(len([s for s in commands if s.startswith('REF ')]),8)
        for n in (1,2):
            for k in (1,2):self.assertIn(f'见表{n}-{k}，见式（{n}-{k}）。',raw(root))

    def test_fixed_chapter_is_explicit_and_limited_to_confirmed_chapters(self):
        self.make(english=True)
        self.plan['captions']['fixed_chapters']={'1':1}
        self.plan['equations']['fixed_chapters']={'1':1,'8':2}
        parts,root=self.apply()
        # One chapter still uses dynamic labels, so the list must exclude
        # punctuation for all chapters. Both visible titles keep the colon.
        self.assertNotIn(b'Chapter %1:',parts['word/numbering.xml'])
        self.assertIn(b'Chapter %1"',parts['word/numbering.xml'])
        self.assertEqual([raw(p) for p in root.iter(W+'p') if 'Title' in raw(p)],[': Title',': Title'])
        cmds=[x.text.strip()for x in root.iter(W+'instrText')]
        self.assertEqual(len([c for c in cmds if c.startswith('STYLEREF')]),2)
        self.assertEqual(len([c for c in cmds if c.startswith('REF ')]),8)
        self.assertEqual(len([c for c in cmds if c.startswith('SEQ ')]),8)
        for p in root.iter(W+'p'):
            codes=' '.join(x.text for x in p.iter(W+'instrText'))
            if 'SEQ ' in codes:self.assertEqual('STYLEREF' in codes,'ThTableC2' in codes)
        checks=json.loads((self.out/'report.json').read_text('utf8'))['checks']
        notes=[c for c in checks if c['code'].endswith('.fixed_chapter')]
        self.assertEqual(len(notes),6)
        self.assertTrue(all(c['status']=='待复核' for c in notes))
        self.assertTrue(all('See report.json' not in report_en.finding(c)['detail'] for c in notes))
        reread=json.loads((self.out/'recheck-native.json').read_text('utf8'))
        self.assertTrue(all('fixed_chapters' not in item for item in reread['modules'].values()))

    def test_invalid_confirmations_are_never_applied(self):
        self.make()
        original=self.src.read_bytes()
        for idx,mapping in enumerate((False,{},[],{'1':True},{'1':-1},{'1':1.5},{'1':2},{'2':1},{'7':2},
                                      {'1':1,'8':1},{'19':3},{'0':1},{'01':1},{'8':'2'})):
            with self.subTest(mapping=mapping):
                self.plan['captions']['fixed_chapters']=mapping
                with self.assertRaises(ValueError):self.apply(str(idx))
                self.assertFalse((self.base/str(idx)).exists())
                self.assertEqual(original,self.src.read_bytes())

    def test_original_reference_scope_and_broken_cache(self):
        from wordskill import number_labels as nl
        self.make()
        _,root=self.apply()
        snapshot=E.tostring(root)
        labels=nl.capture(root)
        self.assertEqual(len(labels),8)
        self.assertEqual(labels['ThEq10'],dict(label='2-1',refs=['2-1']))
        self.assertEqual(labels['ThTable14'],dict(label='2-2',refs=['2-2']))
        self.assertEqual(E.tostring(root),snapshot)
        self.assertEqual(nl.compare(labels,labels)[0]['status'],'通过')
        stale=deepcopy(labels)
        stale['ThEq10']['refs'][0]='2-4'
        self.assertEqual(nl.compare(stale,labels)[0]['status'],'不符合')

    def test_editor_number_differences_never_pass_or_leak_field_text(self):
        from wordskill import number_labels as nl
        plan={'ThFig2':dict(label='1-1',refs=['1-1','1-1']),'ThEq4':dict(label='1.2',refs=[])}
        for diff,status in (({},'未实测'),({'label':'Private Chapter title-1'},'不符合'),
                            ({'label':'1:-1'},'不符合'),({'label':'1-3'},'不符合'),
                            ({'refs':['1-1']},'未实测'),({'refs':['1-1','1-0']},'不符合'),
                            ({'refs':['1-1','1-1','1-1']},'未实测'),({'refs':[None,'1-1']},'未实测')):
            actual=deepcopy(plan)
            if diff:actual['ThFig2'].update(diff)
            else:del actual['ThFig2']
            r,obs=nl.compare(plan,actual)
            self.assertEqual(r['status'],status,(diff,obs))
            self.assertEqual(r['code'],'QA.native_numbers')
            self.assertEqual(obs[0]['name'],'ThFig2')
            self.assertNotIn('Private Chapter',str((r,obs)))
            self.assertNotIn('See report.json',report_en.finding(r)['detail'])

    def test_field_instructions_may_be_split_but_page_references_are_distinct(self):
        from wordskill import number_labels as nl
        root=E.Element(W+'document')
        p=E.SubElement(E.SubElement(root,W+'body'),W+'p')
        name='ThTable5'
        b=E.SubElement(p,W+'bookmarkStart',{W+'name':name,W+'id':'10'})
        p.extend(field(r'STYLEREF 1 \s','1'))
        E.SubElement(E.SubElement(p,W+'r'),W+'t').text='-'
        p.extend(field(r'SEQ ThTable \* ARABIC \s 1','1'))
        E.SubElement(p,W+'bookmarkEnd',{W+'id':'10'})
        command=field(r'REF "ThTable5" \h','1-1')
        cmd=command[1].find(W+'instrText')
        cmd.text=' RE'
        extra=E.Element(W+'r')
        E.SubElement(extra,W+'instrText').text='F "ThTable5" '+r'\h '
        command.insert(2,extra)
        p.extend(command)
        p.extend(field(r'PAGEREF ThTable5 \h','9'))
        p.extend(field(r'REF ThTable5 \p','above'))
        p.extend(field(r'REF CustomerBookmark \h','private text'))
        simple=E.SubElement(p,W+'fldSimple',{W+'instr':' REF ThTable5 '+r'\h'})
        E.SubElement(E.SubElement(simple,W+'r'),W+'t').text='1-1'
        self.assertEqual(nl.capture(root),{name:dict(label='1-1',refs=['1-1','1-1'])})
        p.remove(b)
        groups=nl.capture(root)
        self.assertEqual(nl.compare(groups,groups)[0]['status'],'未实测')

    def test_ordinary_references_without_numbered_targets_are_out_of_scope(self):
        from wordskill import number_labels as nl
        doc=Document()
        p=doc.add_paragraph('ThTable1')._p
        p.extend(field('STYLEREF 1','Sample chapter'))
        p.extend(field(r'REF Bib_001 \h','[1]'))
        p.extend(field(r'REF MyTable5 \h','2-1'))
        p.extend(field(r'PAGEREF ThTable5 \h','12'))
        self.assertEqual(nl.capture(doc._element),{})

    def test_fixed_chapter_confirmations_cannot_travel_with_unbound_plans_or_profiles(self):
        from wordskill import storage
        self.make()
        self.plan['captions']['fixed_chapters']={'1':1}
        cfg=self.base/'unbound.json'
        cfg.write_text(json.dumps(self.plan),encoding='utf8')
        out=self.base/'oops'
        with self.assertRaisesRegex(ValueError,'fixed_chapters'):
            run(parser().parse_args(list(map(str,['apply',self.src,'--native',cfg,
                                                  '--enable-native','--out',out]))))
        self.assertFalse(out.exists())
        profile,_=storage.learn(dict(paragraphs=[],sections=[],review=[],source_sha256=""),
                                "example","v1","generic")
        profile['native']=self.plan
        with self.assertRaisesRegex(ValueError,'fixed_chapters'):
            storage.validate_profile(profile)

    def test_writer_reads_only_numbered_fields_and_never_exports_prose(self):
        from types import SimpleNamespace as NS
        from wordskill.uno_worker import _numbers
        def ref(name,value,part=2,source=2):
            return NS(SourceName=name,ReferenceFieldSource=source,ReferenceFieldPart=part,
                      getPresentation=lambda _:value)
        fields=[ref('ThFig1','1-1'),ref('ThFig1','12',0),ref('ThEq4','Title-2'),
                ref('ThTable5','private'),ref('ThFig1','11',2,0),NS()]
        cursor=NS(hasMoreElements=lambda:bool(fields),nextElement=lambda:fields.pop(0))
        marks={'ThFig1':'1-1','ThEq4':'Title-2'}
        obj=NS(getBookmarks=lambda:NS(hasByName=lambda n:n in marks,
                                      getByName=lambda n:NS(Anchor=NS(String=marks[n]))),
               getTextFields=lambda:NS(createEnumeration=lambda:cursor))
        self.assertEqual(_numbers(obj,['ThFig1','ThEq4','ThEq8']),
            {'ThFig1':dict(label='1-1',refs=['1-1']),'ThEq4':dict(label='?',refs=['?']),
             'ThEq8':dict(label=None,refs=[])})

    def test_a_bookmark_missing_one_end_or_duplicated_is_unverified(self):
        from wordskill import number_labels as nl
        self.make()
        _,root=self.apply()
        start=next(b for b in root.iter(W+'bookmarkStart')if b.get(W+'name')=='ThEq3')
        end=next(b for b in root.iter(W+'bookmarkEnd')if b.get(W+'id')==start.get(W+'id'))
        original=nl.capture(root)
        extra=deepcopy(start)
        extra.set(W+'id','117')
        second=deepcopy(end)
        second.set(W+'id','117')
        end.addnext(extra)
        extra.addnext(second)
        self.assertIsNone(nl.capture(root)['ThEq3']['label'])
        extra.getparent().remove(extra)
        end.getparent().remove(end)
        self.assertEqual(nl.compare(original,nl.capture(root))[0]['status'],'未实测')

    def test_checking_and_verifying_differing_labels_with_real_pdf_bytes(self):
        from test_proof import write_pdf,sample
        from unittest.mock import patch
        from wordskill import pairs,number_labels as nl,report
        self.make()
        _,root=self.apply()
        doc=self.out/'formatted.docx'
        before=doc.read_bytes()
        results={}
        for folder,engine in [('word','word'),('wrong','libreoffice'),('missing','libreoffice')]:
            out=self.base/folder
            def render(src,dest,delivery,**kwargs):
                write_pdf(dest,[sample('readback test')],suffix=folder)
                delivery.update(toc_lines=[],positions=[],tables=[])
                if folder!='missing':
                    vals=nl.capture(root)
                    if folder=='wrong':
                        vals['ThTable4']['refs'][0]='Unknown private heading-1'
                    delivery['number_readings']=vals
                key='WORD.reopen' if engine=='word' else 'LO.layout'
                return [report.record('visual-qa',key,'test','通过',1,1)]
            target='wordskill.proof.render_word' if engine=='word'else'wordskill.libreoffice.render'
            with patch(target,render),patch('wordskill.pairs.platform.system',return_value=pairs.RENDERERS[engine]):
                run(parser().parse_args(list(map(str,['finish',doc,'--renderer',engine,'--render',
                                                     '--trusted','--deliver','--strict','--out',out]))))
            results[folder]=pairs.verify(out)
            data=json.loads((out/'pagination.json').read_text('utf8'))
            self.assertEqual(len(data['native_numbers']),8)
            for filename in ['report.json','report.en.json','report.html','report.en.html','pagination.json']:
                content=(out/filename).read_text('utf8')
                self.assertNotIn('Unknown private heading',content)
            row=next(r for r in json.loads((out/'report.json').read_text('utf8'))['checks']
                     if r['code']=='QA.native_numbers')
            self.assertEqual(row['status'],dict(word='通过',wrong='不符合',missing='未实测')[folder])
        self.assertEqual(doc.read_bytes(),before)
        self.assertEqual(results['wrong']['verdict'],'未通过')
        self.assertEqual(results['missing']['delivery'],'draft_review_required')
        compare=self.base/'compare'
        run(parser().parse_args(list(map(str,['compat',self.base/'word',self.base/'wrong',
                                              '--strict','--out',compare]))))
        diff=json.loads((compare/'comparison.json').read_text('utf8'))['native_numbers']
        self.assertEqual(len(diff['different']),1)
        self.assertIn('status',diff['different_by_field'])
        self.assertNotIn('See report.json',next(r for r in json.loads((compare/'report.en.json').read_text(
            'utf8'))['checks'] if r['code']=='PAIR.native_numbers')['detail'])
    def test_fixed_prefix_is_still_visible_during_final_proof(self):
        from wordskill import number_labels as nl
        self.make(english=True)
        self.plan['captions']['fixed_chapters']={'1':1}
        _,root=self.apply()
        results=[]
        nl.check(root,dict(number_readings=nl.capture(root)),results)
        self.assertEqual([r['status']for r in results if r['code']=='QA.native_numbers'],['通过'])
        rows=[r for r in results if r['code']=='QA.fixed_chapter']
        self.assertEqual([r['status']for r in rows],['待复核'])
        self.assertEqual(set(rows[0]['actual']),{'ThTable4','ThTable7'})
        self.assertNotIn('See report.json',report_en.finding(rows[0])['detail'])

    def test_figure_table_and_equation_series_do_not_collide(self):
        self.make()
        doc=Document(self.src)
        for p in doc.paragraphs:
            if p.text.startswith('表'):
                fig=p.insert_paragraph_before('图'+p.text[1:])
                pic=fig.insert_paragraph_before()
                pic.add_run()._r.append(OxmlElement('w:drawing'))
        doc.save(self.src)
        _,root=self.apply()
        cmds=[t.text.strip()for t in root.iter(W+'instrText')]
        for n in (1,2):
            for kind in ('Fig','Eq','Table'):
                self.assertEqual(cmds.count(fr'SEQ Th{kind}C{n} \* ARABIC'),2)
        self.assertEqual(sum(s.startswith('STYLEREF') for s in cmds),12)
        from wordskill import number_labels as nl
        labels=nl.capture(root)
        self.assertEqual(len(labels),12)
        self.assertEqual(nl.compare(labels,labels)[0]['status'],'通过')

