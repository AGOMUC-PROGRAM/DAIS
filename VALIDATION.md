# DAIS source candidate · local evaluation

Linux x86-64, Python 3.12, local Qwen3 4B Q4_K_M, llama.cpp build 13004, 4,096 context, temperature zero. CPU tests used four threads. The locally supplied GGUF hash begins f6f85177. The official download has different bytes. Revalidate before sign-off.

## Existing workflow

Before changing the engine, an existing police release, four synthetic variations of the same location record (TXT, XLSX, JSON, CSV) and a scanned synthetic PDF were replayed. The release reference was a previously checked 17-field export. The real document and reference are excluded. Both versions removed all 15 labelled identifiers across these inputs, preserved 21 selected facts, produced 16 merged masks and flagged one OCR section. Conservative precision proxy 15/16 (93.75%) counts the extra mask as false. Label recall and removal 15/15. Exact span precision requires full independent annotations. Both matched 17/17 reference fields including nine blanks and zero unsupported populated fields out of eight. This measures agreement on one release, not general police accuracy.

Original versus revised CPU processing times including extraction for the police release were 37.89 versus 37.53 seconds. Hinglish text was 5.38 versus 5.39 seconds and the OCR fixture redaction took 5.70 versus 5.51 seconds excluding OCR. The repeated-row stress case passed 50/50 batches and 100,000/100,000 output rows in both versions. Classification plus row processing took 5.04 versus 5.20 seconds, excluding workbook I/O. Peak Python/model RSS in KiB were 296288/3877724 versus 160224/3610260. Separate process peaks are not additive. Cache and host load affect timings.

## Public fixtures

Seven synthetic tables with two records each. The original default applied the police schema to all. The candidate selected the matching template for each. Sensitive column removal precision was 13/14 (92.9%) versus 24/24, recall and removal 13/24 (54.2%) versus 24/24. Correct retained column mappings were 4/16 versus 16/16. The candidate preserved all 32 expected values. The original assigned 11 retained fields to incorrect targets. The candidate assigned zero. Mapping time across seven tables was 47.36 versus 35.67 seconds. Peak Python/model RSS in KiB was 43976/3704936 versus 58836/3607300. This comparison measures the effect of profile selection. It does not measure standalone LLM quality.

Six short labelled synthetic text documents derived from the non-police examples ran on an RTX 4060 with GPU layers set to all. Detection precision proxy 22 labelled removals / 22 masks, recall 22/22 and removal 22/22. Retention 12/12 and correct expected extractions 12/12. Unsupported outputs 0/12 populated fields. Warm processing took 0.33–0.60 seconds per document. A separate GPU smoke run showed 3,144 MiB allocated to the inference process. The initial clinic test missed a patient ID. After correcting multiword labels all six fixtures passed. A browser test verified preference conflict rejection, saved settings after reload, mandatory removals and a combined three-row XLSX export.

## Reproduction and limits

From the project virtual environment run python -B -m unittest discover -s tests, python -B tests/benchmark.py and python -B tests/documents.py. To compare a retained original checkout, use python -B tests/benchmark.py --source PATH --legacy. Batch tests count repeated rows. Review the public fixtures before modifying labels. Repetitive English samples, single-run timings and one real document are insufficient for broad release acceptance. Outstanding checks include independently labelled multilingual and adversarial samples, native Windows and macOS, and evaluation with the official downloaded weights. No production accuracy guarantee.

## Ubuntu installer smoke test

A clean extraction in an isolated home on Ubuntu 26.04 x86-64 used the system PATH and forced CPU setup. The installer provisioned Python 3.12.16, llama.cpp b13171, 11 packages, English and Hindi OCR files and the official 4B model. A local structured response was received. The desktop entry passed desktop-file-validate. A test intercepted the launch URL and opened it in headless Chromium, started the installed CPU model and shut down the dashboard. All 16 unit tests passed. This verifies startup, not the accuracy of the new model weights. Base Ubuntu packages were already present. The apt installation branch, native desktop trust prompts, Vulkan acceleration and physical ARM hardware remain untested. ARM64 wheels were downloaded with the pinned hashes and the CPU runtime archive matched its checksum.

## Police field checks

A local 4B and 8B smoke test used two synthetic labelled reports, one in English and one in Hindi. Both models' redacted drafts retained the station, district, event site, date and time and masked the sample name and phone. The extraction pipeline produced those five fields on both examples with both models. The English example also checked distinct reporting times and a separate recovery location. The 4B Hindi draft raised one manual review flag. The extraction test ran directly on that draft. In the dashboard an operator must review flagged passages before extraction. Synthetic forms do not establish performance on unlabelled narratives, scanned FIRs or multi-incident reports.
