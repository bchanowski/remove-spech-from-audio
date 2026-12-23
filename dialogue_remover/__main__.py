"""Run the dialogue-removal worker from a terminal."""

import argparse
from pathlib import Path
import signal
import sys

from .pipeline import JobError, inspect_tracks, remove_dialogue


def progress(stage, detail):
    print(f"[{stage}] {detail}", file=sys.stderr, flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Remove spoken dialogue from a local audio or video file.")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("tracks", help="List audio stream indices")
    listing.add_argument("input", type=Path)
    removal = commands.add_parser("remove", help="Export an instrumental audio file")
    removal.add_argument("input", type=Path)
    removal.add_argument("-o", "--output", type=Path, help="WAV or MP3 output path")
    removal.add_argument("--stream", type=int, help="Audio stream index from the tracks command")
    removal.add_argument("--overwrite", action="store_true", help="Replace an existing output after export succeeds")
    removal.add_argument("--model-dir", type=Path, help="Override the local model cache directory")
    removal.add_argument(
        "--backend", choices=("auto", "cpu", "directml"), default="auto",
        help="Automatic mode prefers DirectML and falls back to CPU.",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "tracks":
            for track in inspect_tracks(args.input):
                default = " (default)" if track.default else ""
                print(f"{track.index}\t{track.codec}\t{track.channels or '?'} channels\t{track.language or 'und'}{default}")
        else:
            result = remove_dialogue(
                args.input, args.output, stream=args.stream, overwrite=args.overwrite,
                model_dir=args.model_dir, backend=args.backend, progress=progress,
            )
            print(result)
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    except (JobError, OSError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    raise SystemExit(main())
