"""Explicit microphone lifetime, generation fences and background DSP."""

from collections import Counter, deque
from dataclasses import replace
import threading
import time
import uuid

from .contracts import (
    ActivityEvent, AudioError, AudioPacket, CaptureState, FRAME_BYTES, FRAME_MS,
    FRAME_SAMPLES, SAMPLE_RATE,
)
from .devices import negotiate, opened_format, resolve_device, resolve_previous
from .ingress import Ingress
from .processing import FrameProcessor
from .vad import VoiceActivity, webrtc_detector


_RECOVERABLE = frozenset((
    "stream_open_failed", "stream_start_failed", "stream_ended", "input_stalled", "device_missing",
))


def _latency_summary(values):
    ordered = sorted(values)
    if not ordered:
        return {"samples": 0, "p95_ms": None, "p99_ms": None, "max_ms": None}
    def percentile(p):
        position = (len(ordered) - 1) * p
        index = int(position)
        return (ordered[index] + (position - index) * (ordered[min(index + 1, len(ordered) - 1)]
                - ordered[index])) / 1_000_000
    return {"samples": len(ordered), "p95_ms": percentile(.95), "p99_ms": percentile(.99),
            "max_ms": ordered[-1] / 1_000_000}


class AudioCapture:
    def __init__(self, backend, config, *, detector=webrtc_detector, clock=time.monotonic_ns):
        self.backend, self.config, self.detector, self.clock = backend, config, detector, clock
        self._lock = threading.Lock()
        self._thread = None
        self._cancel = None
        self._state, self._error = CaptureState.OFF, None
        self._epoch, self._stream_id = 0, ""
        self._selection = self._device = self._native = self._ingress = None
        self._requested_native = None
        self._latency_seconds = None
        self._release_completed = True
        self._cleanup_error = None
        self._frames = deque()
        self._events = deque(maxlen=32)
        self._event_sequence = 0
        self._speech = False
        self._consumer_gap = False
        self._counts = Counter()
        self._timings = {key: deque(maxlen=4096) for key in ("portaudio_adc", "callback_estimate")}
        self._queue_age = deque(maxlen=4096)
        self._diagnostic_series = {key: deque(maxlen=4096) for key in (
            "callback_interval", "reported_current_minus_adc", "callback_to_worker_take",
            "discarded_native_age", "worker_frame_conversion", "resampler_pending",
            "frame_tail", "callback_estimate_minus_segment_clock",
        )}
        self._callback_sizes = Counter()
        self._native_clock = Counter()
        self._stream_clock = {}
        self._peak = self._rms = None
        self._peak_ingress_ms = 0.0
        self._ring_bytes = 0

    @property
    def state(self):
        with self._lock:
            return self._state

    def start(self, selection):
        """An explicit new selection, including an explicitly authorized default."""
        with self._lock:
            self._launch(selection, None)

    def resume(self):
        """Resume the previously selected endpoint. Never resolve a new default."""
        with self._lock:
            if self._state not in (CaptureState.MUTED, CaptureState.ERROR) or self._selection is None:
                raise AudioError("resume_requires_mute_or_error")
            if self._device is None:
                raise AudioError("reselect_device")
            self._launch(self._selection, self._device)
            self._counts["resume_requests"] += 1

    def _launch(self, selection, previous):
        if self._thread is not None and self._thread.is_alive():
            raise AudioError("previous_worker_running")
        if not self._release_completed:
            raise AudioError("previous_stream_cleanup_unverified")
        self._selection, self._device = selection, previous
        self._requested_native = self._native = None
        self._latency_seconds = None
        self._stream_id = uuid.uuid4().hex
        self._invalidate(CaptureState.STARTING, "activation")
        self._error = self._cleanup_error = None
        self._cancel = threading.Event()
        self._thread = threading.Thread(
            target=self._run, args=(selection, previous, self._cancel), daemon=True, name="Atlas audio",
        )
        self._thread.start()

    def mute(self, timeout=0.5):
        return self._interrupt(CaptureState.MUTED, "mute", timeout)

    def stop(self, timeout=2.0):
        return self._interrupt(CaptureState.STOPPED, "stop", timeout)

    def _interrupt(self, state, reason, timeout):
        with self._lock:
            if self._state != state:
                if self._cancel is not None:
                    self._cancel.set()
                self._counts["mute_requests" if state == CaptureState.MUTED else "stop_requests"] += 1
                self._invalidate(state, reason)
            thread = self._thread
        if thread is not None:
            thread.join(timeout)
        with self._lock:
            if thread is not None and thread.is_alive():
                self._counts["shutdown_timeouts"] += 1
                return False
            return self._release_completed

    def _event(self, kind, reason):
        if len(self._events) == self._events.maxlen:
            self._counts["activity_queue_drops"] += 1
        self._events.append(ActivityEvent(
            self._epoch, self._stream_id, self._event_sequence, self.clock(), kind, reason,
        ))
        self._event_sequence += 1
        self._counts[kind] += 1

    def _invalidate(self, state, reason):
        self._epoch += 1
        if self._ingress is not None:
            self._ingress.accepting = False
        self._counts["frames_discarded_on_fence"] += len(self._frames)
        self._frames.clear()
        self._events.clear()
        if self._speech:
            self._event("speech_end", reason)
        self._speech = self._consumer_gap = False
        self._event("reset", reason)
        self._state = state

    def _run(self, selection, previous, cancelled):
        try:
            with self.backend.worker_context():
                self._run_attempts(selection, previous, cancelled)
        except AudioError as err:
            with self._lock:
                if not cancelled.is_set():
                    self._invalidate(CaptureState.ERROR, str(err))
                    self._error = str(err)
                    self._counts["stream_failures"] += 1

    def _run_attempts(self, selection, previous, cancelled):
        for attempt in range(self.config.retry_max + 1):
            if cancelled.is_set():
                return
            with self._lock:
                epoch = self._epoch
            try:
                self._session(selection, previous, cancelled, epoch)
                return
            except AudioError as err:
                with self._lock:
                    previous = self._device
                    if (cancelled.is_set() or not self._release_completed or str(err) not in _RECOVERABLE
                            or previous is None or previous.endpoint_id is None or attempt == self.config.retry_max):
                        return
                    self._state = CaptureState.RECOVERING
                    self._counts["recovery_attempts"] += 1
                if cancelled.wait(self.config.retry_backoff_ms[attempt] / 1000):
                    return

    def _session(self, selection, previous, cancelled, epoch):
        stream = ingress = processor = None
        stream_started = False
        try:
            device = resolve_device(self.backend, selection) if previous is None else resolve_previous(self.backend, previous)
            with self._lock:
                if cancelled.is_set():
                    return
                self._device = device
            requested = negotiate(self.backend, device, self.config)
            ingress = Ingress(requested, self.config.ingress_ms, self.clock)
            ended = threading.Event()
            with self._lock:
                if cancelled.is_set():
                    return
                self._requested_native = requested
                self._ingress = ingress
            stream = self.backend.open(device, requested, ingress.callback, ended.set)
            with self._lock:
                self._release_completed = False
            native = opened_format(stream, requested)
            processor = FrameProcessor(native, self.config, epoch, self._stream_id)
            voice = VoiceActivity(self.config, self.detector)
            if cancelled.is_set():
                return
            try:
                stream.start()
                stream_started = True
            except Exception:
                raise AudioError("stream_start_failed") from None
            latency = float(stream.latency)
            self._sample_stream_clock(stream, "start")
            with self._lock:
                if cancelled.is_set():
                    return
                self._native = native
                self._latency_seconds = latency
                self._state, self._error = CaptureState.ACTIVE, None
            self._consume(ingress, processor, voice, ended, cancelled, epoch)
        except Exception as err:
            reason = str(err) if isinstance(err, AudioError) else "capture_worker_failed"
            with self._lock:
                if not cancelled.is_set():
                    self._invalidate(CaptureState.ERROR, reason)
                    self._error = reason
                    self._counts["stream_failures"] += 1
            raise AudioError(reason) from None
        finally:
            if ingress is not None:
                ingress.accepting = False
            if stream is not None:
                if stream_started:
                    self._sample_stream_clock(stream, "end")
                self._close(stream)
            if ingress is not None:
                # No future worker receives these samples, even when native close is unverified.
                ingress.clear()
                with self._lock:
                    self._collect_ingress(ingress)
                    self._ingress = None
                    if processor is not None:
                        self._counts["incomplete_pcm_samples"] += processor.incomplete_samples

    def _close(self, stream):
        abort_failed = False
        try:
            stream.abort(ignore_errors=False)
        except Exception:
            abort_failed = True
        try:
            stream.close(ignore_errors=False)
        except Exception:
            with self._lock:
                self._cleanup_error = "stream_close_failed"
            return
        with self._lock:
            self._release_completed = True
            if abort_failed:
                self._counts["abort_errors"] += 1

    def _sample_stream_clock(self, stream, stage):
        before = self.clock()
        try:
            native_seconds = float(stream.time)
        except Exception:
            return
        after = self.clock()
        if not 0 < native_seconds < float("inf"):
            return
        with self._lock:
            if stage == "start":
                self._stream_clock.clear()
            self._stream_clock[stage] = ((before + after) // 2, native_seconds, after - before)

    def _consume(self, ingress, processor, voice, ended, cancelled, epoch):
        origin = self.clock()
        continuity = 0
        while not cancelled.is_set():
            if ended.is_set():
                raise AudioError("stream_ended")
            now = self.clock()
            last = ingress.last_callback_ns
            limit = self.config.startup_seconds if last is None else self.config.stall_seconds
            if now - (origin if last is None else last) > limit * 1_000_000_000:
                raise AudioError("input_stalled")
            if ingress.continuity != continuity:
                continuity = ingress.continuity
                self._gap(processor, voice, epoch, "ingress_gap")
            block = ingress.take()
            if block is None:
                cancelled.wait(.004)
                continue
            if block.continuity != continuity or block.continuity != ingress.continuity:
                if block.continuity != ingress.continuity:
                    with self._lock:
                        self._counts["stale_native_blocks"] += 1
                    continue
                continuity = block.continuity
                self._gap(processor, voice, epoch, "ingress_gap")
            worker_at = self.clock()
            age = worker_at - block.received_ns
            if age > self.config.ingress_ms * 1_000_000:
                with self._lock:
                    self._counts["stale_native_blocks"] += 1
                    self._diagnostic_series["discarded_native_age"].append(age)
                self._gap(processor, voice, epoch, "stale_native_block")
                continue
            if processor.clock_discontinuity(block):
                self._gap(processor, voice, epoch, "timestamp_gap")
            offset = processor.timeline_offset_ns(block)
            try:
                frames = processor.feed(block)
            except AudioError:
                with self._lock:
                    self._counts["invalid_native_blocks"] += 1
                self._gap(processor, voice, epoch, "invalid_samples")
                continue
            converted_at = self.clock()
            pending = processor.resampler_pending_samples
            with self._lock:
                self._diagnostic_series["callback_to_worker_take"].append(age)
                self._diagnostic_series["worker_frame_conversion"].append(converted_at - worker_at)
                self._diagnostic_series["resampler_pending"].append(
                    pending * 1_000_000_000 / SAMPLE_RATE)
                self._diagnostic_series["frame_tail"].append(
                    processor.incomplete_samples * 1_000_000_000 / SAMPLE_RATE)
                if offset is not None and block.timestamp_source == "callback_estimate":
                    self._diagnostic_series["callback_estimate_minus_segment_clock"].append(offset)
            for frame, level in frames:
                edge = voice.observe(frame, level)
                with self._lock:
                    if self._epoch != epoch or cancelled.is_set():
                        return
                    if continuity != ingress.continuity:
                        self._counts["stale_processing_batches"] += 1
                        break
                    self._publish(frame, level, edge, voice.active, block.received_ns, continuity)

    def _gap(self, processor, voice, epoch, reason):
        incomplete = processor.reset()
        voice.reset()
        with self._lock:
            if self._epoch != epoch:
                return
            self._counts["incomplete_pcm_samples"] += incomplete
            self._counts["discontinuities"] += 1
            self._counts["stale_output_frames"] += len(self._frames)
            self._frames.clear()
            if self._speech:
                self._event("speech_end", reason)
            self._speech = False
            self._event("reset", reason)

    def _publish(self, frame, level, edge, active, received_ns, continuity):
        now = self.clock()
        if len(self._frames) == self.config.output_frames:
            self._counts["output_overflow_frames"] += len(self._frames)
            self._frames.clear()
            self._consumer_gap = True
        self._frames.append((now, continuity, AudioPacket(frame, level, active)))
        self._counts["frames"] += 1
        self._counts["speech_frames"] += active
        self._counts["clipped_samples"] += level.clipped_samples
        self._counts["max_output_frames"] = max(self._counts["max_output_frames"], len(self._frames))
        delivery_ns = now - frame.monotonic_start_ns - FRAME_MS * 1_000_000
        if delivery_ns >= 0:
            self._timings[frame.timestamp_source].append(delivery_ns)
        else:
            self._counts["invalid_delivery_timestamps"] += 1
        self._queue_age.append(now - received_ns)
        self._peak = level.peak_dbfs if self._peak is None else max(self._peak, level.peak_dbfs)
        self._rms = level.rms_dbfs if self._rms is None else max(self._rms, level.rms_dbfs)
        self._speech = active
        if edge is not None:
            self._event(edge, "vad")

    def take_frames(self):
        with self._lock:
            expires = self.clock() - self.config.output_frames * FRAME_MS * 1_000_000
            current = self._ingress.continuity if self._ingress is not None else None
            while self._frames and (self._frames[0][0] < expires or self._frames[0][1] != current):
                self._frames.popleft()
                self._counts["stale_output_frames"] += 1
                self._consumer_gap = True
            result = [packet for _, _, packet in self._frames]
            self._frames.clear()
            if result and self._consumer_gap:
                result[0] = replace(result[0], frame=replace(result[0].frame, gap_before=True))
                self._consumer_gap = False
            return tuple(result)

    def take_activity(self):
        with self._lock:
            events = tuple(self._events)
            self._events.clear()
            return events

    def _collect_ingress(self, ingress):
        self._counts.update(
            callbacks=ingress.callbacks, callback_drops=ingress.drops,
            dropped_native_samples=ingress.dropped_samples, native_status_flags=ingress.native_flags,
            discarded_native_blocks=ingress.discarded_blocks, discarded_native_samples=ingress.discarded_samples,
        )
        self._peak_ingress_ms = max(self._peak_ingress_ms, ingress.max_pending * 1000 / ingress.native.sample_rate)
        self._ring_bytes = max(self._ring_bytes, ingress.buffer.nbytes + ingress.scratch.nbytes)
        self._diagnostic_series["callback_interval"].extend(ingress.callback_intervals_ns)
        self._diagnostic_series["reported_current_minus_adc"].extend(ingress.adc_offsets_ns)
        for size, count in ingress.callback_sizes.items():
            if size in self._callback_sizes or len(self._callback_sizes) < 32:
                self._callback_sizes[size] += count
            else:
                self._native_clock["other_block_sizes"] += count
        self._native_clock.update(ingress.clock_counts)

    def metadata(self):
        with self._lock:
            requested, native = self._requested_native, self._native
            def format_dict(value):
                return ({"sample_rate": value.sample_rate, "channels": value.channels, "dtype": value.dtype}
                        if value is not None else None)
            stream_clock = {"samples": len(self._stream_clock), "delta_vs_host_ms": None}
            if self._stream_clock.keys() >= {"start", "end"}:
                start, end = self._stream_clock["start"], self._stream_clock["end"]
                stream_clock["delta_vs_host_ms"] = (end[1] - start[1]) * 1000 - (end[0] - start[0]) / 1_000_000
                stream_clock["max_probe_span_ms"] = max(start[2], end[2]) / 1_000_000
            return {
                "schema_version": 1, "state": self._state, "error": self._error,
                "host_api": self._device.host_api if self._device is not None else None,
                "requested_format": format_dict(requested), "negotiated_format": format_dict(native),
                "canonical_format": {"sample_rate": SAMPLE_RATE, "channels": 1, "encoding": "PCM_S16LE",
                                     "frame_ms": FRAME_MS, "samples": FRAME_SAMPLES, "bytes": FRAME_BYTES},
                "vad": {"engine": "webrtc", "mode": self.config.vad_mode, "gain_db": self.config.gain_db,
                        "noise_floor_dbfs": self.config.noise_floor_dbfs},
                "stream_latency_ms": None if self._latency_seconds is None else self._latency_seconds * 1000,
                "buffers": {"ingress_limit_ms": self.config.ingress_ms, "ingress_peak_ms": self._peak_ingress_ms,
                            "output_limit_ms": self.config.output_frames * FRAME_MS,
                            "native_ring_and_scratch_bytes": self._ring_bytes,
                            "output_pcm_limit_bytes": self.config.output_frames * FRAME_BYTES},
                "counts": dict(self._counts),
                "levels": {"max_rms_dbfs": self._rms, "max_peak_dbfs": self._peak},
                "frame_delivery": {key: _latency_summary(values) for key, values in self._timings.items()},
                "last_callback_to_publish": _latency_summary(self._queue_age),
                "timing_diagnostics": {
                    "physical_capture_latency_verified": False,
                    "adc_uncertainty": "PortAudio-reported clock only; ADC accuracy is not independently verified",
                    "callback_estimate_uncertainty": "First block arrival minus duration anchors the segment; driver buffering and clock drift are unknown",
                    "direct_latency_boundary": "Host monotonic receipt of the latest contributing block to publication",
                    "samples_per_series_limit": 4096,
                    "clock_validity_counts": dict(self._native_clock),
                    "callback_block_sizes": dict(self._callback_sizes),
                    "stream_clock": stream_clock,
                    **{key: _latency_summary(values) for key, values in self._diagnostic_series.items()},
                },
                "shutdown": {"worker_alive": self._thread is not None and self._thread.is_alive(),
                             "release_completed": self._release_completed, "error": self._cleanup_error},
            }
