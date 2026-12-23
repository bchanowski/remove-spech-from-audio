# Dialogue-removal benchmark

Run the same input through BandIt v2 Multi and UVR MDX-Net Inst HQ 3. BandIt produces two candidates, music plus effects and the original mix minus estimated dialogue. MDX produces its instrumental stem. The runner writes lossless copies with matched integrated loudness for listening and retains the raw tracks for measurement.

See [the benchmark results](RESULTS.md) for timings, speech checks, and playback.

## Set up on Windows

From the project directory, with FFmpeg on PATH:

```powershell
python -m venv .benchmark-venv
.\.benchmark-venv\Scripts\python.exe -m pip install -r benchmark/requirements.txt
New-Item -ItemType Directory -Force .benchmark/media, .benchmark/models/bandit, .benchmark/models/mdx
```

- Download [BandIt v2 Multi `checkpoint-multi.ckpt`](https://zenodo.org/records/12701995) to `.benchmark/models/bandit`. The runner verifies the published checkpoint's SHA-256 using the pinned [inference registry](https://github.com/openmirlab/bandit-infer/tree/96ea0ec12aeb444f379c2f5145fb8ee58b58cf19). The weights are CC BY-SA 4.0.
- Download [UVR-MDX-NET-Inst_HQ_3.onnx](https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-MDX-NET-Inst_HQ_3.onnx) to `.benchmark/models/mdx`. Audio Separator can populate the accompanying UVR metadata on first use. To populate it manually, save [download_checks.json](https://raw.githubusercontent.com/TRvlvr/application_data/main/filelists/download_checks.json), [VR metadata](https://raw.githubusercontent.com/TRvlvr/application_data/main/vr_model_data/model_data_new.json) as `vr_model_data.json`, and [MDX metadata](https://raw.githubusercontent.com/TRvlvr/application_data/main/mdx_model_data/model_data_new.json) as `mdx_model_data.json` into the same directory. Redistribution terms for this checkpoint still need confirmation.

## Run

```powershell
.\.benchmark-venv\Scripts\python.exe benchmark/compare.py .benchmark/media/sintel.mp4 .benchmark/sintel --bandit-hop 4 --threads 6
```

The runner takes the first audio track, decodes it to stereo, and supplies each model with audio at its native rate. Use `--start` and `--duration` in seconds for excerpts, or `--model bandit` or `--model mdx` to isolate dependency or model issues. Each invocation needs a fresh output directory. `run.json` records actual audio duration and wall times including model load and raw output. Use `listen` for playback and `raw` for measurements.

BandIt defaults to the published one-second hop between eight-second windows. On CPU this can take many minutes per trailer. Pass `--bandit-hop 4` to reproduce the lower-overlap full comparison. Pass `--bandit-hop 8 --duration 8` for a single unblended window on an excerpt.

## Listening protocol

Replay the same region from the original and the three matched outputs. Score dialogue as intelligible, faint fragments, or unintelligible. Score the score and effects independently for missing elements, changed stereo image, pumping, warbling, and rough transitions. Pay particular attention to overlapping words, reverb, and the speech-free control. Use the best score-preserving output that meets the dialogue requirement. One-model runs produce listening copies matched within that run.

The trailer fixtures are [Sintel](https://durian.blender.org/download/) ([480p trailer MP4](https://download.blender.org/durian/trailer/sintel_trailer-480p.mp4)), [Tears of Steel](https://mango.blender.org/production/tears-of-steel-teaser/) ([teaser MP4 archive](https://download.blender.org/demo/movies/tears-of-steel_teaser.mp4.zip)), and [Big Buck Bunny](https://peach.blender.org/2008/03/trailer/) ([trailer MOV](https://download.blender.org/peach/trailer/trailer_480p.mov)) as a speech-free baseline. The Blender Foundation created these open movies under CC BY 3.0. The singing check uses a local excerpt of [*I Move On (Sintel's Song)*](https://www.janmorgenstern.com/2010/10/%E2%80%9Csintel%E2%80%9D-%E2%80%93-complete-score-now-available-for-download/), composed by Jan Morgenstern and performed by Helena Fix. Keep fixtures and outputs local. Add a representative 2–3 minute trailer when available.

## Controlled mix

Generate a 22-second fixture with known speech and background stems from the Big Buck Bunny trailer and an installed Windows voice. The voice can differ between machines.

```powershell
.\benchmark\make_control.ps1 -Trailer .benchmark/media/big-buck-bunny.mov
.\.benchmark-venv\Scripts\python.exe benchmark/compare.py .benchmark/control-fixture/mix.wav .benchmark/control --bandit-hop 4 --threads 6
.\.benchmark-venv\Scripts\python.exe benchmark/measure_control.py .benchmark/control-fixture/bed.wav .benchmark/control-fixture/voice.wav .benchmark/control/raw/original.wav .benchmark/control/raw/mdx-instrumental.wav .benchmark/control/raw/bandit-music-effects.wav .benchmark/control/raw/bandit-minus-dialogue.wav
```

The measurement fits both aligned reference waveforms simultaneously over the speech-active samples. It estimates the gain of the component that matches each reference and reports energy that matches neither. Use this to supplement listening. Distorted speech can remain even when little of it still matches the reference waveform.

## Measure performance on Windows

The [milestone 3 results](PERFORMANCE.md) cover the Radeon benchmark, output parity, and resource use.

Install the matching [CPU or DirectML requirements](../README.md#select-a-cli-backend) in separate environments. The DirectML environment can benchmark both providers on the same runtime version. Run the jobs sequentially and use a new output name per run.

```powershell
.\.dml-venv\Scripts\python.exe -m benchmark.performance .\trailer.m4a .benchmark/trailer-cpu.wav --backend cpu
.\.dml-venv\Scripts\python.exe -m benchmark.performance .\trailer.m4a .benchmark/trailer-gpu.wav --backend directml
```

The harness uses the production media pipeline and writes a WAV plus a JSON report with elapsed time, real-time factor, active providers, peak process working set, and concurrent job file size. Run a short diagnostic with `--profile` in a separate process to verify provider placement. Profile records can add overhead. For GPU memory, sample the Windows `GPU Process Memory` counters for the worker PID printed at startup.
