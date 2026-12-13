"""Open the loopback dashboard on the machine running the browser."""
import os
import platform
import shutil
import subprocess
import webbrowser


def in_wsl():
    return "microsoft" in platform.release().lower() or bool(os.getenv("WSL_INTEROP"))


def open_dashboard(port):
    url = f"http://127.0.0.1:{int(port)}"
    if not in_wsl():
        return webbrowser.open(url)
    explorer = shutil.which("explorer.exe")
    if explorer:
        try:
            subprocess.Popen([explorer, url], cwd="/", stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    print(f"Open {url} in your Windows browser.", flush=True)
    return False
