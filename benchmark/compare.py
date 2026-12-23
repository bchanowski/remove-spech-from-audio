"""Run the milestone 1 models on the same local recording."""

import argparse
from contextlib import nullcontext
import json
import math
from pathlib import Path
import shutil
import subprocess
from time import perf_counter
from unittest.mock import patch

import numpy as np
import soundfile as sf


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".benchmark"
MDX_MODEL = "UVR-MDX-NET-Inst_HQ_3.onnx"
BANDIT_SHA256 = "abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc"


def ffmpeg(*args, capture=False):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", *map(str, args)],
        check=True,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def read_audio(path):
    return sf.read(path, dtype="float32", always_2d=True)


def write_audio(path, samples, rate):
    if samples.ndim != 2 or samples.shape[1] != 2 or not np.isfinite(samples).all():
        raise ValueError(f"Invalid stereo audio for {path.name}")
    sf.write(path, samples, rate, subtype="FLOAT")


def bandit(source, output, threads, hop_seconds):
    import torch
    from bandit_infer import BanditSession
    from bandit_infer._v2 import runtime

    torch.set_num_threads(threads)
    samples, rate = read_audio(source)
    if hop_seconds == 8 and len(samples) != 8 * rate:
        raise ValueError("An unblended BandIt probe requires exactly eight seconds of audio")

    handler_factory = runtime.StandardTensorChunkedInferenceHandler

    def make_handler(**settings):
        # The pinned inference package exposes overlap only on its internal v2 handler.
        settings["hop_size_seconds"] = hop_seconds
        handler = handler_factory(**settings)
        if hop_seconds == 8:
            handler.scaled_window.fill_(1.0)
        return handler

    override = nullcontext()
    if hop_seconds != 1:
        override = patch.object(runtime, "StandardTensorChunkedInferenceHandler", make_handler)
    with override, BanditSession(
        "v2-multi",
        device="cpu",
        checkpoint_path=WORK / "models/bandit/checkpoint-multi.ckpt",
        checkpoint_sha256=BANDIT_SHA256,
    ) as session:
        stems = session.infer(np.ascontiguousarray(samples.T), sample_rate=rate)

    music_effects = np.asarray(stems["music"] + stems["effects"]).T
    speech = np.asarray(stems["speech"]).T
    if music_effects.shape != samples.shape or speech.shape != samples.shape:
        raise ValueError("BandIt stem shape does not match the decoded input")

    for label, track in {
        "bandit-music-effects": music_effects,
        "bandit-minus-dialogue": samples - speech,
        "bandit-dialogue": speech,
    }.items():
        write_audio(output / f"{label}.wav", track, rate)


def mdx(source, output):
    from audio_separator.separator import Separator

    separator = Separator(
        model_file_dir=str(WORK / "models/mdx"),
        output_dir=str(output),
        output_single_stem="Instrumental",
        output_format="WAV",
        use_soundfile=True,
        normalization_threshold=1.0,
    )
    separator.load_model(MDX_MODEL)
    paths = separator.separate(str(source))
    if len(paths) != 1:
        raise ValueError(f"Expected one MDX instrumental stem, got {paths}")
    generated = output / paths[0]
    shutil.move(generated, output / "mdx-instrumental.wav")


def listening_copies(paths, output):
    measurements = {}
    target_lufs = -23.0
    for path in paths:
        analysis = ffmpeg(
            "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-",
            capture=True,
        ).stderr
        data, _ = json.JSONDecoder().raw_decode(analysis[analysis.rindex("{"):])
        loudness, peak = float(data["input_i"]), float(data["input_tp"])
        measurements[path] = loudness, peak
        if math.isfinite(loudness) and math.isfinite(peak):
            target_lufs = min(target_lufs, loudness - peak - 1.0)

    for path, (loudness, _) in measurements.items():
        gain = target_lufs - loudness if math.isfinite(loudness) else 0.0
        ffmpeg(
            "-loglevel", "error", "-y", "-i", path, "-af", f"volume={gain:.2f}dB",
            "-ar", "48000", "-c:a", "pcm_s24le", output / path.name,
        )
    return target_lufs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="New directory for this benchmark run")
    parser.add_argument("--model", choices=("bandit", "mdx", "both"), default="both")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--threads", type=int, default=4, help="BandIt CPU threads")
    parser.add_argument(
        "--bandit-hop", type=int, choices=(1, 4, 8), default=1,
        help="Stock 1 s hop, experimental 4 s hop, or one unblended 8 s window",
    )
    args = parser.parse_args()
    if not args.source.is_file() or not math.isfinite(args.start) or args.start < 0 or args.threads < 1:
        parser.error("Choose a local file, a nonnegative start, and positive thread count")
    if args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0):
        parser.error("Duration must be positive")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    raw = output / "raw"
    raw.mkdir()
    reference = raw / "original.wav"
    trim = ["-t", args.duration] if args.duration is not None else []
    ffmpeg(
        "-loglevel", "error", "-ss", args.start, "-i", args.source.resolve(), *trim,
        "-map", "0:a:0", "-ar", "48000", "-ac", "2", "-c:a", "pcm_f32le", reference,
    )
    duration = sf.info(reference).duration
    if duration <= 0:
        raise ValueError("No audio in the selected input range")

    timings = {}
    if args.model in ("bandit", "both"):
        print("Running BandIt v2 on CPU", flush=True)
        start = perf_counter()
        bandit(reference, raw, args.threads, args.bandit_hop)
        timings["bandit"] = round(perf_counter() - start, 2)
    if args.model in ("mdx", "both"):
        print("Running MDX", flush=True)
        start = perf_counter()
        mdx_input = raw / "mdx-input.wav"
        ffmpeg("-loglevel", "error", "-i", reference, "-ar", "44100", "-c:a", "pcm_f32le", mdx_input)
        mdx(mdx_input, raw)
        timings["mdx"] = round(perf_counter() - start, 2)
        mdx_input.unlink()

    tracks = [path for path in sorted(raw.glob("*.wav")) if path.name != "bandit-dialogue.wav"]
    for path in tracks:
        info = sf.info(path)
        if info.channels != 2 or abs(info.duration - duration) > 0.02:
            raise ValueError(f"Unexpected channel count or duration for {path.name}")
    listening = output / "listen"
    listening.mkdir()
    target_lufs = listening_copies(tracks, listening)
    report = {
        "source": args.source.name,
        "start_seconds": args.start,
        "duration_seconds": duration,
        "load_and_process_seconds": timings,
        "bandit_hop_seconds": args.bandit_hop if "bandit" in timings else None,
        "bandit_cpu_threads": args.threads if "bandit" in timings else None,
        "listening_target_lufs": target_lufs,
    }
    (output / "run.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
