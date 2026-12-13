"""Use the same public fixtures against two local source trees. No data is logged."""

import argparse
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--source", type=Path, default=ROOT)
parser.add_argument("--legacy", action="store_true")
args = parser.parse_args()
sys.path.insert(0, str(args.source.resolve()))
from runtime import Runtime
import records
import analysis_record

runtime = Runtime()
try:
    runtime.start()
    runtime.worker.join()
    assert runtime.status == "Ready", runtime.status
    for path in sorted((ROOT / "examples").glob("*.csv")):
        domain = path.stem
        keys, rows = records.load_tables(path.name, path.read_bytes())[0]
        expected = 2 if domain == "law" else 3 if domain in ("general", "custom") else 4
        start = time.monotonic()
        if args.legacy:
            fields = analysis_record.FIELDS
            result = records.propose(keys, rows, "", runtime, fields)
        else:
            from profiles import policy

            config = policy(
                {
                    "profile": domain,
                    "fields": keys[expected:] if domain == "custom" else [],
                }
            )
            fields = config.fields
            result = records.propose(keys, rows, "", runtime, fields, config)
        removed = [a == "remove" for a in result["actions"]]
        correct = sum(
            a == k and b == "keep"
            for a, k, b in zip(
                result["targets"][expected:],
                keys[expected:],
                result["actions"][expected:],
            )
        )
        wrong = sum(
            bool(a) and a != k and b != "remove"
            for a, k, b in zip(
                result["targets"][expected:],
                keys[expected:],
                result["actions"][expected:],
            )
        )
        print(
            domain,
            "sensitive columns",
            expected,
            "removed",
            sum(removed[:expected]),
            "false removals",
            sum(removed[expected:]),
            "retained mapped",
            correct,
            len(keys) - expected,
            "wrong targets",
            wrong,
            "seconds",
            round(time.monotonic() - start, 2),
            flush=True,
        )
        if not args.legacy:
            output = records.process(
                {**result, "profile": domain, "fields": list(fields)}, runtime, config
            )
            assert output == [row[expected:] for row in rows]
finally:
    runtime.stop()
    if sys.platform.startswith("linux"):
        import resource

        print(
            "RSS KiB python/model",
            resource.getrusage(0).ru_maxrss,
            resource.getrusage(-1).ru_maxrss,
        )
