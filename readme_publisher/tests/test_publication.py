import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from readme_publisher.manifest import load_specifications
from readme_publisher.publication import publish_specifications


def write_manifest(directory, products=("asana", "command")):
    for product in products:
        (directory / f"{product}.yaml").write_text("openapi: 3.0.0\n")
    manifest = directory / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "products": [{"slug": p, "file": f"{p}.yaml"} for p in products],
            }
        )
    )
    return manifest


class TestPublication(unittest.TestCase):
    def setUp(self):
        patch = mock.patch("readme_publisher.publication.ReferenceMigration")
        self.migrations = patch.start()
        self.migration = self.migrations.return_value
        self.addCleanup(patch.stop)

    def test_uploads_separate_definitions_to_same_branch_with_stable_slugs(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                publish_specifications(
                    "test-preview",
                    write_manifest(directory, ("asana", "command", "example")),
                )
            self.assertEqual(run.call_count, 3)
            self.assertEqual(
                [call.args[-1] for call in self.migrations.call_args_list],
                ["command", "example"],
            )
            for call, product in zip(
                run.call_args_list, ("command", "example", "asana")
            ):
                command = call.args[0]
                self.assertEqual(
                    command[command.index("--slug") + 1], f"{product}.json"
                )
                self.assertEqual(command[command.index("--branch") + 1], "test-preview")
                self.assertIn(str(directory / f"{product}.yaml"), command)

    def test_migration_failure_prevents_removing_command_from_asana(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.migration.migrate.side_effect = ValueError("Migration failed")
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                with self.assertRaisesRegex(ValueError, "Migration failed"):
                    publish_specifications("test-preview", write_manifest(directory))
            run.assert_called_once()
            self.assertIn("command.json", run.call_args.args[0])

    def test_untagged_source_only_publishes_asana(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                publish_specifications("1.1", write_manifest(directory, ("asana",)))
            run.assert_called_once()
            self.assertIn("asana.json", run.call_args.args[0])

    def test_missing_reference_fails_before_uploading(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch("subprocess.run") as run,
        ):
            with self.assertRaises(FileNotFoundError):
                publish_specifications("1.1", Path(temporary) / "missing.json")
            run.assert_not_called()

    def test_companion_publishes_legacy_input_until_codez_handoff(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            legacy = directory / "legacy.yaml"
            legacy.write_text("openapi: 3.0.0\n")
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                publish_specifications("1.1", directory / "missing.json", legacy)
            run.assert_called_once()
            self.assertIn(str(legacy), run.call_args.args[0])
            self.assertIn("asana.json", run.call_args.args[0])
            self.migrations.assert_not_called()

    def test_manifest_takes_precedence_over_legacy_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = write_manifest(directory)
            legacy = directory / "legacy.yaml"
            legacy.write_text("openapi: 3.0.0\n")
            self.assertEqual(
                set(load_specifications(manifest, legacy)), {"asana", "command"}
            )
            manifest.write_text('{"version": 999, "products": []}')
            with self.assertRaisesRegex(ValueError, "Unsupported reference manifest"):
                load_specifications(manifest, legacy)

    def test_invalid_manifest_entries_fail_before_uploading(self):
        cases = [
            [{"slug": "command", "file": "command.yaml"}],
            [{"slug": "asana", "file": "../private.yaml"}],
            [{"slug": "../private", "file": "../private.yaml"}],
            [{"slug": "asana", "file": "asana.yaml"}] * 2,
        ]
        for products in cases:
            with (
                self.subTest(products=products),
                tempfile.TemporaryDirectory() as temporary,
            ):
                directory = Path(temporary)
                manifest = write_manifest(directory)
                manifest.write_text(json.dumps({"version": 1, "products": products}))
                with mock.patch("subprocess.run") as run:
                    with self.assertRaises(ValueError):
                        publish_specifications("1.1", manifest)
                    run.assert_not_called()

    def test_missing_product_file_stops_before_any_upload(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = write_manifest(directory)
            (directory / "command.yaml").unlink()
            with mock.patch("subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "missing or linked"):
                    publish_specifications("1.1", manifest)
                run.assert_not_called()

    def test_product_file_cannot_link_to_a_private_specification(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = write_manifest(directory)
            private = directory / "private.yaml"
            private.write_text("Private schema")
            (directory / "command.yaml").unlink()
            (directory / "command.yaml").symlink_to(private)
            with mock.patch("subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "missing or linked"):
                    publish_specifications("1.1", manifest)
                run.assert_not_called()

    def test_later_product_migration_failure_also_blocks_asana_upload(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = write_manifest(Path(temporary), ("asana", "command", "example"))
            self.migration.migrate.side_effect = [None, ValueError("Migration failed")]
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 0)
                ) as run,
            ):
                with self.assertRaisesRegex(ValueError, "Migration failed"):
                    publish_specifications("1.1", manifest)
            self.assertEqual(run.call_count, 2)
            self.assertFalse(
                any("asana.json" in call.args[0] for call in run.call_args_list)
            )

    def test_upload_failure_stops_and_does_not_expose_key_in_exception(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with (
                mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
                mock.patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], 1)
                ) as run,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "upload failed for command"
                ) as error:
                    publish_specifications("1.1", write_manifest(directory))
            self.assertNotIn("test-key", str(error.exception))
            run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
