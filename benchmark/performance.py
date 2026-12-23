"""Measure an MDX removal job in a fresh Windows process."""

import argparse
from collections import Counter
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

from dialogue_remover import mdx, pipeline
from dialogue_remover.__main__ import progress


def peak_working_set():
    class MemoryCounters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
                "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile",
            )
        ]

    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.restype = wintypes.HANDLE
    counters = MemoryCounters()
    counters.size = ctypes.sizeof(counters)
    get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
    get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    if not get_memory(current_process(), ctypes.byref(counters), counters.size):
        raise ctypes.WinError()
    return counters.peak_working_set


def main():
    started = perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="New WAV output path")
    parser.add_argument("--model-dir", type=Path, default=Path(".benchmark/models/mdx"))
    parser.add_argument("--backend", choices=("cpu", "directml"), default="cpu")
    parser.add_argument("--device", default=0, type=int, help="DXGI adapter index for DirectML")
    parser.add_argument("--profile", action="store_true", help="Collect operator placement in a separate diagnostic run")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".wav":
        parser.error("The benchmark uses WAV so it can compare decoded output exactly")

    import onnxruntime as ort
    import soundfile as sf

    session_factory = ort.InferenceSession
    media_runner = pipeline.ffmpeg
    report_path = args.output.with_suffix(".json")
    if report_path.exists():
        parser.error(f"Report already exists: {report_path}")
    sessions = []
    timings = {}
    peak_disk_bytes = 0
    provider = "DmlExecutionProvider" if args.backend == "directml" else mdx.PROVIDER
    if provider not in ort.get_available_providers():
        parser.error(f"{provider} is unavailable in this environment")

    def initialize_session(model, *, providers, sess_options):
        if providers[0] == mdx.DIRECTML:
            providers = [(mdx.DIRECTML, {"device_id": args.device}), mdx.PROVIDER]
        if args.profile:
            sess_options.enable_profiling = True
            sess_options.profile_file_prefix = str(args.output.resolve().with_suffix(".ort-profile"))
        session = session_factory(model, providers=providers, sess_options=sess_options)
        sessions.append(session)
        return session

    def timed_media(*arguments):
        nonlocal peak_disk_bytes
        result = media_runner(*arguments)
        target = arguments[-1]
        source = arguments[arguments.index("-i") + 1]
        if target.parent.name.startswith(".dialogue-export-"):
            peak_disk_bytes = sum(item.stat().st_size for item in source.parent.iterdir()) + target.stat().st_size
        return result

    def record_progress(stage, detail):
        timings.setdefault(stage, perf_counter() - started)
        progress(stage, detail)

    print(f"Benchmark worker PID {os.getpid()}", file=sys.stderr, flush=True)
    with patch.object(ort, "InferenceSession", initialize_session), patch.object(pipeline, "ffmpeg", timed_media):
        result = pipeline.remove_dialogue(
            args.source, args.output, model_dir=args.model_dir, backend=args.backend, progress=record_progress,
        )
    elapsed = perf_counter() - started
    if len(sessions) != 1:
        raise RuntimeError("Expected one MDX inference session for non-silent input")
    session = sessions[0]
    if session.get_providers()[0] != provider:
        raise RuntimeError(f"Requested {provider}, got {session.get_providers()}")
    seconds = sf.info(result).duration
    report = {
        "pid": os.getpid(), "source": args.source.name, "seconds_audio": seconds,
        "seconds_wall": elapsed, "realtime_factor": elapsed / seconds,
        "stage_starts_seconds": timings, "peak_working_set_bytes": peak_working_set(),
        "job_peak_disk_bytes": peak_disk_bytes, "final_output_bytes": result.stat().st_size,
        "providers": session.get_providers(), "ort_version": ort.__version__,
        "dxgi_adapter": args.device if args.backend == "directml" else None,
    }
    if args.profile:
        profile_path = Path(session.end_profiling())
        events = json.loads(profile_path.read_text(encoding="utf-8"))
        report["profile_provider_events"] = dict(Counter(
            item["args"]["provider"] for item in events if "provider" in item.get("args", {})
        ))
        report["profile_path"] = str(profile_path)
    with report_path.open("x", encoding="utf-8") as report_file:
        json.dump(report, report_file, indent=2)
        report_file.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
