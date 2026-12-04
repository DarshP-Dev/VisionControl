from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace
import math
import unittest

import numpy as np

from atlas.audio.config import AudioConfig
from atlas.audio.contracts import AudioError, FRAME_SAMPLES, NS_PER_SECOND
from atlas.audio.devices import NativeFormat
from atlas.audio.ingress import Ingress, NativeBlock
from atlas.audio.processing import FrameProcessor, encode_pcm
from atlas.audio.vad import VoiceActivity, webrtc_detector


START_NS = 8_000_000_000
TIMING = SimpleNamespace(currentTime=3.12, inputBufferAdcTime=3.10)


def mono(values):
    return np.asarray(values, dtype=np.float32).reshape(-1, 1)


def block(data, rate, position=0, source="portaudio_adc"):
    start = START_NS + position * NS_PER_SECOND // rate
    return NativeBlock(data, start, start + 20_000_000, source, 0)


def process(rate, samples, sizes):
    processor = FrameProcessor(NativeFormat(rate, 1), AudioConfig(), 1, "fixture")
    position = 0
    frames = []
    for size in sizes:
        data = samples[position:position + size]
        if not len(data):
            break
        frames.extend(processor.feed(block(mono(data), rate, position)))
        position += len(data)
    return frames


class IngressTests(unittest.TestCase):
    def test_wraparound_with_variable_input_keeps_owned_data(self):
        ingress = Ingress(NativeFormat(48_000, 1), 20, clock=lambda: START_NS)
        incoming = mono(np.arange(650))
        ingress.callback(incoming, len(incoming), TIMING, False)
        incoming.fill(-1)
        first = ingress.take()
        np.testing.assert_array_equal(first.samples[:, 0], np.arange(650))
        self.assertEqual(first.start_ns, START_NS - 20_000_000)
        data = mono(np.arange(450) + 200)
        ingress.callback(data, len(data), TIMING, False)
        np.testing.assert_array_equal(ingress.take().samples, data)
        self.assertLessEqual(ingress.max_pending, ingress.capacity)
        self.assertIsNone(ingress.take())

    def test_overflow_and_status_drop_stale_backlog(self):
        ingress = Ingress(NativeFormat(16_000, 1), 20)
        data = mono(np.ones(200))
        ingress.callback(data, 200, TIMING, False)
        ingress.callback(data, 200, TIMING, False)
        self.assertEqual((ingress.drops, ingress.discarded_blocks), (1, 1))
        self.assertIsNone(ingress.take())
        ingress.callback(data, 200, TIMING, True)
        self.assertIsNone(ingress.take())
        ingress.callback(data, 200, TIMING, False)
        self.assertEqual(ingress.take().continuity, 2)
        self.assertEqual(ingress.native_flags, 1)

    def test_callback_never_waits_for_lock_and_rejects_oversized_blocks(self):
        ingress = Ingress(NativeFormat(16_000, 1), 20)
        with ingress.lock:
            ingress.callback(mono(np.ones(320)), 320, TIMING, False)
        ingress.callback(mono(np.zeros(321)), 321, TIMING, False)
        self.assertEqual(ingress.drops, 2)
        self.assertEqual(ingress.dropped_samples, 641)
        self.assertIsNone(ingress.take())

    def test_clock_fallback_and_disabled_callback(self):
        ingress = Ingress(NativeFormat(48_000, 1), 20, clock=lambda: START_NS)
        bad_clock = SimpleNamespace(currentTime=0, inputBufferAdcTime=0)
        ingress.callback(mono(np.zeros(480)), 480, bad_clock, False)
        data = ingress.take()
        self.assertEqual((data.timestamp_source, data.start_ns), ("callback_estimate", START_NS - 10_000_000))
        ingress.accepting = False
        ingress.callback(mono(np.zeros(480)), 480, TIMING, False)
        self.assertIsNone(ingress.take())

    def test_future_wasapi_adc_is_counted_and_remains_an_estimate(self):
        ticks = iter((START_NS, START_NS + 10_000_000))
        ingress = Ingress(NativeFormat(48_000, 1), 20, clock=lambda: next(ticks))
        timing = SimpleNamespace(currentTime=3.0, inputBufferAdcTime=3.012)
        for _ in range(2):
            ingress.callback(mono(np.zeros(480)), 480, timing, False)
        self.assertEqual(ingress.take().timestamp_source, "callback_estimate")
        self.assertEqual(ingress.clock_counts, {"future_adc_time": 2})
        self.assertEqual(ingress.callback_sizes, {480: 2})
        self.assertEqual(tuple(ingress.callback_intervals_ns), (10_000_000,))
        self.assertEqual(tuple(ingress.adc_offsets_ns), (-12_000_000, -12_000_000))


class ProcessingTests(unittest.TestCase):
    def test_pcm_little_endian_symmetric_negative_boundary_and_gain(self):
        pcm, level = encode_pcm(np.array([-1.0, .5, 0, 1.0, 2.0], dtype=np.float32))
        self.assertEqual(pcm[:4], b"\x00\x80\x00\x40")
        np.testing.assert_array_equal(np.frombuffer(pcm, dtype="<i2"), [-32768, 16384, 0, 32767, 32767])
        self.assertEqual(level.clipped_samples, 2)
        self.assertEqual(level.peak_dbfs, 0)
        _, quiet = encode_pcm(np.full(320, .5, dtype=np.float32), gain=.5)
        self.assertAlmostEqual(quiet.rms_dbfs, -12.0412, places=3)
        _, silence = encode_pcm(np.zeros(320, dtype=np.float32))
        self.assertEqual((silence.peak_dbfs, silence.rms_dbfs), (-120, -120))

    def test_16k_passthrough_variable_block_sizes_and_immutable_frame(self):
        frames = process(16_000, np.full(640, .5), [1, 318, 108, 213])
        self.assertEqual(len(frames), 2)
        a, b = [frame for frame, _ in frames]
        self.assertEqual((a.sample_rate, a.channels, a.sample_count, len(a.pcm)), (16_000, 1, 320, 640))
        self.assertEqual(a.pcm, b"\x00\x40" * 320)
        self.assertEqual((b.sequence, b.start_sample, b.monotonic_start_ns), (1, 320, START_NS + 20_000_000))
        with self.assertRaises(FrozenInstanceError):
            a.sequence = 1

    def test_44_and_48k_conversion_is_stateful_across_arbitrary_chunks(self):
        for rate in (44_100, 48_000):
            with self.subTest(rate=rate):
                samples = .3 * np.sin(2 * np.pi * 853 * np.arange(rate) / rate)
                uniform = process(rate, samples, [rate // 100] * 100)
                varied = process(rate, samples, [1, 111, 563, 907, 17, 1_313] * 30)
                count = min(len(uniform), len(varied))
                self.assertGreaterEqual(count, 48)
                for (a, _), (b, _) in zip(uniform, varied):
                    self.assertEqual(a.start_sample, b.start_sample)
                    np.testing.assert_allclose(
                        np.frombuffer(a.pcm, dtype="<i2").astype(int),
                        np.frombuffer(b.pcm, dtype="<i2").astype(int), atol=1,
                    )

    def test_quality_rejects_alias_and_preserves_impulse_location(self):
        rate = 48_000
        samples = np.arange(rate) / rate
        def output(signal):
            frames = process(rate, signal, [480] * 100)
            return np.frombuffer(b"".join(f.pcm for f, _ in frames), dtype="<i2").astype(float)
        low = output(.5 * np.sin(2 * np.pi * 1000 * samples))
        high = output(.5 * np.sin(2 * np.pi * 11000 * samples))
        self.assertGreater(np.sqrt(np.mean(low[1000:] ** 2)), 10_000)
        self.assertLess(np.sqrt(np.mean(high[1000:] ** 2)), 20)
        impulse = np.zeros(rate)
        impulse[4800] = .8
        self.assertAlmostEqual(int(np.argmax(np.abs(output(impulse)))), 1600, delta=1)

    def test_gap_invalidates_incomplete_tail_and_marks_first_new_frame(self):
        processor = FrameProcessor(NativeFormat(16_000, 1), AudioConfig(), 5, "mic")
        processor.feed(block(mono(np.full(300, .5)), 16_000))
        self.assertEqual(processor.reset(), 300)
        output = processor.feed(block(mono(np.full(320, -.5)), 16_000, position=4000))
        frame, level = output[0]
        self.assertTrue(frame.gap_before)
        self.assertEqual(frame.pcm, b"\x00\xc0" * FRAME_SAMPLES)
        self.assertAlmostEqual(level.peak_dbfs, 20 * math.log10(.5), places=3)

    def test_downmix_gain_and_invalid_samples(self):
        data = np.column_stack((np.full(320, .25), np.full(320, -.25))).astype(np.float32)
        processor = FrameProcessor(NativeFormat(16_000, 2), AudioConfig(), 1, "mix")
        output = processor.feed(block(data, 16_000))
        self.assertEqual(output[0][0].pcm, bytes(640))
        config = replace(AudioConfig(), channel_policy="select", channel_index=1, gain_db=6.020599913)
        processor = FrameProcessor(NativeFormat(16_000, 2), config, 1, "channel")
        output = processor.feed(block(data, 16_000))
        self.assertEqual(output[0][0].pcm, b"\x00\xc0" * FRAME_SAMPLES)
        data[0, 0] = np.nan
        with self.assertRaisesRegex(AudioError, "invalid_samples"):
            processor.feed(block(data, 16_000, position=320))

    def test_advertised_clock_gap_and_source_change(self):
        processor = FrameProcessor(NativeFormat(16_000, 1), AudioConfig(), 1, "clock")
        data = mono(np.zeros(320))
        processor.feed(block(data, 16_000))
        self.assertFalse(processor.clock_discontinuity(block(data, 16_000, position=320)))
        self.assertTrue(processor.clock_discontinuity(block(data, 16_000, position=1200)))
        self.assertTrue(processor.clock_discontinuity(block(data, 16_000, position=320, source="callback_estimate")))

    def test_fallback_timeline_drift_reported_without_fabricating_an_adc_gap(self):
        processor = FrameProcessor(NativeFormat(16_000, 1), AudioConfig(), 1, "clock")
        data = mono(np.zeros(320))
        processor.feed(block(data, 16_000, source="callback_estimate"))
        delayed = block(data, 16_000, position=320 + 1600, source="callback_estimate")
        self.assertEqual(processor.timeline_offset_ns(delayed), 100_000_000)
        self.assertFalse(processor.clock_discontinuity(delayed))


class VadTests(unittest.TestCase):
    def test_hysteresis_noise_floor_and_reset(self):
        config = replace(AudioConfig(), vad_start_votes=3, vad_start_window=5, vad_end_frames=3)
        detector = SimpleNamespace(is_speech=lambda pcm, rate: True)
        voice = VoiceActivity(config, lambda mode: detector)
        loud = process(16_000, np.full(320, .25), [320])[0]
        quiet = process(16_000, np.full(320, .0001), [320])[0]
        self.assertEqual([voice.observe(*item) for item in (loud, quiet, loud, quiet, loud)],
                         [None, None, None, None, "speech_start"])
        self.assertTrue(voice.active)
        self.assertEqual([voice.observe(*quiet) for _ in range(3)], [None, None, "speech_end"])
        self.assertFalse(voice.active)
        voice.observe(*loud)
        voice.reset()
        self.assertEqual(len(voice.votes), 0)

    def test_pinned_detector_observes_silence_and_speech_like_fixture(self):
        voice = webrtc_detector(2)
        self.assertFalse(voice.is_speech(bytes(640), 16_000))
        t = np.arange(3200) / 16_000
        harmonic = sum(np.sin(2 * np.pi * frequency * t) for frequency in (160, 320, 480, 800))
        frames = process(16_000, .18 * harmonic, [320] * 10)
        self.assertTrue(any(voice.is_speech(frame.pcm, 16_000) for frame, _ in frames))
