"""Package only reviewed source paths. Never archive a working directory wholesale."""
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from uuid import uuid4
from shutil import copyfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import build_release as release


class Distribution(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.src=self.folder/"project"
        self.dst=self.folder/"local.zip"
        for name in release.FILES:
            f=self.src/name
            f.parent.mkdir(parents=True,exist_ok=True)
            copyfile(ROOT/name,f)

    def test_only_reviewed_files_and_portable_metadata(self):
        marker=uuid4().hex.encode("ascii")
        for item in [".env","outputs/report.json","library/private/profile.json","example.docx",
                     ".venv/pyvenv.cfg","tests/draft.py","scripts/debug.py","notes.md",".git/config"]:
            p=self.src/item
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(marker)
        release.build(self.src,self.dst)
        with ZipFile(self.dst) as z:
            self.assertEqual(z.namelist(),["word-format-skill/"+p for p in release.FILES])
            self.assertFalse(z.comment)
            for info in z.infolist():
                self.assertFalse(info.extra)
                self.assertNotIn(marker,z.read(info))
        other=self.folder/"second.zip"
        release.build(self.src,other)
        self.assertEqual(self.dst.read_bytes(),other.read_bytes())

    def test_missing_license(self):
        (self.src/"LICENSE").rename(self.src/"missing")
        with self.assertRaises((ValueError,OSError)):
            release.build(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_license_terms_and_attribution_are_checked(self):
        license_file=self.src/"LICENSE"
        original=license_file.read_text(encoding="utf-8")
        for changed in (original.replace("xiaobaibai-zhenxiaobai","Sample Name"),
                        original.replace("shall be included","may be omitted"),
                        original.replace("LIABLE","RESPONSIBLE")):
            self.assertNotEqual(original,changed)
            license_file.write_text(changed,encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"LICENSE"):
                release.build(self.src,self.dst)
            self.assertFalse(self.dst.exists())

    def test_release_credit_and_security_policy(self):
        release.build(self.src,self.dst)
        owner="xiaobaibai-zhenxiaobai"
        credit="Copyright (c) 2026 "+owner
        with ZipFile(self.dst) as z:
            def read(name):
                return z.read("word-format-skill/"+name).decode("utf-8-sig")
            self.assertEqual(read("LICENSE").splitlines()[2],credit)
            self.assertIn(credit,read("RELEASE.md"))
            policy=read("SECURITY.md")
            self.assertIn("https://github.com/"+owner+"/word-format-skill",policy)
            self.assertIn("Report a vulnerability",policy)
            self.assertIn("不要公开",policy)
            self.assertIn("Do not post",policy)
            for path in ("README.md","README.en.md","FEEDBACK.md","RELEASE.md"):
                self.assertIn("](SECURITY.md)",read(path))
            self.assertFalse(any("/.github/" in name for name in z.namelist()))

    def test_missing_security_policy_stops_release(self):
        (self.src/"SECURITY.md").rename(self.src/"policy-backup")
        with self.assertRaises((ValueError,OSError)):
            release.build(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_license_line_endings(self):
        path=self.src/"LICENSE"
        path.write_text(path.read_text(encoding="utf-8"),encoding="utf-8",newline="\r\n")
        release.build(self.src,self.dst)
        self.assertTrue(self.dst.is_file())

    def test_private_path_in_reviewed_file(self):
        path="/".join(["C:","Users","Example","Documents","source.docx"])
        (self.src/"README.md").write_text("file at "+path)
        with self.assertRaises(ValueError):
            release.build(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_unexpected_sensitive_content(self):
        for content in ("contact "+"example"+"@example.org","api_"+"key = 'fake_example_value'",
                        "-----BEGIN "+"PRIVATE KEY-----","/home/"+"example/Documents/input",
                        "personal mobile "+"138"+"00000000"):
            (self.src/"README.md").write_text(content)
            with self.subTest(content=content),self.assertRaises(ValueError):
                release.build(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_existing_zip_is_never_replaced(self):
        self.dst.write_bytes(b"preserve")
        with self.assertRaises(FileExistsError):
            release.build(self.src,self.dst)
        self.assertEqual(self.dst.read_bytes(),b"preserve")
