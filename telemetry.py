"""Machine-wide readings. Publish only the most recent snapshot."""
import shutil
import subprocess
import time

import psutil

latest = {}


def accelerator(binary):
    result = subprocess.run(
        [binary, "--query-gpu=utilization.gpu,memory.used,memory.total",
         "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True, timeout=1,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    values = {}
    for index, line in enumerate(result.stdout.splitlines()):
        load, used, total = (part.strip() for part in line.split(","))
        suffix = f" {index}" if len(result.stdout.splitlines()) > 1 else ""
        if load.isdigit():
            values["GPU" + suffix] = int(load)
        if used.isdigit() and total.isdigit() and int(total):
            values["VRAM" + suffix] = round(100 * int(used) / int(total), 1)
    return values


def monitor():
    global latest
    binary = shutil.which("nvidia-smi")
    psutil.cpu_percent()
    time.sleep(0.3)
    retry = 0
    while True:
        start = time.monotonic()
        sample = {}
        try:
            sample["CPU"] = psutil.cpu_percent()
            sample["RAM"] = psutil.virtual_memory().percent
        except (OSError, psutil.Error):
            pass
        if binary and start >= retry:
            try:
                sample.update(accelerator(binary))
            except (OSError, ValueError, subprocess.SubprocessError):
                retry = start + 30
        latest = sample
        time.sleep(max(0.1, 1.8 - (time.monotonic() - start)))
