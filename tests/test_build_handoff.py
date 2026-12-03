import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class TestBuildHandoff(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.repository = root / "openapi"
        self.repository.mkdir()
        (self.repository / "defs").mkdir()
        shutil.copy2(
            Path(__file__).resolve().parent.parent / "Makefile",
            self.repository / "Makefile",
        )
        self.source = root / "codez-spec"
        (self.source / "dist").mkdir(parents=True)
        (self.source / "build.py").write_text("pass\n")
        (self.source / "dist" / "asana_oas_docs.yaml").write_text(
            "Legacy combined documentation"
        )
        (self.source / "dist" / "asana_oas_sdk.yaml").write_text("SDK input")
        (self.source / "app_components_oas.yaml").write_text("App Components")

    def build(self):
        return subprocess.run(
            ["make", "build_spec"],
            cwd=self.repository,
            env={**os.environ, "OPENAPI_DIR": str(self.source)},
            check=True,
            capture_output=True,
            text=True,
        )

    def test_companion_keeps_legacy_manual_build_working(self):
        self.build()
        self.assertEqual(
            (self.repository / "defs" / "asana_oas.yaml").read_text(),
            "Legacy combined documentation",
        )

    def test_updated_codez_uses_its_consumer_safe_exporter(self):
        scripts = self.source / "github_actions_scripts"
        scripts.mkdir()
        (scripts / "export_public_artifacts.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "destination = Path(sys.argv[sys.argv.index('--destination') + 1])\n"
            "(destination / 'defs' / 'asana_oas.yaml').write_text('Filtered consumer specification')\n"
        )
        self.build()
        self.assertEqual(
            (self.repository / "defs" / "asana_oas.yaml").read_text(),
            "Filtered consumer specification",
        )

    def test_legacy_codez_cannot_overwrite_consumers_after_product_handoff(self):
        (self.repository / "docs").mkdir()
        (self.repository / "docs" / "manifest.json").write_text('{"version": 1}')
        with self.assertRaises(subprocess.CalledProcessError):
            self.build()
        self.assertFalse((self.repository / "defs" / "asana_oas.yaml").exists())

    def test_failed_new_export_does_not_fall_back_to_combined_documentation(self):
        scripts = self.source / "github_actions_scripts"
        scripts.mkdir()
        (scripts / "export_public_artifacts.py").write_text("raise SystemExit(4)\n")
        with self.assertRaises(subprocess.CalledProcessError):
            self.build()
        self.assertFalse((self.repository / "defs" / "asana_oas.yaml").exists())


if __name__ == "__main__":
    unittest.main()
