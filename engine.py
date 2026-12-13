"""Local input extraction, constrained inference and deterministic masking."""

import csv
from functools import cache
import geonamescache
import io
import json
import re
import zipfile
from pathlib import Path

from openpyxl import load_workbook
from ocr import read_pdf

LIMIT = 60000
TYPES = ["PERSON", "PHONE", "REMOVE"]
SCHEMA = {
    "type": "object",
    "properties": {
        "matches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "phrase": {"type": "string"},
                    "kind": {"type": "string", "enum": TYPES},
                },
                "required": ["phrase", "kind"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["matches"],
    "additionalProperties": False,
}
MOBILE = re.compile(r"(?<![\w.])(?:\+?91[ -]?|0)?[6-9](?:[ -]?\d){9}(?!\w|\.\d)")
KEEP = re.compile(
    r"\b(address|addr|location|locality|road|street|district|station|village|city|state|landmark|place|area|lat|latitude|lon|lng|long|longitude|coordinates?|gps|pincode|pin code|email|id|fir number|fir no|date|time|category|पता|स्थान|थाना)\b"
)
PERSON = re.compile(
    r"(?:(?:complainant|victim|caller|accused|suspect|witness|informant|officer|father|mother|husband|person|reporter|first|last|full|middle|applicant) ?)*(?:name|naam|नाम)s?"
)
PHONE = re.compile(
    r"\b(phone|mobile|telephone|landline|contact|मोबाइल|फोन)(?: ?(?:number|no|num))?s?$"
)
# Keep decimal degrees intact even if a fractional part resembles a mobile number.
PROTECTED = re.compile(
    r"(?i)\b(?:lat|latitude|lon|lng|longitude|gps|coordinates?)\b|(?<!\w)[+-]?\d{1,3}\.\d+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"\b(?:address|location|पता|स्थान)\s*[:=]\s*[^;|\n]*?(?=\b(?:name|phone|mobile|contact|नाम|फोन|मोबाइल)\b|[;|\n]|\.\s+\w|$)"
)


def field_kind(label):
    label = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(label))
    label = re.sub(r"[_\s./:-]+", " ", label.lower()).strip()
    if re.search(
        r"\b(narrative|description|remarks|summary|details|text|statement)\b", label
    ):
        return None
    if label == "fir" or KEEP.search(label):
        return "keep"
    if PERSON.fullmatch(label):
        return "PERSON"
    if PHONE.search(label):
        return "PHONE"
    return None


def append_table(output, rows, fields):
    headers = None
    for row in rows:
        if not any(value is not None and value != "" for value in row):
            continue
        if headers is None:
            headers = [field_kind(value) for value in row]
            is_header = any(headers)
        else:
            is_header = False
        for index, value in enumerate(row):
            if index:
                output.write(" | ")
            left = output.tell()
            output.write("" if value is None else str(value))
            kind = headers[index] if index < len(headers) else None
            if is_header:
                kind = "keep"
            if kind and output.tell() > left:
                fields.append((left, output.tell(), kind))
        output.write("\n")
        if output.tell() > LIMIT:
            raise ValueError("Table exceeds 60,000 characters.")


def json_fields(text):
    # Use the original token boundaries so coordinates keep their exact precision.
    token = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\]]|[^\s,:{}\[\]"]+')
    stack = []
    kind = None
    for m in token.finditer(text):
        value = m.group()
        if value in ("{", "["):
            stack.append(kind)
        elif value in ("}", "]"):
            stack.pop()
            kind = stack[-1] if stack else None
        elif value.startswith('"') and re.match(r"\s*:", text[m.end() : m.end() + 100]):
            key = json.loads(value)
            kind = (
                "keep"
                if stack and stack[-1] == "keep" and key.lower() == "name"
                else field_kind(key)
            )
            yield m.start(), m.end(), "keep"
        elif kind and value not in ('""', "null", "true", "false"):
            if value.startswith('"'):
                yield m.start() + 1, m.end() - 1, kind
            else:
                yield m.start(), m.end(), "keep" if kind == "keep" else kind + "_NUMBER"


def extract(name, data, pages=None):
    fields = []
    ext = Path(name).suffix.lower()
    stream = io.BytesIO(data)
    if ext == ".pdf":
        text = read_pdf(data, pages if pages is not None else [])
    elif ext == ".xlsx":
        with zipfile.ZipFile(stream) as archive:
            if sum(f.file_size for f in archive.infolist()) > 32_000_000:
                raise ValueError("Workbook exceeds the expanded size limit.")
        workbook = load_workbook(
            stream, read_only=True, data_only=False, keep_links=False
        )
        output = io.StringIO()
        try:
            for sheet in workbook:
                if (
                    sheet.max_row
                    and sheet.max_column
                    and sheet.max_row * sheet.max_column > 120000
                ):
                    raise ValueError("Workbook sheet exceeds the cell limit.")
                append_table(output, sheet.values, fields)
                output.write("\n")
        finally:
            workbook.close()
        text = output.getvalue()
    elif ext in {".json", ".csv", ".txt"}:
        text = data.decode("utf-8-sig")
        if ext == ".json":
            json.loads(text)
            fields.extend(json_fields(text))
        if ext == ".csv":
            output = io.StringIO()
            append_table(output, csv.reader(io.StringIO(text), strict=True), fields)
            text = output.getvalue()
    else:
        raise ValueError("Choose PDF, XLSX, JSON, CSV or TXT.")
    if not text.strip() or len(text) > LIMIT:
        raise ValueError(
            "Choose a nonempty document with at most 60,000 extracted characters."
        )
    return text, fields


@cache
def cities():
    data = geonamescache.GeonamesCache().get_cities()
    return {
        city["name"].casefold() for city in data.values() if city["countrycode"] == "IN"
    }


def location_context(text, left, phrase):
    before = text[max(0, left - 60) : left]
    return phrase.casefold() in cities() and re.search(
        r"(?:\b(?:in|at|near|city|district|from|location|address)[: ]*|\d[ ,]+)$",
        before,
        re.I,
    )


def remove_email(instructions):
    return any(
        re.search(
            r"\b(?:remove|drop|mask|delete|redact|exclude|hide)\b[^.;\n]*?\be-?mails?\b",
            clause,
            re.I,
        )
        and not re.search(
            r"\b(?:keep|retain|preserve|except|not|never)\b", clause, re.I
        )
        for clause in re.split(r"[.;\n]", instructions)
    )


def source_matches(chunk, phrase, kind):
    # PDF layout breaks and OCR spacing can differ from the copied phrase.
    if kind == "PHONE":
        digits = re.sub(r"[+()\s-]", "", phrase)
        if not digits.isdigit() or not 6 <= len(digits) <= 15:
            return
        pattern = r"\+?" + r"[()\s-]*".join(digits)
    else:
        pattern = r"\s+".join(re.escape(part) for part in phrase.split())
    if phrase[0].isalnum():
        pattern = r"(?<!\w)" + pattern
    if phrase[-1].isalnum():
        pattern += r"(?!\w)"
    yield from re.finditer(pattern, chunk, re.IGNORECASE)


def redact(text, chat, fields=(), instructions="", *, allow_review=False, config=None):
    ranges = []
    custom = bool(instructions) or (
        config is not None
        and (not config.incident or config.remove != config.template.remove)
    )
    # Keep offsets fixed while hiding known fields from the model. The same name
    # can occur both as a person and within a street address.
    masked = list(text)
    spans = []
    for left, right, kind in fields:
        masked[left:right] = " " * (right - left)
        if kind != "keep":
            spans.append((left, right, kind))
    unstructured = "".join(masked)
    spans.extend((m.start(), m.end(), "PHONE") for m in MOBILE.finditer(unstructured))
    if remove_email(instructions):
        spans.extend(
            (m.start(), m.end(), "REMOVE")
            for m in re.finditer(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", unstructured)
        )
    if config and (not config.incident or config.remove != config.template.remove):
        from profiles import detections

        spans.extend(detections(unstructured, config))
    for match in () if custom else PROTECTED.finditer(unstructured):
        masked[match.start() : match.end()] = " " * len(match.group())
    visible = "".join(masked)

    for start in range(0, len(text), 1400):
        chunk = visible[start : start + 1600]
        if not any(c.isalnum() for c in chunk):
            continue
        result = chat(chunk)
        if (
            not isinstance(result, dict)
            or set(result) != {"matches"}
            or not isinstance(result["matches"], list)
        ):
            raise ValueError("Invalid model response. Review could not be prepared.")
        unresolved = 0
        for match in result["matches"]:
            if not isinstance(match, dict) or set(match) != {"phrase", "kind"}:
                raise ValueError("Unexpected model fields.")
            phrase, kind = match["phrase"], match["kind"]
            if not isinstance(phrase, str) or kind not in TYPES:
                raise ValueError("Invalid model match.")
            phrase = phrase.strip()
            if (
                not phrase
                or (kind == "REMOVE" and not custom)
                or (kind == "PERSON" and any(c.isdigit() for c in phrase))
            ):
                unresolved += 1
                continue
            verified = False
            for candidate in source_matches(chunk, phrase, kind):
                left, right = start + candidate.start(), start + candidate.end()
                if text[left:right] != candidate.group():
                    continue
                verified = True
                if kind == "PERSON" and location_context(text, left, phrase):
                    continue
                spans.append((left, right, kind))
            if not verified:
                unresolved += 1
        if unresolved:
            if not allow_review:
                raise ValueError("Unmatched model suggestions require manual review.")
            ranges.append(
                {
                    "first_line": 1 + text.count("\n", 0, start),
                    "last_line": 1 + text.count("\n", 0, start + len(chunk)),
                    "count": unresolved,
                }
            )
        if start + len(chunk) == len(text):
            break
    merged = []
    for left, right, kind in sorted(spans, key=lambda v: (v[0], -v[1])):
        if merged and left < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], right)
        else:
            merged.append([left, right, kind])
    output = text
    for left, right, kind in reversed(merged):
        marker = "[" + kind.removesuffix("_NUMBER") + "]"
        if kind.endswith("_NUMBER"):
            marker = json.dumps(marker)
        output = output[:left] + marker + output[right:]
    return {"redacted_text": output, "redactions": len(merged), "review_ranges": ranges}
