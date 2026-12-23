# Milestone 3 performance

## Setup

Windows 11 x64, Ryzen 5 7600X, Radeon RX 9060 XT (driver 32.0.31044.16), Python 3.13.17, and the same UVR MDX-Net Inst HQ 3 checkpoint and audio pipeline approved in milestone 1. The main CPU and DirectML comparison used the same ONNX Runtime 1.24.4 DirectML wheel. The default CLI's CPU-only wheel remains pinned to ONNX Runtime 1.32.0.

The first input was the user's 159-second trailer. The second was a 125-second montage of the benchmark's three Blender audio tracks. The 477-second input was three concatenated plays of the user's trailer, used to measure longer-file resource use. All fixtures and outputs remained local.

## Timing and memory

Elapsed time covers startup inside the benchmark worker, track inspection, decoding, model load, inference, and WAV export. Each measurement used a fresh worker and model session with cached model files and normal Windows caching. The ratio is elapsed time divided by the input duration. RAM is the worker's peak working set and VRAM is sampled per-worker dedicated GPU memory. Job disk usage counts decoded audio, the instrumental intermediate, and the staged export while all three files exist.

| Input and run | Provider | Wall time | Real-time factor | RAM | VRAM | Job disk |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| User trailer, first DirectML run | DirectML | 20.88 s | 0.131 | 1.01 GiB | 1.77 GiB | 147 MiB |
| User trailer, CPU comparison | CPU | 82.92 s | 0.521 | 3.33 GiB | — | 147 MiB |
| User trailer, DirectML repeat | DirectML | 15.21 s | 0.096 | 0.98 GiB | 1.77 GiB | 147 MiB |
| Trailer montage | CPU | 63.76 s | 0.511 | 3.24 GiB | — | 115 MiB |
| Trailer montage | DirectML | 13.23 s | 0.106 | 0.91 GiB | 1.77 GiB | 115 MiB |
| Long fixture | DirectML | 35.31 s | 0.074 | 1.81 GiB | 1.77 GiB | 442 MiB |

The initial CPU-only wheel run took 403.20 s while the DirectML environment was being installed. The MDX inference loop itself took about 64 s, and most of the excess elapsed time was before model execution. The same-runtime CPU comparison puts DirectML at 4.0–5.5× faster on the user's trailer and 4.8× faster on the montage.

A separate 12-second audio run recorded 448 ONNX Runtime kernel events on `DmlExecutionProvider`. Windows reported GPU-engine activity for the same worker on the Radeon. Decoding, audio transforms, and export still use the CPU. The sampled VRAM peaks were consistent during the full inputs. Windows returned an invalid counter sample at the end of some runs, so the table uses the highest valid reading.

## Output quality and fallback

The trailer exports each contained 7,014,400 stereo frames at 44.1 kHz. Both measured −16.16 LUFS and −1.20 dBTP. The peak absolute sample difference was 8.34 × 10⁻⁷ of full scale, with 122.76 dB signal-to-residual ratio. The repeat pair produced the same measurements. On the montage, the peak difference was 9.54 × 10⁻⁷ and both outputs measured −15.81 LUFS. Compare the [CPU export](../.benchmark/performance/trailer-cpu-1.wav) and [DirectML export](../.benchmark/performance/trailer-dml-1.wav) at the same playback volume.

The owner approved the DirectML output. Automatic mode now prefers DirectML, with a CPU-only option in the desktop app. A real request for DirectML in the CPU-only environment reported `CPUExecutionProvider` and completed the export. Regression tests also cover an initialization failure followed by a CPU retry.
