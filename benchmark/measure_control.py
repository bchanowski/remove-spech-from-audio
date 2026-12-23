"""Estimate how much of each known source remains in a controlled mix."""

import argparse
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf


def decibels(amplitude_ratio):
    return 20 * np.log10(max(abs(amplitude_ratio), 1e-12))


def read_output(path, rate):
    pcm = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0",
            "-ac", "2", "-ar", str(rate), "-f", "f32le", "-",
        ],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(pcm, dtype="<f4").reshape(-1, 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bed", type=Path, help="Aligned stereo music and effects reference WAV")
    parser.add_argument("voice", type=Path, help="Aligned stereo dialogue reference WAV")
    parser.add_argument("output", nargs="+", type=Path, help="Raw separation outputs or original mixture")
    args = parser.parse_args()

    bed, rate = sf.read(args.bed, always_2d=True)
    voice, voice_rate = sf.read(args.voice, always_2d=True)
    if rate != voice_rate or bed.shape != voice.shape or bed.shape[1] != 2:
        parser.error("The reference tracks must have the same stereo shape and sample rate")

    speech_active = np.any(voice != 0, axis=1)
    references = np.column_stack((bed[speech_active].ravel(), voice[speech_active].ravel()))
    if np.linalg.matrix_rank(references) != 2:
        parser.error("The speech-active interval must contain independent speech and bed signals")

    for path in args.output:
        samples = read_output(path, rate)
        if abs(len(samples) - len(bed)) > int(0.02 * rate):
            parser.error(f"{path} and the reference tracks must have matching durations")
        shared_frames = min(len(samples), len(bed))
        output = samples[:shared_frames][speech_active[:shared_frames]].ravel()
        aligned = references[:len(output)]
        coefficients, _, _, _ = np.linalg.lstsq(aligned, output, rcond=None)
        residual = output - aligned @ coefficients
        residual_ratio = np.linalg.norm(residual) / np.linalg.norm(aligned[:, 0])
        print(
            f"{path.name}: bed {decibels(coefficients[0]):+.2f} dB, "
            f"coherent speech {decibels(coefficients[1]):+.2f} dB, "
            f"unmatched signal relative to bed {decibels(residual_ratio):+.2f} dB"
        )


if __name__ == "__main__":
    main()
