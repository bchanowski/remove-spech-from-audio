"""Track selection, local media conversion, and safe export."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import mdx


class JobError(Exception):
    """An error to show to the person running a job."""


@dataclass(frozen=True)
class AudioTrack:
    index: int
    codec: str
    channels: int | None
    language: str | None
    default: bool


def local_source(path):
    source = path.resolve()
    if not source.is_file():
        raise JobError(f"Input file does not exist or is not a regular file: {path}")
    return source


def run_media(tool, arguments, check_cancel=None):
    try:
        with subprocess.Popen(
            [tool, *map(str, arguments)], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as process:
            try:
                if check_cancel is None:
                    stdout, stderr = process.communicate()
                else:
                    while True:
                        check_cancel()
                        try:
                            stdout, stderr = process.communicate(timeout=0.2)
                            break
                        except subprocess.TimeoutExpired:
                            continue
            except BaseException:
                process.kill()
                process.communicate()
                raise
    except FileNotFoundError as error:
        raise JobError(f"{tool} was not found. Install FFmpeg and add its bin directory to PATH.") from error
    if process.returncode:
        detail = stderr.strip() or f"exit status {process.returncode}"
        raise JobError(f"{tool} failed: {detail}")
    return stdout


def inspect_tracks(path, check_cancel=None):
    source = local_source(path)
    output = run_media("ffprobe", [
        "-v", "error", "-protocol_whitelist", "file", "-select_streams", "a",
        "-show_entries", "stream=index,codec_name,channels:stream_disposition=default:stream_tags=language",
        "-of", "json", "-i", source,
    ], check_cancel)
    try:
        streams = json.loads(output).get("streams", [])
    except json.JSONDecodeError as error:
        raise JobError("ffprobe returned invalid track information.") from error
    tracks = [
        AudioTrack(
            index=stream["index"], codec=stream.get("codec_name", "unknown"),
            channels=stream.get("channels"), language=stream.get("tags", {}).get("language"),
            default=bool(stream.get("disposition", {}).get("default")),
        )
        for stream in streams
    ]
    if not tracks:
        raise JobError(f"The input has no audio tracks: {source.name}")
    return tracks


def select_track(tracks, index):
    if index is None:
        return next((track for track in tracks if track.default), tracks[0])
    for track in tracks:
        if track.index == index:
            return track
    options = ", ".join(str(track.index) for track in tracks)
    raise JobError(f"Stream {index} is not an audio track. Available audio stream indices: {options}.")


def check_destination(source, target, overwrite):
    if target == source or (target.exists() and source.exists() and target.samefile(source)):
        raise JobError("The output must be a different file from the input.")
    if target.is_symlink():
        raise JobError(f"Choose an output path that is not a symbolic link: {target}")
    if target.exists():
        if not target.is_file():
            raise JobError(f"The output path is not a regular file: {target}")
        if not overwrite:
            raise JobError(f"Output already exists: {target}. Choose a new path or use --overwrite.")


def ffmpeg(*arguments, check_cancel=None):
    return run_media("ffmpeg", [
        "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror", *arguments,
    ], check_cancel)


def inspect_pcm(path, expected_frames=None):
    import numpy as np
    import soundfile as sf

    with sf.SoundFile(path) as audio:
        if audio.frames == 0 or audio.channels != 2 or audio.samplerate != mdx.SAMPLE_RATE:
            raise JobError("Expected nonempty stereo audio at the MDX sample rate.")
        if expected_frames is not None and audio.frames != expected_frames:
            raise JobError("The separated audio does not match the decoded duration.")
        peak = 0.0
        for block in audio.blocks(blocksize=65536, dtype="float32"):
            if not np.isfinite(block).all():
                raise JobError("The audio contains invalid samples.")
            peak = max(peak, float(np.max(np.abs(block))))
        return audio.frames, peak


def publish(staged, source, target, overwrite):
    check_destination(source, target, overwrite)
    try:
        if overwrite:
            staged.replace(target)
        elif os.name == "nt":
            staged.rename(target)
        else:
            # POSIX rename can overwrite an existing file without warning.
            os.link(staged, target)
    except FileExistsError as error:
        raise JobError(f"Output already exists: {target}. Choose a new path or use --overwrite.") from error


def remove_dialogue(
    path, output=None, *, stream=None, overwrite=False, model_dir=None, backend="auto", progress, check_cancel=None,
):
    source = local_source(path)
    target = output or path.with_name(f"{path.stem}.instrumental.wav")
    target = target.parent.resolve() / target.name
    extension = target.suffix.lower()
    if extension not in {".wav", ".mp3"}:
        raise JobError("Choose a .wav or .mp3 output filename.")
    if not target.parent.is_dir():
        raise JobError(f"The output directory does not exist: {target.parent}")
    check_destination(source, target, overwrite)
    model_dir = (model_dir or mdx.default_model_dir()).resolve()

    progress("probe", source.name)
    tracks = inspect_tracks(source, check_cancel) if check_cancel else inspect_tracks(source)
    track = select_track(tracks, stream)
    media_options = {"check_cancel": check_cancel} if check_cancel else {}
    with TemporaryDirectory(dir=target.parent, prefix=".dialogue-export-") as staging:
        staged = Path(staging) / f"output{extension}"
        with TemporaryDirectory(prefix="dialogue-remover-") as temporary:
            work_dir = Path(temporary)
            decoded = work_dir / "decoded.wav"
            progress("decode", f"Audio stream {track.index} ({track.codec})")
            ffmpeg(
                "-protocol_whitelist", "file", "-i", source, "-map", f"0:{track.index}",
                "-map_metadata", "-1", "-map_chapters", "-1", "-ac", "2", "-ar", mdx.SAMPLE_RATE,
                "-c:a", "pcm_f32le", "-rf64", "auto", decoded, **media_options,
            )
            frames, input_peak = inspect_pcm(decoded)
            if check_cancel:
                check_cancel()
            if input_peak == 0:
                progress("separate", "The selected track is silent")
                stem, peak = decoded, input_peak
            else:
                progress("separate", "Loading the MDX model")
                try:
                    stem = mdx.separate(decoded, work_dir, model_dir, progress, backend=backend, **media_options)
                except Exception as error:
                    raise JobError(f"MDX separation failed: {error}") from error
                _, peak = inspect_pcm(stem, expected_frames=frames)

            progress("export", target.name)
            ceiling = 0.89 if extension == ".mp3" else 0.999
            gain = ["-af", f"volume={ceiling / peak:.12g}"] if peak > ceiling else []
            encoding = (
                ["-c:a", "libmp3lame", "-q:a", "2"] if extension == ".mp3"
                else ["-c:a", "pcm_s24le", "-rf64", "auto"]
            )
            ffmpeg("-i", stem, "-map", "0:a:0", "-map_metadata", "-1", *gain, *encoding, staged, **media_options)
        if check_cancel:
            check_cancel()
        publish(staged, source, target, overwrite)
    return target


def save_export(prepared, source, target, *, overwrite=False, check_cancel):
    prepared = local_source(prepared)
    source = source.resolve()
    target = target.parent.resolve() / target.name
    if target.suffix.lower() != prepared.suffix.lower():
        raise JobError(f"Use the {prepared.suffix} extension for this export.")
    check_destination(source, target, overwrite)
    check_destination(prepared, target, overwrite)
    with TemporaryDirectory(dir=target.parent, prefix=".dialogue-export-") as staging:
        staged = Path(staging) / "output"
        with prepared.open("rb") as reader, staged.open("wb") as writer:
            while block := reader.read(1024 * 1024):
                check_cancel()
                writer.write(block)
        check_cancel()
        publish(staged, source, target, overwrite)
    return target
