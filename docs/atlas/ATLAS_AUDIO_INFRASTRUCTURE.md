# Atlas audio infrastructure

Phase 5.1 provides independently runnable Windows microphone capture, canonical frames, voice activity and metadata-only diagnostics. The existing vision tracker runs in its own process.

## Installation and dependency decisions

From the repository root, create a separate environment with Windows x64 CPython 3.13. The commands below use the repository’s existing interpreter to create it.

```powershell
.\.venv\Scripts\python.exe -m venv .venv-atlas-audio
.\.venv-atlas-audio\Scripts\python.exe -m pip --isolated install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r requirements-atlas-audio.txt
.\.venv-atlas-audio\Scripts\python.exe -m pip check
.\.venv-atlas-audio\Scripts\python.exe -B -m unittest discover -s atlas/audio/tests -t . -q
```

The Windows x64, CPython 3.13 lock retains the existing NumPy 2.5.4, SoundDevice 0.5.6, cffi 2.1.1 and pycparser 3.11 pins. SoXR 1.0.0 uses the published `cp312-abi3-win_amd64` wheel. WebRTC VAD uses `webrtcvad-wheels` 2.0.14 with `cp313-cp313-win_amd64`. All six wheel digests matched PyPI release metadata, and binary-only offline installation, import and dependency checks succeeded on Python 3.13.7 x64. For a preverified wheelhouse, replace the index argument with `--no-index --find-links <wheelhouse>`.

SoXR's PyPI provenance identifies its upstream GitHub build workflow. The pinned WebRTC wheel matches PyPI’s published SHA-256 and has an included license notice. PyPI did not return a publisher attestation for that artifact. SoXR and libsoxr are LGPL-2.1-or-later and the wheel includes libsoxr and PFFFT notices. The WebRTC Python wrapper uses MIT terms with bundled upstream C notices. Keep applicable notices and review redistribution obligations before packaging binaries. [SoXR release and notices](https://pypi.org/project/soxr/1.0.0/) · [WebRTC wheel](https://pypi.org/project/webrtcvad-wheels/2.0.14/) · [SoundDevice streams](https://python-sounddevice.readthedocs.io/en/0.5.6/api/streams.html).

## Pipeline and safety

`sounddevice.InputStream` opens an explicitly selected endpoint at an accepted native rate and channel count. The worker initializes Windows COM before opening and rechecks the stream's rate, channel count and dtype before starting it. The endpoint can be named with its host API and optional channel capacity or chosen by current session index. Explicit host-default selection is available. The default is resolved once per explicit activation.

The callback copies float32 blocks into a preallocated bounded sample ring. The callback never waits for the worker, runs DSP, writes files or updates the console. A lock collision, invalid block, input flag or overflow is a discontinuity. Backlog is dropped, the DSP resets and the next published frame carries a gap marker. The worker uses separate scratch space and rejects stale native input. A slow reader can lose aged or excess output frames, observable in the counters and next frame's gap marker.

The worker uses mono input where available, can downmix or select a channel, and maintains one SoXR low-latency filtered stream across arbitrary block sizes. The 16 kHz path bypasses resampling. The filtered low-quality mode was selected for shorter output batches and tested for passband amplitude, alias rejection and impulse alignment. The worker emits immutable **320-sample, 640-byte PCM S16LE frames every 20 ms of canonical audio**. Each frame carries its stream, epoch, sequence, sample position, timestamp source and gap marker. The worker discards partial PCM and pending resampler output on a gap, mute or stop. Capture timestamps use PortAudio ADC/current-time offsets when plausible and a separately labeled callback estimate otherwise.

Gain applies before saturated PCM conversion. WebRTC VAD runs on complete canonical frames. A configurable post-gain RMS floor gates voice votes while still feeding each frame to WebRTC. Default sensitivity uses mode 2, three positive votes in five frames to start and 15 consecutive negatives to end. This rejects quiet background noise and smooths brief changes. Noise that resembles speech can still trigger activity. The current stage uses no separate speech denoiser or persistent preroll. VAD output is activity state and transition evidence without a calibrated score.

Mute and stop invalidate the active epoch before aborting the native stream. The owner thread closes its own stream. A bounded join can report native cleanup as unverified while retaining the fence and refusing a new stream in the same service. Caller-held packets can be checked against the current epoch. Detection and probing open no microphone. Capture requires a new explicit request at every CLI launch.

On disconnect or callback stall, Atlas invalidates frames and reports an error. The public SoundDevice device list used here does not expose stable OS endpoint IDs. The Windows adapter therefore requires explicit retry or reselection after failure. Retry resolves the same unique host/name/channel fingerprint, even for a stream originally selected as the default. If Windows has cached its input list, restart the diagnostics and select the input again. The backend interface supports bounded automatic retries for a provider that supplies a verified stable ID. Tests use an injected provider to verify that route and prevent fallback to another identity.

## Configuration

Pass `--config <path>` to set supported keys in one `[audio]` table. Keys and combinations are validated before opening a device. Here is an example of a persistent selection.

```toml
[audio]
host_api = "WASAPI"
device_selector = "Microphone (UGREEN Camera Audio)"
device_channels = 2
preferred_rate = "device-default"
channel_policy = "mono-or-mean"
gain_db = 0.0
noise_floor_dbfs = -60.0
ingress_ms = 200
output_frames = 10
vad_mode = 2
vad_start_votes = 3
vad_start_window = 5
vad_end_frames = 15
startup_seconds = 5.0
stall_seconds = 1.0
retry_max = 3
retry_backoff_ms = [500, 1000, 2000]
```

Use `channel_policy = "select"` with zero-based `channel_index` for explicit channel selection. Gain supports −24 to +24 dB and the noise floor −100 to −20 dBFS. An integer `preferred_rate` requests that exact rate. A configured `device_selector = "system-default"` explicitly authorizes the selected host API’s current default for an explicit capture command. The default configuration has no selected microphone. Buffers can be reduced to suit a profile, with hard limits of 200 ms native ingress and ten canonical frames. Keep the native window large enough for the selected driver's callback block.

## Windows diagnostics

Use an interactive PowerShell window in the repository root. Capture writes no audio file. An explicit fresh report path saves only numeric and format/status diagnostics. Skip `--report` to use console output only.

```powershell
$atlasAudio = '.\.venv-atlas-audio\Scripts\python.exe'
$atlasMic = 'Microphone (UGREEN Camera Audio)'
$atlasOut = 'hand_tracking/benchmarks/owner_audio_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
New-Item -ItemType Directory -Path $atlasOut | Out-Null
& $atlasAudio -B -m atlas.audio --list-devices
& $atlasAudio -B -m atlas.audio --probe-input --host-api WASAPI --device-name $atlasMic
# Explicit selection of the current device index or host default is also supported.
& $atlasAudio -B -m atlas.audio --probe-input --host-api WASAPI --system-default
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 30 --report "$atlasOut/manual.json"
```

Wait for **MICROPHONE ACTIVE**. Press **M** to mute, speak briefly while muted, then press **M** or **R** to resume the same endpoint. Speak again after **MICROPHONE ACTIVE** and press **Q** to stop. Use a 45 s duration for this sequence. A pass records active → muted → active, zero frames drained while muted, the expected epoch resets and a clean stream release. The retention fence is also verified in automated tests with queued and caller-held frames.

Keep the UGREEN microphone connected at normal working distance. Start the speech trial when ready and follow the printed script for about 57 s. It includes no intentional speech, conversational speech, two short phrases, soft speech, sustained speech and speech from the normal seat. The initial interval qualifies as quiet-room evidence only when room conditions are confirmed. Start the noise trial separately with a keyboard and, if available, a fan. Follow the cues for about 54 s, including fan or typing alone, the same noise with speech, and ordinary room sound. Type only the suggested keys. The speech/noise trials compare VAD activity within the completed windows and through pauses. Note which prompts were performed and whether room noise persisted. A cue is an intended label, with VAD events measured relative to the cue and no independent speech-onset label.

```powershell
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --acceptance speech --report "$atlasOut/speech.json"
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --acceptance noise --report "$atlasOut/noise.json"
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 45 --report "$atlasOut/lifecycle.json"
foreach ($trial in 1..3) {
    & $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 30 --report "$atlasOut/quiet-$trial.json"
}
```

Run the three 30 s quiet trials only when the room is quiet for all three. Compare the native and canonical format, timing, activity, drops, buffer levels and clean release against the acceptance gates. Use a fresh report path each time.

Run device-loss testing separately from the camera benchmark. After **MICROPHONE ACTIVE**, unplug the UGREEN, wait for **MICROPHONE INACTIVE**, reconnect to the same port, wait about five seconds and press **R**. After resuming, speak briefly and stop with **Q**. Allow up to 65 s. A pass shows fail-closed stream loss, no endpoint swap, explicit recovery and clean release. If enumeration is stale, close the CLI, rerun `--list-devices` and explicitly select the UGREEN in a fresh session. In another 12 s session, use the current exact Intel WASAPI friendly name or index from the device list. The Intel check requires actual canonical frames and clean release.

```powershell
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 65 --report "$atlasOut/reconnect.json"
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 10 --report "$atlasOut/ugreen-restart.json"
& $atlasAudio -B -m atlas.audio --list-devices
$atlasIntel = Read-Host 'Exact Intel WASAPI friendly name from the current device list'
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasIntel --duration 12 --report "$atlasOut/intel.json"
```

### Vision coexistence

Use the verified UGREEN RGB camera index and profile. Keep two hands clearly visible, camera settings, orientation, lighting, power plan and background load fixed. Run three fresh pairs alternating the order. Start audio in a second console only for the audio-on trial. Set `$atlasOut` to the same existing report directory in both consoles. Wait for **MICROPHONE ACTIVE** and launch the same vision command promptly so the measurement fits within the audio window. Verify overlap and both reports’ shutdown status. Use fresh report names for all runs.

```powershell
# Audio console, for the audio-on half of each pair.
& $atlasAudio -B -m atlas.audio --capture --host-api WASAPI --device-name $atlasMic --duration 55 --report "$atlasOut/coexist-audio-1.json"
# Vision console, audio off then audio on, or in the opposite order for a matched pair.
.\.venv\Scripts\python.exe -B -m hand_tracking.hand_tracker --camera-index 0 --backend msmf --width 1920 --height 1080 --fps 60 --capture-pipeline sync --windows-timer-policy system --headless --benchmark --warmup 5 --duration 30 --report "$atlasOut/coexist-vision-1-off.json"
```

## Reading the measurements

CPU is audio process CPU time divided by the first-active-to-stop measurement window, expressed relative to one logical core. For uninterrupted trials this is the active window. Working-set growth is the process high-water minus the pre-audio-import working set. Estimated delivery spans the inferred end of the canonical frame to publication. An ADC-based estimate maps the reported ADC/current-time offset to monotonic callback receipt and rejects implausible timestamps. The fallback anchors the first block's start at callback receipt minus block duration and advances by sample count until a gap resets the segment. A change in callback phase or delayed native delivery can move that estimate relative to host time.

The directly measured `last_callback_to_publish` series starts at receipt of the most recent native block that contributed to the frame. It excludes preceding driver buffers and sample collection. Read it with `timing_diagnostics` for callback gaps, block sizes, clock validity, stream-clock probes, worker queue age and framing time. Resampler backlog and partial frame tail are quantities of audio expressed in milliseconds. They can overlap and should not be summed as elapsed wall time. The reported input stream latency is a driver/host estimate. The JSON contains bounded numeric timing summaries, level and voice counts, connection and cleanup state. It excludes PCM, recording paths, endpoint IDs and native exception text.

Compare measured values to the [Phase 5.1 budgets](ATLAS_PHASE_5_1_BRIEF.md#acceptance-and-stopping-point). For the vision target compare matched audio-off/on FPS and frame timing with the actual hand-count bins. Preserve the [Phase 5.0 measurements](ATLAS_PERFORMANCE_BASELINE.md) as historical references.
