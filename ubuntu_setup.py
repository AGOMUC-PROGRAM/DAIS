"""Bootstrap a local DAIS installation from pinned Linux releases."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from desktop import in_wsl

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / ".dais"
PYTHON = ROOT / ".venv/bin/python"
BUILD = "b13171"
UV = {'arm64': ('https://files.pythonhosted.org/packages/96/72/da1119f94034d7173e6c8e2cd77a6299744458f0af3cb8e3a04d5cd419d1/uv-0.13.7-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.musllinux_1_1_aarch64.whl',
           'a90f5d95716ab83091f0f73a8e7ec64e557abf2a28537fcd719b2ac88e6f725a'),
 'x64': ('https://files.pythonhosted.org/packages/b9/93/0e053a2ca4523ee9825ccbedeb7121470d0a188933f11688b6d90d7f5c08/uv-0.13.7-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
         '2c9bdc4a872b60a93c5f26c0791089ea11585a4f9d3b3c017d78eb8487505e25')}
RUNTIMES = {'arm64': '3e4742f96a224d3e28f5eddb9e35dbe69927e63f9abde50fd42231038c4e237d',
 'vulkan-arm64': 'ca976ee4314b0555021d4592864b46f0529731bb13defbcd88d3b035d03c139f',
 'vulkan-x64': '40233e459624654c2d05cc4e43df51c3072be4ac255e3d83e69380fe1a2708b0',
 'x64': '9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b'}


def fetch(url, expected, target):
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=90) as response, target.open("wb") as out:
        while block := response.read(1024 * 1024):
            out.write(block)
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Checksum mismatch for {target.name}. Retry installation.")


def python_environment(arch, work):
    wheel = work / "uv.whl"
    fetch(*UV[arch], wheel)
    uv = work / "uv"
    with zipfile.ZipFile(wheel) as package:
        entry = next(n for n in package.namelist() if n.endswith("/scripts/uv"))
        with package.open(entry) as src, uv.open("wb") as out:
            shutil.copyfileobj(src, out)
    uv.chmod(0o700)
    os.environ["PATH"] = str(work) + os.pathsep + os.environ["PATH"]
    os.environ["UV_PYTHON_INSTALL_DIR"] = str(TOOLS / "python")
    if not PYTHON.exists():
        subprocess.run([uv, "python", "install", "3.12", "--no-bin"], check=True)
        subprocess.run([uv, "venv", "--managed-python", "--python", "3.12",
                        ROOT / ".venv"], check=True)
    subprocess.run([PYTHON, "-c", "import sys; sys.exit(sys.version_info[:2] != (3,12))"],
                   check=True)


def server(flavour, work):
    name = f"llama-{BUILD}-bin-ubuntu-{flavour}.tar.gz"
    base = TOOLS / f"{BUILD}-{flavour}"
    binary = base / f"llama-{BUILD}" / "llama-server"
    if not binary.is_file():
        archive = work / name
        fetch(f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/{name}",
              RUNTIMES[flavour], archive)
        extracted = work / flavour
        extracted.mkdir()
        subprocess.run(["tar", "-xzf", archive, "-C", extracted], check=True)
        extracted.rename(base)
    subprocess.run([binary, "--version"], check=True, timeout=30)
    return binary


def smoke_test(binary):
    env = dict(os.environ, LLAMA_BIN=str(binary))
    subprocess.run([PYTHON, "-B", "-c", """
import app, pypdfium2, tesserocr
from runtime import Runtime
runtime = Runtime()
try:
    runtime.start()
    runtime.worker.join()
    if runtime.status != 'Ready':
        raise SystemExit(runtime.status)
    response = runtime.chat('Synthetic test. Phone 9876543210.')
    if not isinstance(response.get('matches'), list):
        raise SystemExit('Unexpected model response.')
    print('Local model responded successfully.', runtime.mode)
finally:
    runtime.stop()
"""], env=env, check=True)


def shortcuts():
    launcher = ROOT / "start.sh"
    launcher.chmod(launcher.stat().st_mode | 0o100)
    path = str(launcher)
    if "\n" in path or "\r" in path:
        raise ValueError("Use a folder without line breaks in its name.")
    path = "".join(("\\" if c in '"`$\\' else "") + c for c in path)
    path = path.replace("\\", "\\\\").replace("%", "%%")
    icon = str(ROOT / "DAIS-icon.svg").replace("\\", "\\\\")
    text = f"""[Desktop Entry]
Type=Application
Name=DAIS Mark 1
Comment=Data Anonymisation and Identity Sanitisation
Exec=/bin/bash "{path}" --open
Icon={icon}
Terminal=false
Categories=Utility;
"""
    home = Path.home()
    applications = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share") / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    targets = [applications]
    config = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
    desktop = str(home / "Desktop")
    if (config / "user-dirs.dirs").is_file():
        desktop = subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip()
    if desktop and Path(desktop) != home:
        targets.append(Path(desktop))

    for folder in targets:
        folder.mkdir(parents=True, exist_ok=True)
        entry = folder / "agomuc-dais.desktop"
        entry.write_text(text, encoding="utf-8")
        entry.chmod(0o700)
        print("Created", entry)


def main(arch):
    TOOLS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
        work = Path(temp)
        print("[1/5] Preparing Python 3.12", flush=True)
        python_environment(arch, work)
        print("[2/5] Installing llama.cpp", flush=True)
        binary = None
        if os.getenv("DAIS_GPU_LAYERS") != "0" and (
            Path("/dev/dri").exists() or Path("/dev/nvidia0").exists()
        ):
            try:
                candidate = server("vulkan-" + arch, work)
                devices = subprocess.run([candidate, "--list-devices"], capture_output=True,
                                         timeout=20, check=True, text=True)
                if any("Vulkan" in line and "llvmpipe" not in line.lower()
                       for line in devices.stdout.splitlines() if ":" in line):
                    binary = candidate
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                print("GPU check unavailable. Using CPU.", error)
        if binary is None:
            binary = server(arch, work)
        print("[3/5] Installing libraries, OCR and model", flush=True)
        subprocess.run([PYTHON, "-B", "setup.py"], check=True)
        print("[4/5] Testing local inference", flush=True)
        try:
            smoke_test(binary)
        except subprocess.CalledProcessError:
            if "vulkan-" not in str(binary.parent.parent.name):
                raise
            print("Retrying with CPU runtime.")
            binary = server(arch, work)
            smoke_test(binary)
        link = work / "llama-server"
        link.symlink_to(binary.relative_to(TOOLS))
        link.replace(TOOLS / "llama-server")
        if in_wsl():
            print("[5/5] WSL setup complete. Keep Ubuntu open while using DAIS.")
            print("For later sessions run bash start.sh --open in this folder.")
            return
        print("[5/5] Adding shortcuts", flush=True)
        shortcuts()
    print("DAIS is installed. Open DAIS from Applications or run ./start.sh --open.")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"DAIS setup failed: {exc}. Fix the reported issue and rerun bash install.sh.")
