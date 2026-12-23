"""The approved MDX instrumental model and its CPU configuration."""

import logging
import os
from pathlib import Path
from unittest.mock import patch


MODEL = "UVR-MDX-NET-Inst_HQ_3.onnx"
SAMPLE_RATE = 44100
PROVIDER = "CPUExecutionProvider"
DIRECTML = "DmlExecutionProvider"


def default_model_dir():
    cache_root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return cache_root / "TrailerDialogueRemover" / "models"


def load_directml(separator, progress):
    import onnxruntime as ort

    if DIRECTML not in ort.get_available_providers():
        progress("separate", "DirectML is unavailable. Using CPU inference.")
        separator.load_model(MODEL)
        return None

    sessions = []
    create_session = ort.InferenceSession

    def open_session(model, *, providers, sess_options):
        memory_pattern = sess_options.enable_mem_pattern
        sess_options.enable_mem_pattern = False
        sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        try:
            session = create_session(model, providers=[DIRECTML, PROVIDER], sess_options=sess_options)
        except Exception as error:
            progress("separate", f"DirectML initialization failed. Retrying on CPU. {error}")
            sess_options.enable_mem_pattern = memory_pattern
            session = create_session(model, providers=providers, sess_options=sess_options)
        else:
            if session.get_providers()[0] != DIRECTML:
                progress("separate", "DirectML did not activate. Using CPU inference.")
        sessions.append(session)
        return session

    # Audio Separator owns the session and exposes no session factory. Scope the
    # override to model loading in this single-job worker and retain the actual session.
    with patch.object(ort, "InferenceSession", open_session):
        separator.load_model(MODEL)
    if len(sessions) != 1:
        raise RuntimeError("The approved MDX configuration requires one ONNX Runtime session")
    return sessions[0]


def separate(source, work_dir, model_dir, progress, *, backend="auto", check_cancel=None):
    import onnxruntime as ort
    import torch
    from audio_separator.separator import Separator

    separator = Separator(
        log_level=logging.WARNING,
        model_file_dir=str(model_dir),
        output_dir=str(work_dir),
        output_single_stem="Instrumental",
        output_format="WAV",
        sample_rate=SAMPLE_RATE,
        use_soundfile=True,
        normalization_threshold=1.0,
    )
    separator.torch_device = torch.device("cpu")
    separator.onnx_execution_provider = [PROVIDER]
    if backend == "directml" or (backend == "auto" and DIRECTML in ort.get_available_providers()):
        session = load_directml(separator, progress)
    else:
        separator.load_model(MODEL)
        session = None
    if separator.model_instance.uses_pytorch_inference:
        raise RuntimeError("The approved MDX configuration requires ONNX Runtime inference")

    provider = session.get_providers()[0] if session else PROVIDER
    progress("separate", f"{MODEL} ({provider})")
    progress("backend", provider)
    if check_cancel:
        run_model = separator.model_instance.model_run

        def cancellable_chunk(spectrum):
            check_cancel()
            return run_model(spectrum)

        separator.model_instance.model_run = cancellable_chunk
        check_cancel()
    files = separator.separate(str(source))
    if session and session.get_providers()[0] != provider:
        progress("separate", f"Inference finished with {session.get_providers()[0]} after fallback.")
        progress("backend", session.get_providers()[0])
    if len(files) != 1:
        raise RuntimeError("MDX did not produce exactly one instrumental track")
    return work_dir / files[0]
