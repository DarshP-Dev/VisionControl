"""A bounded native-sample ring with a nonblocking callback handoff."""

from collections import Counter, deque
from dataclasses import dataclass
import math
import threading
import time

import numpy as np

from .contracts import NS_PER_SECOND


@dataclass(slots=True)
class NativeBlock:
    samples: np.ndarray
    start_ns: int
    received_ns: int
    timestamp_source: str
    continuity: int


class Ingress:
    def __init__(self, native, milliseconds, clock=time.monotonic_ns):
        self.native = native
        self.capacity = native.sample_rate * milliseconds // 1000
        self.buffer = np.empty((self.capacity, native.channels), dtype=np.float32)
        self.scratch = np.empty_like(self.buffer)
        self.clock = clock
        self.lock = threading.Lock()
        self.headers = deque()
        self.accepting = True
        self.last_callback_ns = None
        self.continuity = 0
        self._retained_continuity = 0
        self._pending = 0
        self._write = 0
        self.callbacks = 0
        self.drops = 0
        self.dropped_samples = 0
        self.native_flags = 0
        self.max_pending = 0
        self.discarded_blocks = 0
        self.discarded_samples = 0
        self.callback_intervals_ns = deque(maxlen=4096)
        self.callback_sizes = Counter()
        self.clock_counts = Counter()
        self.adc_offsets_ns = deque(maxlen=4096)

    def _drop(self, count):
        # PortAudio serializes callbacks for an input stream.
        self.drops += 1
        self.dropped_samples += count
        self.continuity += 1

    def _discard_old(self):
        if self._retained_continuity != self.continuity:
            self.discarded_blocks += len(self.headers)
            self.discarded_samples += self._pending
            self.headers.clear()
            self._pending = self._write = 0
            self._retained_continuity = self.continuity

    def callback(self, data, frames, timing, status):
        if not self.accepting:
            return
        now = self.clock()
        if self.last_callback_ns is not None:
            self.callback_intervals_ns.append(now - self.last_callback_ns)
        self.last_callback_ns = now
        self.callbacks += 1
        if frames in self.callback_sizes or len(self.callback_sizes) < 32:
            self.callback_sizes[frames] += 1
        else:
            self.clock_counts["other_block_sizes"] += 1
        if status:
            self.native_flags += 1
            self._drop(max(0, frames))
            return
        if (not 0 < frames <= self.capacity or data.shape != (frames, self.native.channels)
                or data.dtype != np.float32):
            self._drop(max(0, frames))
            return
        if not self.lock.acquire(blocking=False):
            self._drop(frames)
            return
        try:
            if not self.accepting:
                return
            self._discard_old()
            if self._pending + frames > self.capacity or len(self.headers) >= 64:
                self._drop(frames)
                self._discard_old()
                return
            lead = min(frames, self.capacity - self._write)
            self.buffer[self._write:self._write + lead] = data[:lead]
            if lead < frames:
                self.buffer[:frames - lead] = data[lead:]
            current, adc = timing.currentTime, timing.inputBufferAdcTime
            offset = current - adc
            if not math.isfinite(current) or current <= 0:
                validity = "current_time_unavailable"
            elif not math.isfinite(adc) or adc <= 0:
                validity = "adc_time_unavailable"
            elif not math.isfinite(offset) or abs(offset) > 10:
                validity = "implausible_adc_offset"
            else:
                self.adc_offsets_ns.append(round(offset * NS_PER_SECOND))
                validity = "future_adc_time" if offset < 0 else "implausible_adc_offset" if offset > 1 else "mapped_adc"
            self.clock_counts[validity] += 1
            if validity == "mapped_adc":
                start = now - round(offset * NS_PER_SECOND)
                source = "portaudio_adc"
            else:
                start = now - frames * NS_PER_SECOND // self.native.sample_rate
                source = "callback_estimate"
            self.headers.append((self._write, frames, start, now, source, self._retained_continuity))
            self._write = (self._write + frames) % self.capacity
            self._pending += frames
            self.max_pending = max(self.max_pending, self._pending)
        finally:
            self.lock.release()

    def take(self):
        """The worker owns the returned scratch view until the next take."""
        with self.lock:
            self._discard_old()
            if not self.headers:
                return None
            offset, count, start, received, source, continuity = self.headers.popleft()
            lead = min(count, self.capacity - offset)
            self.scratch[:lead] = self.buffer[offset:offset + lead]
            if lead < count:
                self.scratch[lead:count] = self.buffer[:count - lead]
            self._pending -= count
            return NativeBlock(self.scratch[:count], start, received, source, continuity)

    def clear(self):
        """Only used by the stream owner after native shutdown."""
        with self.lock:
            self.headers.clear()
            self.buffer.fill(0)
            self.scratch.fill(0)
            self._pending = self._write = 0
