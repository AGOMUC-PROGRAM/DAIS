"""Deterministic source archive. Only reviewed files can enter the distribution."""

from pathlib import Path
import hashlib
import zipfile

root = Path(__file__).resolve().parent
files = """DAIS_LOGO.png DAIS-icon.svg .gitignore LICENSE NOTICE install.sh ubuntu_setup.py README.md VALIDATION.md requirements.txt setup.py start.sh desktop.py updates.py
analysis_record.py app.py engine.py index.html ocr.py profiles.py records.py model_files.py runtime.py telemetry.py
build_release.py tests/test_updates.py tests/test_desktop.py tests/test_rules.py tests/test_runtime.py tests/benchmark.py tests/documents.py
examples/general.csv examples/healthcare.csv examples/healthcare.txt examples/banking.csv
examples/academic.csv examples/hr.csv examples/law.csv examples/custom.csv""".split()
out = root / "dist"
out.mkdir(exist_ok=True)
archive = out / "DAIS-source-rc1.zip"
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as z:
    for name in sorted(files):
        source = root / name
        if source.resolve() != source or not source.is_file():
            raise ValueError(name)
        data = source.read_bytes()
        if source.suffix != ".png":
            data = data.replace(b"\r\n", b"\n")
        item = zipfile.ZipInfo("DAIS/" + name, (2026, 1, 1, 0, 0, 0))
        item.create_system = 3
        item.external_attr = (0o100755 if name in ("start.sh", "install.sh") else 0o100644) << 16
        z.writestr(item, data)
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(out / "SHA256SUMS").write_bytes(f"{digest}  {archive.name}\n".encode())
print(digest)
