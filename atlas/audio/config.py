"""Validated audio settings. Activation is always an explicit command."""

from dataclasses import dataclass, fields, replace
import math
import tomllib


@dataclass(frozen=True, slots=True)
class AudioConfig:
    host_api: str = "WASAPI"
    device_selector: str | None = None
    device_channels: int | None = None
    preferred_rate: int | str = "device-default"
    channel_policy: str = "mono-or-mean"
    channel_index: int | None = None
    gain_db: float = 0.0
    noise_floor_dbfs: float = -60.0
    ingress_ms: int = 200
    output_frames: int = 10
    vad_mode: int = 2
    vad_start_votes: int = 3
    vad_start_window: int = 5
    vad_end_frames: int = 15
    startup_seconds: float = 5.0
    stall_seconds: float = 1.0
    retry_max: int = 3
    retry_backoff_ms: tuple[int, ...] = (500, 1000, 2000)

    def __post_init__(self):
        for name in ("host_api", "device_selector"):
            value = getattr(self, name)
            if name == "device_selector" and value is None:
                continue
            if type(value) is not str or not value.strip() or not value.isprintable():
                raise ValueError(f"{name} must be a non-empty printable string")
        if self.device_channels is not None:
            _integer("device_channels", self.device_channels, 1, 1024)
            if self.device_selector in (None, "system-default"):
                raise ValueError("device_channels requires a named device selector")
        if self.preferred_rate != "device-default":
            _integer("preferred_rate", self.preferred_rate, 8_000, 192_000)
        if self.channel_policy not in ("mono-or-mean", "select"):
            raise ValueError("channel_policy must be mono-or-mean or select")
        if self.channel_policy == "select":
            _integer("channel_index", self.channel_index, 0, 7)
        elif self.channel_index is not None:
            raise ValueError("channel_index requires channel_policy=select")
        for name, low, high in (
            ("ingress_ms", 20, 200), ("output_frames", 1, 10),
            ("vad_mode", 0, 3), ("vad_start_window", 1, 30),
            ("vad_end_frames", 1, 100), ("retry_max", 0, 3),
        ):
            _integer(name, getattr(self, name), low, high)
        _integer("vad_start_votes", self.vad_start_votes, 1, self.vad_start_window)
        for name, low, high in (
            ("gain_db", -24, 24), ("noise_floor_dbfs", -100, -20),
            ("startup_seconds", 0.1, 15), ("stall_seconds", 0.1, 10),
        ):
            value = getattr(self, name)
            if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
                raise ValueError(f"{name} must be between {low} and {high}")
        if type(self.retry_backoff_ms) is not tuple or not self.retry_max <= len(self.retry_backoff_ms) <= 3:
            raise ValueError("retry_backoff_ms must cover retry_max with at most three delays")
        for delay in self.retry_backoff_ms:
            _integer("retry_backoff_ms delay", delay, 0, 5_000)


def _integer(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer between {low} and {high}")


def load_config(path=None):
    config = AudioConfig()
    if path is None:
        return config
    with open(path, "rb") as source:
        data = tomllib.load(source)
    if set(data) != {"audio"} or not isinstance(data["audio"], dict):
        raise ValueError("configuration must contain one [audio] table")
    values = data["audio"]
    if set(values) - {item.name for item in fields(config)}:
        raise ValueError("unknown audio configuration key")
    if isinstance(values.get("retry_backoff_ms"), list):
        values["retry_backoff_ms"] = tuple(values["retry_backoff_ms"])
    return replace(config, **values)
