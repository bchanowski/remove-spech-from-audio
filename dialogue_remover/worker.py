"""Run one desktop job and send newline-delimited progress and result events."""

import argparse
from contextlib import redirect_stdout
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .pipeline import inspect_tracks, remove_dialogue, save_export


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--cancel-file", type=Path)
    commands = parser.add_subparsers(dest="operation", required=True)
    tracks = commands.add_parser("tracks")
    tracks.add_argument("source", type=Path)
    remove = commands.add_parser("remove")
    remove.add_argument("source", type=Path)
    remove.add_argument("output", type=Path)
    remove.add_argument("--stream", type=int, required=True)
    remove.add_argument("--backend", choices=("auto", "cpu"), default="auto")
    remove.add_argument("--model-dir", type=Path)
    save = commands.add_parser("save")
    save.add_argument("source", type=Path)
    save.add_argument("prepared", type=Path)
    save.add_argument("output", type=Path)
    save.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)

    stdout = sys.stdout

    def send(kind, **payload):
        print(json.dumps({"kind": kind, **payload}), file=stdout, flush=True)

    def check_cancel():
        if args.cancel_file and args.cancel_file.exists():
            raise KeyboardInterrupt

    try:
        with redirect_stdout(sys.stderr):
            if args.operation == "tracks":
                result = [asdict(track) for track in inspect_tracks(args.source, check_cancel)]
            elif args.operation == "remove":
                result = str(remove_dialogue(
                    args.source, args.output, stream=args.stream, model_dir=args.model_dir,
                    backend=args.backend, check_cancel=check_cancel,
                    progress=lambda stage, detail: send("progress", stage=stage, detail=detail),
                ))
            else:
                result = str(save_export(
                    args.prepared, args.source, args.output, overwrite=args.overwrite, check_cancel=check_cancel,
                ))
        send("result", value=result)
        return 0
    except KeyboardInterrupt:
        send("cancelled")
        return 130
    except Exception as error:
        send("error", message=str(error) or type(error).__name__)
        return 1
