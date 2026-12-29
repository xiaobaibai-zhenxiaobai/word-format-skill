"""Even if the new folder only contains a copy, detect dangerous old output."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from main import parser,run
from wordskill import storage
from wordskill.package import sha
from wordskill.native.field_utils import field


class FinalCheck(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work=Path(tmp.name)
        self.f=self.work/'formatted.docx'

    def doc(self,body='见表 1。',caption='数据',ref=False):
        d=Document()
        d.add_heading('第1章 方案',1)
        p=d.add_paragraph(body)
        if ref:
            p._p.extend(field('REF ThTable3 \\h','1-1'))
        p=d.add_paragraph('表 ')
        tag=OxmlElement('w:bookmarkStart')
        tag.set(qn('w:id'),'16')
        tag.set(qn('w:name'),'ThTable3')
        p._p.append(tag)
        p.add_run('1-')
        p._p.extend(field('SEQ ThTableC1','1'))
        tag=OxmlElement('w:bookmarkEnd')
        tag.set(qn('w:id'),'16')
        p._p.append(tag)
        p.add_run(' '+caption)
        d.add_table(1,1)
        d.save(self.f)

    def check(self,*opts):
        out=self.work/'finished'
        run(parser().parse_args(['finish',str(self.f),'--out',str(out),'--strict',*opts]))
        return {c['code']:c for c in storage.load_json(out/'report.json')['checks']}

    def test_orphaned_prose_after_copy(self):
        self.doc()
        self.assertEqual(self.check()['QA.unbound_references']['status'],'待复核')

    def test_prose_wrongly_numbered_by_earlier_version(self):
        self.doc('其他内容','为本次调查结果。')
        self.assertEqual(self.check()['QA.caption_role']['status'],'待复核')

    def test_reference_and_quantity_are_safe(self):
        self.doc('资产负债表1月份，见表 ',ref=True)
        self.assertNotIn('QA.unbound_references',self.check())

    def test_manual_and_live_in_one_paragraph(self):
        self.doc('见表 1，另见表 ',ref=True)
        self.assertIn('QA.unbound_references',self.check())

    def test_mismatched_link_type(self):
        self.doc('见图 ',ref=True)
        self.assertIn('QA.unbound_references',self.check())

    def prior(self,f,digest=None):
        storage.dump(f,dict(version='0.1.0',verdict='需复核',summary={'待复核':1},
            meta={'复查文件 SHA-256':digest or sha(self.f.read_bytes()),'任务':'apply'},
            checks=[dict(code='captions.position',status='待复核',detail='not for export')]))

    def test_audit_reports_unlinked_mentions_across_run_protection(self):
        self.doc("见表 ")
        d=Document(self.f)
        h=OxmlElement("w:hyperlink")
        h.set(qn("w:anchor"),"ThTable3")
        r=OxmlElement("w:r")
        t=OxmlElement("w:t");t.text="9";r.append(t);h.append(r)
        d.paragraphs[1]._p.append(h)
        d.save(self.f)
        dest=self.work/"audit"
        run(parser().parse_args(["audit",str(self.f),"--all-checks","--out",str(dest)]))
        self.assertIn("QA.unbound_references",[r["code"]for r in storage.load_json(dest/"report.json")["checks"]])

    def test_render_command_also_checks_old_unlinked_mentions(self):
        from wordskill import proof,number_labels
        from wordskill.package import read_package
        from unittest.mock import patch
        self.doc()
        def render(doc,dest,action,state):
            state.update(positions=[],toc_lines=[],number_readings=number_labels.capture(read_package(doc)[1]))
            return []
        with patch.object(proof,"_word_job",side_effect=render),patch.object(proof,"scan_pdf",return_value=[]):
            checks=proof.render_word(self.f,self.work/"test.pdf")
        self.assertIn("QA.unbound_references",[r["code"]for r in checks])

    def test_previous_risk_carries_without_private_text(self):
        self.doc('正文')
        self.prior(self.work/'report.json')
        record=self.check()['QA.prior_review']
        self.assertEqual(record['status'],'待复核')
        self.assertNotIn('not for export',str(record))

    def test_prior_failed_check_does_not_turn_into_a_weaker_review(self):
        self.doc('正文')
        path=self.work/'report.json'
        self.prior(path)
        obj=storage.load_json(path)
        obj['verdict']='未通过'
        obj['checks'][0]['status']='不符合'
        obj['summary']={'不符合':1}
        path.write_text(json.dumps(obj),encoding='utf8')
        row=self.check()['QA.prior_review']
        self.assertEqual(row['status'],'不符合')
        self.assertEqual(row['actual']['failed'],1)
        self.assertNotIn('not for export',str(row))

    def test_invalid_or_unreadable_automatic_handoff_stays_unverified(self):
        self.doc('正文')
        (self.work/'report.json').write_text('{',encoding='utf8')
        row=self.check()['QA.prior_review']
        self.assertEqual(row['status'],'待复核')
        self.assertEqual(row['actual'],{'unverified':1})

    def test_other_source_cannot_provide_evidence(self):
        self.doc()
        f=self.work/'other.json'
        self.prior(f,'f'*64)
        with self.assertRaises(ValueError):self.check('--prior-report',str(f))
        self.assertFalse((self.work/'finished').exists())
