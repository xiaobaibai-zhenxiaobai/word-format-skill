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

    def test_com_startup_timeout_reports_only_live_candidates_without_killing(self):
        (self.work/"owner.json").unlink()
        (self.work/"activation.json").write_text(
            '{"candidates":[{"pid":201,"created":10},{"pid":202,"created":20}]}',encoding="utf-8-sig")
        self.exited.side_effect=[True,False]
        detail=proof._exit_detail(self.work)
        self.assertIn("PID 202",detail)
        self.assertIn("归属未确认",detail)
        self.assertNotIn("PID 201",detail)
        self.proc.kill.assert_not_called()

    def test_failed_activation_cannot_prove_ownership(self):
        (self.work/"owner.json").unlink()
        (self.work/"activation.json").write_text('{"candidates":[{"pid":77,"created":8}]}',encoding="utf-8")
        self.assertIn("实例记录",proof._exit_detail(self.work))
        self.exited.assert_called_once_with(77,8,wait_ms=0)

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


class WriterFailures(unittest.TestCase):
    def check_failure(self,stage,expected,timeout=False):
        from wordskill import libreoffice
        with TemporaryDirectory() as d, patch.object(subprocess,"Popen") as launch, \
                patch.object(libreoffice.os,"killpg",create=True) as terminate, \
                patch.object(libreoffice.signal,"SIGKILL",9,create=True):
            work=Path(d)
            (work/"step.txt").write_text(stage,encoding="ascii")
            child=launch.return_value
            child.pid=12345
            child.returncode=1
            if timeout:
                child.communicate.side_effect=subprocess.TimeoutExpired("worker",180)
            else:
                child.communicate.return_value=(None,b"private-document-path")
            with self.assertRaises(ValueError) as error:
                libreoffice._worker(work,"soffice","uno-python")
            message=str(error.exception)
            self.assertIn(expected,message)
            self.assertNotIn("private",message)
            self.assertNotIn(d,message)
            self.assertTrue(launch.call_args.kwargs["start_new_session"])
            terminate.assert_called_once_with(12345,9)
            child.wait.assert_called_once()

    def test_writer_step_and_cleanup(self):
        for stage in ("connect","open","refresh","measure","export","close"):
            with self.subTest(step=stage):
                self.check_failure(stage,stage)

    def test_unknown_worker_message_is_not_echoed(self):
        self.check_failure("private-document-path","unknown")

    def test_timeout_reports_stage_and_stops_private_group(self):
        self.check_failure("refresh","refresh",timeout=True)


class SlowApplications(unittest.TestCase):
    """Simulate a slow healthy connection without waiting or touching Office."""

    def test_word_allows_delayed_shutdown_of_exact_process_only(self):
        import ctypes
        with patch.object(ctypes,"WinDLL",create=True) as factory:
            api=factory.return_value
            api.OpenProcess.return_value=10
            api.GetProcessTimes.return_value=1  # zero-filled create time
            api.WaitForSingleObject.side_effect=lambda handle,ms:0 if ms>=90000 else 258
            self.assertTrue(proof._word_exited(42,0))
            self.assertEqual(api.WaitForSingleObject.call_count,1)
            self.assertLessEqual(api.WaitForSingleObject.call_args.args[1],180000)
            self.assertTrue(proof._word_exited(42,1))  # reused PID
            self.assertFalse(proof._word_exited(42,0,wait_ms=0))
            self.assertEqual(api.WaitForSingleObject.call_count,2)
            self.assertEqual(api.CloseHandle.call_count,3)
            api.TerminateProcess.assert_not_called()

    def test_delayed_writer_connection_and_early_exit(self):
        from wordskill import uno_worker
        from unittest.mock import Mock
        resolver,proc=Mock(),Mock()
        proc.poll.return_value=None
        clock=[0.]
        def resolve(name):
            self.assertEqual(name,"uno:private-test")
            if clock[0]<100:
                raise RuntimeError("starting")
            return "connected"
        resolver.resolve.side_effect=resolve
        def tick(t):
            clock[0]+=t
            if clock[0]>190:
                raise AssertionError("unbounded wait")
        with patch.object(uno_worker.time,"sleep",tick),patch.object(uno_worker.time,"monotonic",lambda:clock[0]):
            self.assertEqual(uno_worker._connect(resolver,proc,"private-test"),"connected")
            clock[0]=0.
            proc.poll.return_value=1
            with self.assertRaises(RuntimeError):
                uno_worker._connect(resolver,proc,"private-test")
            self.assertEqual(clock[0],0.)
            proc.poll.return_value=None
            with self.assertRaises(TimeoutError):
                uno_worker._connect(resolver,proc,"private-test",limit=1.)
            self.assertLessEqual(clock[0],1.25)
            resolver.resolve.side_effect=KeyboardInterrupt()
            with self.assertRaises(KeyboardInterrupt):
                uno_worker._connect(resolver,proc,"private-test")

