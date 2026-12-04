"""Fixed prompts and numeric observations for the owner-assisted audio trials."""

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Interval:
    label: str
    seconds: int
    speaking: bool
    cue: str


_PAUSE = Interval("pause", 3, False, "Pause speaking.")
_LINE = " Say: The camera is ready. I can hear the test. Repeat until the next cue."
PROTOCOLS = {
    "speech": (
        Interval("room_without_intentional_speech", 5, False, "Stay at normal working distance without speaking."),
        Interval("conversation", 6, True, "Speak conversationally." + _LINE),
        _PAUSE,
        Interval("short_phrase_1", 3, True, "Say only: Camera ready."),
        _PAUSE,
        Interval("short_phrase_2", 3, True, "Say only: Audio is active."),
        _PAUSE,
        Interval("quiet_speech", 6, True, "Speak softly, without whispering." + _LINE),
        _PAUSE,
        Interval("continuous_speech", 8, True, "Read continuously, with minimal pauses." + _LINE),
        _PAUSE,
        Interval("working_distance", 6, True, "Stay in your usual seat and speak normally." + _LINE),
        _PAUSE,
    ),
    "noise": (
        Interval("fan_setup", 8, False, "Switch on the fan if available. Do not speak."),
        Interval("fan_only", 8, False, "Keep the fan on and do not speak."),
        Interval("fan_and_speech", 8, True, "Leave the fan running and speak normally." + _LINE),
        Interval("fan_off", 5, False, "Switch off the fan and stop speaking."),
        Interval("typing_only", 7, False, "Type using A, S, D, J, K, L or space. Do not speak."),
        Interval("typing_and_speech", 8, True, "Continue typing and speak normally." + _LINE),
        Interval("ordinary_room", 8, False, "Stop typing. Let ordinary room sound continue without speaking."),
    ),
}


class CueTrial:
    def __init__(self, name):
        self.name = name
        self.intervals = PROTOCOLS[name]
        self.duration = sum(interval.seconds for interval in self.intervals)
        self.observations = []

    def update(self, elapsed):
        index = len(self.observations)
        if index >= len(self.intervals):
            return None
        if self.observations:
            previous = self.observations[-1]
            if elapsed < previous["end_seconds"]:
                return None
        interval = self.intervals[index]
        self.observations.append({
            "label": interval.label, "speech_intended": interval.speaking,
            "start_seconds": elapsed, "end_seconds": elapsed + interval.seconds,
            "counts": Counter(frames=0, speech_frames=0, speech_start=0, speech_end=0),
            "first_start_since_cue_ms": None, "first_end_since_cue_ms": None,
        })
        return interval

    def observe(self, frames, events, elapsed, started_ns):
        if not self.observations:
            return
        last = self.observations[-1]
        if elapsed < last["end_seconds"]:
            last["counts"]["frames"] += len(frames)
            last["counts"]["speech_frames"] += sum(packet.speech_active for packet in frames)
        for event in events:
            if event.reason != "vad" or event.kind not in ("speech_start", "speech_end"):
                continue
            event_seconds = (event.monotonic_ns - started_ns) / 1_000_000_000
            for observation in reversed(self.observations):
                start = observation["start_seconds"]
                if start <= event_seconds < observation["end_seconds"]:
                    observation["counts"][event.kind] += 1
                    key = "first_start_since_cue_ms" if event.kind == "speech_start" else "first_end_since_cue_ms"
                    if observation[key] is None:
                        observation[key] = (event_seconds - start) * 1000
                    break

    def report(self, elapsed):
        intervals = [dict(item, complete=elapsed >= item["end_seconds"]) for item in self.observations]
        return {
            "protocol": self.name, "complete": len(intervals) == len(self.intervals)
            and all(item["complete"] for item in intervals),
            "label_source": "displayed owner prompts; actual speech timing is not independently labeled",
            "frame_assignment": "host time when the CLI drains the output batch",
            "intervals": intervals,
            "intended_speech_windows_without_activity": sum(
                item["complete"] and item["speech_intended"] and item["counts"]["speech_frames"] == 0
                for item in intervals
            ),
        }
