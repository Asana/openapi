import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

import requests
import yaml

from rollout.command_reference import (
    ReferenceMigration,
    run_rollout,
)

ROOT = "/branches/test-preview"
ASANA = ROOT + "/apis/asana.json"
COMMAND = ROOT + "/apis/command.json"
RESOURCE = ROOT + "/reference/custom-resource-url"
ORIGINAL = ROOT + "/reference/custom-ticket-url"
SECOND = ROOT + "/reference/create-ticket"
GENERATED_RESOURCE = ROOT + "/reference/generated-resource"
DUPLICATE = ROOT + "/reference/generated-ticket"
SECOND_DUPLICATE = ROOT + "/reference/generated-create-ticket"
NEW_OPERATION = ROOT + "/reference/new-command-operation"


def page(uri, path=None, method="get", parent=None, command=False, body=""):
    return {
        "uri": uri,
        "slug": uri.rsplit("/", 1)[1],
        "title": "A manually customized title",
        "type": "endpoint" if path else "basic",
        "category": {
            "uri": ROOT + "/categories/reference/" + ("Command" if command else "Asana")
        },
        "parent": {"uri": parent},
        "api": {
            "uri": (COMMAND if command else ASANA) if path else None,
            "path": path or "",
            "method": method,
        },
        "content": {"body": body, "excerpt": "manual excerpt", "next": {"pages": []}},
    }


class Response:
    def __init__(self, status, data=None):
        self.status_code = status
        self.data = data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"ReadMe returned {self.status_code}")

    def json(self):
        return {"data": copy.deepcopy(self.data)}


class ReadMe:
    def __init__(self):
        self.headers = {}
        self.calls = []
        self.paths = {
            "/command/tickets/{gid}": {"get": {}},
            "/command/tickets": {"post": {}},
            "/tasks": {"get": {}},
        }
        self.pages = {
            RESOURCE: page(
                RESOURCE,
                body="Manual resource introduction\n{/* START_AUTOMATED_SECTION */}\nGenerated table",
            ),
            ORIGINAL: page(
                ORIGINAL,
                "/command/tickets/{gid}",
                parent=RESOURCE,
                body="Hand-written endpoint details",
            ),
            SECOND: page(SECOND, "/command/tickets", method="post", parent=RESOURCE),
            ROOT + "/reference/gettask": page(
                ROOT + "/reference/gettask", "/tasks", body="Asana documentation"
            ),
        }
        self.fail_patch = None
        self.include_schema = True
        self.include_reference_schema = True
        self.destination = COMMAND

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def request(self, method, url, **kwargs):
        uri = urlsplit(url).path.removeprefix("/v2")
        self.calls.append((method, uri, kwargs))
        if uri == ASANA:
            return Response(
                200,
                {
                    "schema": {"paths": self.paths} if self.include_schema else None,
                    "upload": {"status": "done"},
                },
            )
        if uri == self.destination:
            return Response(200, {"upload": {"status": "done"}})
        if uri == ROOT + "/categories/reference":
            return Response(
                200,
                [
                    {"uri": ROOT + "/categories/reference/Asana"},
                    {"uri": ROOT + "/categories/reference/Command"},
                ],
            )
        if uri.endswith("/pages"):
            category = uri.removesuffix("/pages")
            return Response(
                200,
                [
                    {k: p[k] for k in ("uri", "slug", "parent")}
                    for p in self.pages.values()
                    if p["category"]["uri"] == category
                ],
            )
        if method == "GET":
            if uri not in self.pages:
                return Response(404)
            result = copy.deepcopy(self.pages[uri])
            if (
                kwargs.get("params") == {"reduce": "false"}
                and result["api"]["uri"] == ASANA
                and self.include_reference_schema
            ):
                result["api"]["schema"] = {"paths": self.paths}
            return Response(200, result)
        if method == "PATCH":
            if uri == self.fail_patch:
                raise requests.HTTPError("Temporary ReadMe failure")
            self.pages[uri].update(copy.deepcopy(kwargs["json"]))
            return Response(200)
        if method == "DELETE":
            assert kwargs["params"] == {"cleanup_definition": "false"}
            assert not any(p["parent"]["uri"] == uri for p in self.pages.values())
            del self.pages[uri]
            return Response(204)
        raise AssertionError((method, uri))

    def upload_command(self):
        self.pages.update(
            {
                GENERATED_RESOURCE: page(GENERATED_RESOURCE, command=True),
                DUPLICATE: page(
                    DUPLICATE,
                    "/command/tickets/{gid}",
                    parent=GENERATED_RESOURCE,
                    command=True,
                ),
                SECOND_DUPLICATE: page(
                    SECOND_DUPLICATE,
                    "/command/tickets",
                    method="post",
                    parent=GENERATED_RESOURCE,
                    command=True,
                ),
                NEW_OPERATION: page(
                    NEW_OPERATION,
                    "/command/new",
                    parent=GENERATED_RESOURCE,
                    command=True,
                ),
            }
        )

        for result in self.pages.values():
            if result["api"]["uri"] == COMMAND:
                result["api"]["uri"] = self.destination

    def upload_asana(self):
        self.paths = {"/tasks": {"get": {}}}
        self.pages = {
            uri: p
            for uri, p in self.pages.items()
            if p["api"]["uri"] != ASANA or p["api"]["path"] == "/tasks"
        }


class TestReferenceMigration(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.spec = Path(self.directory.name) / "command.yaml"
        self.spec.write_text(
            yaml.safe_dump(
                {
                    "paths": {
                        "/command/tickets/{gid}": {"get": {}},
                        "/command/tickets": {"post": {}},
                        "/command/new": {"get": {}},
                    }
                }
            )
        )
        self.readme = ReadMe()
        patch = mock.patch(
            "rollout.command_reference.requests.Session",
            return_value=self.readme,
        )
        patch.start()
        self.addCleanup(patch.stop)
        self.migration = ReferenceMigration(
            "test-preview", "test-key", self.spec, "command"
        )

    def test_preserves_original_urls_content_and_hierarchy_through_asana_update(self):
        before = copy.deepcopy(self.readme.pages)
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.readme.upload_asana()
        self.migration.verify()
        for uri in (RESOURCE, ORIGINAL, SECOND):
            self.assertEqual(self.readme.pages[uri]["content"], before[uri]["content"])
            self.assertEqual(self.readme.pages[uri]["slug"], before[uri]["slug"])
            self.assertEqual(self.readme.pages[uri]["parent"], before[uri]["parent"])
            self.assertTrue(
                self.readme.pages[uri]["category"]["uri"].endswith("/Command")
            )
        self.assertEqual(self.readme.pages[ORIGINAL]["api"]["uri"], COMMAND)
        self.assertEqual(self.readme.pages[NEW_OPERATION]["parent"]["uri"], RESOURCE)
        self.assertNotIn(DUPLICATE, self.readme.pages)
        self.assertNotIn(SECOND_DUPLICATE, self.readme.pages)
        self.assertNotIn(GENERATED_RESOURCE, self.readme.pages)
        self.assertEqual(
            self.readme.pages[ROOT + "/reference/gettask"],
            before[ROOT + "/reference/gettask"],
        )

    def test_discovers_originals_when_definition_metadata_omits_schema(self):
        self.readme.include_schema = False
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.readme.upload_asana()
        self.migration.verify()
        self.assertEqual(self.readme.pages[ORIGINAL]["api"]["uri"], COMMAND)

    def test_preserves_manual_child_pages(self):
        child = ROOT + "/reference/manual-command-guide"
        self.readme.pages[child] = page(child, parent=RESOURCE, body="Custom guide")
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.assertEqual(self.readme.pages[child]["content"]["body"], "Custom guide")
        self.assertTrue(
            self.readme.pages[child]["category"]["uri"].endswith("/Command")
        )

    def test_migration_uses_the_requested_product_definition(self):
        self.readme.destination = ROOT + "/apis/example.json"
        migration = ReferenceMigration("test-preview", "test-key", self.spec, "example")
        before = copy.deepcopy(self.readme.pages)
        migration.capture()
        self.readme.upload_command()
        migration.migrate()
        self.readme.upload_asana()
        migration.verify()
        self.assertEqual(
            self.readme.pages[ORIGINAL]["api"]["uri"], self.readme.destination
        )
        self.assertEqual(
            self.readme.pages[ORIGINAL]["content"], before[ORIGINAL]["content"]
        )
        self.assertNotIn(DUPLICATE, self.readme.pages)

    def test_discovers_originals_when_schema_metadata_has_no_paths(self):
        for schema in ({}, {"openapi": "3.0.1"}):
            with (
                self.subTest(schema=schema),
                mock.patch.object(
                    self.readme,
                    "get",
                    return_value=Response(
                        200, {"schema": schema, "upload": {"status": "done"}}
                    ),
                ),
            ):
                migration = ReferenceMigration(
                    "test-preview", "test-key", self.spec, "command"
                )
                migration.capture()
                self.assertEqual(set(migration.originals), {RESOURCE, ORIGINAL, SECOND})

    def test_repeat_after_success_requires_no_reference_page_migration(self):
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.readme.upload_asana()
        before = copy.deepcopy(self.readme.pages)
        self.readme.calls.clear()
        again = ReferenceMigration("test-preview", "test-key", self.spec, "command")
        again.capture()
        again.migrate()
        again.verify()
        self.assertEqual(self.readme.pages, before)
        self.assertEqual(
            [call[:2] for call in self.readme.calls], [("GET", ASANA), ("GET", COMMAND)]
        )

    def test_repeat_publish_preserves_pages_when_definition_omits_schema(self):
        alias = ROOT + "/reference/another-ticket-url"
        self.readme.pages[alias] = page(
            alias,
            "/command/tickets/{gid}",
            parent=RESOURCE,
            body="Another original URL with manual content",
        )
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.readme.upload_asana()
        before = copy.deepcopy(self.readme.pages)
        for schema in (None, {}, {"openapi": "3.0.1"}):
            with (
                self.subTest(schema=schema),
                mock.patch.object(
                    self.readme,
                    "get",
                    return_value=Response(
                        200, {"schema": schema, "upload": {"status": "done"}}
                    ),
                ),
            ):
                self.readme.calls.clear()
                again = ReferenceMigration(
                    "test-preview", "test-key", self.spec, "command"
                )
                again.capture()
                again.migrate()
                again.verify()
                self.assertEqual(self.readme.pages, before)
                self.assertFalse(
                    any(method != "GET" for method, _, _ in self.readme.calls)
                )

    def test_unavailable_full_schema_stops_before_modifying_pages(self):
        self.readme.include_schema = False
        self.readme.include_reference_schema = False
        before = copy.deepcopy(self.readme.pages)
        with self.assertRaisesRegex(ValueError, "complete published Asana definition"):
            self.migration.capture()
        self.assertEqual(self.readme.pages, before)
        self.assertFalse(any(method != "GET" for method, _, _ in self.readme.calls))

    def test_refuses_to_delete_a_generated_copy_with_manual_content(self):
        self.migration.capture()
        self.readme.upload_command()
        self.readme.pages[DUPLICATE]["content"]["body"] = "Someone edited this page"
        before = copy.deepcopy(self.readme.pages)
        with self.assertRaisesRegex(ValueError, "contains manual content"):
            self.migration.migrate()
        self.assertEqual(self.readme.pages, before)

    def test_nested_resource_pages_are_preserved_and_duplicates_deleted_leaf_first(
        self,
    ):
        old_root = ROOT + "/reference/custom-command-root"
        generated_root = ROOT + "/reference/generated-command-root"
        self.readme.pages[old_root] = page(old_root, body="Manual root introduction")
        self.readme.pages[RESOURCE]["parent"] = {"uri": old_root}
        self.migration.capture()
        self.readme.upload_command()
        self.readme.pages[generated_root] = page(generated_root, command=True)
        self.readme.pages[GENERATED_RESOURCE]["parent"] = {"uri": generated_root}
        self.migration.migrate()
        self.assertEqual(self.readme.pages[RESOURCE]["parent"]["uri"], old_root)
        self.assertEqual(
            self.readme.pages[old_root]["content"]["body"], "Manual root introduction"
        )
        self.assertNotIn(generated_root, self.readme.pages)

    def test_refuses_to_delete_a_copy_edited_after_originals_move(self):
        self.migration.capture()
        self.readme.upload_command()
        original_request = self.readme.request

        def request(method, url, **kwargs):
            result = original_request(method, url, **kwargs)
            if method == "PATCH" and url.endswith("/create-ticket"):
                self.readme.pages[DUPLICATE]["content"]["body"] = "New manual edit"
            return result

        self.readme.request = request
        with self.assertRaisesRegex(ValueError, "edited during migration"):
            self.migration.migrate()
        self.assertEqual(
            self.readme.pages[DUPLICATE]["content"]["body"], "New manual edit"
        )
        self.assertIn("/command/tickets", self.readme.paths)

    def test_rejects_uris_outside_the_preview(self):
        with self.assertRaisesRegex(ValueError, "outside its branch"):
            self.migration._request("GET", "/branches/1.1/reference/gettask")
        self.assertFalse(self.readme.calls)

    def test_missing_originals_abort_before_uploading_anything(self):
        del self.readme.pages[ORIGINAL]
        with self.assertRaisesRegex(ValueError, "Missing existing"):
            self.migration.capture()
        self.assertFalse(any(method != "GET" for method, _, _ in self.readme.calls))

    def test_shared_navigation_aborts_before_modifying_pages(self):
        self.readme.pages[ROOT + "/reference/shared-task"] = page(
            ROOT + "/reference/shared-task", "/tasks", parent=RESOURCE
        )
        with self.assertRaisesRegex(ValueError, "shared with another product"):
            self.migration.capture()

    def test_partial_failure_keeps_original_urls_and_manual_content(self):
        before = copy.deepcopy(self.readme.pages)
        self.migration.capture()
        self.readme.upload_command()
        self.readme.fail_patch = SECOND
        with self.assertRaises(requests.HTTPError):
            self.migration.migrate()
        for uri in (RESOURCE, ORIGINAL, SECOND):
            self.assertEqual(self.readme.pages[uri]["content"], before[uri]["content"])
        self.assertIn("/command/tickets", self.readme.paths)

    def test_modified_original_content_is_detected(self):
        self.migration.capture()
        self.readme.upload_command()
        self.migration.migrate()
        self.readme.pages[ORIGINAL]["content"]["body"] = "Unexpected change"
        with self.assertRaisesRegex(ValueError, "content changed"):
            self.migration.verify()

    def test_partial_migration_retry_stops_before_adopting_leftover_duplicates(self):
        self.migration.capture()
        self.readme.upload_command()
        self.readme.fail_patch = SECOND
        with self.assertRaises(requests.HTTPError):
            self.migration.migrate()
        before = copy.deepcopy(self.readme.pages)
        self.readme.calls.clear()
        again = ReferenceMigration("test-preview", "test-key", self.spec, "command")
        with self.assertRaisesRegex(ValueError, "reconcile.*before retrying"):
            again.capture()
        self.assertEqual(self.readme.pages, before)
        self.assertFalse(any(method != "GET" for method, _, _ in self.readme.calls))

    def test_retry_with_omitted_schema_stops_after_originals_have_moved(self):
        self.migration.capture()
        self.readme.upload_command()
        request = self.readme.request

        def fail_delete(method, url, **kwargs):
            if method == "DELETE":
                raise requests.HTTPError("Temporary ReadMe failure")
            return request(method, url, **kwargs)

        self.readme.request = fail_delete
        with self.assertRaises(requests.HTTPError):
            self.migration.migrate()
        self.readme.include_schema = False
        before = copy.deepcopy(self.readme.pages)
        self.readme.calls.clear()
        again = ReferenceMigration("test-preview", "test-key", self.spec, "command")
        with self.assertRaisesRegex(ValueError, "reconcile.*before retrying"):
            again.capture()
        self.assertEqual(self.readme.pages, before)
        self.assertFalse(any(method != "GET" for method, _, _ in self.readme.calls))

    def rollout_inputs(self):
        root = Path(self.directory.name)
        asana = root / "asana.yaml"
        asana.write_text(yaml.safe_dump({"paths": {"/tasks": {"get": {}}}}))
        return asana, root / "before.json", root / "report.json"

    def test_plan_performs_no_uploads_or_page_writes(self):
        asana, snapshot, report = self.rollout_inputs()
        with (
            mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
            mock.patch("subprocess.run") as upload,
        ):
            result = run_rollout("test-preview", asana, self.spec)
        self.assertEqual(result["status"], "planned")
        upload.assert_not_called()
        self.assertFalse(snapshot.exists())
        self.assertFalse(report.exists())

    def test_apply_snapshots_before_writes_and_reports_only_after_verification(self):
        asana, snapshot, report = self.rollout_inputs()
        before = copy.deepcopy(self.readme.pages)

        def upload(command, **kwargs):
            self.assertTrue(snapshot.exists())
            self.assertFalse(report.exists())
            if command[command.index("--slug") + 1] == "command.json":
                self.readme.upload_command()
            else:
                self.readme.upload_asana()
            return subprocess.CompletedProcess(command, 0)

        with (
            mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
            mock.patch("subprocess.run", side_effect=upload),
        ):
            result = run_rollout(
                "test-preview",
                asana,
                self.spec,
                apply=True,
                snapshot=snapshot,
                report=report,
            )
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["version"], "test-preview")
        self.assertEqual(
            json.loads(snapshot.read_text())["pages"][ORIGINAL]["content"],
            before[ORIGINAL]["content"],
        )
        self.assertEqual(
            self.readme.pages[ORIGINAL]["content"], before[ORIGINAL]["content"]
        )
        self.assertEqual(self.readme.pages[ORIGINAL]["slug"], before[ORIGINAL]["slug"])
        self.assertEqual(json.loads(report.read_text()), result)

    def test_upload_failure_keeps_snapshot_and_does_not_issue_report(self):
        asana, snapshot, report = self.rollout_inputs()
        with (
            mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
            mock.patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([], 1)
            ) as upload,
            self.assertRaisesRegex(RuntimeError, "upload failed"),
        ):
            run_rollout(
                "test-preview",
                asana,
                self.spec,
                apply=True,
                snapshot=snapshot,
                report=report,
            )
        self.assertEqual(upload.call_count, 1)
        self.assertTrue(snapshot.exists())
        self.assertFalse(report.exists())

    def test_manual_content_change_after_asana_upload_does_not_issue_report(self):
        asana, snapshot, report = self.rollout_inputs()

        def upload(command, **kwargs):
            if command[command.index("--slug") + 1] == "command.json":
                self.readme.upload_command()
            else:
                self.readme.upload_asana()
                self.readme.pages[ORIGINAL]["content"]["body"] = "changed"
            return subprocess.CompletedProcess(command, 0)

        with (
            mock.patch.dict(os.environ, {"README_API_KEY": "test-key"}),
            mock.patch("subprocess.run", side_effect=upload),
            self.assertRaisesRegex(ValueError, "content changed"),
        ):
            run_rollout(
                "test-preview",
                asana,
                self.spec,
                apply=True,
                snapshot=snapshot,
                report=report,
            )
        self.assertTrue(snapshot.exists())
        self.assertFalse(report.exists())

    def test_existing_snapshot_is_never_overwritten(self):
        asana, snapshot, report = self.rollout_inputs()
        snapshot.write_text("original backup")
        with self.assertRaises(FileExistsError):
            run_rollout(
                "test-preview",
                asana,
                self.spec,
                apply=True,
                snapshot=snapshot,
                report=report,
            )
        self.assertEqual(snapshot.read_text(), "original backup")
        self.assertFalse(report.exists())


if __name__ == "__main__":
    unittest.main()
