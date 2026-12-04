from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from atlas.audio.config import AudioConfig, load_config
from atlas.audio.contracts import AudioError
from atlas.audio.devices import (
    NativeFormat, PortAudioBackend, Selection, negotiate, opened_format, resolve_device, resolve_previous,
)
from atlas.audio.tests.fakes import FakeBackend, microphone


class ConfigTests(unittest.TestCase):
    def test_defaults_require_explicit_selection_and_respect_bounds(self):
        config = load_config()
        self.assertIsNone(config.device_selector)
        self.assertEqual((config.ingress_ms, config.output_frames), (200, 10))

    def test_load_audio_settings(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.toml"
            path.write_text(
                '[audio]\ndevice_selector = "Test input"\ndevice_channels = 2\n'
                'channel_policy = "select"\nchannel_index = 1\ngain_db = -3\n'
                'noise_floor_dbfs = -48.5\nretry_max = 1\nretry_backoff_ms = [100]\n',
                encoding="utf-8",
            )
            config = load_config(path)
            self.assertEqual(config.device_channels, 2)
            self.assertEqual(config.channel_index, 1)
            self.assertEqual(config.retry_backoff_ms, (100,))
            self.assertEqual(config.noise_floor_dbfs, -48.5)

    def test_unknown_wrong_type_and_cross_field_settings(self):
        for values in (
            {"ingress_ms": 201}, {"ingress_ms": True}, {"output_frames": 11},
            {"preferred_rate": 192_001}, {"preferred_rate": []}, {"channel_index": 1},
            {"device_selector": []}, {"host_api": 1}, {"device_channels": 2},
            {"channel_policy": "select"}, {"vad_start_votes": 6}, {"vad_mode": 4},
            {"gain_db": float("nan")}, {"noise_floor_dbfs": 0}, {"retry_backoff_ms": (50,)},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(AudioConfig(), **values)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.toml"
            for content in ("[vision]\n", '[audio]\nunexpected = true\n'):
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_config(path)


class DeviceTests(unittest.TestCase):
    def test_portaudio_enumeration_excludes_outputs_and_preserves_host_default(self):
        module = SimpleNamespace(
            query_hostapis=lambda: [{"name": "Windows WASAPI", "default_input_device": 1}],
            query_devices=lambda: [
                {"name": "Output", "max_input_channels": 0, "hostapi": 0},
                {"name": "Microphone\n", "max_input_channels": 2, "hostapi": 0, "default_samplerate": 48_000.0},
            ],
            PortAudioError=OSError,
        )
        device, = PortAudioBackend(module).inputs()
        self.assertEqual((device.index, device.name, device.host_api, device.default_rate),
                         (1, "Microphone", "Windows WASAPI", 48_000))
        self.assertTrue(device.host_default)

    def test_duplicates_refuse_unless_explicit_index_or_channel_disambiguates(self):
        a, b = microphone(channels=1), microphone(12, channels=4, default=False)
        backend = FakeBackend([a, b])
        with self.assertRaisesRegex(AudioError, "device_ambiguous"):
            resolve_device(backend, Selection(host_api="WASAPI", name=a.name))
        self.assertEqual(resolve_device(backend, Selection(host_api="WASAPI", name=a.name, channels=4)), b)
        self.assertEqual(resolve_device(backend, Selection(index=12)), b)
        self.assertEqual(resolve_device(backend, Selection(host_api="WASAPI", system_default=True)), a)

    def test_selection_validation(self):
        for values in ({}, {"index": -1}, {"index": 2, "name": "mic"}, {"system_default": True},
                       {"index": 2, "channels": 1}, {"host_api": "MME", "name": ""}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                Selection(**values)

    def test_missing_device_and_reindexing(self):
        original = microphone()
        replacement = microphone(8, name="New default")
        backend = FakeBackend([replacement])
        with self.assertRaisesRegex(AudioError, "device_missing"):
            resolve_previous(backend, original)
        moved = replace(original, index=13, host_default=False)
        backend.devices.append(moved)
        self.assertEqual(resolve_previous(backend, original), moved)
        self.assertEqual(resolve_device(backend, Selection(host_api="WASAPI", system_default=True)), replacement)

    def test_identity_does_not_fall_back_to_same_name_when_stable_id_changes(self):
        original = microphone(endpoint="one")
        backend = FakeBackend([microphone(3, endpoint="two")])
        with self.assertRaisesRegex(AudioError, "device_missing"):
            resolve_previous(backend, original)

    def test_probes_native_default_then_channel_fallback_and_validates_open(self):
        device = microphone(rate=48_000, channels=2)
        backend = FakeBackend([device], supports=lambda d, f: f.channels == 2 and f.sample_rate == 48_000)
        result = negotiate(backend, device, AudioConfig())
        self.assertEqual(backend.probes, [NativeFormat(48_000, 1), NativeFormat(48_000, 2)])
        self.assertEqual(result, NativeFormat(48_000, 2))
        stream = SimpleNamespace(samplerate=48_000., channels=2, dtype="float32")
        self.assertEqual(opened_format(stream, result), result)
        stream.samplerate = 44_100.
        with self.assertRaisesRegex(AudioError, "negotiated_format_mismatch"):
            opened_format(stream, result)
        with self.assertRaisesRegex(AudioError, "input_format_unsupported"):
            negotiate(backend, device, replace(AudioConfig(), preferred_rate=16_000))

    def test_select_channel_requires_enough_channels(self):
        device = microphone(rate=48_000, channels=2)
        backend = FakeBackend([device])
        selected = replace(AudioConfig(), channel_policy="select", channel_index=1)
        self.assertEqual(negotiate(backend, device, selected), NativeFormat(48_000, 2))
        with self.assertRaisesRegex(AudioError, "input_format_unsupported"):
            negotiate(backend, device, replace(selected, channel_index=2))
