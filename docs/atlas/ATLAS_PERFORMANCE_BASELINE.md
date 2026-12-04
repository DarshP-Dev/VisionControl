# VisionControl performance baseline for Atlas

Measured 2026-11-30 on Intel Core Ultra 7 155U / Intel Graphics, Windows 11 26H2, Python 3.13.7, OpenCV 5.0.0.93 and MediaPipe 1.1.1. See the [host snapshot](ATLAS_HARDWARE_ASSESSMENT.md) for memory and display details. Benchmark commands ran in sequence. Desktop and motor output remained simulated.

## Finalization live camera verification

After the owner corrected the connection, Windows PnP listed **UGREEN Camera 4K** using the USB video class driver. Media Foundation enumeration independently mapped UGREEN to **MSMF index 0** and integrated RGB to index 1. OpenCV's MSMF backend opens a position in that enumeration. Keep this index scoped to the current device configuration. Read-only enumeration worked in the sandbox. Its camera-open attempts for indices 0–2 with MSMF and DirectShow still failed. The Windows process outside the sandbox successfully opened the identified UGREEN device. Windows privacy settings were not changed. [Microsoft Media Foundation enumeration](https://learn.microsoft.com/en-us/windows/win32/medfound/audio-video-capture-in-media-foundation) · [OpenCV 5.0 MSMF source](https://github.com/opencv/opencv/blob/5.0.0/modules/videoio/src/cap_msmf.cpp).

The latest-thread smoke test initialized in **7.53 s**, delivered a first frame after **8.03 s**, measured **59.98 FPS** for 240 frames and shut down in **0.31 s** with `release_completed=true`, `worker_alive=false` and no shutdown error. Three synchronous reopens also completed. Requested and driver-reported capture was **1920 × 1080 at 60 FPS**. Actual decoded frame dimensions were **1920 × 1080**. The MJPG request was rejected and the backend FOURCC readback remained ambiguous. Delivery counts host BGR frames, with sensor exposure rate and age outside this metric.

| Camera-only run | Measured seconds | Frames | Mean delivered FPS | Delivery interval p95 / p99 (ms) | CPU (% of one logical core) | Working set (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 30.01 | 1802 | 60.04 | 32.17 / 33.67 | 92.93 | 180.22 |
| 2 | 30.02 | 1801 | 60.00 | 32.29 / 33.89 | 92.19 | 181.45 |
| 3 | 30.01 | 1801 | 60.01 | 31.72 / 33.59 | 86.37 | 179.40 |

Camera-only runs used sync, MSMF and system timer policy, with 5 s warm-up, no preview or inference and one camera reader. The retained raw numeric files are in the ignored `hand_tracking/benchmarks/atlas_phase50_finalization_20261130/` directory.

### Owner-assisted headless tracking

Three sets alternated hand only, face tracking, combined and simulated motor. Every run used MSMF index 0, sync, the system timer policy, actual 1920 × 1080 BGR, requested 60 FPS, 5 s warm-up and 30 s measurement. Hand inference stayed full resolution and face inference used 640 × 360. The owner kept one face near the camera and adjusted palm placement between sets. Lighting, poses and ordinary background applications were not instrumented. An active-session checkpoint reported Balanced power on AC and 4.44 GiB available, compared with 2.70 GiB near the start of finalization.

Counts are frames by observed population. Face counts are detector observations before temporal association. Two observations can represent an ambiguous or duplicate detection and confer no identity claim. CPU is percent of one logical core. Working set is an end-of-run sample. Pacing is p95/p99 completed-frame interval.

| Workload | Run | Seconds | Frames | App FPS | Pacing p95 / p99 (ms) | CPU (%) | Working set (MiB) | Hands 0/1/2 | Faces 0/1/2+ |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Hand only | 1 | 30.02 | 1348 | 44.90 | 28.66 / 31.91 | 163.12 | 340.64 | 1218/130/0 | — |
| Hand only | 2 | 30.00 | 1543 | 51.43 | 28.48 / 36.28 | 175.83 | 339.41 | 1543/0/0 | — |
| Hand only | 3 | 30.01 | 1451 | 48.35 | 27.26 / 32.75 | 155.27 | 340.88 | 814/4/633 | — |
| Face tracking | 1 | 30.00 | 1800 | 60.00 | 31.36 / 33.69 | 113.59 | 281.05 | — | 0/1800/0 |
| Face tracking | 2 | 30.02 | 1800 | 59.97 | 31.36 / 34.14 | 105.15 | 279.27 | — | 0/1800/0 |
| Face tracking | 3 | 30.00 | 1800 | 60.00 | 31.59 / 33.78 | 113.69 | 264.44 | — | 55/1717/28 |
| Hand + face | 1 | 30.01 | 1217 | 40.55 | 35.22 / 40.45 | 162.81 | 355.02 | 1122/94/1 | 0/1217/0 |
| Hand + face | 2 | 30.01 | 1582 | 52.72 | 22.66 / 28.01 | 172.45 | 337.41 | 1582/0/0 | 0/1582/0 |
| Hand + face | 3 | 30.01 | 1071 | 35.68 | 32.07 / 34.09 | 160.71 | 354.83 | 0/99/972 | 5/1064/2 |
| Simulated motor | 1 | 30.01 | 1062 | 35.39 | 39.71 / 50.69 | 156.24 | 355.43 | 924/131/7 | 0/1062/0 |
| Simulated motor | 2 | 30.00 | 1524 | 50.80 | 22.90 / 27.25 | 174.05 | 354.89 | 1524/0/0 | 0/1524/0 |
| Simulated motor | 3 | 30.01 | 1025 | 34.15 | 33.70 / 35.76 | 160.60 | 355.42 | 0/0/1025 | 1/982/42 |

Face tracking completed three characterizations. It saw at least one face in 5,345 of 5,400 frames, with first and second runs reporting one face throughout. In the strongest initial hand-only run, 633 of 1,451 frames contained two hands, with **27.83 / 33.77 ms** p95/p99 within that stratum. In combined run 3, **965 of 1,071** frames contained exactly two hands and one face, at **35.68 app FPS** across the run. In motor run 3, all 1,025 frames contained two hands and 982 also contained exactly one face, at **34.15 app FPS**. Motor reports show virtual driver only and hardware output false in all three runs. Nonzero virtual movement was accepted for 5.66, 9.29 and 22.30 s respectively across each session, including warm-up. The different hand and face populations make the headline FPS values unsuitable for causal performance comparisons across modes.

### Steady two-hand follow-up

The owner held both palms steadily for three additional headless, hand-only runs with the same camera, resolution, inference settings and duration. Runs 2 and 3 sustained two detections on every measured frame. Run 1 had intermittent one-hand detection. Its whole-run FPS includes both populations. The two-hand pacing columns are restricted to frames with exactly two observations.

| Run | Seconds | Frames | App FPS | Pacing p95 / p99 (ms) | CPU (% one core) | Working set (MiB) | Hands 0/1/2 | Two-hand coverage | Two-hand p95 / p99 (ms) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 1 | 30.02 | 1228 | 40.91 | 30.76 / 32.93 | 159.32 | 340.57 | 0/260/968 | 78.8% | 30.35 / 33.05 |
| 2 | 30.03 | 1183 | 39.40 | 29.64 / 31.83 | 154.66 | 341.54 | 0/0/1183 | 100.0% | 29.64 / 31.83 |
| 3 | 30.01 | 1127 | 37.56 | 33.94 / 46.71 | 160.54 | 341.52 | 0/0/1127 | 100.0% | 33.94 / 46.71 |

The two sustained trials provide a usable reference for comparable laptop workloads. Before implementing Phase 5.1, an additional owner-assisted audio-off run on the same headless profile observed exactly two hands on all **1,294** frames. It measured **43.13 FPS** in 30.00 s, with p95/p99 **26.64 / 30.56 ms** and **157.11%** CPU relative to one core. The three sustained observations are useful historical references. The Phase 5.1 coexistence gate still uses fresh pairs with matched conditions and observed hand populations. Repeated high-coverage combined and virtual-motor workloads remain separate.

### Gesture simulation and preview startup

Three fresh visible preview runs used the same UGREEN camera settings, 5 s warm-up and 30 s measurement. The operator used the palm-cursor profile with virtual mouse actions, and the reports recorded simulation mode and a disarmed, released state on exit. Face inference was disabled. Timing from camera read completion to virtual cursor dispatch excludes sensor and physical gesture latency.

| Run | Seconds | Frames | App FPS | Pacing p95 / p99 (ms) | CPU (% one core) | Working set (MiB) | Hands 0/1/2 | Virtual moves | Read-to-move p95 / p99 (ms) | Launch to ready preview (s) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1 | 30.01 | 1023 | 34.08 | 32.86 / 34.35 | 170.55 | 360.77 | 0/793/230 | 224 | 24.45 / 25.57 | 9.20 |
| 2 | 30.04 | 998 | 33.23 | 34.58 / 36.91 | 169.59 | 361.18 | 0/589/409 | 205 | 24.81 / 25.50 | 9.21 |
| 3 | 30.02 | 1015 | 33.81 | 33.76 / 38.59 | 161.14 | 360.64 | 0/421/594 | 206 | 31.00 / 34.38 | 9.36 |

The startup diagnostic timed each fresh launch using the shared Windows performance counter. A pass-through probe marked the first completed HighGUI event pump after the first submitted preview frame. It left render and input behavior unchanged. All three sessions observed the owner's `H` help toggle. The times include camera configuration, model setup and app launch under the visible gesture workload. This is a preview-readiness measure, with monitor presentation time and the owner's reaction time outside it.

### GPU counter sample

Windows GPU Engine and GPU Process Memory counters were available outside the sandbox. A separate ten-sample, 1 Hz observation of the running tracker during the interactive benchmark block reported 3D engine mean **17.28%** and peak **21.84%**, video-processing mean **15.92%** and peak **16.17%**, and zero on the sampled compute engine. Per-instance shared usage peaked at **112.50 MiB**, and sampled dedicated usage was zero. These are per-engine or per-instance counters from one active block. Time-aligned GPU values for each trial and a matched idle GPU baseline were not collected. The configured hand and face model delegates use CPU, while the measured process can also use GPU resources for video.

After camera and tracker shutdown and before regression testing, six one-second working-session samples gave median whole-host CPU **4.10%** and **4.90 GiB** median available RAM, with **4.83 GiB** minimum. These host-level readings provide context for the active process metrics and have a different denominator. Background applications remained under owner control. [Host workload observations](ATLAS_HARDWARE_ASSESSMENT.md#memory-observations).

## Phase 5.1 standalone audio timing

On 2026-12-04, three fresh 30 s UGREEN WASAPI runs sampled the ordinary working room. The owner could not provide a quiet room in this session. Use the earlier quiet reports for historical comparison. [Published quiet-room runs](PHASE_5_1_QUIET_ROOM_RESULTS.md).

All three negotiated 48 kHz, mono, float32 and published 16 kHz mono PCM S16LE in 20 ms frames. Native callbacks had 480 samples (10 ms) in every case. PortAudio reported 22 ms of input latency and no usable ADC time. Every accepted callback reported an ADC time 8 ms in the future. Stream clock advancement differed from the host monotonic clock by roughly 0.002–0.003 ms between the two probes per run. The two clock probes test relative advancement over the session. They do not validate hardware capture timestamps.

| Ambient run | Callbacks | Canonical frames (speech-marked) | Callback interval p95 / p99 / max (ms) | Estimated delivery p95 / p99 (ms) | Latest callback to publish p95 / p99 (ms) | Ingress / output peak (ms) | CPU (% one core) | Incremental peak working set (MiB) |
|---|---:|---:|---|---|---|---|---:|---:|
| 1 | 2,998 | 1,498 (1,229) | 11.88 / 12.61 / 35.47 | 27.24 / 34.86 | 5.64 / 7.61 | 20 / 40 | 8.96 | 23.47 |
| 2 | 2,988 | 1,493 (1,331) | 11.98 / 12.87 / 127.89 | 126.76 / 129.13 | 5.50 / 9.36 | 40 / 80 | 8.96 | 23.43 |
| 3 | 2,998 | 1,498 (1,326) | 11.99 / 12.63 / 27.68 | 34.20 / 36.12 | 5.61 / 7.68 | 30 / 40 | 9.11 | 23.08 |

All three released the microphone and owner thread. They reported zero callback drops, stale native blocks, stale or overflowed output frames, status flags or discontinuities. The VAD counts describe unknown ambient activity. They provide neither speech accuracy nor the quiet-room behavior.

The latest callback-to-worker p95 was 4.78–4.86 ms and frame conversion p95 was 0.79–0.80 ms. Resampler backlog and the incomplete canonical frame tail were 20.0 ms and 17.5 ms of audio at p95 in all three runs. The ambient outlier had a 127.89 ms maximum callback interval, a 127.75 ms maximum callback-to-worker age, and a 128.48 ms maximum callback-to-publish interval. Its callback-estimated block timestamp ran 103.16 ms ahead of the anchored sample timeline at p95, compared with 10.61 and 11.39 ms in the other runs. The estimates capture an input scheduling or delivery gap carried forward by that segment's sample clock. The host-side observations leave the contributions from WASAPI, driver buffering, Python thread scheduling and other Windows processes unresolved. [Timing definitions](ATLAS_AUDIO_INFRASTRUCTURE.md#reading-the-measurements).

## Original camera and desktop metrics

| Metric | Result | Evidence and interpretation |
|---|---|---|
| Current camera delivery and vision FPS, low-percentile FPS | **NOT MEASURED** | Independent delivery tried both indices 0/1 via MSMF and DirectShow. All four attempts exited with error before warm-up, zero frames and null FPS. Do not interpret these as 0 FPS from a successfully opened camera. |
| Live hand-tracking FPS | **NOT MEASURED** | Headless production hand tracker initialized the verified CPU model but failed to open index 0/MSMF. No measured frames. |
| Live face-tracking FPS and combined motor/face | **NOT MEASURED** | Camera access failed and the BlazeFace artifact was absent. The existing public setup command failed DNS. |
| End-to-end gesture latency | **NOT MEASURED** | Camera/control path was unavailable. Existing host-age and virtual dispatch timings begin after camera delivery and exclude physical gesture onset/sensor latency. |
| Idle and active production app CPU/RAM | **NOT MEASURED** | No healthy camera application run. Synthetic process readings below have different workloads and scope. |
| Production GPU utilization and dedicated/shared VRAM utilization | **NOT MEASURED** | No camera workload, accessible GPU Engine counter set not found. DXGI adapter capacity and process budget are recorded separately in the hardware assessment. |
| Process launch to usable app startup | **NOT MEASURED** | Existing execution ended before the first frame. Camera initialization and historical model setup timings are component stages. |
| Test suite | **1,120 passed, 0 failed, 0 skipped** | Nine `unittest` discoveries. Manual webcam, live controls, physical hardware and FreeCAD GUI/geometry revalidation were outside those test counts. [Test log](PHASE_5_0_WORKLOG.md#executed-verification). |

This table records the original audit before the owner corrected the camera connection and the pinned face model was restored. The requested live profile used 1920 × 1080 at 60 FPS, sync, system timer policy, headless, 5 s warm-up and 30 s measurement. At that time the actual capture dimensions, pacing and device state were unknown.

## Original measured synthetic baselines

The existing motor benchmark ran three repeats per workload, 100 warmup and 500 measured frames per repeat, with independent 500-frame render probes and an 8-second synthetic closed-loop scene at 60 simulated Hz. The host-workload cases total 7.68 s measured wall time. Each row lists three per-run means and the median of three run-level p95 values. Host workloads use deterministic observations and no native capture, neural inference, preview event pump or physical output.

| Simulated workload | Host total mean per repeat (ms) | Median run p95 (ms) |
|---|---:|---:|
| One face, no hands, motor disabled | 0.1008 / 0.0990 / 0.1491 | 0.1784 |
| One face, no hands, motor enabled | 0.1420 / 0.1377 / 0.2412 | 0.2310 |
| One face and two hands, motor disabled | 0.5982 / 1.3506 / 1.1316 | 1.9077 |
| One face and two hands, motor enabled | 0.6061 / 1.2777 / 1.4076 | 2.4350 |
| One face and two hands, digital reframe, motor disabled | 0.6407 / 1.2242 / 1.4857 | 2.1579 |
| One face and two hands, digital reframe, motor enabled | 0.6926 / 1.3034 / 1.2164 | 2.2086 |

For two hands with simulated motors and no reframe, CPU was 92.7%, 97.7%, 99.8% of one logical core in the tight loop. Each working-set snapshot was 48.3 MiB. Windows process CPU sampling is coarse over short runs. The simulated closed loop ended with normalized error approximately (+0.0702, −0.0701) and zero limit hits from an initial (+0.5628, −0.4060). Field of view and dynamics are synthetic assumptions.

The existing hand synthetic benchmark ran 54 cases across six workloads and three observed hand counts, three repeats of 500 measured iterations and 100 warmup. Total measured case wall time was 16.72 s. For two hands, static gesture processing median run mean was **1.0024 ms**, median run p95 **1.7923 ms**. The simulated palm-cursor path had median run mean **1.5729 ms** and median run p95 **2.5926 ms**. These timings are host-side fixture processing, and virtual input counts include warmup. Load/scheduling, allocator state and synthetic observation mixes explain why repeat distributions are reported rather than attributed to a single stage.

### CPU inference on a blank image

An isolated inline diagnostic used the production `create_landmarker(MODEL_PATH, 2)`, CPU VIDEO mode, `InferenceInput` full-size BGR→RGB, `mp.Image` and the existing `FrameTimestamp`. It ran three fresh processes on a 1920 × 1080 all-zero BGR array. Each process measured imports + model setup, waited idle 5 s with its model loaded, separately timed the first inference, warmed 1 s, then processed frames as fast as possible for 5 s. FPS is completed detection invocations per measured wall second. The interval is the timed conversion + image + detection operation. No hands were detected across 829 measured frames. No webcam, display or control ran.

| Run | Model-stage ready (s) | Model setup + first inference, excluding intentional idle (s) | Frames/s | Inference interval p95 (ms) | Idle → active CPU, one core | Idle → active working set |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 2.00 | 2.05 | 52.87 | 25.48 | 0.0% → 134.0% | 137.46 → 159.13 MiB |
| 2 | 1.51 | 1.56 | 56.30 | 23.92 | 0.0% → 135.4% | 136.85 → 158.70 MiB |
| 3 | 1.44 | 1.47 | 56.28 | 23.62 | 0.0% → 145.6% | 136.84 → 158.49 MiB |

The ignored directory `hand_tracking/benchmarks/atlas_phase50_20261130/` contains `camera-{0,1}-{msmf,dshow}.json`, `hand-only.json`, `motor.json`, `gesture.json` and `model-blank-{1,2,3}.json`. The raw SHA-256 for `motor.json` is `7eeb64b6dcf394a94bb824855e62b82355bca4a9f2aa3fa1c53ffc30d187a669`, and for `gesture.json` is `dfc69f531c6367395aa50a5622502fc95bf5dec7ec15b51235c134d3417c958c`.

## Historical references

The Phase 4.1 report used UGREEN, 1920 × 1080, latest-thread, and 5 s warmup + 20 s headless. It recorded 41.85 app FPS for the hand/gesture run (two hands in all 838 completed frames), 59.84 FPS for 640 × 360 face detection with one face in all 1,197 frames, and 39.22 FPS for the mixed hand-count combined run. Hand/gesture frame interval p95/p99 was 26.50/29.65 ms, CPU 282.87% of one core and working set 265.87 MiB in that run. Face-only here means detection; temporal tracking performance remains a separate measurement. The Phase 3.11 corrected owner run recorded 36.86 focused and 41.00 minimized FPS in steady two-second buckets with full two-hand recognition and simulated/disarmed controls. It produced zero accepted cursor actions. Conditions, device and revisions differ from this phase. [Phase 4.1](../../PHASE_4_1.md#real-hardware-measurements) · [Phase 3.11](../../PHASE_3_11.md#full-two-hand-hardware-acceptance-with-the-correction).

## Reproduce on the owner desktop

Connect the intended camera, close other camera consumers, confirm Windows desktop camera access, and run from the repo root in interactive PowerShell. Use consistent lighting, pose, scene, power mode and background load. Enumerate cameras with `pnputil /enum-devices /connected /class Camera` and record friendly names only. Index 0/MSMF was verified for UGREEN in finalization. After any device reconfiguration, use the probe below with one index/backend at a time. If identity is ambiguous, use the camera-only preview and briefly cover the UGREEN lens to confirm the feed. Record camera device, actual dimensions and backend. Open one camera client at a time. Keep physical servo power disconnected.

```powershell
$phase50Python = '.\.venv\Scripts\python.exe'
$phase50Out = 'hand_tracking/benchmarks/owner_atlas_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
New-Item -ItemType Directory -Path $phase50Out | Out-Null
$phase50Camera = 0
$phase50Backend = 'msmf'
$phase50Common = @('--camera-index',"$phase50Camera",'--backend',$phase50Backend,'--width','1920','--height','1080','--fps','60','--capture-pipeline','sync','--windows-timer-policy','system','--warmup','5','--duration','30')
& $phase50Python -B -m camera.benchmark_delivery --camera-index $phase50Camera --backend $phase50Backend --width 1920 --height 1080 --fps 60 --capture-pipeline latest-thread --warmup 1 --duration 4 --report "$phase50Out/camera-smoke.json"
foreach ($rep in 1..3) {
    & $phase50Python -B -m camera.benchmark_delivery @phase50Common --report "$phase50Out/camera-$rep.json"
}
# Use the existing hash-verified model setup if the model is missing.
& $phase50Python -B -m face_tracking.download_model
$phase50FaceReady = $LASTEXITCODE -eq 0
foreach ($rep in 1..3) {
    & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --report "$phase50Out/hands-$rep.json"
    if ($phase50FaceReady) {
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --face-only --face-tracking --face-inference-resolution 640x360 --report "$phase50Out/face-$rep.json"
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --face-tracking --face-inference-resolution 640x360 --report "$phase50Out/combined-$rep.json"
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --motor-simulate --face-inference-resolution 640x360 --report "$phase50Out/motor-sim-$rep.json"
    }
}
foreach ($rep in 1..3) {
    & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --benchmark --gestures --pinch --gesture-states --swipes --controls --control-mode simulate --control-gesture-profile palm-cursor --control-mapping absolute --control-mouse --report "$phase50Out/gesture-sim-$rep.json"
}
& $phase50Python -B -m motor_control.benchmark --frames 500 --warmup 100 --repeats 3 --render-frames 500 --report "$phase50Out/motor-synthetic.json"
& $phase50Python -B -m hand_tracking.benchmark_synthetic --frames 500 --warmup 100 --repeats 3 --max-hands 2 --palm --report "$phase50Out/gesture-synthetic.json"
```

1. Center one face and keep both open palms forward, separated and visible during the hand, combined and motor workloads. Move gently within the image. For a matched two-hand report, inspect the observed bins and repeat a run dominated by fewer hands. Record two-hand coverage explicitly and use frame timing by observed workload. Report mixed runs with their actual populations. Check `status=completed`, auto-termination, resource cleanup and observed face counts. Repeat idle recognition separately with no hands or faces, using a fresh output directory.
2. Report `capture_only_consumer_fps` for camera and `average_application_fps` for pipelines. A completed application frame runs one hand inference unless face-only and one face update when tracking is enabled. Divide matching observed workload counts by appropriately matched measurement durations, and label workload changes. Use `timings.consumer_delivery_interval` for camera and `timings.frame_interval` for pipelines for P95/P99. For representative low-equivalent FPS use 1000 / P95 interval in ms, label this pacing transform and keep it separate from the run average. Also report minimum or P5 of full fixed-duration bins if retained.
3. For gesture simulation, manually press A in the preview if it is not already armed, perform 20 eligible gestures, then disarm with D. Use `pacing.timings.host_frame_age_at_dispatch` and explicit virtual action counts for a host-only surrogate. For physical gesture onset-to-visible-feedback, use a consenting controlled scene and an existing high-frame-rate device only if available. Capture the physical gesture and feedback in the same timing reference, count ≥20 trials, and report frame-period uncertainty and median/p95. Otherwise leave physical gesture latency unmeasured.
4. Take CPU from `resources.process_cpu_percent_of_one_core` and RSS from `memory.working_set_bytes_at_exit` with peak where available. Capture true idle (no tracker running) and active 30 s windows with Task Manager or Performance Monitor if available. Use GPU Engine utilization and dedicated/shared adapter memory in the same windows, and record whether readings are per process or whole system.
5. For launch-to-usable preview, run the same preview benchmark without `--headless` and without `--controls`, three fresh processes, and use a stopwatch from launch to the first rendered frame that responds to the `H` overlay toggle. Report observer timing uncertainty. For a reproducible headless proxy use a positive `--warmup 0.1`, then record the launch-to-“Warm-up complete” marker and distinguish it from preview usability. Run focus/minimize acceptance using the [existing Phase 4.5 schedule](../../PHASE_4_5.md#exact-owner-run-powershell-acceptance).
