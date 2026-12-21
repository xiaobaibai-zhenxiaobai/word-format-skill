"""Exercise cancellation, ownership and coverage without starting Word."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill import proof


class WorkerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        (self.work/"owner.json").write_text('{"pid":123,"created":456}',encoding="utf-8-sig")
        (self.work/"step.txt").write_text("save",encoding="utf-8-sig")
        start = patch.object(subprocess, "Popen")
        self.proc = start.start().return_value
        self.addCleanup(start.stop)
        self.proc.returncode = 0
        check = patch.object(proof, "_word_exited", return_value=True)
        self.exited = check.start()
        self.addCleanup(check.stop)

    def test_timeout_requests_cooperative_cancel(self):
        self.proc.wait.side_effect = [subprocess.TimeoutExpired("worker",1), 0]
        with self.assertRaisesRegex(RuntimeError, "超时.*save"):
            proof._run_worker(["worker"],self.work)
        self.assertTrue((self.work/"cancel").exists())
        self.proc.kill.assert_not_called()
        self.exited.assert_called_once_with(123,456)

    def test_keyboard_interrupt(self):
        self.proc.wait.side_effect = [KeyboardInterrupt(), 0]
        with self.assertRaisesRegex(RuntimeError, "中断.*save"):
            proof._run_worker(["worker"],self.work)
        self.proc.kill.assert_not_called()
        self.assertTrue((self.work/"cancel").exists())

    def test_blocked_com_records_residual_instance(self):
        self.proc.wait.side_effect = [subprocess.TimeoutExpired("worker",1)]*2+[1]
        self.exited.return_value = False
        with self.assertRaisesRegex(RuntimeError, "停止工作脚本.*PID 123.*456"):
            proof._run_worker(["worker"],self.work)
        self.proc.kill.assert_called_once_with()

    def test_success_status_cannot_mask_unconfirmed_exit(self):
        self.exited.return_value = False
        with self.assertRaisesRegex(RuntimeError, "PID 123"):
            proof._run_worker(["worker"],self.work)

    def test_partial_metadata(self):
        (self.work/"owner.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "实例记录"):
            proof._run_worker(["worker"],self.work)
        self.exited.assert_not_called()

    def test_no_persistent_word_option_assignment(self):
        worker = Path(proof.__file__).with_name("render_word.ps1").read_text(encoding="utf-8-sig")
        self.assertNotRegex(worker, r"(?i)\.Options\.\w+\s*=")
        self.assertIn("$word.Quit()", worker)
        self.assertNotIn("Stop-Process",worker)

    def test_uninspectable_embedded_data_blocked_before_open(self):
        from lxml import etree as ET
        from wordskill.package import W
        for tag in ("object", "altChunk"):
            story = ET.Element(W+"hdr")
            ET.SubElement(story,W+tag)
            with self.assertRaisesRegex(ValueError,"预检"):
                proof._preflight({"word/header1.xml":ET.tostring(story)}, ET.Element(W+"document"))

    def test_coverage_and_refresh_warning(self):
        data = dict(pages=1,stable=True,version="16",fields=dict(errors=0,unresolved=0,locked=0),
                    spans=[],table_coverage_unknown=True,printRefresh=True)
        rows = proof._word_records(data, 1)
        self.assertEqual(rows[0]["measured_tables"], [])
        self.assertEqual([row["status"] for row in rows], ["通过","通过","待复核","未实测"])
