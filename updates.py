"""User-initiated release checks. Never install or execute downloaded files."""
import hashlib
import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from urllib.parse import urlsplit

VERSION = "v0.1.0-rc.1"
REPO = "AGOMUC-PROGRAM/DAIS-Mark-1"
FEED = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
LIMIT = 16 * 1024 * 1024


def version(tag):
    match = re.fullmatch(r"v(\d{1,6})\.(\d{1,6})\.(\d{1,6})(?:-(alpha|beta|rc)\.(\d{1,6}))?", tag)
    if match:
        return (*map(int, match.groups()[:3]), ("alpha", "beta", "rc", None).index(match[4]),
                int(match[5] or 0))


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or dest.netloc not in {
            "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
        }:
            raise ValueError("Unexpected release download host.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "DAIS-Mark-1-updater"})
    try:
        with urllib.request.build_opener(ReleaseRedirect()).open(request, timeout=15) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError("Release feed or package unavailable. No files changed.") from exc
        raise ValueError(f"GitHub returned HTTP {exc.code}. Try again later.") from exc
    except OSError as exc:
        raise ValueError("Cannot reach GitHub. Check your connection and try again.") from exc
    if len(data) > limit:
        raise ValueError("Release data exceeds the download limit.")
    return data


def check():
    releases = json.loads(fetch(FEED, 4 * 1024 * 1024))
    if not isinstance(releases, list):
        raise ValueError("Invalid release feed.")
    current = version(VERSION)
    candidates = []
    for release in releases:
        tag = release.get("tag_name", "")
        code = version(tag)
        if not code or release.get("draft") or (current[3] == 3 and
                (code[3] < 3 or release.get("prerelease"))):
            continue
        candidates.append((code, release))
    if not candidates:
        raise ValueError("No compatible releases have been published yet.")
    code, latest = max(candidates, key=lambda pair: pair[0])
    if code <= current:
        return None
    packages = [a for a in latest["assets"] if a.get("state") == "uploaded"
                and re.fullmatch(r"DAIS-source-[a-zA-Z0-9.-]+\.zip", a["name"])]
    if len(packages) != 1:
        raise ValueError("The latest release has no unique DAIS source ZIP.")
    asset = packages[0]
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest) or not 0 < asset["size"] <= LIMIT:
        raise ValueError("Missing checksum or unsupported package size.")
    return {"version": latest["tag_name"], "name": asset["name"],
            "size": asset["size"], "sha256": digest[7:]}


def download(selection):
    package = check()
    if not package or selection != package:
        raise ValueError("The available release changed. Check for updates again.")
    url = f"https://github.com/{REPO}/releases/download/{package['version']}/{package['name']}"
    data = fetch(url, package["size"])
    if len(data) != package["size"] or hashlib.sha256(data).hexdigest() != package["sha256"]:
        raise ValueError("Download failed SHA-256 verification. Discarded.")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if ("DAIS/install.sh" not in names or "DAIS/app.py" not in names or
                any(not n.startswith("DAIS/") or "\\" in n or ".." in n.split("/") or
                    n.startswith(("DAIS/.venv/", "DAIS/.dais/")) for n in names)):
            raise ValueError("Unexpected DAIS archive layout.")
    return data
