"""Metadata-only diagnostic reports and Windows resource boundaries."""

import ctypes
from ctypes import wintypes
import json
import os


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("page_fault_count", wintypes.DWORD),
        ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
        ("peak_paged_pool", ctypes.c_size_t), ("paged_pool", ctypes.c_size_t),
        ("peak_non_paged_pool", ctypes.c_size_t), ("non_paged_pool", ctypes.c_size_t),
        ("pagefile_usage", ctypes.c_size_t), ("peak_pagefile_usage", ctypes.c_size_t),
    ]


def process_memory():
    if os.name != "nt":
        return None
    kernel = ctypes.WinDLL("kernel32")
    psapi = ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = (
        wintypes.HANDLE, ctypes.POINTER(_ProcessMemoryCounters), wintypes.DWORD,
    )
    counters = _ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        return None
    return counters.working_set, counters.peak_working_set


def resource_report(baseline, current, elapsed, cpu, active_seconds):
    result = {
        "wall_seconds": elapsed, "active_seconds": active_seconds,
        "process_cpu_seconds": cpu,
        "process_cpu_percent_of_one_core": 100 * cpu / elapsed if elapsed else None,
    }
    if baseline is not None and current is not None:
        result.update(
            working_set_before_audio_imports_bytes=baseline[0], working_set_at_end_bytes=current[0],
            peak_working_set_bytes=current[1], incremental_peak_working_set_bytes=max(0, current[1] - baseline[0]),
        )
    return result


def write_report(path, report):
    """Exclusive create. Only the CLI's explicit metadata schema is written."""
    with path.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2, allow_nan=False)
        target.write("\n")
