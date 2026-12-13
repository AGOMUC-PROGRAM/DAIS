import hashlib
import io
import json
import unittest
import zipfile
from unittest.mock import patch
import updates


class Updates(unittest.TestCase):
    def setUp(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("DAIS/install.sh", "#!/bin/sh")
            z.writestr("DAIS/app.py", "# fixture")
        self.data = buf.getvalue()
        self.asset = {"name": "DAIS-source-rc2.zip", "state": "uploaded", "size": len(self.data),
                      "digest": "sha256:" + hashlib.sha256(self.data).hexdigest()}
        self.release = {"tag_name": "v0.1.0-rc.2", "assets": [self.asset]}

    def feed(self):
        return json.dumps([self.release]).encode()

    def test_versions(self):
        self.assertLess(updates.version("v1.0.0-beta.10"), updates.version("v1.0.0-rc.1"))
        self.assertLess(updates.version("v1.0.0-rc.10"), updates.version("v1.0.0"))
        self.assertIsNone(updates.version("../../unknown"))

    @patch("updates.fetch")
    def test_verified(self, fetch):
        fetch.side_effect = [self.feed(), self.feed(), self.data]
        self.assertEqual(updates.download(updates.check()), self.data)

    @patch("updates.fetch")
    def test_checksum_and_stale_selection(self, fetch):
        fetch.side_effect = [self.feed(), self.feed(), b'x' * len(self.data), self.feed()]
        package = updates.check()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            updates.download(package)
        with self.assertRaisesRegex(ValueError, "changed"):
            updates.download(package | {"name": "wrong.zip"})

    @patch("updates.fetch")
    def test_current_and_unpublished(self, fetch):
        self.release["tag_name"] = updates.VERSION
        fetch.side_effect = [self.feed(), b"[]"]
        self.assertIsNone(updates.check())
        with self.assertRaisesRegex(ValueError, "published"):
            updates.check()

    @patch("updates.fetch")
    def test_no_digest(self, fetch):
        self.asset.pop("digest")
        fetch.return_value = self.feed()
        with self.assertRaisesRegex(ValueError, "checksum"):
            updates.check()
