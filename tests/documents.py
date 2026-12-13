"""End-to-end model measurements using only public synthetic records."""

from pathlib import Path
import sys
import time
import re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
import profiles
import records
from runtime import Runtime

runtime = Runtime()
totals = [0] * 9
try:
    runtime.start()
    runtime.worker.join()
    assert runtime.status == "Ready", runtime.status
    for path in sorted((ROOT / "examples").glob("*.csv")):
        domain = path.stem
        if domain == "law":
            continue
        keys, rows = records.load_tables(path.name, path.read_bytes())[0]
        protected = 3 if domain in ("custom", "general") else 4
        config = profiles.policy(
            {
                "profile": domain,
                "fields": keys[protected:] if domain == "custom" else [],
            }
        )
        values = rows[0]
        text = "\n".join(f"{k}: {v}" for k, v in zip(keys, values))
        expected = dict(zip(keys[protected:], values[protected:]))
        start = time.monotonic()
        draft = engine.redact(
            text, lambda x: config.chat(runtime, x), config=config, allow_review=True
        )
        output = draft["redacted_text"]
        fields = records.extract_fields(output, config, runtime, [])
        removed = sum(v not in output for v in values[:protected])
        kept = sum(v in output for v in expected.values())
        correct = sum(fields.get(k) == v for k, v in expected.items())
        false = sum(v is not None and expected.get(k) != v for k, v in fields.items())
        populated = sum(v is not None for v in fields.values())
        stats = [
            removed,
            protected,
            draft["redactions"],
            kept,
            len(expected),
            correct,
            false,
            populated,
            len(draft["review_ranges"]),
        ]
        print(domain, stats, "seconds", round(time.monotonic() - start, 2), flush=True)
        totals = [a + b for a, b in zip(totals, stats)]
finally:
    runtime.stop()
print(
    "removed / expected / masks / retained / expected / correct fields / wrong / populated / flagged sections",
    totals,
)
assert totals[0] == totals[1] and totals[3] == totals[4] == totals[5] and totals[6] == 0
