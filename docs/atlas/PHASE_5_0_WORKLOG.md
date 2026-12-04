# Phase 5.0 worklog

## Original architecture and preparation

2026-11-30. The initial checkout was clean on `main` at `d5155befdbac74c2fa30f3f3a2ba062bfaf51e58`. Source, logs, history, model setup, hardware assets and tests were inspected before planning. [Repository audit](PHASE_5_0_REPOSITORY_AUDIT.md).

## Work completed

- Reconciled previous hardware acceptance, engineering simulation and owner reports with current code and CAD commits. Kept Phase 4 physical work and operator ownership open.
- Verified Windows, CPU topology, available memory, Intel graphics and driver, display DPI, camera enumeration, local audio API/device modes, packages and model hash. Recorded access limits. [Hardware assessment](ATLAS_HARDWARE_ASSESSMENT.md).
- Retained existing test and benchmark tooling. Ran motor and gesture fixtures, four camera probes, a production hand-tracker attempt and a repeated blank-image model diagnostic. Stored raw numerical outputs in the existing ignored benchmark area. [Performance baseline](ATLAS_PERFORMANCE_BASELINE.md).
- Documented the architecture and eight diagrams, event/data contracts, routing, security policy and threat model, static UI wireframes and implementation-ready audio brief. [Architecture](ATLAS_ARCHITECTURE.md) · [Security](ATLAS_SECURITY_DESIGN.md) · [Interface](ATLAS_INTERFACE_SPECIFICATION.md) · [5.1 brief](ATLAS_PHASE_5_1_BRIEF.md).
- Assessed published Windows wheels, optional runtime/model candidates, licensing, resource budgets and local-only cost constraints. [Technology matrix](ATLAS_TECHNOLOGY_EVALUATION.md).
- Added a Phase 5 index in the root README. Created twelve Markdown documents under `docs/atlas/`. No runtime, requirements, CAD or prior Phase 4 documentation files were edited. No branch, staging, commit, merge, fetch or push was performed.

## Executed verification

All command paths below are relative to the repository root. `..venv\Scripts\python.exe -B -m unittest discover` was invoked with the following arguments:

| Discovery arguments | Passed | Failed | Skipped |
|---|---:|---:|---:|
| `-s camera -q` | 75 | 0 | 0 |
| `-s gestures/tests -t . -q` | 165 | 0 | 0 |
| `-s hand_tracking -t . -q` | 259 | 0 | 0 |
| `-s controls/tests -t . -q` | 267 | 0 | 0 |
| `-s face_tracking/tests -t . -q` | 256 | 0 | 0 |
| `-s motor_control/tests -t . -q` | 77 | 0 | 0 |
| `-s hardware/freestanding_mount -p test_engineering.py -q` | 7 | 0 | 0 |
| `-s hardware/freestanding_mount/history/pre_freecad -p test_engineering.py -q` | 7 | 0 | 0 |
| `-s hardware/freestanding_mount/history/pre_measured_horn -p test_engineering.py -q` | 7 | 0 | 0 |
| **Total** | **1,120** | **0** | **0** |

Fixture warning examples included synthetic missing FOURCC/FPS readback and temporary hash-verified mock face artifacts. Every discovery exited 0. FreeCAD GUI regeneration, present-day webcam/desktop acceptance, physical power/assembly and live Windows input were not part of these suites.

Other verification commands:

- `python -m pip list`, `python -m pip check`, `python -B -m sounddevice`, `Get-PSDrive -Name C`, `pnputil /enum-devices /connected /class <Display|Camera|Monitor>`, registry fields limited to the OS/driver, direct Win32 CPU/RAM/DPI and DXGI reads, SQLite FTS5 in-memory query, and PortAudio `check_input_settings`. CIM/PnP cmdlets and installed-memory API had access limits. `pnputil` and native APIs supplied alternatives for most fields.
- `python -B -m motor_control.benchmark --frames 500 --warmup 100 --repeats 3 --render-frames 500 --report <fresh-path>` and `python -B -m hand_tracking.benchmark_synthetic --frames 500 --warmup 100 --repeats 3 --max-hands 2 --palm --report <fresh-path>`. Both passed. The inline diagnostic loaded the existing verified hand model and synthetic arrays only.
- `python -B -m camera.benchmark_delivery --camera-index <0|1> --backend <msmf|dshow> --width 1920 --height 1080 --fps 60 --warmup 5 --duration 30 --report <fresh-path>`. All four combinations returned camera-open errors, with no frames.
- `python -B -m hand_tracking.hand_tracker --headless --benchmark --width 1920 --height 1080 --fps 60 --warmup 5 --duration 30 --report <fresh-path>`. Model initialization succeeded and video open failed. `python -B -m face_tracking.download_model --destination <temporary-path>` failed DNS before retrieving the model.
- Git status, worktree, branch and history commands are listed in the repository audit. The read-only GitHub branch listing and commit comparison verified current upstream `main`. [Git snapshot](PHASE_5_0_REPOSITORY_AUDIT.md#git-snapshot).
- Checked documentation links and heading anchors, table widths, code fences, all eight Mermaid blocks by count, the owner PowerShell block with the PowerShell parser, and the documented hand-tracker argument combinations without opening a device. Git whitespace and file-scope checks found no issues.

## Decisions and open work

Architecture is local-first with independent Atlas process and one vision camera owner. The Windows discovery results favor CPU-first development, native-rate capture and stateful resampling. Proposed 5.1 pins need binary/import validation when that phase begins. No current trial proved live mic audio, camera/gesture performance, installed SAPI voices or combined AI/GPU throughput.

Phase 5.0 documentation is ready for review. The owner should run the interactive Windows capture and diagnostic procedures and confirm base/branch choice before full acceptance. Phase 5.1 starts only after authorization. Physical Phase 4 integration proceeds on its existing schedule. [Acceptance gaps](PHASE_5_0_COMPLETION_AUDIT.md).

## Finalization on the Atlas branch

The owner approved the architecture, security direction, interface, technology evaluation and 5.1 audio direction. Finalization began clean on `codex/phase-5-atlas` at review commit `ad895a3` and used the existing worktree. The stable merge base and published review commit were verified with local Git and read-only GitHub comparisons. The finalization changes are documentation only and are for a local commit. [Finalization Git evidence](PHASE_5_0_REPOSITORY_AUDIT.md#finalization-git-state).

- The owner corrected the UGREEN connection and provided Task Manager memory and accelerator readings. PnP and native Media Foundation independently identified the RGB camera. The sandbox could enumerate but could not open it. The camera-only smoke and repeated sync delivery runs worked through the Windows process outside the sandbox.
- The pinned BlazeFace setup initially failed DNS inside the sandbox. The authorized retry succeeded and verified the exact expected SHA-256. The ignored artifact was retained locally. PortAudio probes identified the UGREEN, headset and Intel microphone endpoints and their accepted settings. No microphone audio was recorded.
- Captured independent working-session memory and power observations and a representative GPU counter sample. The owner subsequently clarified the normal-use estimate as 4–5 GB available. The estimate and separate desktop's installed capacity are owner-reported.
- Ran owner-assisted headless benchmarks using the existing hand-tracker CLI and simulated motor path. The intended and actual observed workloads are distinguished in the baseline. Reports are numerical and remain locally ignored. [Measurements and limitations](ATLAS_PERFORMANCE_BASELINE.md).
- Ran three visible gesture simulations and measured startup of the same previews. An initial headless startup proxy was rejected at argument parsing because the tracker requires positive warm-up. The recorded startup timings use the successful preview measurement, with help-toggle confirmation in all three trials.
- The owner stayed for three additional hand-only runs with steady palms. Two sustained two detections for every measured frame. The first follow-up measured 78.8% two-hand coverage. [Follow-up results](ATLAS_PERFORMANCE_BASELINE.md#steady-two-hand-follow-up).
- Expanded the approved milestone detail and added laptop and desktop profile requirements, explicit negative self-approval tests and the related enforcement limitations. Updated the Phase 5.1 brief for session-local device selection. These refinements changed design documents only. No inference runtime or LLM was provisioned, and Phase 5.1 implementation did not begin.

### Finalization validation

Reran `python -B -m unittest discover` for camera, hand tracking, face tracking, controls and motor control using the original discovery arguments above. All **934 tests passed**, with zero failures and skips. `python -B -m pip check` passed. `python -B -m face_tracking.download_model` reverified the installed pinned artifact. The original 1,120-test run remains a separate historical result.

The final text audit checks repository links and anchors, table structure and code fences, the eight architecture diagrams by count, approved milestone numbering, PowerShell syntax, benchmark safety flags and staged scope. Remaining evidence gaps and owner instructions are in the acceptance audit. [Updated disposition](PHASE_5_0_COMPLETION_AUDIT.md#finalization-changes-to-earlier-gaps).
