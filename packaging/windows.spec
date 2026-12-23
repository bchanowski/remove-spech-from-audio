# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata


root = Path(SPECPATH).parent
data = collect_data_files("audio_separator")
data += collect_data_files("PySide6", subdir="LICENSES")
data += collect_data_files("shiboken6", subdir="LICENSES")
data += copy_metadata("audio-separator", recursive=True)
for package in ("onnxruntime-directml", "PySide6-Essentials", "shiboken6"):
    data += copy_metadata(package)

analysis = Analysis(
    [str(root / "packaging" / "entry.py")],
    pathex=[str(root)],
    binaries=collect_dynamic_libs("onnxruntime") + collect_dynamic_libs(
        "torchvision", search_patterns=["*.dll", "*.pyd"],
    ),
    datas=data,
    hiddenimports=["audio_separator.separator.architectures.mdx_separator", "librosa.core.audio"],
    excludes=["matplotlib", "IPython", "pytest", "tkinter"],
)
archive = PYZ(analysis.pure)
desktop = EXE(
    archive, analysis.scripts, [], exclude_binaries=True,
    name="Trailer Dialogue Remover", console=False, upx=False,
)
worker = EXE(
    archive, analysis.scripts, [], exclude_binaries=True,
    name="dialogue-worker", console=True, hide_console="hide-early", upx=False,
)
release = COLLECT(
    desktop, worker, analysis.binaries, analysis.datas,
    name="Trailer-Dialogue-Remover", upx=False,
)
