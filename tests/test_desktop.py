import unittest
from unittest.mock import patch
import desktop


class DesktopTests(unittest.TestCase):
    def test_ubuntu(self):
        with patch.dict("os.environ", {"WSL_INTEROP": ""}), patch(
            "platform.release", return_value="6.8.0-generic"
        ), patch("webbrowser.open") as browser:
            desktop.open_dashboard(18765)
            browser.assert_called_once_with("http://127.0.0.1:18765")

    def test_wsl_default_browser(self):
        with patch("platform.release", return_value="6.6-microsoft-standard-WSL2"), patch(
            "shutil.which", return_value="/mnt/c/Windows/explorer.exe"
        ), patch("subprocess.Popen") as launch:
            self.assertTrue(desktop.open_dashboard(18766))
            self.assertEqual(launch.call_args.args[0], [
                "/mnt/c/Windows/explorer.exe", "http://127.0.0.1:18766"])

    def test_interop_unavailable(self):
        with patch.dict("os.environ", {"WSL_INTEROP": "/run/WSL/test"}), patch(
            "shutil.which", return_value=None
        ), patch("builtins.print") as notice:
            self.assertFalse(desktop.open_dashboard(18765))
            self.assertIn("http://127.0.0.1:18765", notice.call_args.args[0])
