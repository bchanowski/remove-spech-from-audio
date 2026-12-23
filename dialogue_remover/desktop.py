"""Launch the desktop window or its isolated file-processing worker."""

import sys


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--worker":
        from .worker import main as run_worker

        return run_worker(args[1:])

    from .window import main as run_window

    return run_window(args)


if __name__ == "__main__":
    raise SystemExit(main())
