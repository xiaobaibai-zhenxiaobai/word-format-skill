"""Portable controls for inspect, static page evidence and opt-in resizing."""
import io,json,sys,unittest,tempfile
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_TAB_ALIGNMENT,WD_TAB_LEADER
from docx.shared import Pt
from PIL import Image
from lxml import etree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from main import parser,run,environment
from wordskill import folio,roles
from wordskill.styles import Styles
from wordskill.package import W,read_package
from wordskill.review import WP,A


class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.src=self.dir/'report.docx'

    def cli(self,cmd,*args,name='out'):
        out=self.dir/name
        run(parser().parse_args([cmd,str(self.src),'--out',str(out),*args]))
        return out

    def static(self,last,printed=None):
        d=Document()
        d.add_paragraph('Contents')
        for t,num in [('First',2),('Last',last)]:
            p=d.add_paragraph()
            p.paragraph_format.tab_stops.add_tab_stop(Pt(375),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
            p.add_run(t+'\t'+str(num))
        d.add_heading('First',1);d.add_heading('Last',1)
        d.save(self.src)
        parts,r,_=read_package(self.src)
        state={'toc_lines':[]}
        folio.bind(state,parts,r,roles.classify(r,Styles(parts))[0])
        contents=folio.Contents(state)
        contents.add(1,dict(raw_lines=['Contents','First.....2','Last.....'+str(last)]))
        contents.add(2,dict(contents=dict(body=['First'],labels=[2] if printed else [])))
        contents.add(3,dict(contents=dict(body=['Last'],labels=printed or [])))
        return contents.findings()[0],state

    def test_wrong_static_page_and_non_native_origin(self):
        row,s=self.static(13)
        self.assertEqual(row['status'],'不符合')
        self.assertEqual(s['verification'][1]['number'],3)
        self.assertFalse(s['toc_lines'])
        self.assertEqual(s['toc_origin'],'static')

    def test_printed_labels_override_total(self):
        self.assertEqual(self.static(13,[13])[0]['status'],'通过')
        self.assertEqual(self.static(3)[0]['status'],'通过')
        self.assertEqual(self.static(3,[13])[0]['status'],'不符合')
        self.assertEqual(self.static(3,[3,13])[0]['status'],'未实测')

    def picture(self,mixed=False):
        d=Document()
        d.add_heading('第1章 图像',1)
        p=d.add_paragraph('说明' if mixed else '')
        p.paragraph_format.left_indent=Pt(20)
        stream=io.BytesIO()
        Image.new('RGB',(480,270),'teal').save(stream,'PNG')
        p.add_run().add_picture(stream,width=Pt(600))
        d.add_paragraph('图 1 数据')
        d.save(self.src)
        return d

    def test_fit_is_opt_in_and_synchronizes_both_extents(self):
        d=self.picture()
        parts=read_package(self.src)[0]
        orig=self.src.read_bytes()
        unchanged=self.cli('finish','--fix-images',name='original')
        self.assertEqual((unchanged/'formatted.docx').read_bytes(),orig)
        for n in range(3):
            out=self.cli('finish','--fit-images',name=str(n))
            self.src=out/'formatted.docx'
            data,root,_=read_package(self.src)
            self.assertEqual({k:v for k,v in parts.items() if k.startswith('word/media')},
                             {k:v for k,v in data.items() if k.startswith('word/media')})
            vals=[(int(t.get('cx')),int(t.get('cy')))for t in root.iter(WP+'extent',A+'ext') if t.get('cx')]
            self.assertEqual(len(vals),2)
            self.assertEqual(vals[0],vals[1])
            x,y=vals[0]
            sec=d.sections[0]
            self.assertLessEqual(x,sec.page_width-sec.left_margin-sec.right_margin-Pt(20))
            self.assertAlmostEqual(x/y,480/270,places=4)
            self.assertEqual(json.loads((out/'report.json').read_text('utf8'))['change_count'],int(n==0))

    def test_no_resize_on_mixed_or_rotated_images(self):
        for i in range(2):
            d=self.picture(mixed=not i)
            if i:
                next(d._element.iter(A+'xfrm')).set('rot','5400000')
                d.save(self.src)
            orig=self.src.read_bytes()
            out=self.cli('finish','--fit-images',name=str(i))
            self.assertEqual((out/'formatted.docx').read_bytes(),orig)
            self.assertIn('IMG.skipped',[r['code'] for r in json.loads((out/'report.json').read_text('utf8'))['checks']])

    def test_inspect_advice_is_bound_read_only_and_has_no_personal_text(self):
        d=Document()
        d.add_paragraph('课程报告',style='Title')
        d.add_paragraph('姓名：SENSITIVE')
        d.add_paragraph('学号：0000000')
        d.add_paragraph('指导教师：SENSITIVE')
        d.add_table(5,2)
        d.save(self.src)
        old=self.src.read_bytes()
        out=self.cli('inspect')
        raw=(out/'guidance.json').read_text('utf8')
        info=json.loads(raw)
        self.assertEqual(set(info['native']),{'numbering','tables','sections','bibliography','captions','equations'})
        self.assertNotIn('SENSITIVE',raw)
        self.assertEqual(info['source_sha256'],read_package(self.src)[2])
        self.assertFalse(info['body_samples'])
        self.assertIn('body_sample_missing',info['warnings'])
        self.assertEqual(json.loads((out/'native-plan.json').read_text('utf8'))['modules'],{})
        self.assertEqual(self.src.read_bytes(),old)

    def test_suggested_scope_is_never_used_without_approval(self):
        d=Document()
        for value in ('姓名：P','学号：N','指导教师：T','1 方法','1.1 样品','实验方法。','1.2 分析','2 结果'):
            d.add_paragraph(value)
        d.save(self.src)
        o=self.cli('inspect')
        load=lambda p:json.loads(p.read_text('utf8'))
        self.assertEqual(load(o/'suggested-map.json')['protect_through'],3)
        info=load(o/'guidance.json')
        self.assertEqual(info['suggestion']['headings'],4)
        self.assertEqual(info['suggestion']['protect_through'],3)
        self.assertEqual(load(o/'map.json')['paragraphs'],{})
        self.assertEqual(info['native']['numbering']['enabled'],False)
        o2=self.cli('inspect','--map',str(o/'suggested-map.json'),name='mapped')
        self.assertIn(6,load(o2/'guidance.json')['body_samples'])
        self.assertIsNone(load(o2/'guidance.json')['suggestion'])

    def test_explicit_unusable_bridge_fails_closed(self):
        import subprocess
        script=Path(__file__).resolve().parents[1]/'scripts/main.py'
        p=subprocess.run([sys.executable,'-B',str(script),'--check-env','--uno-python',str(self.dir/'absent')],
                         capture_output=True)
        self.assertEqual(p.returncode,1)
        self.assertNotEqual(json.loads(p.stdout)['uno_bridge'],'available')

    def test_no_uno_import_does_not_qualify_as_interpreter(self):
        from wordskill import libreoffice
        from unittest.mock import patch
        with patch.object(sys,'platform','linux'),patch('shutil.which',return_value=sys.executable), \
                patch('subprocess.run',return_value=type('Process',(),dict(returncode=0,stdout=b''))()):
            with self.assertRaisesRegex(ValueError,'UNO'):
                libreoffice._runtime(sys.executable)

    def test_module_status_distinguishes_audit_write_and_unused(self):
        d=Document()
        d.add_heading('第1章 研究',1)
        d.add_paragraph('见表 1。')
        d.add_paragraph('表 1 数据')
        d.add_table(2,2)
        d.save(self.src)
        plan=self.dir/'plan.json'
        plan.write_text(json.dumps(dict(source_sha256=read_package(self.src)[2],
                       modules=dict(captions=dict(apply=True),numbering={}))),encoding='utf8')
        for cmd in ('audit','apply'):
            opt=['--enable-native'] if cmd=='apply' else []
            target=self.cli(cmd,'--native',str(plan),'--require-bound-plan',*opt,name=cmd)
            status=json.loads((target/'scope.json').read_text('utf8'))['module_status']
            self.assertEqual(len(status),6)
            self.assertEqual(status['captions']['mode'],'write_requested' if cmd=='apply' else 'check_only')
            self.assertEqual(status['captions']['changes'],2 if cmd=='apply' else 0)
            self.assertEqual(status['numbering']['mode'],'check_only')
            self.assertEqual(status['tables']['mode'],'not_selected')
            self.assertIn('只检查',(target/'report.html').read_text('utf8'))
            self.assertIn('Check only',(target/'report.en.html').read_text('utf8'))
            self.assertEqual('Write requested' in (target/'report.en.html').read_text('utf8'),cmd=='apply')
            self.assertIn('Native module summary',json.loads((target/'report.en.json').read_text('utf8'))['meta'])

    def test_wrong_profile_flags_point_to_the_correct_command(self):
        from main import main
        import contextlib
        for option in ('--library','--rules'):
            with contextlib.redirect_stderr(io.StringIO()) as err,self.assertRaises(SystemExit):
                main(['--batch','apply','example.docx',option,'sample','--out',str(self.dir/'never')])
            message=json.loads(err.getvalue())['message']
            self.assertIn('--profile',message)
            self.assertIn('learn',message)
            self.assertFalse((self.dir/'never').exists())

    def test_env_reports_bridge_separately(self):
        info=environment()
        self.assertIn(info['uno_bridge'],('available','unavailable','not_applicable','writer_missing','not_checked'))
