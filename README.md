# Trailer Dialogue Remover

Remove spoken dialogue from local audio and video files. Both Windows entry points use the approved MDX instrumental model to keep the score and effects where possible.

## Use the Windows desktop app

Open **Trailer Dialogue Remover.exe** from the [portable release folder described here](packaging/RELEASE.md). Drop a media file or use **Browse**, choose an audio track and WAV or MP3, then click **Remove dialogue**. Use **Save As** after the result is ready.

**Automatic** prefers DirectML and falls back to CPU. Choose **CPU only** in the compute device menu to force CPU processing. The app shows the provider used for the job.

To run from source or build the portable Windows x64 folder, use Python 3.13 and FFmpeg on PATH:

```powershell
python -m venv .dml-venv
.\.dml-venv\Scripts\python.exe -m pip install -r requirements-release.txt
.\.dml-venv\Scripts\python.exe -m dialogue_remover.desktop
.\packaging\build_windows.ps1
```

The build produces `dist/Trailer-Dialogue-Remover`. Keep both executables and `_internal` together. FFmpeg is a separate prerequisite and the model is downloaded on first use.

## Run the CLI

Use the tested Windows x64 Python 3.13 environment and put `ffmpeg` and `ffprobe` on PATH. The FFmpeg build needs the `libmp3lame` encoder for MP3 exports.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m dialogue_remover tracks .\trailer.mp4
.\.venv\Scripts\python.exe -m dialogue_remover remove .\trailer.mp4
.\.venv\Scripts\python.exe -m dialogue_remover remove .\trailer.mp4 --stream 2 -o .\soundtrack.mp3
```

The default export is `<name>.instrumental.wav` beside the input. The CLI uses the marked default audio track or the first available audio track. Use an index reported by `tracks` for `--stream`. WAV is stereo 24-bit PCM at 44.1 kHz. MP3 uses the same channel count and sample rate.

The first non-silent job can download the model and metadata into `%LOCALAPPDATA%\TrailerDialogueRemover\models`. Processing uses the local cache on subsequent jobs. Use `--model-dir .benchmark/models/mdx` to reuse the existing benchmark cache when available.

Press Ctrl+C to cancel. A native inference call can take a moment to return before cleanup finishes. An existing export is replaced only when `--overwrite` is passed and the new export has finished encoding. The source file stays intact.

## Select a CLI backend

The CLI also defaults to `--backend auto`. Use a separate environment to install DirectML because the CPU and DirectML wheels share the `onnxruntime` import. Both environments use the same local MDX model cache.

```powershell
python -m venv .dml-venv
.\.dml-venv\Scripts\python.exe -m pip install -r requirements-directml.txt
.\.dml-venv\Scripts\python.exe -m dialogue_remover remove .\trailer.mp4 --backend directml -o .\soundtrack-gpu.wav
```

The CLI reports the active inference provider. If DirectML is unavailable or cannot initialize, processing uses CPU inference. `--backend cpu` selects CPU explicitly in either environment.

## Project status

MDX and its DirectML output passed listening review. The CLI passed Windows checks for MP4, MOV, MKV, WAV, MP3, M4A, and FLAC. The desktop app uses the same worker pipeline for track selection, audio conversion and separation, and safe export.

- [Project plan](PROJECT_PLAN.md) covers the stack, architecture, acceptance tests, and technical risks.
- [AGENTS.md](AGENTS.md) covers repository development and verification.
- [Benchmark](benchmark/README.md) describes the local quality comparison.

Run the file-safety checks with `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
