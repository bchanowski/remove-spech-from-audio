"""Asynchronous Qt transport for a single desktop worker."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import QObject, QProcess, Signal


class WorkerProcess(QObject):
    progress = Signal(str, str)
    completed = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_events)
        self.process.readyReadStandardError.connect(self.read_errors)
        self.process.errorOccurred.connect(self.process_error)
        self.process.finished.connect(self.finished)

    def start(self, *arguments):
        self.pending = b""
        self.errors = b""
        self.outcome = None
        try:
            self.cancel_directory = TemporaryDirectory(prefix="dialogue-cancel-")
        except OSError as error:
            self.completed.emit("error", str(error))
            return
        self.cancel_file = Path(self.cancel_directory.name) / "cancel"
        if getattr(sys, "frozen", False):
            program = Path(sys.executable).with_name("dialogue-worker.exe")
            prefix = []
        else:
            program = sys.executable
            prefix = ["-m", "dialogue_remover.desktop"]
        self.process.start(str(program), [*prefix, "--worker", "--cancel-file", str(self.cancel_file), *map(str, arguments)])

    def cancel(self):
        self.cancel_file.touch(exist_ok=True)

    def read_events(self):
        self.pending += bytes(self.process.readAllStandardOutput())
        *lines, self.pending = self.pending.split(b"\n")
        for line in lines:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event["kind"] == "progress":
                self.progress.emit(event["stage"], event["detail"])
            else:
                self.outcome = event

    def read_errors(self):
        self.errors = (self.errors + bytes(self.process.readAllStandardError()))[-4096:]

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.cancel_directory.cleanup()
            self.completed.emit("error", self.process.errorString())

    def finished(self, exit_code, _exit_status):
        self.read_events()
        self.read_errors()
        self.cancel_directory.cleanup()
        event = self.outcome
        if event and event["kind"] == "result" and exit_code == 0:
            self.completed.emit("result", event["value"])
        elif event and event["kind"] == "cancelled":
            self.completed.emit("cancelled", None)
        elif event and event["kind"] == "error":
            self.completed.emit("error", event["message"])
        else:
            detail = self.errors.decode("utf-8", errors="replace").strip()
            self.completed.emit("error", detail or f"The audio worker exited with code {exit_code}.")
