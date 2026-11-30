# VisionControl performance baseline for Atlas

Measured 2026-11-30 on Intel Core Ultra 7 155U / Intel Graphics, Windows 11 26H2, Python 3.13.7, OpenCV 5.0.0.93 and MediaPipe 1.1.1. See the [host snapshot](ATLAS_HARDWARE_ASSESSMENT.md) for memory and display details. Production benchmark commands were run in sequence. There was no authorized physical motor or live desktop input during this work.

## Current camera and desktop metrics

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

The requested live profile used 1920 × 1080 at 60 FPS, sync, system timer policy, headless, 5 s warm-up and 30 s measurement. Actual capture dimensions, frame pacing and device state are unknown. Device enumeration only proves the integrated devices were listed by Windows.

## Current measured synthetic baselines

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

Connect the intended camera, close other consumers, confirm Windows desktop camera access, and run from the repo root in the interactive owner's PowerShell. Use consistent lighting, pose, scene, AC power mode and background load. Start with camera index 0/MSMF. If it fails, change one variable at a time to choose the connected RGB device and working backend. Record which device delivered the reported resolution. Open only one camera client at a time. Physical servo power stays disconnected for these commands.

```powershell
$phase50Python = '.\.venv\Scripts\python.exe'
$phase50Out = 'hand_tracking/benchmarks/owner_atlas_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
New-Item -ItemType Directory -Path $phase50Out | Out-Null
$phase50Camera = 0
$phase50Backend = 'msmf'
$phase50Common = @('--camera-index',"$phase50Camera",'--backend',$phase50Backend,'--width','1920','--height','1080','--fps','60','--capture-pipeline','sync','--windows-timer-policy','system','--warmup','5','--duration','30')
foreach ($rep in 1..3) {
    & $phase50Python -B -m camera.benchmark_delivery @phase50Common --report "$phase50Out/camera-$rep.json"
    & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --report "$phase50Out/hands-$rep.json"
}
# Use the existing hash-verified model setup if the model is missing.
& $phase50Python -B -m face_tracking.download_model
if ($LASTEXITCODE -eq 0) {
    foreach ($rep in 1..3) {
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --face-only --face-tracking --face-inference-resolution 640x360 --report "$phase50Out/face-$rep.json"
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --face-tracking --face-inference-resolution 640x360 --report "$phase50Out/combined-$rep.json"
        & $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --headless --benchmark --motor-simulate --face-inference-resolution 640x360 --report "$phase50Out/motor-sim-$rep.json"
    }
}
& $phase50Python -B -m hand_tracking.hand_tracker @phase50Common --benchmark --gestures --pinch --gesture-states --swipes --controls --control-mode simulate --control-gesture-profile palm-cursor --control-mapping absolute --control-mouse --report "$phase50Out/gesture-sim.json"
& $phase50Python -B -m motor_control.benchmark --frames 500 --warmup 100 --repeats 3 --render-frames 500 --report "$phase50Out/motor-synthetic.json"
& $phase50Python -B -m hand_tracking.benchmark_synthetic --frames 500 --warmup 100 --repeats 3 --max-hands 2 --palm --report "$phase50Out/gesture-synthetic.json"
```

1. Keep two hands visible during the hand workload and one face present in the face workload. In combined runs show both. Repeat idle recognition separately with no hands or faces, using a fresh output directory. Check `status=completed`, auto-termination, resource cleanup and actual observed hand/face bins. Report incomplete runs separately. Keep the production hand/face models at defaults except where the command states the face bounds.
2. Report `capture_only_consumer_fps` for camera and `average_application_fps` for pipelines. A completed application frame runs one hand inference unless face-only and one face update when tracking is enabled. Divide matching observed workload counts by appropriately matched measurement durations, and label workload changes. Use `timings.consumer_delivery_interval` for camera and `timings.frame_interval` for pipelines for P95/P99. For representative low-equivalent FPS use 1000 / P95 interval in ms, label this pacing transform and keep it separate from the run average. Also report minimum or P5 of full fixed-duration bins if retained.
3. For gesture simulation, manually press A in the preview if it is not already armed, perform 20 eligible gestures, then disarm with D. Use `pacing.timings.host_frame_age_at_dispatch` and explicit virtual action counts for a host-only surrogate. For physical gesture onset-to-visible-feedback, use a consenting controlled scene and an existing high-frame-rate device only if available. Capture the physical gesture and feedback in the same timing reference, count ≥20 trials, and report frame-period uncertainty and median/p95. Otherwise leave physical gesture latency unmeasured.
4. Take CPU from `resources.process_cpu_percent_of_one_core` and RSS from `memory.working_set_bytes_at_exit` with peak where available. Capture true idle (no tracker running) and active 30 s windows with Task Manager or Performance Monitor if available. Use GPU Engine utilization and dedicated/shared adapter memory in the same windows, and record whether readings are per process or whole system.
5. For launch-to-usable preview, run the same preview benchmark without `--headless` and without `--controls`, three fresh processes, and use a stopwatch from launching the command to the first usable preview frame with a responsive `H` overlay toggle. Report observer timing uncertainty. For a reproducible headless proxy use `--warmup 0`, capture launch-to-“Warm-up complete” and report separately from usability. Run focus/minimize acceptance using the [existing Phase 4.5 schedule](../../PHASE_4_5.md#exact-owner-run-powershell-acceptance).
