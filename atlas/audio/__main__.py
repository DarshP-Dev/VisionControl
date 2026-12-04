"""Independent Atlas audio diagnostics CLI."""

import argparse
import json
import math
from pathlib import Path
import sys
import time
import tomllib

from .acceptance import CueTrial, PROTOCOLS
from .config import load_config
from .contracts import AudioError, CaptureState
from .devices import PortAudioBackend, Selection, negotiate, resolve_device
from .diagnostics import process_memory, resource_report, write_report


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list-devices", action="store_true", help="list inputs without opening a stream")
    mode.add_argument("--probe-input", action="store_true", help="check a format without opening a stream")
    mode.add_argument("--capture", action="store_true", help="explicitly start bounded microphone capture")
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--device-index", type=int, help="use the index from the current device list")
    selector.add_argument("--device-name", help="exact friendly name under the selected host API")
    selector.add_argument("--system-default", action="store_true", help="authorize the selected host API's default")
    parser.add_argument("--host-api", help="for example WASAPI or MME")
    parser.add_argument("--device-channels", type=int, help="disambiguate same-name input devices by capacity")
    parser.add_argument("--config", type=Path, help="validated TOML with an [audio] table")
    parser.add_argument("--duration", type=float, help="capture seconds, default 30")
    parser.add_argument("--report", type=Path, help="fresh metadata-only JSON path")
    parser.add_argument("--acceptance", choices=PROTOCOLS, help="show fixed speech or noise test cues")
    args = parser.parse_args(argv)
    if args.duration is not None:
        if not args.capture or not math.isfinite(args.duration) or not .1 <= args.duration <= 600:
            parser.error("--duration requires --capture and 0.1 to 600 seconds")
    if args.report is not None and not args.capture:
        parser.error("--report requires --capture")
    if args.acceptance is not None and (not args.capture or args.duration is not None or args.report is None):
        parser.error("--acceptance requires --capture and --report and sets its own duration")
    if args.device_index is not None and args.device_index < 0:
        parser.error("--device-index must be nonnegative")
    if args.list_devices and any((args.device_index is not None, args.device_name is not None,
                                  args.system_default, args.device_channels is not None)):
        parser.error("list devices before selecting an input")
    return args


def selection_for(args, config):
    if args.device_index is not None:
        return Selection(host_api=args.host_api, index=args.device_index, channels=args.device_channels)
    host = args.host_api or config.host_api
    if args.system_default:
        return Selection(host_api=host, system_default=True, channels=args.device_channels)
    if args.device_name is not None:
        return Selection(host_api=host, name=args.device_name, channels=args.device_channels)
    if config.device_selector == "system-default":
        return Selection(host_api=host, system_default=True, channels=args.device_channels)
    if config.device_selector is not None:
        return Selection(host_api=host, name=config.device_selector,
                         channels=args.device_channels if args.device_channels is not None else config.device_channels)
    raise AudioError("select_input_explicitly")


def _console_key():
    if sys.platform == "win32" and sys.stdin.isatty():
        import msvcrt

        if msvcrt.kbhit():
            key = msvcrt.getwch()
            if key in ("\x00", "\xe0") and msvcrt.kbhit():
                msvcrt.getwch()
                return ""
            return key.lower()
    return ""


def run_capture(args, config, backend, selection, baseline, *, key_reader=_console_key):
    from .capture import AudioCapture

    capture = AudioCapture(backend, config)
    trial = CueTrial(args.acceptance) if args.acceptance else None
    interactive = sys.stdin.isatty()
    if trial is not None:
        print("Capture requested. Follow the on-screen cues. Ctrl+C stops.", flush=True)
    else:
        print("Capture requested. M toggles mute, R retries the same endpoint, Q or Ctrl+C stops.", flush=True)
    capture.start(selection)
    requested_at = time.monotonic()
    deadline = requested_at + config.startup_seconds
    begin_wall = begin_cpu = None
    active_seconds = 0.0
    last_time, last_state = requested_at, None
    status, issue = "error", None
    transitions = []
    cli_controls = {"mute_keys": 0, "resume_keys": 0, "quit_keys": 0, "frames_while_muted": 0}
    started_ns = None
    elapsed = 0.0
    try:
        while True:
            now = time.monotonic()
            state = capture.state
            if last_state == CaptureState.ACTIVE:
                active_seconds += now - last_time
            if state != last_state:
                if len(transitions) < 32:
                    transitions.append({"since_request_seconds": now - requested_at, "state": state})
                if state == CaptureState.ACTIVE:
                    print("MICROPHONE ACTIVE", flush=True)
                    if begin_wall is None:
                        begin_wall, begin_cpu = now, time.process_time()
                        started_ns = time.monotonic_ns()
                        deadline = now + (trial.duration + 2 if trial is not None else args.duration or 30)
                elif state == CaptureState.MUTED:
                    print("MICROPHONE MUTED", flush=True)
                elif state in (CaptureState.ERROR, CaptureState.RECOVERING):
                    print(f"MICROPHONE INACTIVE ({state}).", flush=True)
            last_time, last_state = now, state
            frames = capture.take_frames()
            events = capture.take_activity()
            if state == CaptureState.MUTED:
                cli_controls["frames_while_muted"] += len(frames)
            if trial is not None and begin_wall is not None:
                elapsed = now - begin_wall
                trial.observe(frames, events, elapsed, started_ns)
                cue = trial.update(elapsed)
                if cue is not None:
                    print(f"[{elapsed:.1f}s] {cue.cue}", flush=True)
                elif len(trial.observations) == len(trial.intervals) and elapsed >= trial.observations[-1]["end_seconds"]:
                    status = "completed" if state == CaptureState.ACTIVE else "error"
                    break
            if state == CaptureState.ERROR and not interactive:
                break
            if now >= deadline:
                if begin_wall is None:
                    issue = "startup_timeout" if state != CaptureState.ERROR else None
                elif state != CaptureState.ERROR:
                    status = "completed"
                break
            key = key_reader()
            if trial is not None:
                key = ""
            if key == "q":
                cli_controls["quit_keys"] += 1
                status = "stopped"
                break
            try:
                if key == "m" and state in (CaptureState.ACTIVE, CaptureState.STARTING, CaptureState.RECOVERING):
                    cli_controls["mute_keys"] += 1
                    print("Muting microphone.", flush=True)
                    if not capture.mute():
                        print("Microphone invalidated. Native cleanup is pending.", flush=True)
                elif (key == "m" and state == CaptureState.MUTED
                      or key == "r" and state in (CaptureState.ERROR, CaptureState.MUTED)):
                    cli_controls["resume_keys"] += 1
                    capture.resume()
            except AudioError as error:
                print(f"Capture cannot resume ({error}).", flush=True)
            time.sleep(.01)
    except KeyboardInterrupt:
        status = "stopped"
    finally:
        end_wall, end_cpu = time.monotonic(), time.process_time()
        if last_state == CaptureState.ACTIVE:
            active_seconds += end_wall - last_time
        released = capture.stop()
        print("MICROPHONE STOPPED" if released else "Capture invalidated; native shutdown is unverified.", flush=True)
    report = capture.metadata()
    if not released:
        status, issue = "error", "shutdown_unverified"
    elif status == "completed" and not report["counts"].get("frames"):
        status, issue = "error", "no_canonical_frames"
    report.update(
        status=status, error=issue or report["error"],
        cli_controls=cli_controls, state_transitions=transitions,
        resources=resource_report(
            baseline, process_memory(),
            0 if begin_wall is None else end_wall - begin_wall,
            0 if begin_cpu is None else end_cpu - begin_cpu, active_seconds,
        ),
    )
    if trial is not None:
        report["acceptance"] = trial.report(elapsed)
    if args.report is not None:
        write_report(args.report, report)
    print(json.dumps(report, ensure_ascii=True, allow_nan=False), flush=True)
    return 1 if status == "error" else 0


def main(argv=None, *, backend_factory=PortAudioBackend):
    args = arguments(argv)
    try:
        config = load_config(args.config)
        selection = None if args.list_devices else selection_for(args, config)
        if args.report is not None and (args.report.exists() or not args.report.parent.is_dir()):
            raise AudioError("report_requires_fresh_path_in_existing_directory")
        baseline = process_memory() if args.capture else None
        backend = backend_factory()
        if args.list_devices:
            devices = backend.inputs()
            if args.host_api is not None:
                key = args.host_api.casefold().removeprefix("windows ")
                devices = [device for device in devices if device.host_api.casefold().removeprefix("windows ") == key]
            for device in devices:
                label = json.dumps(device.name, ensure_ascii=True)
                default = " (host default)" if device.host_default else ""
                print(f"{device.index:3}  {device.host_api}  {label}  "
                      f"{device.max_channels} in  {device.default_rate} Hz{default}")
            return 0
        if args.probe_input:
            device = resolve_device(backend, selection)
            native = negotiate(backend, device, config)
            print(f"Format accepted by {device.host_api}: "
                  f"{native.sample_rate} Hz, {native.channels} channel(s), {native.dtype}. No stream opened.")
            return 0
        return run_capture(args, config, backend, selection, baseline)
    except ModuleNotFoundError:
        print("Install the pinned audio environment from requirements-atlas-audio.txt.", file=sys.stderr)
    except (OSError, tomllib.TOMLDecodeError):
        print("Could not read the audio configuration or create the report.", file=sys.stderr)
    except (ValueError, AudioError) as error:
        print(f"Audio diagnostic failed ({error}).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
