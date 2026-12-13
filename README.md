# DAIS Mark 1

**Engineered in India by AGOMUC PROGRAM**, a DPIIT-recognised startup. [Verify startup recognition on Startup India](https://www.startupindia.gov.in/content/sih/en/startupgov/validate-startup-recognition.html). Recognition applies to the developer and does not certify DAIS.

Data Anonymisation and Identity Sanitisation is an offline review workspace for removing direct identifiers and extracting selected facts. Source release candidate under Apache 2.0. See [validation](VALIDATION.md) for measured performance and limits.

This release targets Ubuntu Desktop and Ubuntu under WSL2 on Windows. WSL2 support is experimental. Native Windows and macOS installers are outside this release.

## Ubuntu desktop · one-command installation

Extract the source ZIP to a permanent writable folder, open a terminal in the extracted DAIS folder and run as your normal user.

```bash
bash install.sh
```

The installer targets Ubuntu 22.04+ on x86-64 and 24.04+ on ARM64. It checks the architecture, RAM and disk space. Have a browser, internet access and at least 5 GiB free. Ubuntu may request your password to install missing system packages through apt. The installer downloads a checksum-pinned uv bootstrap, provisions private Python 3.12, installs llama.cpp b13171, libraries, English and Hindi OCR and the 4B model. A compatible Vulkan driver enables the accelerator probe. CPU is the fallback. Drivers are not installed. For a CPU-only rehearsal, use `DAIS_GPU_LAYERS=0 bash install.sh`.

Setup tests model inference locally, creates an Applications launcher and a shortcut when a desktop directory is available, then opens the local dashboard. Click **Start model** to load 4B for your session. Keep the terminal open during the first run. The test model is stopped before launching the dashboard. For setup without launching use `bash install.sh --no-launch`. Later open DAIS from Applications or run `./start.sh --open`. Ubuntu may require right-clicking the desktop icon and choosing **Allow Launching**. If a browser does not open, visit http://127.0.0.1:18765. Use **Shut down app** before relaunching.

Keep the installation folder in place. Shortcuts, the virtual environment and local runtime depend on its location. A new Ubuntu machine needs the extracted source, not another machine’s .venv. Initial setup uses the Ubuntu package repositories as needed, PyPI, GitHub and Hugging Face. The optional 8B checkbox can download an additional model. Ordinary processing with installed models works offline. Rehearse on the actual laptop before presenting. ARM packages have been checked for availability, but physical Apple Silicon operation is unverified.

## Windows with Ubuntu on WSL2 · experimental

If Ubuntu is already installed, check that the VERSION column shows 2 with `wsl --list --verbose` in PowerShell. Otherwise, with administrator approval, run the following in administrator PowerShell, restart if requested and finish creating your user in Ubuntu. See [Microsoft’s WSL installation guide](https://learn.microsoft.com/en-us/windows/wsl/install).

```powershell
wsl --install -d Ubuntu
```

Extract the ZIP. Put the fresh DAIS folder in the Ubuntu home directory, for example by opening Ubuntu, running `cd ~ && explorer.exe .` and copying the folder into that window. Keep the virtual environment and models on the Linux filesystem. Run these commands in Ubuntu as your regular user.

```bash
cd ~/DAIS
bash install.sh
```

Keep the Ubuntu terminal open. DAIS attempts to open the default Windows browser using Windows interoperability. If necessary open http://127.0.0.1:18765 manually and click **Start model**. See [Microsoft’s localhost networking guide](https://learn.microsoft.com/en-us/windows/wsl/networking). DAIS binds to loopback only. No LAN port forwarding is needed. WSL installations skip desktop shortcuts. For later sessions run `cd ~/DAIS && bash start.sh --open`. Plan for CPU processing. GPU support and end-to-end Windows browser access are unverified on WSL2.

## Manual installation on Ubuntu

Use 64-bit Python 3.12 with venv, a recent [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) installation providing llama-server or llama on PATH, and a modern local browser. The original evaluation used llama.cpp build 13004. Set LLAMA_BIN to its full executable path if necessary. In the extracted DAIS directory run the following.

```sh
python3.12 setup.py
./start.sh
```

Initial setup needs internet for missing dependencies, OCR data and the 2.5 GB model. It checks pinned wheel hashes and downloaded model and OCR hashes. For a disconnected install, stage the matching wheels in a local directory, use pip with PIP_NO_INDEX and PIP_FIND_LINKS or their UV equivalents, and put eng.traineddata and hin.traineddata from [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) in .venv after creating the environment. Set SENTINEL_GGUF to the full path of an approved local Qwen3-4B-Q4_K_M.gguf before setup and at runtime. Verify existing model files yourself. An existing local model in .venv or the legacy user cache is reused. The launcher never downloads dependencies or data. Keep the browser and workstation under your control.

Open http://127.0.0.1:18765 and click Start model. SENTINEL_PORT changes the local port. Auto mode asks llama.cpp for available accelerators at each model start and lets it fit layers into free device memory. Install a GPU-enabled llama.cpp build and compatible drivers for acceleration. CPU-only installations work without configuration. If the accelerator fails to load or its process exits, DAIS attempts one CPU restart. Retry any interrupted record after Ready appears. The sidebar shows GPU or hybrid execution when the runtime reports the number of offloaded layers. Set DAIS_GPU_LAYERS to 0 to force CPU, all or a count to request specific offloading, or auto for the default. Stop model releases the runtime. Shut down app also closes the server. Close any remaining browser tabs separately.

### Optional Qwen3 8B

The default is Qwen3 4B. Check **Use larger model (8B)** to switch to Qwen3 8B. If missing, DAIS downloads the [official model](https://huggingface.co/Qwen/Qwen3-8B-GGUF/blob/main/Qwen3-8B-Q4_K_M.gguf) from Hugging Face (5.03 GB, Apache 2.0), checks SHA-256 and starts it. This one-time download needs internet and 5.2 GB free disk space. Documents stay local. Cancel download discards the partial file. Uncheck to start 4B. For offline deployment, preinstall with `python3 setup.py --add-8b` or set DAIS_GGUF_8B to an approved local file. API clients can send `{"model":"8B","install":true}` to /api/start. Omitting install prevents downloading. The larger model needs more memory and may run slower. Validate it on labelled samples before using it for sensitive data. The existing evaluation covers 4B only.

Estimated minimum for small inputs is a modern four-core CPU, 8 GB RAM and 6 GB free disk. Prefer 16 GB RAM or more and 10 GB free disk for larger batches. An optional 6 GB or larger GPU leaves room for the desktop. These are planning estimates. Linux x86-64 CPU and NVIDIA acceleration were exercised. WSL2 and ARM64 execution still need validation.

## Process a batch

1. Add files or choose a folder including subfolders. Search or filter the queue. Start with the fictional examples in examples/. Use a separate run for each domain.
2. Open Preferences. General purpose is the default. Choose law enforcement and public safety, healthcare, banking, academic research, human resources or custom. Previous saved profiles load in law enforcement mode. Check required removals and profile-specific fields. For example, enter “Remove employee names while preserving salary and department”. For additional hard removals use Also remove with exact column labels. Use custom output fields for a specific subset or schema. Choose validation types and preferred format. Save under a name, edit and save again, or switch off saved instructions. Store rules only. Anyone using this browser profile can read saved settings.
3. Prepare the queue. Each review uses the settings captured at preparation. Open reviews, check the source and warnings, correct documents and rerun extraction as needed. Table mapping uses column headings and a sample of the first row. Check mappings before running. Review text calls Qwen per value. Keep copies values. Verify mappings on unusual columns, hidden worksheets, coordinates and mixed content. Failed files can be retried separately.
4. Use **Process matching sheets** after verifying that identical headers, actions, output names and settings mean the same thing across files. Only untouched matching sheets without blocking alerts are processed. This does not approve their outputs.
5. **Batch review** groups up to ten files and shows up to five evenly spaced rows per sheet. Uncheck a file to hold it for individual inspection. OCR, unresolved extraction, identifier warnings, incomplete sheets and partially approved workbooks require individual handling. Precision reminders remain visible. Samples cannot establish that every row is safe. Review sensitive records individually before release.
6. Approve only checked results. Export each review or combine all fully approved files, regardless of queue filters, as JSON, CSV or XLSX. ZIP options preserve file and sheet boundaries with numbered outputs instead of original filenames. The on-screen list shows their order. ZIP and spreadsheet requests must fit the 150 MB request limit. Combined spreadsheets are limited to 150,000 rows and 256 columns. Split large queues before processing. Raw redacted text also supports TXT. Excel sheets are rebuilt with inert strings. CSV formula-like strings are prefixed with an apostrophe. Downloaded files remain under your control. Pause and resume work within the same tab. Refreshing clears the queue.

## Boundaries

XLSX, CSV and JSON accept up to 64 MB, 150,000 rows per table and 256 columns. JSON accepts objects or arrays of objects. Use distinct headers on row one. PDF and UTF-8 TXT accept 10 MB and 60,000 characters, up to 80 unencrypted PDF pages. English and Hindi OCR runs on pages without usable text. Inspect partial scans and handwriting. One document represents one record. Split multi-record documents first. Automatic extraction uses at most 20 fields. Missing or conflicting values can remain blank. PDF exports omit layout, metadata and images. Large batches and XLSX exports require RAM. Split combined XLSX/CSV exports exceeding 150,000 records or 150 MB request size.

Open the law enforcement profile for the original 17-field contract. Location and time can identify people in combination. Exact matches can be assigned to the wrong role. Dates and coordinates require source verification. Rules catch common identifiers and explicit conflicting preferences. Novel phrasing, indirect identifiers, uncommon languages and malicious documents can still mislead a small model. Review every release. Removing direct identifiers cannot establish anonymity.

Processing uses loopback only. The local JSON API accepts X-Sentinel-Key from the local page. Any local process with page access can read it. Use a trusted single-user workstation. POST /api/prepare takes records or a name and base64 data. POST /api/batch takes keys, actions, rows (up to 2,000), output_names and the same settings. POST /api/review handles documents. POST /api/fields takes reviewed text. Profile keys are general, law, healthcare, banking, academic, hr and custom. Omitted profile selects law for older API clients. Use fields, instructions, remove, retain and validators to adjust the contract. POST /api/export takes reviewed rows, format xlsx or csv and approved=true. Automated clients must provide their own human approval step. Outbound delivery is removed. In-memory drafts can persist until the tab and runtime close. OS swap, crash dumps, browser extensions, clipboard and downloads are outside DAIS control.

The sidebar shows whole-system CPU and RAM use, plus GPU utilisation and video memory when NVIDIA nvidia-smi provides them. Each line shows the last 30 readings, roughly 54 seconds. A dash means unavailable. Existing installations can rerun setup.py to install psutil.

## Build and licences

Run python build_release.py in the source root. The allowlisted archive and SHA256SUMS appear under dist/. Verify with sha256sum -c SHA256SUMS inside dist or Get-FileHash on Windows. The builder fixes ordering, timestamps, modes and line endings. No model, interpreter, binary wheel, OCR data, private configuration, real record or browser state is bundled.

DAIS includes LICENSE and NOTICE. [Qwen](https://huggingface.co/Qwen/Qwen3-4B-GGUF) and OCR language files use Apache-2.0. [llama.cpp](https://github.com/ggml-org/llama.cpp) uses MIT. Installed package metadata identifies openpyxl, et-xmlfile, geonamescache and tesserocr as MIT, defusedxml and typing-extensions as Python Software Foundation licences, Pillow as MIT-CMU, pypdf and psutil as BSD-3-Clause and XlsxWriter as BSD-2-Clause. [GeoNames](https://www.geonames.org/export/) data requires attribution. [pypdfium2](https://pypdfium2.readthedocs.io/en/stable/readme.html) lists BSD-3-Clause, Apache-2.0 and additional dependency licences. Binary redistribution requires separately auditing and retaining platform-specific notices for PDFium, Tesseract, Leptonica, image codecs and GPU runtime libraries. This release covers source only.

## Incident addresses in Excel and JSON

General purpose removes addresses. Select **Use law enforcement profile** before preparing police files. Leave automatic extraction enabled and the custom field list empty for the standard fields, including `incident_address` and `recovery_address`. Check whether a generic Address or Location column really refers to the incident. Personal addresses and recovery sites should not be used as incident locations. Re-add files prepared under another profile. Verify precise locations before sharing, as they can identify people.

The law enforcement profile checks explicit English and Hindi labels against the model output. Review warnings list missing document fields. Structured batches also flag gaps in the incident address, police station, district, incident date and time when requested. Confirm generic addresses, discrepancies and omitted facts against the source. If the source does not establish a fact, leave it blank.

## Check for updates

Open **About DAIS** using the information icon and click **Check for updates**. DAIS contacts GitHub only on request for this check. No documents or settings are included. Choose **Download update** to save the ZIP after verifying its size and SHA-256 against GitHub release metadata. This verifies integrity against the publisher’s GitHub account and does not provide an independent code signature. The app never runs downloaded code automatically.

Export your work, shut down the app and back up the existing folder. Extract the verified ZIP and merge its DAIS folder into your installation, replacing the source files while keeping the hidden .venv and .dais directories. Run `bash install.sh` from the same folder to refresh dependencies and shortcuts. A first upgrade from a version without the update checker requires a manually downloaded ZIP.

For maintainers, publish releases in AGOMUC-PROGRAM/DAIS-Mark-1. Increment VERSION in updates.py and use the same Git tag, such as v0.1.0-rc.2. Attach one DAIS-source-*.zip from build_release.py and its SHA256SUMS file. The checker uses GitHub's asset digest. Prerelease builds include beta and release candidate updates. Stable builds only consider stable releases.
