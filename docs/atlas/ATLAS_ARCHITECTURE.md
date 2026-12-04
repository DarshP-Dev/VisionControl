# Atlas architecture

In this proposal, the existing tracker remains the owner of the webcam and its capture clock. Atlas adds an independent desktop process so chat, audio and ordinary operations remain usable with camera hardware absent or busy. A future opt-in bridge exchanges bounded messages and health state. [Repository evidence](PHASE_5_0_REPOSITORY_AUDIT.md).

## 1 · Current VisionControl

```mermaid
flowchart LR
    C["OpenCV camera · MSMF sync or latest-frame worker"] --> T["hand_tracking.hand_tracker · capture consumer"]
    T --> H["MediaPipe hands · smoothing · optional track IDs"]
    H --> G["gestures · features, pinch, state, swipes"]
    G --> D["controls · arbitration, safety, simulation or Win32"]
    T --> F["Optional BlazeFace · association · primary lock"]
    F --> R["Centering · optional digital crop"]
    R --> M["Virtual motor simulator"]
    T --> V["HighGUI preview · timing and JSON reports"]
    R --> V
    M --> V
```

## 2 · Proposed Atlas components

```mermaid
flowchart LR
    subgraph Input
        I["Mic · chat · keyboard / push-to-talk · gestures · camera"]
    end
    subgraph Perception
        P["Capture · VAD · wake · STT · OCR · UIA · vision adapters"]
    end
    subgraph Intelligence
        N["Direct intent · router · session context · memory · planner"]
        L["Local provider"]
        C["Optional cloud provider"]
    end
    subgraph Security
        B["OS session · scope · schema · approval · stop · audit"]
    end
    subgraph Execution
        E["Apps · windows · input · files · browser · diagnostics · development · camera · routines"]
        V["Outcome verifier"]
    end
    F["Chat · speech · progress · approvals · results · diagnostics"]
    I --> P --> N
    N <--> L
    N <--> C
    N --> B --> E --> V --> F
    B --> F
    P --> F
    F -->|"Trusted confirmation channel"| B
```

## 3 · VisionControl integration

```mermaid
flowchart LR
    S["Existing tracker process · one camera reader"] --> O["Opt-in observation adapter · no image copy"]
    O --> J["Local authenticated IPC · bounded metadata"]
    J --> H["Atlas ownership policy · freshness and ambiguity"]
    H --> B["Broker · input lease and cancellation"]
    B --> D["Windows adapter · simulation before live"]
    B --> M["Simulated camera port · future physical adapter"]
    K["Legacy GUI and controls CLI"] --- S
```

Use the existing gesture/face objects via an adapter and keep the synchronous and latest-frame capture options. Initial bridge is a per-user Windows named pipe prototype in 5.12 with restrictive ACL, peer session checks and explicit schema limits. Always timestamp observations at origin. An absent, stale, occluded, ambiguous or conflicting association revokes operator ownership and drops any new dependent action. Track IDs are temporary observation history. No biometric identification is in scope. When supervised by Atlas, gesture intents enter its broker and only that broker holds the desktop actuator lease. The standalone tracker keeps its existing controls lifecycle. Atlas cannot independently become a second actuator while integrated controls own input. Motion and desktop leases are independent and physical controls require their own eventual Phase 4 stop and calibration.

## 4 · Audio pipeline

```mermaid
flowchart LR
    A["Selected Windows endpoint · native accepted format"] --> B["PortAudio callback · bounded copied blocks"]
    B --> C["Worker · downmix · streaming resample · frameize"]
    C --> D["16 kHz mono PCM · 20 ms"]
    D --> E["Local VAD and amplitude summary"]
    D -.-> F["Future wake or STT consumer"]
    E --> G["Status and waveform · coalesced"]
    F -.-> H["Future partial or exact final transcript"]
```

Phase 5.1 implements the explicitly activated input, bounded callback and worker, canonical frame contract and local VAD. The audio worker closes the input on mute, stop or loss and invalidates its stream epoch. Diagnostic timing distinguishes the host-monotonic interval after the last contributing callback from estimates derived from the ADC or fallback sample clock. [Audio infrastructure](ATLAS_AUDIO_INFRASTRUCTURE.md).

## 5 · Reasoning and execution

```mermaid
sequenceDiagram
    participant U as User/UI
    participant R as Router/planner
    participant P as Provider
    participant B as Permission broker
    participant T as Tool and verifier
    U->>R: Typed or committed final/corrected transcript
    alt Exact supported intent with unique typed target
        R->>R: Build deterministic proposal
    else Reasoning required
        R->>P: Scoped context and allowed tool schemas
        P-->>R: Text or typed proposals
    end
    R->>B: Proposal, task scope, target and deadline
    opt Policy requires approval
        B-->>U: Trusted approval card
        U->>B: Approve exact plan or reject
    end
    alt Validated and authorized
        B->>T: One-use execution permit
        T-->>B: Verified, failed or uncertain result
        B-->>U: Progress and verified outcome
    else Denied or stale
        B-->>U: Reason and safe recovery option
    end
```

Tier 1 covers unambiguous commands such as opening an approved app or setting volume. Tier 2 supplies local conversation, intent and structured proposals. Tier 3 is optional cloud reasoning behind the same provider interface and a data-export gate. Local timeouts preserve direct and typed interaction. Conversation without requested side effects returns text without tool execution. No automatic cloud failover.

## 6 · Shared events and concurrency

```mermaid
flowchart LR
    A["Audio worker"] --> E["Bounded domain queues"]
    V["Vision bridge"] --> E
    U["UI commands"] --> E
    W["Model and schedule workers"] --> E
    E --> D["Session coordinator · immutable events"]
    D --> S["Coalesced status and UI snapshots"]
    D --> B["Broker · reliable bounded control channel"]
    K["Stop latch · highest priority"] --> B
    K --> A
    K --> W
```

Each envelope carries `schema_version, event_id, session_id, task_id?, source, stream_id, seq, epoch, occurred_at_utc, monotonic_ns, kind, correlation_id?, payload, uncertainty?, error?, cancel_generation`. Source identity and process session are assigned at ingress. Monotonic values are comparable within a clock domain only. IPC includes host receipt time and rejects expired or inconsistent clock data. Uncertainty uses source-reported score with its semantics, qualitative observation, or unknown. Errors carry code, safe summary and retryability.

| Contract | Required payload |
|---|---|
| AudioFrame / VoiceActivity | Format, frames/sample offset, start time, gap/epoch, bounded bytes reference / start-end state, detected duration and algorithm metadata |
| WakeDetected | Phrase ID, timestamp, model/version, score type if present and activation window |
| TranscriptPartial | Utterance ID, revision, text, unstable span and audio bounds |
| TranscriptFinal / TranscriptCorrected | Immutable exact text, utterance ID, revision, source/locale and audio span / edit text with immutable final event ID and trusted UI actor |
| UserMessage / AssistantMessage | Message ID, origin, text, turn, transcript reference or response revision, provider and completion state |
| AIRequest / AIResponse | Request ID, tier, text/context references and labels, allowed schema IDs, budget and deadline / provider, stop reason, text delta or typed proposals, usage and errors |
| ToolDefinition / ToolInvocation | Versioned input/output schema, privilege, domain, side-effect class, verifier and idempotency / tool/version, typed arguments, target, deadline, task and idempotency key |
| PermissionDecision / ApprovalRequest | Allow/deny/ask, reason, policy version, binding and expiry / exact display summary, operation hash, redacted diff, destination, effect, expiry and trusted response reference |
| ToolResult / TaskProgress | Effect state, verifier evidence reference, prior/after state and errors / monotonic step, status, operation budget and task generation |
| Cancellation / Error | Scope, epoch, reason, requested/acknowledged state / source, safe code, severity, retryability and correlation |
| Notification / MultimodalContext | Created/due UTC, zone, quiet-hours policy, summary and consent scope / capture epoch, age, dimensions/coordinate space, ephemeral face/hand references, ambiguity and transform |

Audio frames are a separate bounded data plane. UI updates coalesce by utterance or waveform stream. Partial revisions and stale cancellations are dropped with counters. Duplicate IDs are ignored within session using bounded caches. Sequence gaps reset stateful consumers. Later results from superseded requests or epochs are ignored. Preserve final transcript, policy, approval, stop and execution result records with reserved capacity and a single writer. If the reliable channel is unavailable or full, refuse new work and latch affected tools safe. Exact final and corrected text remain separate from interpreted intent and verified outcomes.

Qt owns the UI thread. PortAudio callback copies into bounded storage; one audio worker handles DSP. Use threads for native device I/O and a small bounded pool for blocking Windows calls. Use a service asyncio loop for IPC, provider I/O and timers. Isolate model runtimes as supervised subprocesses with explicit readiness/health, memory and latency budgets, one heavy model active, deadlines, graceful stop and timeout termination. Keep camera capture unchanged. Acquire narrow locks only around local state; never hold across OS/native/model calls. Use resource leases for screen, foreground input and camera. Propagate cooperative cancellation plus generation checks at every side-effect boundary. On worker failure, revoke leases, discard stale results, release held input and retain auditable partial outcomes. A stuck native call is reported as uncertain, and restarts use fresh epochs.

## 7 · Permission boundaries

```mermaid
flowchart LR
    X["Untrusted speech, UI content, model and tool output"] --> S["Typed proposal · strict schemas"]
    Y["Trusted session confirmation"] --> G["Broker · scope, target, policy and approval checks"]
    S --> G
    E["Stop latch / session lock"] --> G
    G -->|"Expiring one-use permit"| A["Non-admin adapter"]
    A --> V["Read-back verification · redacted audit"]
    G -->|"Deny / clarify / dry run"| U["User feedback"]
```

## 8 · Local and cloud data flow

```mermaid
flowchart LR
    I["Audio / screen / workspace"] --> M["Bounded local memory"]
    M --> P["Local perception"]
    P --> L["Local model and UI"]
    L --> H["Opt-in local history or preferences"]
    L --> G["Explicit provider and data-scope gate"]
    G --> R["Redaction · preview · authorized TLS request"]
    R --> C["Optional remote provider"]
    C -->|"Untrusted structured result"| L
```

## Windows hardware profiles

Use the same Atlas build on both Windows computers with versioned local profiles. Keep hardware observations separate from requested limits. Profile resolution starts with safe defaults, adds verified local capabilities, then applies the owner's selected profile and overrides within those capabilities. Resolve devices per session and report effective settings and fallback reasons. Store no device serials or paths in shareable diagnostics.

| Proposed settings group | Policy and runtime behavior |
|---|---|
| `cpu`, `power` | Set per-worker thread caps and a reserve for vision/UI. Balanced on the laptop, conservative on battery. A desktop profile can raise concurrency only after a matched load test. |
| `memory` | Sample OS available RAM and process high-water marks. Use approximately 2 GiB OS headroom where practical and per-model estimates with margin. The laptop owner expects 4–5 GB available during normal use. Pause background work under pressure and unload idle models after a configurable grace period. Avoid repeated reloads by requiring sustained recovery. |
| `accelerator` | Probe the selected backend and fall back to CPU with a status reason. Record dedicated memory and shared-system consumption separately. Shared memory counts toward RAM pressure. NPU support remains a future provider investigation. |
| `models` | Choose from explicit approved model IDs with artifact hashes, working-memory caps, bounded context and one heavy model initially. Load lazily. On insufficient headroom use deterministic commands or report local reasoning unavailable. Cloud stays independently opt-in. |
| `speech`, `background` | Endpoint selector, accepted native input, VAD and worker budget. Configure STT candidate/threads and limits on wake, waveform, OCR and proactive work. Rate-limit or pause secondary work before degrading vision. |
| `vision` | Store a camera selector and an independently verified backend, resolution, requested rate, capture mode and face bounds. Pass these to the existing vision owner only by explicit configuration. Report measured delivery, workload counts and pacing separately. |

The laptop profile starts CPU-first and favors predictable behavior under multitasking, with short context and deferred heavy work. The desktop profile also starts CPU-first until its CPU, GPU, usable RAM, dedicated/shared memory and backend are measured. Release both profiles through the same capability and regression gates. Phase 5.0 defines the contract for later implementation. [Profile values and evidence gates](ATLAS_TECHNOLOGY_EVALUATION.md#windows-deployment-profiles).

## Proposed package boundaries

Add a sibling Python package `atlas/` following the current component-oriented layout. `contracts/` defines messages and ports, `core/` supervises lifecycle and task routing, `audio/` owns capture and DSP, `perception/` holds STT/wake/screen adapters, `providers/` holds model adapters, `policy/` owns validation/approval, `tools/` holds typed adapters and verifiers, `ui/` owns presentation and trusted approval channels, `storage/` is the persistence boundary, and `integrations/` bridges legacy vision. Tests live beside the component or under its `tests/` as with existing packages. Lower layers depend on contracts and injected ports, so audio and fakes run independently of Qt, providers and drivers.

## Decision records

| ADR | Context and alternatives | Proposed decision and rationale | Trade-off and risk | Reconsider when |
|---|---|---|---|---|
| A-01 | Camera loop owns Windows timing, inference and control safety. Consider embedding Atlas or a separate process. | Separate Atlas process with optional metadata IPC, preserving independent operation and one camera owner. | IPC freshness and lifecycle complexity. | Paired traces establish that process separation materially harms latency or reliability. |
| A-02 | Choose model-only, cloud-first or three tiers. | Deterministic exact intents, local reasoning, optional gated cloud. Core works offline with predictable permissions. | Small-model quality and routing maintenance. | Benchmarks show a tier adds no viable scoped capability. |
| A-03 | Consider one unbounded event bus, a single serial loop or bounded channels. | Separate real-time data, reliable control and coalesced UI channels. | Cross-channel ordering requires epochs and tests. | Stress tests show stalls or drops at planned rates. |
| A-04 | Tool permissions in model/UI versus dedicated broker. | Central broker with OS-session confirmation, typed ports, fail-closed verification and stop. | Integration effort for each live adapter and incomplete atomicity with external apps. | Audit or adverse tests expose a bypass or unusable confirmation pattern. |
| A-05 | Native capture everywhere versus fixed canonical audio. | Native format negotiation and resample to 16 kHz mono, 20 ms packets. WASAPI rejects 16 kHz on this host. | DSP and discontinuity handling add complexity. | Consumer benchmarks justify a versioned rate or frame change. |
| A-06 | Coordinate clicks and global screenshots versus semantic targets. | UIA/window identity first, scoped capture on demand, coordinates only as explicitly validated fallback. | Some apps expose incomplete accessibility trees. | Supported-app fixtures expose a material coverage gap. |
| A-07 | Unified assistant state versus separate activity axes. | Independent input, task and playback states coordinated by session and stop. | More combinations to test. | UI telemetry shows state combinations users cannot interpret. |
