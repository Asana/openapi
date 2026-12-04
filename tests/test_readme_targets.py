import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import readme_targets
from convert_yaml_to_json import convert_yaml_to_json
from readme_targets import targets


class TestReadmeTargets(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "docs").mkdir()

    def manifest(self, products=("asana", "command")):
        for product in products:
            (self.root / "docs" / f"{product}.yaml").write_text("openapi: 3.0.0\n")
        path = self.root / "docs/manifest.json"
        path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "products": [{"slug": p, "file": f"{p}.yaml"} for p in products],
                }
            )
        )
        return path

    def report(self, version):
        (self.root / ".github").mkdir(exist_ok=True)
        (self.root / ".github/readme-command-migration.json").write_text(
            json.dumps(
                {
                    "status": "verified",
                    "version": version,
                    "pages": {"original": {"slug": "unchanged"}},
                }
            )
        )

    def test_legacy_input_before_first_export(self):
        self.assertEqual(
            targets(self.root), [{"spec": "defs/asana_oas.yaml", "slug": "asana"}]
        )

    def test_command_is_blocked_until_production_report_is_present(self):
        path = self.manifest()
        with self.assertRaisesRegex(ValueError, "one-time Command"):
            targets(self.root, path)
        self.report("test-preview")
        with self.assertRaisesRegex(ValueError, "one-time Command"):
            targets(self.root, path)
        self.report("1.1")
        self.assertEqual(
            targets(self.root, path),
            [
                {"spec": "docs/asana.yaml", "slug": "asana"},
                {"spec": "docs/command.yaml", "slug": "command"},
            ],
        )

    def test_new_products_do_not_need_command_migration(self):
        path = self.manifest(("asana", "example"))
        self.assertEqual(
            [p["slug"] for p in targets(self.root, path)], ["asana", "example"]
        )

    def test_explicit_missing_manifest_does_not_fall_back(self):
        with self.assertRaises(FileNotFoundError):
            targets(self.root, self.root / "missing.json")

    def test_missing_manifest_after_product_export_does_not_fall_back(self):
        (self.root / "docs/asana.yaml").write_text("openapi: 3.0.0")
        with self.assertRaisesRegex(ValueError, "without its manifest"):
            targets(self.root)

    def test_unlisted_and_linked_files_are_rejected(self):
        path = self.manifest(("asana",))
        data = json.loads(path.read_text())
        data["products"][0]["file"] = "../private.yaml"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "specification"):
            targets(self.root, path)
        path = self.manifest(("asana",))
        (self.root / "docs/asana.yaml").unlink()
        (self.root / "docs/asana.yaml").symlink_to(path)
        with self.assertRaisesRegex(ValueError, "specification"):
            targets(self.root, path)

    def test_existing_json_conversion_is_preserved_for_selected_files(self):
        source = self.root / "docs/asana.yaml"
        source.write_text("name: café\nvalues: [1, true, null]\n")
        convert_yaml_to_json([source])
        self.assertEqual(
            json.loads(source.with_suffix(".json").read_text()),
            {"name": "café", "values": [1, True, None]},
        )
        with self.assertRaises(FileNotFoundError):
            convert_yaml_to_json([self.root / "missing.yaml"])

    def test_failed_gate_exits_without_emitting_a_matrix(self):
        manifest = self.manifest()
        script = self.root / "readme_targets.py"
        shutil.copy2(readme_targets.__file__, script)
        result = subprocess.run(
            [sys.executable, str(script), str(manifest)],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("one-time Command", result.stderr)
