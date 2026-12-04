from contextlib import contextmanager
from types import SimpleNamespace
import threading
import time

import numpy as np

from atlas.audio.contracts import AudioError, FRAME_SAMPLES
from atlas.audio.devices import InputDevice


def microphone(index=7, name="Test input", *, default=True, endpoint=None, channels=2, rate=16_000):
    return InputDevice(index, "Windows WASAPI", name, channels, rate, default, endpoint)


class FakeStream:
    latency = .01

    def __init__(self, native, callback, finished, *, on_start=None):
        self.samplerate, self.channels, self.dtype = native.sample_rate, native.channels, native.dtype
        self.callback, self.finished = callback, finished
        self.on_start = on_start
        self.started = threading.Event()
        self.abort_requested = threading.Event()
        self.closed = threading.Event()
        self.abort_release = threading.Event()
        self.abort_release.set()
        self.close_error = False

    def start(self):
        self.started.set()
        if self.on_start is not None:
            self.on_start(self)

    def emit(self, value=.1, frames=FRAME_SAMPLES, *, status=False):
        data = np.full((frames, self.channels), value, dtype=np.float32)
        self.callback(data, frames, SimpleNamespace(currentTime=0., inputBufferAdcTime=0.), status)

    def abort(self, ignore_errors=True):
        self.abort_requested.set()
        if not self.abort_release.wait(5):
            raise RuntimeError("fixture did not release abort")

    def close(self, ignore_errors=True):
        if self.close_error:
            raise OSError("private native error text")
        self.closed.set()


class FakeBackend:
    def __init__(self, devices=None, *, supports=None, on_start=None):
        self.devices = [microphone()] if devices is None else devices
        self.format_supported = supports or (lambda d, f: f.sample_rate == d.default_rate)
        self.on_start = on_start
        self.probes = []
        self.streams = []
        self.open_attempts = []
        self.open_error = None
        self.native_override = None
        self.worker_thread = None
        self.worker_exited = threading.Event()

    @contextmanager
    def worker_context(self):
        self.worker_thread = threading.get_ident()
        self.worker_exited.clear()
        try:
            yield
        finally:
            self.worker_exited.set()

    def inputs(self):
        return tuple(self.devices)

    def supports(self, device, native):
        self.probes.append(native)
        return self.format_supported(device, native)

    def open(self, device, native, callback, finished):
        if threading.get_ident() != self.worker_thread:
            raise AssertionError("native stream opened outside its owner context")
        self.open_attempts.append(device)
        if self.open_error:
            raise AudioError(self.open_error)
        stream = FakeStream(self.native_override or native, callback, finished, on_start=self.on_start)
        self.streams.append(stream)
        return stream


class DataDetector:
    def is_speech(self, pcm, sample_rate):
        return any(pcm)


def until(predicate, seconds=2):
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError("audio fixture did not reach expected state")
        time.sleep(.002)
