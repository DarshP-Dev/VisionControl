from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from atlas.audio.__main__ import main
from atlas.audio.acceptance import CueTrial
from atlas.audio.diagnostics import resource_report
from atlas.audio.tests.fakes import FakeBackend, microphone


class CliTests(unittest.TestCase):
    def invoke(self, backend, *args):
        output = io.StringIO()
        error = io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            result = main(args, backend_factory=lambda: backend)
        return result, output.getvalue(), error.getvalue()

    def test_help_and_safe_enumeration_probe(self):
        backend = FakeBackend()
        rc, out, _ = self.invoke(backend, "--list-devices", "--host-api", "WASAPI")
        self.assertEqual(rc, 0)
        self.assertIn("Test input", out)
        rc, out, _ = self.invoke(backend, "--probe-input", "--system-default")
        self.assertEqual(rc, 0)
        self.assertIn("16000 Hz", out)
        self.assertEqual(backend.open_attempts, [])

    def test_capture_without_explicit_selector_does_not_open(self):
        backend = FakeBackend()
        rc, _, error = self.invoke(backend, "--capture", "--duration", ".1")
        self.assertEqual(rc, 1)
        self.assertIn("select_input_explicitly", error)
        self.assertEqual(backend.open_attempts, [])

    def test_timed_capture_report_is_metadata_only_and_exclusive(self):
        backend = FakeBackend([microphone(name="private device label", endpoint="private identifier")],
                              on_start=lambda stream: stream.emit(.25))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            args = ("--capture", "--device-index", "7", "--duration", ".12", "--report", str(path))
            rc, out, _ = self.invoke(backend, *args)
            self.assertEqual(rc, 0)
            self.assertIn("MICROPHONE ACTIVE", out)
            self.assertIn("MICROPHONE STOPPED", out)
            text = path.read_text(encoding="utf-8")
            result = json.loads(text)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["negotiated_format"]["sample_rate"], 16_000)
            self.assertEqual(result["counts"]["frames"], 1)
            self.assertTrue(result["shutdown"]["release_completed"])
            self.assertNotIn("private", text)
            self.assertNotIn("sequence", text)
            self.assertNotIn("stream_id", text)
            self.assertNotIn("pcm", [key.lower() for key in result.keys()])
            self.assertEqual(self.invoke(backend, *args)[0], 1)
            self.assertEqual(len(backend.open_attempts), 1)
            self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_resource_normalization_and_memory_increment(self):
        result = resource_report((1_000, 1_000), (2_000, 4_000), 10, 1, 8)
        self.assertEqual(result["process_cpu_percent_of_one_core"], 10)
        self.assertEqual(result["incremental_peak_working_set_bytes"], 3_000)
        self.assertEqual(result["active_seconds"], 8)

    def test_acceptance_reports_observed_cues_and_late_event_assignment(self):
        trial = CueTrial("speech")
        trial.update(0)
        trial.observe((SimpleNamespace(speech_active=False),), (), .1, 0)
        self.assertEqual(trial.update(5).label, "conversation")
        trial.observe((SimpleNamespace(speech_active=True),), (), 5.2, 0)
        trial.update(11)
        trial.observe((), (SimpleNamespace(kind="speech_start", reason="vad",
                                            monotonic_ns=5_140_000_000),), 11, 0)
        report = trial.report(11)
        first, speech, pause = report["intervals"]
        self.assertEqual(first["counts"]["frames"], 1)
        self.assertEqual(speech["counts"]["speech_frames"], 1)
        self.assertAlmostEqual(speech["first_start_since_cue_ms"], 140)
        self.assertFalse(pause["complete"])
        self.assertFalse(report["complete"])
