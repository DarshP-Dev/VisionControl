from dataclasses import replace
import threading
import unittest

from atlas.audio.capture import AudioCapture
from atlas.audio.config import AudioConfig
from atlas.audio.contracts import AudioError, CaptureState
from atlas.audio.devices import NativeFormat, Selection
from atlas.audio.tests.fakes import DataDetector, FakeBackend, microphone, until


class CaptureTests(unittest.TestCase):
    def capture(self, backend=None, **config_changes):
        backend = FakeBackend() if backend is None else backend
        config = replace(AudioConfig(), vad_start_votes=1, **config_changes)
        capture = AudioCapture(backend, config, detector=lambda mode: DataDetector())
        self.addCleanup(capture.stop)
        return backend, capture

    def activate(self, backend, capture, selection=Selection(index=7)):
        capture.start(selection)
        until(lambda: capture.state == CaptureState.ACTIVE)
        return backend.streams[-1]

    def frame_count(self, capture):
        return capture.metadata()["counts"].get("frames", 0)

    def test_activation_processing_vad_mute_resume_and_safe_stop(self):
        backend, capture = self.capture(vad_end_frames=2)
        self.assertEqual(capture.state, CaptureState.OFF)
        self.assertEqual(backend.open_attempts, [])
        stream = self.activate(backend, capture)
        stream.emit()
        until(lambda: self.frame_count(capture) == 1)
        first, = capture.take_frames()
        self.assertTrue(first.speech_active)
        self.assertEqual([e.kind for e in capture.take_activity()], ["reset", "speech_start"])
        stream.emit(value=0)
        stream.emit(value=0)
        until(lambda: self.frame_count(capture) == 3)
        self.assertEqual([e.kind for e in capture.take_activity()], ["speech_end"])
        stream.emit()
        until(lambda: self.frame_count(capture) == 4)
        self.assertTrue(capture.mute())
        self.assertTrue(stream.closed.is_set())
        self.assertEqual(capture.state, CaptureState.MUTED)
        self.assertEqual(capture.take_frames(), ())
        self.assertEqual([(e.kind, e.reason) for e in capture.take_activity()],
                         [("speech_end", "mute"), ("reset", "mute")])
        stream.emit()
        self.assertEqual(self.frame_count(capture), 4)
        backend.devices = [replace(backend.devices[0], index=10)]
        capture.resume()
        until(lambda: capture.state == CaptureState.ACTIVE)
        self.assertEqual(backend.open_attempts[-1].index, 10)
        backend.streams[-1].emit()
        until(lambda: self.frame_count(capture) == 5)
        new, = capture.take_frames()
        self.assertNotEqual(first.frame.epoch, new.frame.epoch)
        self.assertNotEqual(first.frame.stream_id, new.frame.stream_id)
        self.assertTrue(capture.stop())
        self.assertTrue(capture.stop())
        self.assertNotEqual(backend.worker_thread, threading.get_ident())
        self.assertTrue(backend.worker_exited.is_set())
        self.assertEqual(capture.take_frames(), ())
        self.assertFalse(capture.metadata()["shutdown"]["worker_alive"])

    def test_stream_ending_requires_reselection_if_default_changes(self):
        backend, capture = self.capture()
        stream = self.activate(backend, capture, Selection(host_api="WASAPI", system_default=True))
        backend.devices = [microphone(10, "new default")]
        stream.finished()
        until(lambda: capture.state == CaptureState.ERROR and stream.closed.is_set()
              and not capture.metadata()["shutdown"]["worker_alive"])
        self.assertEqual(capture.metadata()["error"], "stream_ended")
        capture.resume()
        until(lambda: capture.state == CaptureState.ERROR and not capture.metadata()["shutdown"]["worker_alive"])
        self.assertEqual(capture.metadata()["error"], "device_missing")
        self.assertEqual(len(backend.open_attempts), 1)
        self.activate(backend, capture, Selection(index=10))
        self.assertEqual(backend.open_attempts[-1].name, "new default")

    def test_verified_identity_recovery_reopens_only_same_device(self):
        original = microphone(endpoint="physical device")
        backend, capture = self.capture(FakeBackend([original]), retry_backoff_ms=(0, 0, 0))
        stream = self.activate(backend, capture)
        stream.emit()
        until(lambda: self.frame_count(capture) == 1)
        first, = capture.take_frames()
        backend.devices = [microphone(8, endpoint="other"), replace(original, index=12)]
        stream.finished()
        until(lambda: capture.state == CaptureState.ACTIVE and len(backend.streams) == 2)
        backend.streams[-1].emit()
        until(lambda: self.frame_count(capture) == 2)
        fresh, = capture.take_frames()
        self.assertEqual(backend.open_attempts[-1].index, 12)
        self.assertNotEqual(first.frame.epoch, fresh.frame.epoch)
        self.assertTrue(stream.closed.is_set())
        self.assertEqual(capture.metadata()["counts"]["recovery_attempts"], 1)

    def test_retries_exhaust_without_opening_other_endpoint(self):
        backend, capture = self.capture(
            FakeBackend([microphone(endpoint="original")]), retry_max=2, retry_backoff_ms=(1, 1),
        )
        stream = self.activate(backend, capture)
        backend.devices = [microphone(10, endpoint="other")]
        stream.finished()
        until(lambda: capture.state == CaptureState.ERROR and not capture.metadata()["shutdown"]["worker_alive"])
        self.assertEqual(capture.metadata()["counts"]["recovery_attempts"], 2)
        self.assertEqual(capture.metadata()["error"], "device_missing")
        self.assertEqual(len(backend.open_attempts), 1)

    def test_failed_open_and_negotiated_mismatch(self):
        for issue in ("stream_open_failed", "negotiated_format_mismatch"):
            with self.subTest(issue=issue):
                backend, capture = self.capture()
                if issue == "stream_open_failed":
                    backend.open_error = issue
                else:
                    backend.native_override = NativeFormat(44_100, 2)
                capture.start(Selection(index=7))
                until(lambda: capture.state == CaptureState.ERROR)
                self.assertEqual(capture.metadata()["error"], issue)
                self.assertTrue(capture.stop())
                self.assertEqual(capture.take_frames(), ())
                if backend.streams:
                    self.assertTrue(backend.streams[-1].closed.is_set())
                    self.assertFalse(backend.streams[-1].started.is_set())

    def test_start_timeout_stops_native_stream(self):
        backend, capture = self.capture(startup_seconds=.1)
        stream = self.activate(backend, capture)
        until(lambda: capture.state == CaptureState.ERROR and stream.closed.is_set())
        self.assertEqual(capture.metadata()["error"], "input_stalled")

    def test_invalid_samples_and_overflow_break_continuity(self):
        backend, capture = self.capture(ingress_ms=20)
        stream = self.activate(backend, capture)
        stream.emit(frames=300)
        stream.emit(value=1, frames=321)
        until(lambda: capture.metadata()["counts"].get("discontinuities", 0) >= 1)
        stream.emit(value=float("nan"))
        until(lambda: capture.metadata()["counts"].get("invalid_native_blocks", 0) >= 1)
        stream.emit(value=-.5)
        until(lambda: self.frame_count(capture) == 1)
        fresh, = capture.take_frames()
        self.assertTrue(fresh.frame.gap_before)
        self.assertEqual(fresh.frame.pcm, b"\x00\xc0" * 320)
        capture.stop()
        self.assertGreaterEqual(capture.metadata()["counts"]["callback_drops"], 1)

    def test_output_overflow_bounded_and_flagged(self):
        backend, capture = self.capture(output_frames=2)
        stream = self.activate(backend, capture)
        stream.emit(frames=320 * 5)
        until(lambda: self.frame_count(capture) == 5)
        remaining = capture.take_frames()
        self.assertEqual(len(remaining), 1)
        self.assertTrue(remaining[0].frame.gap_before)
        self.assertEqual(capture.metadata()["counts"]["output_overflow_frames"], 4)
        self.assertEqual(capture.metadata()["counts"]["max_output_frames"], 2)

    def test_output_age_expires_even_without_queue_growth(self):
        backend, capture = self.capture(output_frames=2)
        stream = self.activate(backend, capture)
        stream.emit()
        until(lambda: self.frame_count(capture) == 1)
        end = capture.clock() + 50_000_000
        until(lambda: capture.clock() >= end)
        self.assertEqual(capture.take_frames(), ())
        self.assertEqual(capture.metadata()["counts"]["stale_output_frames"], 1)
        stream.emit()
        until(lambda: self.frame_count(capture) == 2)
        self.assertTrue(capture.take_frames()[0].frame.gap_before)

    def test_stop_fences_concurrent_callback_while_native_abort_is_blocked(self):
        backend, capture = self.capture()
        stream = self.activate(backend, capture)
        stream.abort_release.clear()
        try:
            result = []
            stopper = threading.Thread(target=lambda: result.append(capture.stop(.04)))
            stopper.start()
            self.assertTrue(stream.abort_requested.wait(1))
            stream.emit()
            stopper.join(1)
            self.assertEqual(result, [False])
            self.assertEqual(capture.take_frames(), ())
            self.assertTrue(capture.metadata()["shutdown"]["worker_alive"])
            with self.assertRaisesRegex(AudioError, "previous_worker_running"):
                capture.start(Selection(index=7))
        finally:
            stream.abort_release.set()
        self.assertTrue(capture.stop())
        self.assertTrue(stream.closed.is_set())

    def test_close_failure_reports_uncertainty_and_prevents_reopening(self):
        backend, capture = self.capture()
        stream = self.activate(backend, capture)
        stream.close_error = True
        self.assertFalse(capture.stop())
        self.assertEqual(capture.metadata()["shutdown"]["error"], "stream_close_failed")
        with self.assertRaisesRegex(AudioError, "previous_stream_cleanup_unverified"):
            capture.start(Selection(index=7))
