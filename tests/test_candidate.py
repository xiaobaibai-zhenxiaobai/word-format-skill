"""Check documentation, bilingual walkthroughs and private feedback using only synthetic data."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/name) for name in ("tools","scripts","examples")]
from build_release import FILES
import feedback
from make_demo import demo
from main import parser,run
from wordskill import __version__,report
from wordskill.package import W,read_package


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


class Candidate(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)

    def test_version_and_documentation_in_archive(self):
        docs=("README.md","README.en.md","SKILL.md","CHANGELOG.md","INSTALL.md",
              "INSTALL.en.md","KNOWN_ISSUES.md","RELEASE.md","SECURITY.md")
        for doc in docs:
            self.assertIn(doc,FILES)
            self.assertIn(__version__,(ROOT/doc).read_text(encoding="utf8"),doc)
        self.assertIn("tools/feedback.py",FILES)
        self.assertIn("FEEDBACK.md",FILES)
        for name in FILES:
            if name.endswith(".md"):
                p=ROOT/name
                body=p.read_text(encoding="utf8")
                for link in re.findall(r"\]\(([^)]+)\)",body):
                    if link.startswith(("#","https://")):
                        continue
                    target=(p.parent/link.split("#")[0]).resolve().relative_to(ROOT).as_posix()
                    self.assertIn(target,FILES,(name,target))
        result=subprocess.check_output([sys.executable,str(ROOT/"scripts/main.py"),"--version"],cwd=self.folder)
        self.assertEqual(result.decode("utf8").strip(),__version__)

    def test_install_guides_agree(self):
        def commands(guide):
            text=(ROOT/guide).read_text(encoding="utf8")
            self.assertIn("word-format-skill-v"+__version__+".zip",text)
            return re.findall(r"~~~(?:powershell|sh)\n(.*?)~~~",text,re.S)
        cn=commands("INSTALL.md")
        self.assertEqual(len(cn),3)
        self.assertIn("--renderer libreoffice",cn[2])
        self.assertIn("--render --trusted --strict",cn[2])
        self.assertEqual(cn,commands("INSTALL.en.md"))

    def test_demo_both_languages(self):
        def call(*args):
            return run(parser().parse_args(list(map(str,args))))
        for lang in ("zh","en"):
            with self.subTest(lang=lang):
                base=self.folder/lang
                demo(base,lang)
                template=base/"template.docx"
                source=base/"draft.docx"
                original=source.read_bytes()
                library=base/"library"
                call("learn",template,"--library",library,"--name","demo","--version","v1","--kind","business")
                profile=library/"demo"/"v1"
                self.assertEqual(call("audit",source,"--profile",profile,"--out",base/"before")["summary"]["不符合"],11)
                after=base/"after"
                result=call("apply",source,"--profile",profile,"--layout","--out",after,"--strict")
                self.assertEqual(result,dict(verdict="范围内通过",summary={"通过":28},change_count=11))
                self.assertEqual(read(after/"summary.json")["version"],__version__)
                self.assertEqual(read(after/"report.en.json")["verdict"],"Passed in scope")
                self.assertEqual(source.read_bytes(),original)
                def content(path):
                    return " ".join(n.text or "" for n in read_package(path)[1].iter(W+"t"))
                self.assertIn("Book exchange" if lang=="en" else "旧书交换记录",content(source))
                self.assertEqual(content(source),content(after/"formatted.docx"))
                call("fill",base/"form.docx","--values",base/"values.json","--out",base/"form")
                with ZipFile(base/"form"/"filled.docx") as doc:
                    self.assertNotIn(b"{{",doc.read("word/document.xml"))

    def test_feedback_without_site_packages(self):
        for lang in ("zh","en"):
            path=self.folder/(lang+".md")
            command=[sys.executable,"-S",str(ROOT/"tools/feedback.py"),"--language",lang,
                     "--topic","install","--out",str(path)]
            result=subprocess.run(command,cwd=self.folder,env=dict(os.environ,PYTHONIOENCODING="cp1252"),
                                  capture_output=True,check=True)
            self.assertIn("未发送" if lang=="zh" else "Nothing sent",result.stdout.decode("utf8"))
            contents=path.read_text(encoding="utf8")
            self.assertIn(__version__,contents)
            self.assertNotIn(str(self.folder),contents)
            attempt=subprocess.run(command,cwd=self.folder,capture_output=True)
            self.assertNotEqual(attempt.returncode,0)
            self.assertEqual(path.read_text(encoding="utf8"),contents)

    def test_feedback_includes_only_counts_and_fixed_labels(self):
        private="PRIVATE_EXCERPT_FOR_TEST"
        row=report.record("styles","style.bold","段 2","待复核",private,"bold",private)
        report.write(self.folder,{"模板":private},[row])
        for lang in ("zh","en"):
            result=feedback.draft(lang,"report",self.folder/"summary.json")
            self.assertIn("待复核 × 1" if lang=="zh" else "Manual review × 1",result)
            self.assertNotIn(private,result)
            self.assertNotIn(str(self.folder),result)
        with self.assertRaises(ValueError):
            feedback.draft("en","report",self.folder/"report.json")

    def test_local_drafts_route_security_concerns_privately(self):
        for lang,warning in (("zh","不要公开"),("en","Do not post")):
            for topic in feedback.TOPICS:
                text=feedback.draft(lang,topic)
                self.assertIn("SECURITY.md",text)
                self.assertIn(warning,text)
                self.assertNotIn("/issues/new",text)

    def test_feedback_refuses_unexpected_data(self):
        report.write(self.folder,{},[report.record("scope","test","body","通过")])
        path=self.folder/"summary.json"
        original=path.read_text(encoding="utf8")
        for mutate in (lambda x:x.update(path="private"),
                       lambda x:x.update(version="unrelated"),
                       lambda x:x["en"].update(detail="private"),
                       lambda x:x["zh"].update(verdict="private"),
                       lambda x:x["zh"]["summary"].update(private=1),
                       lambda x:x["en"].update(change_count=True),
                       lambda x:x["en"]["summary"].update(Passed=2)):
            sample=json.loads(original)
            mutate(sample)
            path.write_text(json.dumps(sample),encoding="utf8")
            with self.assertRaises(ValueError):
                feedback.draft("en","report",path)
        for bad in ('{"version":1,"version":2}',"["*2000,"x"*9000):
            path.write_text(bad,encoding="utf8")
            with self.assertRaises((ValueError,RecursionError)):
                feedback.draft("zh","format",path)
