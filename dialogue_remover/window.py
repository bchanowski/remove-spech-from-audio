"""The Windows desktop interface for one audio job at a time."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from .worker_process import WorkerProcess


THEME = """
QWidget { background: #101721; color: #e9f1fb; }
QLabel { background: transparent; }
QLabel#title { font-size: 30px; font-weight: 650; color: #f5f8ff; }
QLabel#fileName { font-size: 17px; font-weight: 600; }
QLabel#fileHint, QLabel#backend, QLabel#status { color: #b0bfd1; }
QLabel#status[error="true"] { color: #ffbab1; }
QFrame#dropArea { background: #182332; border: 1px dashed #566d87; border-radius: 12px; }
QFrame#dropArea[hover="true"] { background: #20374a; border: 1px dashed #78ead9; }
QPushButton, QComboBox { background: #243247; border: 1px solid #53677f; border-radius: 7px;
    min-height: 34px; padding: 1px 12px; }
QPushButton:hover, QComboBox:hover { background: #30425a; }
QPushButton:focus, QComboBox:focus { border: 2px solid #9deee3; }
QPushButton#primary { background: #82e1d1; color: #0c202a; border-color: #82e1d1; font-weight: 650; }
QPushButton#primary:hover { background: #a7f1e4; }
QPushButton#primary:focus { border: 2px solid #ffffff; }
QPushButton#primary[secondary="true"] { background: #243247; color: #e9f1fb; border-color: #53677f; }
QPushButton#primary[secondary="true"]:disabled { background: #1d2737; color: #8d9cb0; border-color: #354357; }
QPushButton:disabled, QComboBox:disabled, QPushButton#primary:disabled {
    background: #1d2737; color: #8d9cb0; border-color: #354357; }
QComboBox QAbstractItemView { background: #243247; selection-background-color: #34685f;
    selection-color: #ffffff; border: 1px solid #6b819a; }
QProgressBar { background: #26364a; border: none; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: #82e1d1; border-radius: 3px; }
"""


class MainWindow(QWidget):
    def __init__(self, model_dir=None):
        super().__init__()
        self.setWindowTitle("Trailer Dialogue Remover")
        self.setMinimumSize(500, 460)
        self.resize(685, 480)
        self.setAcceptDrops(True)
        self.model_dir = model_dir
        self.source = None
        self.prepared = None
        self.saved = None
        self.scratch = None
        self.operation = None
        self.cancelling = False
        self.closing = False

        self.worker = WorkerProcess(self)
        self.worker.progress.connect(self.on_progress)
        self.worker.completed.connect(self.on_completed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(14)

        title = QLabel(self.windowTitle(), objectName="title")
        layout.addWidget(title)

        self.drop_area = QFrame(objectName="dropArea")
        drop_layout = QVBoxLayout(self.drop_area)
        drop_layout.setContentsMargins(18, 12, 18, 12)
        drop_layout.setSpacing(7)
        self.file_name = QLabel("Drop an audio or video file here", objectName="fileName")
        self.file_name.setTextFormat(Qt.TextFormat.PlainText)
        self.file_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_name.setWordWrap(True)
        drop_layout.addWidget(self.file_name)
        self.file_hint = QLabel("MP4, MOV, MKV, WAV, MP3, M4A, FLAC and more", objectName="fileHint")
        self.file_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_hint.setWordWrap(True)
        drop_layout.addWidget(self.file_hint)
        self.browse = QPushButton("&Browse…")
        self.browse.clicked.connect(self.choose_source)
        drop_layout.addWidget(self.browse, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.drop_area)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(7)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.tracks = QComboBox()
        self.backend = QComboBox()
        self.backend.addItem("Automatic (DirectML → CPU)", "auto")
        self.backend.addItem("CPU only", "cpu")
        self.format = QComboBox()
        self.format.addItem("WAV · lossless", ".wav")
        self.format.addItem("MP3 · smaller file", ".mp3")
        for caption, control in (("Audio &track", self.tracks), ("Compute &device", self.backend), ("Output &format", self.format)):
            label = QLabel(caption)
            label.setBuddy(control)
            control.setAccessibleName(caption.replace("&", ""))
            form.addRow(label, control)
        layout.addLayout(form)

        self.backend_status = QLabel(objectName="backend")
        self.backend_status.hide()
        layout.addWidget(self.backend_status)
        self.status = QLabel("Choose a file to get started.", objectName="status")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status.setMinimumHeight(30)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName("Job in progress")
        self.bar.hide()
        layout.addWidget(self.bar)
        layout.addStretch()

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.cancel_button = QPushButton("&Cancel")
        self.cancel_button.clicked.connect(self.cancel)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        self.open_button = QPushButton("&Open file")
        self.open_button.clicked.connect(self.open_saved)
        actions.addWidget(self.open_button)
        self.remove_button = QPushButton("&Remove dialogue", objectName="primary")
        self.remove_button.clicked.connect(self.remove)
        actions.addWidget(self.remove_button)
        self.save_button = QPushButton("&Save As…", objectName="primary")
        self.save_button.clicked.connect(self.save)
        actions.addWidget(self.save_button)
        layout.addLayout(actions)
        self.refresh()
        self.browse.setFocus()

    def set_status(self, text, *, error=False):
        self.status.setText(text)
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def refresh(self):
        busy = self.operation is not None
        for control in (self.browse, self.backend, self.format):
            control.setEnabled(not busy)
        self.tracks.setEnabled(not busy and self.tracks.count() > 0)
        self.remove_button.setEnabled(not busy and self.tracks.count() > 0)
        self.remove_button.setProperty("secondary", self.prepared is not None)
        self.remove_button.style().unpolish(self.remove_button)
        self.remove_button.style().polish(self.remove_button)
        self.save_button.setVisible(self.prepared is not None)
        self.save_button.setEnabled(not busy and self.prepared is not None)
        self.open_button.setVisible(self.saved is not None)
        self.open_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.cancel_button.setEnabled(busy and not self.cancelling)
        self.bar.setVisible(busy)

    @staticmethod
    def dropped_path(event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = Path(urls[0].toLocalFile())
            if path.is_file():
                return path
        return None

    def highlight_drop(self, active):
        self.drop_area.setProperty("hover", active)
        self.drop_area.style().unpolish(self.drop_area)
        self.drop_area.style().polish(self.drop_area)

    def dragEnterEvent(self, event):
        if self.operation is None and self.dropped_path(event):
            self.highlight_drop(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.highlight_drop(False)
        event.accept()

    def dropEvent(self, event):
        self.highlight_drop(False)
        if self.operation is None and (path := self.dropped_path(event)):
            event.acceptProposedAction()
            self.select_source(path)

    def choose_source(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose an audio or video file", str(self.source.parent) if self.source else "",
            "Media files (*.mp4 *.mov *.mkv *.webm *.wav *.mp3 *.m4a *.flac *.ogg *.aac);;All files (*)",
        )
        if path:
            self.select_source(Path(path))

    def discard_preview(self):
        self.prepared = None
        self.saved = None
        if self.scratch:
            self.scratch.cleanup()
            self.scratch = None

    def select_source(self, path):
        if self.operation is not None:
            return
        self.discard_preview()
        self.source = path.resolve()
        self.file_name.setText(self.source.name)
        self.file_name.setToolTip(str(self.source))
        self.file_hint.hide()
        self.backend_status.hide()
        self.tracks.clear()
        self.start("tracks", "Reading audio tracks…", self.source)

    def start(self, operation, status, *args):
        self.operation = operation
        self.cancelling = False
        self.set_status(status)
        self.refresh()
        self.worker.start(operation, *args)

    def remove(self):
        self.discard_preview()
        self.backend_status.hide()
        try:
            self.scratch = TemporaryDirectory(prefix="dialogue-desktop-")
        except OSError as error:
            self.set_status(str(error), error=True)
            self.refresh()
            return
        output = Path(self.scratch.name) / f"instrumental{self.format.currentData()}"
        options = ["--model-dir", self.model_dir] if self.model_dir else []
        self.start(
            "remove", "Preparing audio…", self.source, output, "--stream", self.tracks.currentData(),
            "--backend", self.backend.currentData(), *options,
        )

    def save(self):
        extension = self.prepared.suffix
        suggestion = self.saved or self.source.with_name(f"{self.source.stem}.instrumental{extension}")
        selected, _ = QFileDialog.getSaveFileName(
            self, "Save processed audio", str(suggestion), f"{extension[1:].upper()} audio (*{extension})",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return
        target = Path(selected)
        if not target.suffix:
            target = target.with_suffix(extension)
        if target.resolve() == self.source:
            self.set_status("Choose a different file from the original.", error=True)
            return
        overwrite = False
        if target.exists():
            answer = QMessageBox.question(
                self, "Replace existing output?", f"Replace {target.name} with the processed audio?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            overwrite = True
        options = ["--overwrite"] if overwrite else []
        self.start("save", "Saving audio…", self.source, self.prepared, target, *options)

    def open_saved(self):
        if self.saved and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.saved))):
            self.set_status(f"Windows could not open {self.saved}.", error=True)

    def cancel(self):
        if self.operation is not None and not self.cancelling:
            try:
                self.worker.cancel()
            except OSError as error:
                self.set_status(f"Could not cancel: {error}", error=True)
                return
            self.cancelling = True
            self.set_status("Cancelling…")
            self.refresh()

    def on_progress(self, stage, detail):
        if self.cancelling:
            return
        if stage == "backend":
            backend = "DirectML GPU" if detail == "DmlExecutionProvider" else "CPU"
            self.backend_status.setText(f"Processing device: {backend}")
            self.backend_status.show()
            self.set_status("Removing dialogue…")
        elif stage == "separate" and "Loading" in detail:
            self.set_status("Loading MDX model. First use may download the model files.")
        elif stage == "separate" and ("fallback" in detail or "CPU" in detail and "(" not in detail):
            self.set_status(detail)
        else:
            phases = {"probe": "Reading media…", "decode": "Decoding audio…", "export": "Encoding audio…"}
            self.set_status(phases.get(stage, "Removing dialogue…"))

    def on_completed(self, kind, value):
        operation, self.operation = self.operation, None
        self.cancelling = False
        if operation == "remove" and kind != "result":
            self.discard_preview()
        if self.closing:
            self.close()
            return
        if kind == "error":
            self.set_status(value, error=True)
        elif kind == "cancelled":
            self.set_status("Cancelled. You can try again.")
        elif operation == "tracks":
            default_index = 0
            for index, track in enumerate(value):
                language = track["language"] or "und"
                label = f"Track {index + 1} · {language} · {track['codec'].upper()}"
                if track["channels"]:
                    label += f" · {track['channels']} ch"
                self.tracks.addItem(label, track["index"])
                if track["default"] and not any(item["default"] for item in value[:index]):
                    default_index = index
            self.tracks.setCurrentIndex(default_index)
            self.set_status("Ready to remove dialogue.")
        elif operation == "remove":
            self.prepared = Path(value)
            self.save_button.setText(f"&Save {self.prepared.suffix[1:].upper()} As…")
            self.set_status("Audio is ready to save.")
        elif operation == "save":
            self.saved = Path(value)
            self.set_status(f"Saved to {self.saved}")
        self.refresh()

    def closeEvent(self, event):
        if self.operation:
            self.closing = True
            self.cancel()
            event.ignore()
        else:
            self.discard_preview()
            event.accept()


def main(argv):
    parser = argparse.ArgumentParser(description="Remove spoken dialogue from a local audio or video file.")
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("--model-dir", type=Path, help="Override the local model cache directory")
    args = parser.parse_args(argv)
    app = QApplication([])
    app.setApplicationName("Trailer Dialogue Remover")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(THEME)
    window = MainWindow(args.model_dir)
    window.show()
    if args.input:
        window.select_source(args.input)
    return app.exec()
