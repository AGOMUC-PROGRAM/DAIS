"""Approved local models. Shared verified installer for setup and explicit dashboard requests."""
import hashlib
import os
import shutil
import tempfile
from urllib.request import urlopen
from pathlib import Path

DIGESTS = {
    "4B": "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
    "8B": "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785",
}


def filename(size):
    if size not in DIGESTS:
        raise ValueError("Choose 4B or 8B.")
    return f"Qwen3-{size}-Q4_K_M.gguf"


def local_path(size, folder):
    name = filename(size)
    override = os.getenv("SENTINEL_GGUF" if size == "4B" else "DAIS_GGUF_8B")
    if override:
        return Path(override).expanduser()
    bundled = Path(folder) / name
    cached = Path.home() / ".cache/sentinel-anonymiser" / name
    return cached if not bundled.is_file() and cached.is_file() else bundled


def download(size, folder, progress, cancelled=lambda: False):
    name = filename(size)
    target = Path(folder) / name
    expected = 5_030_000_000 if size == "8B" else 2_500_000_000
    if shutil.disk_usage(folder).free < expected + 100_000_000:
        raise ValueError(f"Free at least {(expected / 1e9 + 0.2):.1f} GB to install {size}.")
    url = f"https://huggingface.co/Qwen/Qwen3-{size}-GGUF/resolve/main/{name}"
    digest = hashlib.sha256()
    progress(f"Downloading {size} · connecting")
    tmp = None
    try:
        with urlopen(url, timeout=30) as src, tempfile.NamedTemporaryFile(
            dir=folder, prefix=name + ".", suffix=".part", delete=False
        ) as out:
            tmp = Path(out.name)
            while not cancelled():
                block = src.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
                out.write(block)
                if out.tell() > expected + 100_000_000:
                    raise ValueError("Unexpected model size. Download rejected.")
                progress(f"Downloading {size} · {min(99, out.tell()*100//expected)}%")
        if cancelled():
            return
        progress(f"Verifying {size}")
        if digest.hexdigest() != DIGESTS[size]:
            raise ValueError("Model checksum mismatch. Retry the download.")
        if not cancelled():
            tmp.replace(target)
    except OSError as error:
        raise ValueError("Model download failed. Check internet, disk space and permissions, then retry.") from error
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
