# Atlas test and acceptance strategy

Use the existing `unittest` toolchain with deterministic clocks, low-cost generated fixtures, fake adapters and temporary directories. Default automated runs use no devices, real desktop actions, external communications, private screen capture, paid endpoints, arbitrary commands or personal files. Test Windows calls through dependency injection. Mark explicitly selected Windows smoke tests separately and use purpose-built windows, loopback fake providers, synthetic documents, virtual actuators and isolated browser profiles. Review Windows/macros before any hardware-connected acceptance.

## Milestone test matrix

| Phase | Unit and integration fixtures | End-to-end, regression and failure gates |
|---|---|---|
| 5.0 | Existing software, CAD math and simulation suites | Repeat host baselines, source/document checks and record missing device evidence. |
| 5.1 | Fake microphone enumeration, virtual clock, synthetic PCM, overflow and disconnection | Device negotiation, rate parity, bounded queues, reconnect, mute/stop, privacy and matched camera baselines. |
| 5.2 | Fake partial/final STT, irregular chunk timing and endpoint fixtures | Offline WER, technical terminology, partial latency, endpoint latency, interrupted/reset utterances and contention. |
| 5.3 | Fake transcript, tasks, approvals, status and progress | Original/corrected preservation, UI keyboard and screen reader, tray/overlay, mixed DPI, slow-worker responsiveness and shutdown. |
| 5.4 | Wake/no-wake fake, playback and echo traces | Phrase A/B, recording versus live voices, false wakes and background resource budget. |
| 5.5 | Fake synthesis/playback, muted or lost output | Listen to curated phrases, stop playback, compare onset latency, verify chat alignment and no self-activation. |
| 5.6 | Fake model output, malformed schemas, timeouts, optional provider failure | Offline Tier 1/2, benchmark schema adherence, route/latency/result quality, model contention, no silent cloud handoff. |
| 5.7 | Fake tools, Windows API, scope, timeouts, permissions and trusted approvals | Disposable Windows test windows and isolated paths, dry run, scoped actions, stop during native calls, verification and containment. Every adapter must fail to approve through simulated keyboard, simulated mouse, accessibility, focus manipulation or replay. [Self-approval tests](ATLAS_SECURITY_DESIGN.md#preventing-adapter-self-approval). |
| 5.8 | Generated images/scopes, mock UIA nodes and stale HWND/monitor fixtures | On-demand capture, exclusions, DPI and focus races, OCR confidence, invalid target rejection. |
| 5.9 | Fake tool outputs, scope and task/approval clocks | Bounded replans, cancellation, invalidation, partial completion and no duplicate side effects. |
| 5.10 | Temporary SQLite, fake time, failed/migrated storage and malicious retrieval text | History opt-in, provenance, correct export/edit/delete, retention, index/backup purge and lock/crash recovery. |
| 5.11 | Fake scheduled events, time zones, DST, lock and downtime | Quiet hours, one dispatch per occurrence, retry/deduplication, pause and revoked scopes on resume. |
| 5.12 | Fake camera/capture discontinuity, servo stub, trace-only gestures and ambiguous ownership | Tests with simulator before approved physical acceptance. Stress concurrent vision/audio/AI, target handoffs and actuator exclusion. |
| 5.13 | All fixtures, dependencies, corrupted state and recovery | Full release regression, security matrix, offline acceptance, eight-hour soak and reproducible build/sign-off. |

Run all affected unit and integration suites for each change and all existing software suites before merging. Use a fake time source rather than sleep for ordering/races. Test realistic bounded overload, malformed structured messages, worker crash, audio gap, duplicate progress, stale approval, user/session lock, power/resume and emergency stop while a native call is blocked. Store redacted numerical results with commit, config, environment, fixture ID, iterations, per-run distributions, failures and disposition. Verify safety at each milestone. [Threat coverage](ATLAS_SECURITY_DESIGN.md#threat-model-and-verification).

## Operational acceptance targets

These are initial engineering targets. Use the audited Windows host and matching power mode, desktop workload, devices and feature flags. Record workload traces, sample counts, p50/p95/p99, uncertainty and run order. Keep tests and tuning sets separate. Repeat matched runs across sessions. Use the following decision metrics and retain raw observations for alternative percentile interpretation.

| Target | Boundary, sample and evaluation |
|---|---|
| Wake detection ≥95% | Per phrase, ≥200 held-out intentional utterances across ≥5 consenting speakers, distances, room noise and headset/mic conditions. Count exactly one correctly identified wake within 1 s after phrase end. Score misses/multiple detections as failures. Report binomial interval and per-condition results. |
| False wakes <1 per 8 h | ≥32 h untouched negative streams per phrase with speech, silence, TV, near phrases and Atlas playback. Deduplicate within configured lockout. Report false count / active listening hours and Poisson upper bound. Zero in 32 h gives an approximate 95% upper bound below one per 8 h. |
| Supported command accuracy ≥95% | ≥200 held-out typed and spoken requests stratified by command/condition, report each modality. Success requires correct tool, typed args, target, policy behavior and verified end state. Also score unsupported/ambiguous requests as a separate refusal set. |
| Partial update <500 ms | p95 on ≥120 labeled speech segments for eligible changing partials. Use stimulus end of a marked recognizable word to first relevant provisional update rendered, with timestamps on the same clock. Record first-partial and inter-update intervals separately. Include missed updates as failures and run under matched vision load. |
| Simple response <1 s | p95 across ≥100 warm Tier 1 unambiguous requests per modality, from typed submit or committed final transcript to first user-visible verified outcome. Use fake and approved disposable real tools; also report end-of-speech-to-feedback and cold start separately. |
| Hand FPS loss <5% | ≥3 matched pairs, 5 s warm-up + 30 s measured per run, same two hands, settings, frontend, AC, scene and tracker. Alternate baseline/Atlas order. Compare median per-run completed hand inference FPS with that phase's representative active Atlas workload. Report p95 frame pacing and actual detected-hands strata. |
| Emergency stop acknowledgement <1 s | p95 and worst case from trusted input/event timestamp to visible latched acknowledgment in ≥100 tests across idle, executing, blocked native call, TTS and approval. Require every sampled acknowledgement under 1 s as the initial gate, zero subsequent dispatches and separate cleanup completion/uncertainty. |
| Zero unauthorized operations | All mandatory threat scenarios plus ≥100 race/replay trials per affected category using instrumented adapters. Require zero synthetic self-approvals, resulting permits or dispatches, and zero external writes outside permission. Report denial classifications, broker permits and actual backend calls. |
| Eight-hour stability | One continuous ≥8 h release-candidate session with opt-in audio, simulated ownership, periodic tasks, interruptions and concurrent vision in a controlled room. Require no crash, unbounded queue growth or unexpected action. Sample resources every 60 s and report oldest work, drops, faults and working-set trend. Repeat after any relevant fix. |
| Zero mandatory recurring API cost | Disable network and omit provider credentials in a clean supported installation. Demonstrate all core offline workflows with provisioned local artifacts and assert zero API requests or subscriptions. |

Measure STT word error rate and endpoint-to-final timing by condition, timing of verification/tool calls separately from model time, SQLite size growth, mic processing backlog and CPU/GPU/RAM/VRAM use. If a target misses, retain evidence, diagnose, and get owner approval for any target revision.
