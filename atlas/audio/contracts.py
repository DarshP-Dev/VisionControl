"""Immutable Phase 5.1 audio contracts."""

from dataclasses import dataclass, field
from enum import StrEnum


SAMPLE_RATE = 16_000
FRAME_MS = 20
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000
FRAME_BYTES = FRAME_SAMPLES * 2
NS_PER_SECOND = 1_000_000_000


class AudioError(RuntimeError):
    """A fixed diagnostic code that can be shared without native error text."""


class CaptureState(StrEnum):
    OFF = "off"
    STARTING = "starting"
    ACTIVE = "active"
    MUTED = "muted"
    RECOVERING = "recovering"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class AudioFrame:
    epoch: int
    stream_id: str
    sequence: int
    start_sample: int
    monotonic_start_ns: int
    timestamp_source: str
    pcm: bytes = field(repr=False)
    gap_before: bool = False
    sample_rate: int = field(default=SAMPLE_RATE, init=False)
    channels: int = field(default=1, init=False)
    encoding: str = field(default="PCM_S16LE", init=False)
    sample_count: int = field(default=FRAME_SAMPLES, init=False)

    def __post_init__(self):
        if type(self.pcm) is not bytes or len(self.pcm) != FRAME_BYTES:
            raise ValueError("AudioFrame requires one immutable 640-byte PCM frame")


@dataclass(frozen=True, slots=True)
class AudioLevel:
    rms_dbfs: float
    peak_dbfs: float
    clipped_samples: int


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    epoch: int
    stream_id: str
    sequence: int
    monotonic_ns: int
    kind: str
    reason: str


@dataclass(frozen=True, slots=True)
class AudioPacket:
    frame: AudioFrame
    level: AudioLevel
    speech_active: bool
