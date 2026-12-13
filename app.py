import base64
import binascii
import json
import os
from pathlib import Path
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from engine import extract, redact
from runtime import Runtime
import records
import profiles
import logging
import telemetry
import updates
import zipfile
import sys
from model_files import DIGESTS, local_path

PORT = int(os.getenv("SENTINEL_PORT", "18765"))
HOST = f"127.0.0.1:{PORT}"
TOKEN = secrets.token_urlsafe(32)
runtime = Runtime()
inference = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, value, content_type="application/json"):
        data = (
            json.dumps(value, ensure_ascii=False).encode()
            if content_type == "application/json"
            else value
        )
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def allowed(self):
        return (
            self.headers.get("Host") == HOST
            and self.headers.get("Origin", "http://" + HOST) == "http://" + HOST
        )

    def model_status(self):
        return self.reply(200, {
            "status": runtime.status, "usage": telemetry.latest, "mode": runtime.mode,
            "model": runtime.model,
            "installed": [size for size in DIGESTS if local_path(size, sys.prefix).is_file()],
        })

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {"error": "Local access only"})
        if self.path in ("/DAIS_LOGO.png", "/DAIS-icon.svg"):
            mime = "image/png" if self.path.endswith(".png") else "image/svg+xml"
            return self.reply(200, Path(__file__).with_name(self.path[1:]).read_bytes(), mime)
        if self.path == "/":
            page = (
                Path(__file__)
                .with_name("index.html")
                .read_bytes()
                .replace(b"__PRECISION_WARNING__", json.dumps(profiles.RISK).encode())
                .replace(b"__VERSION__", updates.VERSION.encode())
                .replace(b"__TOKEN__", TOKEN.encode())
                .replace(b"__PROFILES__", json.dumps(profiles.options()).encode())
            )
            return self.reply(200, page, "text/html")
        if self.path == "/api/status":
            return self.model_status()
        self.reply(404, {"error": "Unknown endpoint"})

    def do_POST(self):
        if not self.allowed() or not secrets.compare_digest(
            self.headers.get("X-Sentinel-Key", ""), TOKEN
        ):
            return self.reply(403, {"error": "Local API key required"})
        if self.path in ("/api/updates/check", "/api/updates/download"):
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 2048:
                    raise ValueError("Invalid release request.")
                body = json.loads(self.rfile.read(size) or b"{}")
                if self.path == "/api/updates/check":
                    return self.reply(200, {"package": updates.check()})
                return self.reply(200, updates.download(body), "application/zip")
            except (TypeError, KeyError, AttributeError, zipfile.BadZipFile, json.JSONDecodeError):
                return self.reply(502, {"error": "Invalid release information. Try again later."})
            except ValueError as exc:
                return self.reply(502, {"error": str(exc)})
        if self.path in ("/api/start", "/api/stop", "/api/shutdown"):
            if self.path == "/api/start":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 <= length <= 1024:
                        raise ValueError
                    body = json.loads(self.rfile.read(length)) if length else {}
                    if not isinstance(body, dict):
                        raise ValueError
                    model = body.get("model", "4B")
                    if model not in ("4B", "8B"):
                        raise ValueError
                    if not inference.acquire(blocking=False):
                        return self.reply(409, {"error": "Wait for processing to finish."})
                    try:
                        if runtime.status == "Ready" and runtime.model != model:
                            runtime.stop()
                        runtime.start(model, install=body.get("install") is True)
                    finally:
                        inference.release()
                except ValueError:
                    return self.reply(400, {"error": "Choose 4B or 8B."})
            else:
                runtime.stop()
            self.model_status()
            if self.path == "/api/shutdown":
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path not in (
            "/api/review",
            "/api/prepare",
            "/api/batch",
            "/api/export",
            "/api/preferences",
            "/api/fields",
        ):
            return self.reply(404, {"error": "Unknown endpoint"})
        if not inference.acquire(blocking=False):
            return self.reply(409, {"error": "Another document is processing"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 150_000_000:
                return self.reply(413, {"error": "Maximum request size is 150 MB"})
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object.")
            if self.path == "/api/preferences":
                config = profiles.policy(body)
                return self.reply(200, {"warnings": config.warnings})
            if self.path == "/api/export":
                if body.get("approved") is not True:
                    raise ValueError("Review and approve the records first.")
                fmt = body["format"]
                if fmt.startswith("zip-"):
                    data = records.export_archive(body["groups"], fmt[4:])
                else:
                    data = records.export(body["rows"], fmt)
                return self.reply(200, data, "application/octet-stream")
            if runtime.status != "Ready":
                return self.reply(409, {"error": "Start the model and wait for Ready"})
            config = profiles.policy(body)
            instructions = config.instructions
            if self.path == "/api/batch":
                rows = records.process(body, runtime, config)
                names = body.get("output_names") or [
                    k for k, a in zip(body["keys"], body["actions"]) if a != "remove"
                ]
                warnings = records.check_rows(rows, names, config)
                return self.reply(200, {"rows": rows, "warnings": warnings})
            if self.path == "/api/fields":
                warnings = []
                data = records.extract_fields(body["text"], config, runtime, warnings)
                if body.get("with_warnings"):
                    return self.reply(200, {"record": data, "warnings": warnings})
                return self.reply(200, data)
            if self.path == "/api/prepare" and "records" in body:
                data = json.dumps(body["records"], ensure_ascii=False).encode()
                body["name"] = "records.json"
            else:
                data = base64.b64decode(body["data"], validate=True)
            if self.path == "/api/prepare":
                if len(data) > 64_000_000:
                    raise ValueError("Maximum table file size is 64 MB.")
                targets = config.fields
                tables = records.load_tables(body["name"], data)
                if not tables:
                    raise ValueError("No populated tables.")
                return self.reply(
                    200,
                    {
                        "fields": targets,
                        "tables": [
                            records.propose(
                                k, r, instructions, runtime, targets, config
                            )
                            for k, r in tables
                        ],
                    },
                )
            if len(data) > 10_000_000:
                return self.reply(413, {"error": "Maximum file size is 10 MB"})
            try:
                pages = []
                if not config.incident and Path(body["name"]).suffix.lower() in (
                    ".xlsx",
                    ".csv",
                    ".json",
                ):
                    raise ValueError("Use /api/prepare for structured profile data.")
                original, fields = extract(body["name"], data, pages)
            except ValueError as e:
                if type(e) is ValueError:
                    raise
                raise ValueError("Cannot decode this file. Check the file contents.")
            except Exception:
                raise ValueError(
                    "Cannot read the document. Check its format and encryption."
                )
            result = redact(
                original,
                lambda chunk: config.chat(runtime, chunk),
                fields,
                instructions=instructions,
                allow_review=True,
                config=config,
            )
            result["ocr_pages"] = pages
            warnings = profiles.warnings_for(result["redacted_text"], config)
            if profiles.INJECTION.search(original):
                warnings.append(
                    "Source contains command-like text. Inspect all fields."
                )
            result["warnings"] = warnings
            if config.fields and Path(body["name"]).suffix.lower() in (".pdf", ".txt"):
                result["fields"] = config.fields
                if not result["review_ranges"]:
                    try:
                        result["record"] = records.extract_fields(
                            result["redacted_text"], config, runtime, warnings
                        )
                    except (ValueError, OSError, KeyError, TypeError):
                        result["extraction_error"] = (
                            "Automatic extraction incomplete. Check the draft and retry extraction."
                        )
            if body.get("include_original") is True:
                result["original"] = original
            self.reply(200, {"status": "requires_review", **result})
        except (
            KeyError,
            TypeError,
            AttributeError,
            UnicodeError,
            binascii.Error,
            json.JSONDecodeError,
        ):
            self.reply(422, {"error": "Invalid request or model output"})
        except ValueError as e:
            self.reply(
                422, {"error": str(e) if type(e) is ValueError else "Malformed input."}
            )
        except Exception:
            self.reply(
                503,
                {
                    "error": "Local processing failed or was interrupted. No export prepared."
                },
            )
        finally:
            inference.release()


if __name__ == "__main__":
    logging.getLogger("pypdf").disabled = True
    logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        threading.Thread(target=telemetry.monitor, daemon=True).start()
        print(f"Open http://{HOST}", flush=True)
        if "--open" in sys.argv:
            from desktop import open_dashboard
            threading.Thread(target=open_dashboard, args=(PORT,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            runtime.stop()
            if runtime.worker and runtime.worker.is_alive():
                runtime.worker.join(timeout=32)
