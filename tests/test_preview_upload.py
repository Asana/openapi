import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from preview_upload import upload_preview


class TestPreviewUpload(unittest.TestCase):
    def test_requires_a_preview_destination_before_uploading(self):
        for version in (
            "",
            "stable",
            "1.1",
            "main",
            "v1.1",
            "vstable",
            "vmain",
            "main-en",
        ):
            with self.subTest(version=version), self.assertRaises(ValueError):
                upload_preview(version, Path("missing.json"))

    def test_uploads_converted_product_specs_with_the_key_and_preview_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "products": [
                            {"slug": p, "file": f"{p}.yaml"}
                            for p in ("asana", "example")
                        ],
                    }
                )
            )
            for product in ("asana", "example"):
                (root / f"{product}.yaml").write_text("info: {title: café}\n")
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                upload_preview("test-preview", manifest)
            self.assertEqual(run.call_count, 2)
            for call, product in zip(run.call_args_list, ("asana", "example")):
                args = call.args[0]
                self.assertEqual(args[args.index("--branch") + 1], "test-preview")
                self.assertEqual(args[args.index("--key") + 1], "test-key")
                self.assertEqual(args[args.index("--slug") + 1], product)
                self.assertEqual(
                    json.loads((root / f"{product}.json").read_text()),
                    {"info": {"title": "café"}},
                )

    def test_upload_failure_is_fatal_without_exposing_the_key(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "asana.yaml").write_text("openapi: 3.0.0")
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "products": [{"slug": "asana", "file": "asana.yaml"}],
                    }
                )
            )
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 1)
                ),
                self.assertRaisesRegex(RuntimeError, "preview upload failed") as caught,
            ):
                upload_preview("test-preview", manifest)
            self.assertNotIn("test-key", str(caught.exception))
