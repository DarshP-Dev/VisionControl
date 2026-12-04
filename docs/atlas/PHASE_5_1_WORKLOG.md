# Phase 5.1 audio worklog

Phase 5.1 added independent microphone capture, bounded native audio ingestion, stateful conversion to PCM and local voice activity detection on the existing Atlas branch. The isolated audio environment uses a binary-only, SHA-256 pinned Windows x64/CPython 3.13 lock. The main VisionControl environment and Phase 4 implementation remained in use without changes to their runtime files. [Audio design, installation and diagnostics](ATLAS_AUDIO_INFRASTRUCTURE.md).

The owner clarified the laptop's normal-use estimate as 4–5 GB **available**. The original measurements remain in the hardware assessment. Use measured available RAM for future model decisions and preserve roughly 2 GiB of system headroom where practical. [Hardware assessment](ATLAS_HARDWARE_ASSESSMENT.md#memory-observations).

## Verification and decisions

- The additional Phase 5.0 audio-off baseline completed before the audio implementation measurements. The headless UGREEN run detected both hands in all 1,294 frames at 43.13 FPS with 26.64 / 30.56 ms p95 / p99 frame intervals. This remains a historical reference. [Vision baseline](ATLAS_PERFORMANCE_BASELINE.md#steady-two-hand-follow-up).
- Verified the six published wheel hashes, installed offline in an isolated environment, imported all four audio/runtime libraries on Python 3.13.7 x64 and ran `pip check`. SoXR distribution provenance was present. The pinned WebRTC artifact had no PyPI publisher attestation. [Dependency details](ATLAS_AUDIO_INFRASTRUCTURE.md#installation-and-dependency-decisions).
- Initial direct and sandboxed UGREEN WASAPI runs failed before callbacks. Direct Windows checks showed callbacks from the UGREEN and Intel devices. Adding COM initialization to the audio-owner thread preceded successful WASAPI capture. Later enumeration and probes confirmed explicit named, index and host-default selection. PortAudio exposed no stable Windows endpoint ID through the public interface in use.
- Completed 13 UGREEN sessions of approximately 30 seconds each. The operator confirmed background noise during earlier runs. The latest quiet-room set observed 46 speech-marked frames out of 4,484. The timing estimates still have long tails. One latest trial discarded three stale native blocks. Every latest session closed cleanly. [Published quiet-room results](PHASE_5_1_QUIET_ROOM_RESULTS.md).

## Automated verification

Ran `python -B -m unittest discover -s atlas/audio/tests -t . -q` in the audio environment. All **38** tests passed with zero skips or failures. Tests include injected devices and driver behavior, 16/44.1/48 kHz conversion, chunk equivalence, amplitude/VAD fixtures, buffering and expiry, mute/stop, failures/recovery, report privacy and worker cleanup.

Reran all existing hardware-independent suites in the VisionControl environment using `python -B -m unittest discover`. Each suite exited 0.

| Suite | Discovery arguments | Passed |
|---|---|---:|
| Camera | `-s camera -q` | 75 |
| Gestures | `-s gestures/tests -t . -q` | 165 |
| Hand tracking | `-s hand_tracking -t . -q` | 259 |
| Controls | `-s controls/tests -t . -q` | 267 |
| Face tracking | `-s face_tracking/tests -t . -q` | 256 |
| Motor control | `-s motor_control/tests -t . -q` | 77 |
| CAD engineering, current and two archives | `-s <CAD directory> -p test_engineering.py -q` | 21 |
| **Total** | Nine suites | **1,120** |

Quiet-room results were published separately in commit `dc3f003` on `codex/phase-5-atlas`. The owner subsequently confirmed fresh quiet-room trials were unavailable for the finalization session.

## Finalization · 2026-12-04

- Added bounded diagnostics for native callback intervals and sizes, PortAudio timestamp validity, relative stream-clock advancement, callback-to-worker age, stale-block age when rejected by the age limit, frame conversion, resampler backlog, partial frame assembly and fallback clock offset. Preserved the 200 ms limits and drop and discontinuity handling.
- The three instrumented 30 s ambient runs reproduced the timing discrepancy. Trial 2 reached 126.76 ms estimated p95 while direct callback-to-publish p95 stayed at 5.50 ms. The recorded tail included a roughly 128 ms callback gap and a similarly long worker queuing delay. The fallback clock remained roughly 103 ms behind block arrival estimates at p95. This explains the difference between the measured intervals. The historical 185.61 ms trial contains too little timing evidence to attribute its gap and stale blocks to an individual driver or host process. [Finalization metrics](ATLAS_PERFORMANCE_BASELINE.md#phase-51-standalone-audio-timing).
- The installed SoundDevice runtime identified PortAudio as `V19.7.0-devel, revision unknown`. Its observed future ADC field is consistent with the upstream v19.7.0 WASAPI implementation setting `inputBufferAdcTime` to the reported current time plus current buffer padding in seconds. Atlas rejects a future ADC time, including the 8 ms observed here. The source corresponds to an upstream release and the loaded runtime does not identify an exact revision. [PortAudio timestamp definition](https://portaudio.com/docs/v19-doxydocs-dev/structPaStreamCallbackTimeInfo.html) · [WASAPI callback implementation](https://github.com/PortAudio/portaudio/blob/v19.7.0/src/hostapi/wasapi/pa_win_wasapi.c#L4554-L4573).
- Added explicit speech and noise cues and report windows, plus metadata for mute, resume, quit and state changes. Numeric reports remain in the locally ignored benchmark directory. Default VAD mode 2, 0 dB gain and the −60 dBFS RMS floor are the baseline.
- The first cued speech attempt ended at 15.95 s and released the microphone. It saved 779 frames with 720 marked as speech. Only the initial no-intent, conversational and first pause windows finished. The first short phrase window was incomplete, and the owner deferred the trial. These measurements carry cue labels with no confirmed speech ground truth and leave controlled speech, endpointing and false-activity acceptance open.
- Finalization automated rerun passed **41 Atlas audio tests** and the same **1,120 existing tests** across the nine suites above, with zero failures, skips or blocked automated cases. `pip check` reported no broken requirements. The new tests cover future timestamps, signed fallback clock offset and assignment of frames and events to cue intervals. [Live acceptance gates](PHASE_5_1_COMPLETION_AUDIT.md).
