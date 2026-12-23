# Project plan

Status — desktop milestone built and verified on the target Windows 11 PC. The [model comparison](benchmark/RESULTS.md) led to owner approval of MDX, and the [performance comparison](benchmark/PERFORMANCE.md) verified automatic DirectML on the RX 9060 XT and the CPU fallback. A separate clean Windows installation remains untested.

## First release

- A single Windows desktop window for one file at a time. Drag in a file or browse for it, choose an audio track if there are several, start processing, then save the result. Show the current phase, provide Cancel, and explain recoverable errors in the window.
- Prioritize making speech unintelligible while keeping the score smooth and recognizable. Effects may remain. Test what happens to singing and document the chosen model’s behavior. A music-only export is a possible follow-up.
- Validate MP4, MOV, MKV, WAV, MP3, M4A, and FLAC using representative codecs. Accept other inputs when the installed FFmpeg build can decode their audio. Use stereo WAV as the default output and offer MP3 for smaller files. Test mono inputs and surround-to-stereo conversion.
- Process locally with offline operation after a one-time model download. Keep temporary data on disk only as needed and leave the input file intact. Use 2–3 minute trailers as the primary workload and test one longer recording before release.

## Recommended stack

| Component | Proposal and trade-off |
| --- | --- |
| Platform | Windows 11 x64 desktop. Python 3.13 is the verified build environment. The portable folder includes its Python runtime. |
| Interface | PySide6 Qt Widgets, with a native file picker and Save As dialog, and a separate worker process. [Qt for Python QProcess docs](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QProcess.html) |
| Media | FFprobe for audio track metadata and FFmpeg for decoding, resampling, downmixing, and final export. This gives broad format coverage with one external dependency. Supported codecs depend on the exact build. Both executables are present on PATH. [FFprobe documentation](https://ffmpeg.org/ffprobe.html) · [FFmpeg documentation](https://ffmpeg.org/ffmpeg-all.html) |
| Separation | The owner selected UVR MDX-Net Inst HQ 3 after comparing it with BandIt on trailer audio. Use the instrumental stem through the local `audio-separator` package. The model can also attenuate singing or leave some spoken dialogue. [Audio Separator project](https://github.com/nomadkaraoke/python-audio-separator) |
| Acceleration | Automatic mode prefers DirectML with CPU fallback. The owner approved the DirectML output after validation on the RX 9060 XT. The UI offers a CPU-only override. [ONNX Runtime DirectML documentation](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html) |
| Setup | Use an isolated environment and pin the verified Python dependencies, model revision, and FFmpeg build after benchmarking. Start with a documented source launch. Package a Windows app folder after the pipeline and UI pass the release checks. |

## Architecture

1. **Desktop window.** Collect a local file, audio track, and output choice. Start a Python worker subprocess and use Qt process events to display progress and keep the window responsive. The same worker is runnable from a CLI for development and tests.
2. **Worker.** Own the job from probe to export. Accept only local files, invoke FFmpeg with explicit arguments, and decode the selected track to the model’s required PCM format. Report real phases. The desktop process sends a cancellation request through a private marker file, and the worker checks it between inference chunks and during FFmpeg jobs. A completed desktop result stays in private temporary storage until Save As publishes it at the chosen destination.
3. **Separator.** Keep model and runtime specifics in one module that takes decoded audio and returns the MDX instrumental output. Use the selected model’s supported chunking if needed and check joins for clicks or level changes. Record the actual backend and any CPU fallback.
4. **Export.** Preserve the decoded track duration and stereo image where applicable. Check for invalid samples and clipping, then encode WAV or MP3. Stage the export beside the destination and publish it only on successful completion. Ask before replacing an existing destination and reject any destination that resolves to the input file.

Keep the UI, worker pipeline, and selected separator as the main code boundaries. Use a single local model cache with a pinned source and a one-time download. Keep model assets out of Git.

## Milestones and acceptance tests

| Milestone | Done when |
| --- | --- |
| 1. Quality proof | Compare the two candidates on several short excerpts and at least one full MP4 trailer. Include speech over quiet score, dialogue over loud music, reverb, heavy effects, singing, and a speech-free control. Use allowed local samples and one controlled mix with known stems. At matched playback loudness, score speech intelligibility and changes to music separately. Advance once the owner accepts the result on representative trailers. If both candidates miss, revisit model choice before building the UI. |
| 2. CLI and file handling | Process the supported input examples into playable WAV and MP3. Check expected duration against decoded audio, allowing encoder padding where applicable. Cover mono, stereo, surround, multiple audio tracks, corrupt media, media without audio, Unicode paths, and an existing destination. Verify that errors and cancellation preserve source files and leave no partial final output. |
| 3. Performance | On the target PC, measure cold and repeat runs on 2–3 minute trailers. Record wall time, elapsed time divided by media duration, peak RAM and VRAM where available, and actual provider. Aim for GPU processing in less than the trailer’s duration as a provisional target. Enable GPU by default only when it is reproducibly faster and the output passes the listening checks. Verify a CPU-only run and measure one longer file for memory and disk usage. |
| 4. Desktop workflow and release | Verify drag and drop, file picker, track selection, progress, cancel, error recovery, and Save As in the running Windows app. Complete a first-run model setup, then process a file offline. Verify the packaged folder on a clean Windows environment, including dependency notices and graceful behavior if GPU support is unavailable. |

## Risks and dependencies

| Risk | How to resolve it |
| --- | --- |
| Speech overlaps the score, with effects and reverb in the same regions | Use trailer listening tests as the primary quality gate. Record residual words, pumping, warbling, transients, and treatment of singing. The controlled mix provides a reference for judging damage to music. |
| Model licensing and checkpoint availability vary | Check each checkpoint’s source, terms, and availability separately from the inference code. Verify rights before bundling assets, including the chosen FFmpeg build and Qt distribution, and include required notices. |
| Driver, Python, wheel, or model incompatibility | Confirm Windows version, GPU driver, VRAM, and runtime combinations at the first milestone. Pin the working combination and document the CPU route. Benchmark actual GPU work rather than relying on provider detection. |
| Stereo conversion affects surround mixes and language tracks vary | Show the selected track and default to the marked default audio track or the first available one. Test mono and 5.1 as well as stereo. |
| Long files, cancellation, and disk usage | Measure a longer file, use supported windowed inference if needed, make progress and failure actionable, and test that cancellation and disk errors leave no partial export. |

## Desktop release verification

- The native packaged window opened, selected the marked default track, ran automatic DirectML inference, and opened its Save As dialog. Qt integration checks exercised drag and drop, alternate track selection, CPU-only mode, Unicode Save As, MP3, compact layout, cancellation and cleanup, and recovery after selecting a file without audio.
- The first-run packaged worker downloaded the model into an empty cache. The final package then passed cached export and cancellation checks from an isolated working directory with Python removed from PATH and network access blocked for the worker. Both DirectML WAV and CPU-only MP3 exports decoded to the expected duration.
- The unsigned portable Windows x64 folder includes the application, Python runtime, and dependency notices. FFmpeg and the model are separate from the bundle. Build instructions and prerequisites are in the [README](README.md) and [release notes](packaging/RELEASE.md).
