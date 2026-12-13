import io
import unittest
from unittest.mock import Mock, patch

from runtime import Runtime


class RuntimeTests(unittest.TestCase):
    def test_device_probe(self):
        with patch("runtime.subprocess.run") as run:
            run.return_value = Mock(stdout="Available devices:\n  (none)", stderr="")
            self.assertFalse(Runtime.has_device(["llama-server"]))
            run.return_value.stderr = "Available devices:\n  CUDA0: RTX 4060"
            self.assertTrue(Runtime.has_device(["llama-server"]))

    def prepare(self, layers, device, fail=False):
        runtime = Runtime()
        with patch.dict("os.environ", {"LLAMA_BIN": "llama-server",
                                      "SENTINEL_GGUF": __file__,
                                      "DAIS_GPU_LAYERS": layers}), patch.object(
            runtime, "has_device", return_value=device
        ), patch.object(runtime, "launch") as launch:
            if fail:
                launch.side_effect = [ValueError("failed load"), None]
            runtime.prepare()
            return [call.args[2] for call in launch.call_args_list]

    def test_no_device(self):
        self.assertEqual(self.prepare("auto", False), ["0"])

    def test_manual_cpu(self):
        self.assertEqual(self.prepare("0", True), ["0"])

    def test_failed_gpu(self):
        self.assertEqual(self.prepare("auto", True, True), ["auto", "0"])

    def test_hybrid(self):
        runtime = Runtime()
        runtime.proc = Mock(stderr=io.BytesIO(b"load_tensors: offloaded 12/37 layers to GPU\n"))
        runtime.read_backend(runtime.proc)
        self.assertEqual(runtime.mode, "Hybrid · 12/37 layers")


class OptionalModelTests(unittest.TestCase):
    def test_bad_choice(self):
        with self.assertRaises(ValueError):
            Runtime().start("../unapproved")

    def test_selection(self):
        runtime = Runtime()
        with patch.dict("os.environ", {"LLAMA_BIN": "llama-server",
                                      "SENTINEL_GGUF": "missing",
                                      "DAIS_GGUF_8B": __file__, "DAIS_GPU_LAYERS": "0"}), patch.object(
            runtime, "launch"
        ) as launch:
            runtime.start("8B")
            runtime.worker.join()
            self.assertEqual(str(launch.call_args.args[1]), __file__)

    def test_download(self):
        import hashlib
        import tempfile
        from pathlib import Path
        import setup
        with tempfile.TemporaryDirectory() as folder, patch.object(
            setup, "DATA", Path(folder)
        ), patch("model_files.urlopen") as fetch, patch.dict(
            "os.environ", {"DAIS_GGUF_8B": ""}
        ), patch.object(Path, "home", return_value=Path(folder)):
            target = Path(folder) / setup.filename("8B")
            fetch.return_value = io.BytesIO(b"bad")
            with self.assertRaises(ValueError):
                setup.model("8B")
            self.assertFalse(target.exists())
            self.assertIn("Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf", fetch.call_args.args[0])
            fetch.return_value = io.BytesIO(b"fixture")
            with patch.dict(setup.DIGESTS, {"8B": hashlib.sha256(b"fixture").hexdigest()}):
                setup.model("8B")
                setup.model("8B")
            self.assertEqual(target.read_bytes(), b"fixture")
            self.assertEqual(fetch.call_count, 2)

    def test_cancel_removes_partial_model(self):
        import tempfile
        from pathlib import Path
        import model_files
        with tempfile.TemporaryDirectory() as folder, patch("model_files.urlopen") as fetch:
            fetch.return_value = io.BytesIO(b"partial")
            messages = []
            model_files.download("8B", folder, messages.append, lambda: len(messages) > 1)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_no_implicit_download(self):
        with patch.dict("os.environ", {"LLAMA_BIN": "llama-server",
                                      "DAIS_GGUF_8B": ""}), patch(
            "runtime.local_path", return_value=Mock(is_file=lambda: False)
        ), patch("runtime.download") as download:
            runtime = Runtime()
            runtime.start("8B")
            runtime.worker.join()
            download.assert_not_called()
            runtime.start("8B", install=True)
            runtime.worker.join()
            download.assert_called_once()

    def test_terminal_progress(self):
        import setup
        def simulate(size, folder, report):
            for percent in (0, 1, 1, 50, 99):
                report(f"Downloading {size} · {percent}%")
            report(f"Verifying {size}")

        for size in ("4B", "8B"):
            output = io.StringIO()
            output.isatty = lambda: True
            with patch("sys.stdout", output), patch.object(setup, "download", simulate), patch.object(
                setup, "local_path", return_value=setup.DATA / setup.filename(size)
            ), patch("pathlib.Path.is_file", return_value=False):
                setup.model(size)
            data = output.getvalue()
            self.assertEqual(data.count("\r"), 5)
            self.assertEqual(data.count("\n"), 2)
            self.assertIn(f"100%\nVerifying {size}", data)
