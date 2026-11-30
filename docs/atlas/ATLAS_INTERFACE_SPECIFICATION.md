# Atlas desktop interface specification

Design proposal and static wireframes for Phase 5.3. Use a dark-compatible palette, cyan/blue accent subject to review, comfortable reading width, reduced motion, text and icons for status, native focus treatment and system theme contrast.

## Modes and interaction

| Mode | Surfaces and behavior |
|---|---|
| Full desktop | Chat history and composer, microphone selector, mute, push-to-talk, wave summary, live transcript, provider/local-cloud indicator, active task timeline, approval cards, cancel/stop, settings and privacy. |
| Floating overlay | Compact mic status, latest utterance or assistant status, push-to-talk and stop. Open chat to review details or confirm actions. Anchor to work area on current monitor and keep it on screen after display changes. |
| Tray | Icon and accessible status text/tooltip, Show Atlas, Enable/Disable, Mute, push-to-talk shortcut settings, Emergency stop and Quit. No persistent listening in tray unless explicitly enabled. |
| Developer diagnostics | Device format, stream/drop counts, delays, current provider, worker health, last error code, task trace and redacted export. No raw microphone, screen, credential or token export. |

Original final recognition is displayed verbatim with provider and context if helpful. Partial text appears in a clearly provisional live region scoped to its utterance and updates on revision. On final, replace the partial row with the recognizer's exact final string and preserve it immutably. Corrections appear as a separately labeled version linked to the original. Editing a pending utterance cancels its unsent interpretation. Editing a committed turn creates a new input with its own authorization, with no replay of completed operations. Retry opens a new utterance/thread reference and preserves both outcomes. Intent and verified actions appear in separate expandable cards. Typed input always works if the mic, speech backend or playback fails.

Approval cards show proposed operation, exact resource/destination, scope, effects, diff/preview, expiry, Approve and Reject. Keep Approve out of implicit Enter/default-submit activation. Untrusted content is rendered as text or sanitized rich content without active action controls. Link captions and accessible names identify destinations. Progress exposes pending, running, verified, partial, failed and cancelled outcomes. Assistant text streams in revision order; playback shows the synchronized segment and supports Stop speaking without cancelling an unrelated task.

## State model

| Axis | Valid transitions |
|---|---|
| Session | Disabled → Standby on explicit enable. Standby → Paused on pause or session lock. Paused → Standby on authorized resume. Any → Disabled on shutdown/latched stop. Fault → Error → Recovering → Standby or Error, with explicit reset after stop. |
| Input | Disabled/Muted → Standby on eligible stream setup or explicit unmute. Standby → Listening on push-to-talk/wake or opted-in activity. Listening → Transcribing as chunks arrive. Listening/Transcribing → Standby on final, timeout or discard. Any active state → Muted on mute; device fault → Error → Recovering → Standby or Error. |
| Task | Idle → Thinking on committed user request. Thinking → Awaiting approval, Executing, Completed or Error. Awaiting approval → Executing after valid authorization, Thinking after a separately scoped replan, or Cancelled on rejection/expiry. Executing → Completed, Thinking (within budget), Paused on recoverable interruption, Cancelled or Error. Paused → Thinking after fresh validation or → Cancelled. Terminal states require a fresh task ID for further execution. |
| Playback | Idle → Speaking on a permitted response segment. Speaking → Idle on finish or interrupt, or → Paused → Speaking on explicit resume. Error → Recovering → Idle or Error. |

Invalid transitions include partial → execution, wake → approval, approval denial/expiry → execution, any stopped state → execution without reset, muted → microphone activity and stale completion → current task update. Mirror axis states in chat and tray rather than collapsing simultaneous activity into one label. Stop overrides the presentation and actuator state.

| User or system event | Expected result |
|---|---|
| Interrupts / speaks during playback | Explicit push-to-talk or Stop speaking interrupts playback. Until reviewed barge-in has reliable echo handling, suppress playback from passive activation. Input stays independent and creates a new turn only on commit. |
| Mutes | Show Muted instantly, close/discard capture and invalidate partial audio; typed input and already authorized task remain usable. |
| Cancels | Cancel selected task, invalidate approvals, show stopping/acknowledged and verified partial effects. Emergency stop is global and latched. |
| Changes microphone | Pause, close old stream, invalidate its epoch and negotiate new format before resuming. Keep selection visible. |
| Closes / minimizes | Minimize preserves active authorized tasks and chosen mic mode. Close defaults to tray only when enabled and configured, with visible mic state; Quit cancels and runs cleanup. |
| Rejects approval | Revoke exact proposal and show reason. Further actions require a new scoped request or independently authorized task step. |
| Starts request during execution | Accept typed or committed voice input. Prompt to queue or cancel the active task if it needs the same resource lease. Show both task IDs. |
| Microphone disconnected | Show endpoint lost, drop partial and old epoch. Recover under selected-device policy; never silently switch mic. Text continues. |

Support Tab/Shift+Tab focus order (history, composer, input controls, tasks, settings), screen reader names, native text selection, scalable typography, a muted microphone indicator independent of sound, keyboard-only approval/stop and no focus-stealing overlay. Throttle ARIA-equivalent accessibility announcements to meaningful transitions/final text. Ensure overlays and dialogs remain operable at 100%, 150% and 200% scaling and on mixed-DPI monitors. [Qt DPI guidance](https://doc.qt.io/qtforpython-6/overviews/qtdoc-highdpi.html).

## Static wireframes

```text
┌ Atlas ───────────────────── Local · Mic on ── Settings ─┐
│ Conversation                         Activity           │
│ Live transcript                      Task 08 · Approval │
│   Open the project…                  Target: project    │
│ Original speech                      Scope: workspace   │
│   Open the project notes.            [Reject] [Approve] │
│ Edited text                                             │
│   Open the release notes.            ▸ Action details   │
│ Atlas response                                          │
├─────────────────────────────────────────────────────────┤
│ Microphone Array ▼  ▁▁▃▆▃▁  [Mute] [Push to talk]        │
│ [Type your message                            ] [Send]  │
│                               [Cancel task] [STOP]      │
└─────────────────────────────────────────────────────────┘

┌ Atlas overlay ── Mic muted · Executing ─┐
│ Opening release notes…      [Chat] [STOP]│
└────────────────────────────────────────┘

Tray menu          Diagnostics
Open Atlas         WASAPI · 48 kHz → 16 kHz
Mic muted          Queue 3/10 · gaps 0 · worker healthy
Emergency stop     Application trace / Export summary
Quit
```
