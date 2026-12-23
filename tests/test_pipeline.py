import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dialogue_remover import pipeline


class FileSafetyTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.root / "source.wav"
        self.target = self.root / "result.wav"
        self.source.write_bytes(b"source")

    def test_input_path_rejected_even_with_overwrite(self):
        with self.assertRaisesRegex(pipeline.JobError, "different file"):
            pipeline.remove_dialogue(self.source, self.source, overwrite=True, progress=lambda *_: None)
        self.assertEqual(self.source.read_bytes(), b"source")

    def test_input_alias_rejected_even_with_overwrite(self):
        try:
            os.link(self.source, self.target)
        except PermissionError as error:
            self.skipTest(f"Hard links are unavailable in this test directory: {error}")
        with self.assertRaisesRegex(pipeline.JobError, "different file"):
            pipeline.remove_dialogue(self.source, self.target, overwrite=True, progress=lambda *_: None)
        self.assertEqual(self.source.read_bytes(), b"source")

    def test_created_destination_is_preserved(self):
        track = pipeline.AudioTrack(0, "pcm", 2, None, False)

        def encode(*arguments):
            arguments[-1].write_bytes(b"staged")
            if arguments[-1].parent.name.startswith(".dialogue-export-"):
                self.target.write_bytes(b"other job")

        with (
            patch.object(pipeline, "inspect_tracks", return_value=[track]),
            patch.object(pipeline, "inspect_pcm", return_value=(44100, 0.0)),
            patch.object(pipeline, "ffmpeg", side_effect=encode),
            self.assertRaisesRegex(pipeline.JobError, "already exists"),
        ):
            pipeline.remove_dialogue(self.source, self.target, progress=lambda *_: None)
        self.assertEqual(self.target.read_bytes(), b"other job")
        self.assertFalse(list(self.root.glob(".dialogue-export-*")))

    def test_cancelled_save_keeps_the_prepared_and_previous_files(self):
        prepared = self.root / "prepared.wav"
        prepared.write_bytes(b"a" * (1024 * 1024 + 1))
        self.target.write_bytes(b"previous result")
        cancel = Mock(side_effect=[None, KeyboardInterrupt()])
        with self.assertRaises(KeyboardInterrupt):
            pipeline.save_export(prepared, self.source, self.target, overwrite=True, check_cancel=cancel)
        self.assertEqual(prepared.stat().st_size, 1024 * 1024 + 1)
        self.assertEqual(self.target.read_bytes(), b"previous result")
        self.assertEqual(self.source.read_bytes(), b"source")
        self.assertFalse(list(self.root.glob(".dialogue-export-*")))

    def test_failed_or_cancelled_export_preserves_original_files(self):
        track = pipeline.AudioTrack(0, "pcm", 2, None, False)
        for failure in (pipeline.JobError("encode failed"), KeyboardInterrupt()):
            for existing in (False, True):
                with self.subTest(failure=type(failure), existing=existing):
                    target = self.root / f"{type(failure).__name__}-{existing}.wav"
                    if existing:
                        target.write_bytes(b"previous result")
                    temporary = []

                    def encode(*arguments):
                        output = arguments[-1]
                        temporary.append(output.parent)
                        output.write_bytes(b"incomplete")
                        if output.parent.name.startswith(".dialogue-export-"):
                            raise failure

                    with (
                        patch.object(pipeline, "inspect_tracks", return_value=[track]),
                        patch.object(pipeline, "inspect_pcm", return_value=(44100, 0.0)),
                        patch.object(pipeline, "ffmpeg", side_effect=encode),
                        self.assertRaises(type(failure)),
                    ):
                        pipeline.remove_dialogue(self.source, target, overwrite=existing, progress=lambda *_: None)
                    self.assertEqual(self.source.read_bytes(), b"source")
                    if existing:
                        self.assertEqual(target.read_bytes(), b"previous result")
                    else:
                        self.assertFalse(target.exists())
                    self.assertTrue(all(not path.exists() for path in temporary))
