"""One-time provisioning. Runtime never invokes this installer."""

import hashlib
import os
import subprocess
import sys
import shutil
from pathlib import Path
from urllib.request import urlopen
from model_files import DIGESTS, download, filename, local_path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".venv"
HASHES = {
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    "hin": "4c73ffc59d497c186b19d1e90f5d721d678ea6b2e277b719bee4e2af12271825",
}


def languages():
    for lang, digest in HASHES.items():
        path = DATA / (lang + ".traineddata")
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        url = (
            "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/"
            + path.name
        )
        with urlopen(url, timeout=60) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("OCR language download failed verification.")
        path.write_bytes(content)


def model(size="4B"):
    name = filename(size)
    target = DATA / name
    path = local_path(size, DATA)
    if path.is_file():
        print(f"Using existing Qwen3 {size} file.")
        return
    if path != target:
        raise SystemExit(f"Configured Qwen3 {size} file is missing.")

    last = -1
    terminal = sys.stdout.isatty()

    def progress(message):
        nonlocal last
        if message.endswith("%"):
            percent = int(message.rsplit(" ", 1)[1][:-1])
            if percent == last:
                return
            last = percent
            if terminal:
                width = max(1, min(34, shutil.get_terminal_size().columns - 25))
                done = width * percent // 100
                bar = "#" * done + "-" * (width - done)
                print(f"\rQwen3 {size} [{bar}] {percent:3d}%", end="", flush=True)
            elif percent % 25 == 0:
                print(message, flush=True)
            return
        if message.startswith("Verifying") and last >= 0:
            progress("Downloaded 100%")
            if terminal:
                print()
            last = -1
        print(message, flush=True)

    try:
        download(size, DATA, progress)
    finally:
        if terminal and last >= 0:
            print()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--add-8b", action="store_true",
                        help="Install only the optional Qwen3 8B model after initial setup.")
    options = parser.parse_args()

    python = DATA / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if options.add_8b:
        if not python.exists():
            raise SystemExit("Run setup.py without options first.")
        model("8B")
        print("Check Use larger model in the DAIS sidebar.")
        sys.exit(0)
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(DATA)], check=True)
    installer = (
        ["uv", "pip", "install", "--python", str(python)]
        if shutil.which("uv")
        else [str(python), "-m", "pip", "install"]
    )
    subprocess.run(
        installer
        + [
            "--require-hashes",
            "--only-binary=:all:",
            "-r",
            str(ROOT / "requirements.txt"),
        ],
        check=True,
    )
    languages()
    model()
    print("Ready. Start DAIS using bash start.sh --open.")
