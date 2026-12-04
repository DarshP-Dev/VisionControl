"""Stateful native-to-canonical conversion on the worker."""

import math

import numpy as np
import soxr

from .contracts import (
    AudioError, AudioFrame, AudioLevel, FRAME_SAMPLES, NS_PER_SECOND, SAMPLE_RATE,
)


def _dbfs(value):
    return 20 * math.log10(value) if value > 1e-6 else -120.0


def encode_pcm(samples, gain=1.0):
    scaled = np.rint(samples.astype(np.float64) * (gain * 32768.0))
    clipped = int(np.count_nonzero((scaled < -32768) | (scaled > 32767)))
    pcm = np.clip(scaled, -32768, 32767).astype("<i2")
    signal = pcm.astype(np.float64) / 32768.0
    level = AudioLevel(
        _dbfs(float(np.sqrt(np.mean(np.square(signal))))),
        _dbfs(float(np.max(np.abs(signal)))), clipped,
    )
    return pcm.tobytes(), level


class FrameProcessor:
    def __init__(self, native, config, epoch, stream_id):
        self.native = native
        self.channel = config.channel_index
        self.gain = 10 ** (config.gain_db / 20)
        self.epoch, self.stream_id = epoch, stream_id
        self.sequence = self.output_samples = 0
        self._start_ns = None
        self.reset(gap=False)

    def reset(self, *, gap=True):
        incomplete = len(self._tail) if self._start_ns is not None else 0
        self._resampler = (
            soxr.ResampleStream(self.native.sample_rate, SAMPLE_RATE, 1, dtype="float32", quality="LQ")
            if self.native.sample_rate != SAMPLE_RATE else None
        )
        self._tail = np.empty(0, dtype=np.float32)
        self._start_ns = None
        self._source = None
        self._native_samples = self._segment_samples = 0
        self._gap = gap
        return incomplete

    @property
    def incomplete_samples(self):
        return len(self._tail)

    @property
    def resampler_pending_samples(self):
        return self._resampler.delay() if self._resampler is not None else 0

    def timeline_offset_ns(self, block):
        """Difference between this block's stamp and the segment sample clock."""
        if self._start_ns is None or block.timestamp_source != self._source:
            return None
        expected = self._start_ns + self._native_samples * NS_PER_SECOND // self.native.sample_rate
        return block.start_ns - expected

    def clock_discontinuity(self, block):
        if self._start_ns is None:
            return False
        if block.timestamp_source != self._source:
            return True
        return self._source == "portaudio_adc" and abs(self.timeline_offset_ns(block)) > 50_000_000

    def feed(self, block):
        data = block.samples
        if not np.isfinite(data).all() or np.abs(data).max() > 32.0:
            raise AudioError("invalid_samples")
        if self._start_ns is None:
            self._start_ns = block.start_ns
            self._source = block.timestamp_source
        if data.shape[1] == 1:
            mono = data[:, 0]
        elif self.channel is not None:
            mono = np.ascontiguousarray(data[:, self.channel])
        else:
            mono = data.mean(axis=1, dtype=np.float32)
        self._native_samples += len(mono)
        samples = self._resampler.resample_chunk(mono, last=False) if self._resampler is not None else mono
        if self._tail.size:
            samples = np.concatenate((self._tail, samples))
        frames = []
        stop = len(samples) - len(samples) % FRAME_SAMPLES
        for offset in range(0, stop, FRAME_SAMPLES):
            pcm, level = encode_pcm(samples[offset:offset + FRAME_SAMPLES], self.gain)
            frames.append((AudioFrame(
                self.epoch, self.stream_id, self.sequence, self.output_samples,
                self._start_ns + self._segment_samples * NS_PER_SECOND // SAMPLE_RATE,
                self._source, pcm, self._gap,
            ), level))
            self.sequence += 1
            self.output_samples += FRAME_SAMPLES
            self._segment_samples += FRAME_SAMPLES
            self._gap = False
        self._tail = samples[stop:].copy()
        return frames
