# Repository instructions

## Scope and approval

- Read [PROJECT_PLAN.md](PROJECT_PLAN.md) before changing this repository. Complete the approved quality benchmark and get the owner's audio quality sign-off before UI work.
- The first release is a single-user Windows desktop app for local dialogue removal from audio and video. Protect soundtrack quality, keep effects if useful, and treat music-only extraction as a separate feature.
- Keep scope focused. Use the separation benchmark to justify new model, dependency, or runtime choices. Ask before destructive operations, publishing, pushing, or making external writes.

## Development

- Keep the desktop UI, media pipeline, and model adapter separate. The CLI and UI should use the same pipeline.
- Keep inference off the UI thread, run one job at a time, and report real progress. Track the effective backend and validate the CPU fallback.
- Treat input files as read-only. Invoke media tools with structured arguments, stage exports before publishing them, and clean up temporary files on completion, failure, and cancellation.
- Keep inputs, outputs, checkpoints, and local environments out of version control. Use generated or permitted fixtures. Record model provenance and verify terms before redistribution.
- Check installed versions and consult current documentation for dependency APIs. Pin the stack once exercised on Windows.

## Verification

- Run applicable tests and checks. Exercise real Windows UI interactions when changing the desktop flow.
- Test the supported format samples and common failure paths. Listen at matched loudness to representative trailers when changing separation or audio handling. Benchmark on the target hardware when changing inference, precision, or chunking.
- Report checks actually run, measured performance, and outstanding limitations. Update the project plan when accepted milestones or behavior change.
