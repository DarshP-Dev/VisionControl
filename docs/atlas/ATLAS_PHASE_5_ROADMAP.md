# Atlas Phase 5 roadmap

Atlas is VisionControl's Windows-first desktop assistant for voice, text, gestures and visual context. The project direction is local-first hybrid, with high autonomy inside authorized scopes, explicit approval checkpoints and opt-in proactive routines. The budget is **$0 CAD additional hardware and $0 mandatory recurring API cost**. Evaluate both **Atlas** and **Hey Atlas** in 5.4. The original, configurable voice and a concise, articulate, occasionally witty personality take behavioral inspiration from JARVIS.

| Phase | Deliverable | Dependencies and release gate |
|---|---|---|
| 5.0 — Architecture and Preparation | Audit repository and host, measure safe baselines, design architecture, permissions and interfaces, prepare 5.1 | The owner approved the design direction. [Finalization evidence and acceptance gaps](PHASE_5_0_COMPLETION_AUDIT.md). |
| 5.1 — Audio Infrastructure | Microphone enumeration and selection, capture, buffering, resampling, local VAD, background processing and diagnostics | Implemented and regression-tested. UGREEN capture and bounded processing verified. Full acceptance remains open, including fresh quiet-room evidence and physical delivery latency. [Completion audit](PHASE_5_1_COMPLETION_AUDIT.md). |
| 5.2 — Speech Recognition | Offline STT, partial and exact final recognition, dictation, endpointing and benchmarks | Requires 5.1 acceptance and separate authorization. Use the canonical frame and VAD contracts to measure latency, accuracy, technical vocabulary and concurrency. |
| 5.3 — Atlas Chat Interface | Full chat, partial/final/corrected text, typed input, waveform, controls, history, status, progress, approvals, retry, emergency stop, overlay, tray, diagnostics and settings | Can prototype against 5.1/5.2 fakes. Gate on voice transcript fidelity, keyboard access, DPI, UI responsiveness and trusted approvals. |
| 5.4 — Wake Word Recognition | Compare both phrases, opt-in standby, follow-up, push-to-talk, shortcut and false-trigger defenses | 5.1–5.3. Meet detection/false-activation targets before enabling a default phrase. |
| 5.5 — Speech Synthesis and Personality | Original configurable local voice, interruptible playback and synchronized chat | 5.1/5.3 and fixture responses. Verify stop, device loss and playback feedback suppression. |
| 5.6 — AI Reasoning Engine | Direct commands, interchangeable local/cloud adapters, routing, context, structured proposals and benchmarks | 5.3 and schema fakes. Verify offline operation, malformed outputs, data export denials and tool-call quality on the host. |
| 5.7 — Computer Operation Toolkit | Apps, windows/monitors, keyboard/mouse, workspace/files/docs, browser, Windows settings, diagnostics/media, development and approved terminal operations | Independent dry-run development after 5.0. Live use requires central broker, validation, approval, verification and stop tests. |
| 5.8 — Screen Awareness | Purposeful multi-monitor/window capture, accessibility, OCR, optional local VLM and validated target interaction | 5.3/5.7. Verify mixed-DPI, sensitive-window exclusions, scoped capture and stale-target denial. |
| 5.9 — Autonomous Agent | Bounded planning, execution, replanning, progress, approvals, verification, cancellation and recovery | 5.6/5.7. Exercise approved end-user workflows with mock/isolated tools, failure injection and safe recovery. |
| 5.10 — Memory and Personalization | Session context, optional persistent local memory, preferences, project knowledge, retrieval, editing, deletion and retention | 5.3/5.6. Verify opt-in, provenance, deletion and isolation of untrusted retrieved content. |
| 5.11 — Proactive Assistance | Opt-in schedules, events, approved system monitoring, notifications, routines, shortcuts and quiet hours | 5.3/5.7/5.9. Verify restart, missed events, time zones, quiet hours and permission expiry. |
| 5.12 — Multimodal Integration | Hand gestures, face tracking, operator ownership, camera control, shared context and unified operations | Simulate interfaces on the Phase 4 baseline. Physical acceptance depends on Phase 4 completion, including calibrated hardware and tested fail-closed ownership. |
| 5.13 — Security, Reliability and Optimization | Full security validation, performance and stability, recovery, documentation and release prep | Integrate milestones after their individual gates. Run the eight-hour soak, release regression and full acceptance matrix. |

## Approved milestone detail

- **5.0 · Architecture and Preparation** covers repository inspection, architecture design, hardware capability assessment, performance baselines, security planning and development preparation. Close it with a traceable audit that distinguishes observations, owner input, design approval and blocked measurements.
- **5.1 · Audio Infrastructure** covers microphone detection, capture, device selection, bounded buffering, resampling, voice activity detection, background processing and diagnostics. Demonstrate native-rate negotiation, canonical frames, disconnection recovery, mute and vision coexistence.
- **5.2 · Speech Recognition** covers offline STT, live partials, finalized transcripts, dictation, endpoint detection and recognition benchmarking. Validate capture-to-partial latency, endpoint-to-final latency and accuracy under representative load.
- **5.3 · Atlas Chat Interface** is a core product milestone. Provide live and exact finalized transcripts, typed conversation, assistant responses, history, waveform, microphone controls, assistant status, action progress, approvals, corrections and retry, emergency stop, a floating overlay, a system tray, settings and diagnostics. The user must be able to inspect what speech recognition registered. Verify accessible controls, stale-state handling, exact transcript fidelity and responsive rendering.
- **5.4 · Wake Word Recognition** covers the custom activation phrase, background listening, follow-up conversations, push-to-talk, activation shortcuts and false activation prevention. Compare “Atlas” and “Hey Atlas” using held-out tests before choosing the default.
- **5.5 · Speech Synthesis and Personality** covers natural speech, an original configurable voice, interruption, synchronized chat responses and personality settings. Verify playback timing, interruption and self-activation controls.
- **5.6 · AI Reasoning Engine** covers interchangeable local and optional cloud language model providers, routing, structured tool calling, contextual reasoning, direct command fast paths and model benchmarking. Verify offline operation, malformed tool output, cloud data scope and Windows hardware profile contention.
- **5.7 · Computer Operation Toolkit** covers application and window/monitor management, keyboard and mouse input, files, document reading/creation, browser interaction, Windows settings, diagnostics, media controls, development environments and approved terminal operations. Require scoped typed operations, verification, stop and independent approval security before live use.
- **5.8 · Screen Awareness** covers screen capture, multiple monitors, OCR, accessibility APIs, local VLM evaluation, interface element recognition and validated screen interaction. Verify target freshness, mixed-DPI coordinates and privacy exclusions.
- **5.9 · Autonomous Agent** covers multi-step planning, independent authorized execution, progress, approval checkpoints, bounded replanning, verification, cancellation and recovery. Verify stopped, partially completed and uncertain operations in isolated fixtures.
- **5.10 · Memory and Personalization** covers short-term context, optional persistent local memory, approved preferences, project knowledge, retrieval, editing, deletion and retention. Verify provenance, user control and privacy.
- **5.11 · Proactive Assistance** covers opt-in schedule and event triggers, approved system monitoring, notifications, routines, spoken shortcuts and quiet hours. Verify pause, restart, daylight-saving changes and revocation.
- **5.12 · Multimodal Integration** integrates gestures, face tracking, physical camera controls, shared context, fail-closed operator ownership and unified computer operations. Use simulated interfaces first. Physical acceptance depends on Phase 4 completion.
- **5.13 · Security, Reliability and Optimization** covers comprehensive security verification, optimization, regression and extended stability testing, crash recovery, documentation and release preparation. Apply security, testing and performance gates throughout Phases 5.1–5.13.

## Definition of done for implementation milestones

1. Define requirements, boundaries and acceptance criteria.
2. Implement the milestone within its approved scope.
3. Run automated tests.
4. Run applicable manual acceptance on the target hardware.
5. Run regression tests.
6. Record applicable performance measurements and workload conditions.
7. Document architecture and implementation decisions.
8. Document limitations, failures and blocked evidence.
9. Update the worklog.
10. Retain verifiable completion evidence and disposition.

Use the agreed engineering targets for wake detection and false activation, command accuracy and latency, partial transcription latency, vision FPS impact, stop acknowledgement, unauthorized actions, stability and mandatory cost. [Test strategy and quantitative targets](ATLAS_TEST_STRATEGY.md).

## Parallel development

The audited base is `d5155befdbac74c2fa30f3f3a2ba062bfaf51e58` on `main`. It includes Phase 4.5 and later CAD revisions. `codex/phase-5-atlas` already exists in the current worktree and holds the Phase 5.0 review and finalization documentation. No separate Phase 4 ref was identified. The four local benchmark branches point to the audited base. Preserve their worktrees and verify upstream freshness before future integration. A dedicated worktree is preferable if Phase 4 work resumes at the same time. Phase 5.1 requires separate authorization. [Git evidence](PHASE_5_0_REPOSITORY_AUDIT.md#git-snapshot).

Keep 5.0–5.11 independent of physical assembly. Use camera observations, simulated centering and motor ports as contracts. Introduce a versioned Phase 4 adapter independently, review contract changes on both lines and integrate only after tests on each line and a matched combined run. Default production flags and the legacy vision CLI stay compatible. Keep new audio/UI/AI dependencies component-scoped and versioned with compatible Windows wheels, licenses and offline regression evidence. Review dependency updates individually, rebuild from lockfiles and review model artifact hashes and licenses before distribution.
