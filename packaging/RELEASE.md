# Trailer Dialogue Remover for Windows

Keep the two executables and the `_internal` folder together. Open **Trailer Dialogue Remover.exe**, choose a local audio or video file, and select **Remove dialogue**. Use **Save As** to keep the result. Automatic mode prefers DirectML and falls back to CPU. The compute device menu also has a CPU-only option.

## Runtime requirements

- 64-bit Windows 11. The portable folder contains the Python runtime and dependencies.
- Install [FFmpeg](https://ffmpeg.org/download.html) separately and add its `bin` folder to PATH. Restart the app after changing PATH. You need `ffmpeg.exe`, `ffprobe.exe`, and a build with the `libmp3lame` encoder for MP3.
- The first non-silent job can download UVR MDX-Net Inst HQ 3 and its metadata. Files are cached under `%LOCALAPPDATA%\TrailerDialogueRemover\models`. With a populated cache, separation and export run offline.

The portable folder is unsigned. No installer is needed. The model weights, media, and FFmpeg binaries are distributed separately from the app folder.

## Third-party components

- [Qt for Python source](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1) and [Qt Base source](https://code.qt.io/cgit/qt/qtbase.git/tag/?h=v6.12.1) 6.12.1 are used under LGPLv3. Their DLLs are separate files in `_internal`. LGPL and GPL license texts are in `licenses`.
- [ONNX Runtime](https://github.com/microsoft/onnxruntime/tree/v1.24.4) is MIT-licensed. DirectML and the provider DLLs ship in the runtime wheel. Upstream license and notice files are in `licenses`.
- [Audio Separator](https://github.com/nomadkaraoke/python-audio-separator) is MIT-licensed. Its dependencies, including PyTorch, NumPy, SoundFile, and librosa, have their own licenses. The dependency metadata directories under `_internal` contain upstream license materials where provided by the wheels.
- The separate [MDX model](https://github.com/TRvlvr/model_repo/releases) is fetched by Audio Separator. Check the checkpoint's terms before redistributing it.

Run the app with the whole release folder. Keep the Qt DLLs replaceable. See [Qt's open-source obligations](https://www.qt.io/development/open-source-lgpl-obligations) for redistribution requirements.
