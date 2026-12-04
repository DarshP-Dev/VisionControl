"""Enumerate, resolve and negotiate PortAudio input endpoints."""

from contextlib import contextmanager
from dataclasses import dataclass, field
import math
import sys

from .contracts import AudioError


def _display_name(value):
    return "".join(char for char in value if char.isprintable()).strip()


def _api_key(value):
    return value.casefold().removeprefix("windows ")


@dataclass(frozen=True, slots=True)
class InputDevice:
    index: int
    host_api: str
    name: str
    max_channels: int
    default_rate: int
    host_default: bool = False
    endpoint_id: str | None = field(default=None, repr=False)

    @property
    def fingerprint(self):
        return _api_key(self.host_api), self.name.casefold(), self.max_channels


@dataclass(frozen=True, slots=True)
class Selection:
    host_api: str | None = None
    name: str | None = None
    channels: int | None = None
    index: int | None = None
    system_default: bool = False

    def __post_init__(self):
        if type(self.system_default) is not bool:
            raise ValueError("system_default must be a boolean")
        if self.index is not None and (type(self.index) is not int or self.index < 0):
            raise ValueError("device index must be a nonnegative integer")
        for value in (self.host_api, self.name):
            if value is not None and (type(value) is not str or not value.strip() or not value.isprintable()):
                raise ValueError("device name and host API must be printable strings")
        if sum((self.name is not None, self.index is not None, self.system_default)) != 1:
            raise ValueError("select a device name, current index, or explicit host default")
        if self.index is None and not self.host_api:
            raise ValueError("name and default selection require a host API")
        if self.channels is not None and (self.name is None or type(self.channels) is not int or self.channels < 1):
            raise ValueError("device channel count requires a named selector")


@dataclass(frozen=True, slots=True)
class NativeFormat:
    sample_rate: int
    channels: int
    dtype: str = "float32"


class PortAudioBackend:
    def __init__(self, module=None):
        if module is None:
            import sounddevice as module
        self.module = module

    @contextmanager
    def worker_context(self):
        if sys.platform != "win32":
            yield
            return
        import ctypes

        # WASAPI uses COM on the thread opening and starting the stream.
        ole32 = ctypes.WinDLL("ole32")
        ole32.CoInitializeEx.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
        ole32.CoInitializeEx.restype = ctypes.c_long
        if ole32.CoInitializeEx(None, 0) < 0:
            raise AudioError("audio_thread_init_failed")
        try:
            yield
        finally:
            ole32.CoUninitialize()

    def inputs(self):
        result = []
        try:
            apis = self.module.query_hostapis()
            devices = self.module.query_devices()
        except self.module.PortAudioError:
            raise AudioError("enumeration_failed") from None
        for index, device in enumerate(devices):
            if device["max_input_channels"] < 1:
                continue
            api = apis[device["hostapi"]]
            rate = device["default_samplerate"]
            result.append(InputDevice(
                index, _display_name(api["name"]), _display_name(device["name"]),
                device["max_input_channels"], round(rate) if math.isfinite(rate) else 0,
                index == api["default_input_device"],
            ))
        return tuple(result)

    def supports(self, device, native):
        try:
            self.module.check_input_settings(
                device=device.index, samplerate=native.sample_rate,
                channels=native.channels, dtype=native.dtype,
            )
        except (self.module.PortAudioError, ValueError):
            return False
        return True

    def open(self, device, native, callback, finished):
        try:
            return self.module.InputStream(
                device=device.index, samplerate=native.sample_rate,
                channels=native.channels, dtype=native.dtype, blocksize=0,
                latency="low", callback=callback, finished_callback=finished,
            )
        except (self.module.PortAudioError, ValueError):
            raise AudioError("stream_open_failed") from None


def _unique(devices):
    if len(devices) != 1:
        raise AudioError("device_missing" if not devices else "device_ambiguous")
    return devices[0]


def resolve_device(backend, selection):
    inputs = [
        device for device in backend.inputs()
        if selection.host_api is None or _api_key(selection.host_api) == _api_key(device.host_api)
    ]
    if selection.index is not None:
        return _unique([device for device in inputs if device.index == selection.index])
    if selection.system_default:
        return _unique([device for device in inputs if device.host_default])
    return _unique([
        device for device in inputs
        if device.name.casefold() == selection.name.casefold()
        and (selection.channels is None or selection.channels == device.max_channels)
    ])


def resolve_previous(backend, previous):
    if previous.endpoint_id is not None:
        return _unique([
            device for device in backend.inputs()
            if device.endpoint_id == previous.endpoint_id
            and _api_key(device.host_api) == _api_key(previous.host_api)
        ])
    return _unique([device for device in backend.inputs() if device.fingerprint == previous.fingerprint])


def negotiate(backend, device, config):
    rates = (device.default_rate, 48_000, 44_100, 16_000)
    if config.preferred_rate != "device-default":
        rates = (config.preferred_rate,)
    min_channels = 1 if config.channel_index is None else config.channel_index + 1
    for rate in dict.fromkeys(rates):
        if not 8_000 <= rate <= 192_000:
            continue
        for channels in range(min_channels, min(device.max_channels, 8) + 1):
            native = NativeFormat(rate, channels)
            if backend.supports(device, native):
                return native
    raise AudioError("input_format_unsupported")


def opened_format(stream, expected):
    if stream.samplerate != expected.sample_rate or stream.channels != expected.channels or stream.dtype != expected.dtype:
        raise AudioError("negotiated_format_mismatch")
    return NativeFormat(round(stream.samplerate), stream.channels, stream.dtype)
