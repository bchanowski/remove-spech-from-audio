import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from dialogue_remover import mdx


class DirectMLTests(unittest.TestCase):
    def test_unavailable_directml_loads_cpu_model(self):
        runtime = SimpleNamespace(get_available_providers=lambda: [mdx.PROVIDER])
        separator = Mock()
        progress = Mock()
        with patch.dict(sys.modules, onnxruntime=runtime):
            self.assertIsNone(mdx.load_directml(separator, progress))
        separator.load_model.assert_called_once_with(mdx.MODEL)
        self.assertIn("Using CPU", progress.call_args.args[1])

    def test_directml_initialization_failure_retries_cpu(self):
        configured = []
        options = SimpleNamespace(enable_mem_pattern=True, execution_mode="default")
        cpu_session = SimpleNamespace(get_providers=lambda: [mdx.PROVIDER])

        def create_session(model, *, providers, sess_options):
            configured.append((providers, sess_options.enable_mem_pattern))
            if providers[0] == mdx.DIRECTML:
                raise RuntimeError("driver error")
            return cpu_session

        runtime = SimpleNamespace(
            InferenceSession=create_session,
            get_available_providers=lambda: [mdx.DIRECTML, mdx.PROVIDER],
            ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL="sequential"),
        )
        separator = SimpleNamespace(load_model=lambda model: runtime.InferenceSession(
            model, providers=[mdx.PROVIDER], sess_options=options,
        ))
        progress = Mock()
        with patch.dict(sys.modules, onnxruntime=runtime):
            self.assertIs(mdx.load_directml(separator, progress), cpu_session)
        self.assertEqual(configured, [([mdx.DIRECTML, mdx.PROVIDER], False), ([mdx.PROVIDER], True)])
        self.assertIs(runtime.InferenceSession, create_session)
        self.assertIn("Retrying on CPU", progress.call_args.args[1])
