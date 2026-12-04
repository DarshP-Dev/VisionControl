# Phase 5.1 quiet-room microphone trials

Three 30-second trials on December 3, 2026 used the local Atlas audio diagnostics build and the UGREEN microphone through Windows WASAPI. The stream negotiated 48 kHz mono float32 and produced 16 kHz mono PCM S16LE in 20 ms frames. WebRTC VAD ran in mode 2 at 0 dB gain with a −60 dBFS RMS floor. The trials followed two earlier sets that the owner reported contained background noise.

| Trial | Active time | Canonical frames | Frames marked as speech | Estimated delivery p95 | Callback-to-publish p95 | CPU (% of one core) |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 30.01 s | 1,499 | 0 (0.00%) | 26.32 ms | 5.53 ms | 7.76% |
| 2 | 30.00 s | 1,487 | 23 (1.55%) | 185.61 ms | 6.20 ms | 8.12% |
| 3 | 30.01 s | 1,498 | 23 (1.54%) | 35.04 ms | 5.54 ms | 9.27% |

All three streams released cleanly. The reports recorded zero callback drops and zero output queue overflows. Trial 2 separately discarded three stale native input blocks and recorded three discontinuities. The trials saved numerical metadata only.

The VAD marked **46 of 4,484 frames (1.03%)** as speech. The earlier sets with reported background noise ranged from 71–74% and 51–58% per trial. These are activity counts for the tested conditions. Speech accuracy and performance in background noise require separate trials.

The 80 ms delivery target remains open. Trial 2 exceeded it using the callback-based estimate. The device supplied no usable ADC timestamps in these trials, so estimated delivery and the directly observed callback-to-publish interval are reported separately.
