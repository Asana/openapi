import argparse
import hashlib
import json
import os
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

import requests
import yaml

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


class ReferenceMigration:
    def __init__(self, version: str, api_key: str, specification: Path, product: str):
        self.root = f"/branches/{version}"
        self.session = requests.Session()
        self.session.headers.update(
            {"authorization": f"Bearer {api_key}", "accept": "application/json"}
        )
        self.originals: dict[str, dict[str, Any]] = {}
        self.before: dict[str, dict[str, Any]] = {}
        self.product = product
        self.destination = f"{self.root}/apis/{product}.json"
        self.category = None
        self.source_schema = None
        with specification.open() as stream:
            self.operations = self._operations(yaml.safe_load(stream))

    @staticmethod
    def _operations(spec):
        return {
            (method, path)
            for path, item in spec.get("paths", {}).items()
            for method in item
            if method in HTTP_METHODS
        }

    @staticmethod
    def _operation(page):
        api = page.get("api") or {}
        return api.get("method"), api.get("path")

    def _legacy_operations(self, schema):
        if isinstance(schema, str):
            schema = yaml.safe_load(schema)
        if isinstance(schema, dict) and isinstance(schema.get("paths"), dict):
            self.source_schema = schema
            return self.operations & self._operations(schema)
        return None

    def _request(self, method, uri, **kwargs):
        if not uri.startswith(self.root + "/"):
            raise ValueError(f"ReadMe migration URI is outside its branch: {uri}")
        response = self.session.request(
            method, "https://api.readme.com/v2" + uri, timeout=60, **kwargs
        )
        response.raise_for_status()
        return response.json()["data"] if method == "GET" else None

    def _summaries(self):
        return {
            page["uri"]: page
            for category in self._request("GET", f"{self.root}/categories/reference")
            for page in self._request("GET", category["uri"] + "/pages")
        }

    def _page(self, uri):
        page = self._request("GET", uri)
        page["api"] = {
            key: (page.get("api") or {}).get(key) for key in ("uri", "method", "path")
        }
        return page

    def capture(self):
        source = self.session.get(
            "https://api.readme.com/v2" + self.root + "/apis/asana.json", timeout=60
        )
        if source.status_code == 404:
            return
        source.raise_for_status()
        data = source.json()["data"]
        if data["upload"]["status"] != "done":
            raise ValueError("The published Asana definition is still processing")
        legacy_operations = self._legacy_operations(data.get("schema"))
        if legacy_operations is None:
            self.before = {uri: self._page(uri) for uri in self._summaries()}
            reference = next(
                (
                    uri
                    for uri, page in self.before.items()
                    if page["type"] == "endpoint"
                    and page["api"]["uri"] == f"{self.root}/apis/asana.json"
                ),
                None,
            )
            if reference:
                page = self._request("GET", reference, params={"reduce": "false"})
                legacy_operations = self._legacy_operations(
                    (page.get("api") or {}).get("schema")
                )
            if legacy_operations is None:
                raise ValueError("Cannot read the complete published Asana definition")
        if not legacy_operations:
            return

        if not self.before:
            self.before = {uri: self._page(uri) for uri in self._summaries()}
        if any(
            page["api"]["uri"] == self.destination
            and self._operation(page) in legacy_operations
            for page in self.before.values()
        ):
            raise ValueError(
                f"{self.product} migration is incomplete: reconcile existing Asana and "
                f"{self.product} reference pages before retrying"
            )
        for uri, page in self.before.items():
            if self._operation(page) in legacy_operations:
                definition = page["api"]["uri"] or ""
                if definition.endswith("/asana.json"):
                    self.originals[uri] = page
        found = {self._operation(page) for page in self.originals.values()}
        if legacy_operations - found:
            raise ValueError(
                f"Missing existing {self.product} reference pages: {legacy_operations - found}"
            )

        for page in list(self.originals.values()):
            parent = page["parent"]["uri"]
            while parent:
                if parent in self.originals:
                    break
                if parent not in self.before:
                    raise ValueError(f"Missing ReadMe parent page: {parent}")
                self.originals[parent] = self.before[parent]
                parent = self.before[parent]["parent"]["uri"]
        while True:
            children = {
                uri: page
                for uri, page in self.before.items()
                if page["parent"]["uri"] in self.originals and uri not in self.originals
            }
            if not children:
                break
            if any(
                page["type"] == "endpoint"
                and self._operation(page) not in self.operations
                for page in children.values()
            ):
                raise ValueError(
                    f"{self.product} reference navigation is shared with another product"
                )
            self.originals.update(children)

    def require_ready(self, product):
        definition = self._request("GET", f"{self.root}/apis/{product}.json")
        if definition["upload"]["status"] != "done":
            raise ValueError(f"ReadMe definition is not ready: {product}")

    def migrate(self):
        self.require_ready(self.product)
        if not self.originals:
            return
        summaries = self._summaries()
        created = {uri: self._page(uri) for uri in summaries if uri not in self.before}
        pages = {**self.before, **created}
        targets = [
            page
            for page in pages.values()
            if page["api"]["uri"] == self.destination
            and self._operation(page) in self.operations
        ]
        categories = {page["category"]["uri"] for page in targets}
        if len(categories) != 1:
            raise ValueError(f"Cannot determine the {self.product} reference category")
        category = {"uri": categories.pop()}
        self.category = category
        originals_by_operation = defaultdict(list)
        for page in self.originals.values():
            if self._operation(page) in self.operations:
                originals_by_operation[self._operation(page)].append(page)

        duplicates = {
            page["uri"]: page
            for page in targets
            if page["uri"] in created
            and self._operation(page) in originals_by_operation
        }
        resources = {}
        for duplicate in duplicates.values():
            originals = originals_by_operation[self._operation(duplicate)]
            parents = {page["parent"]["uri"] for page in originals}
            if len(parents) != 1:
                raise ValueError(
                    f"{self.product} operation has conflicting existing resource parents"
                )
            old_parent = parents.pop()
            new_parent = duplicate["parent"]["uri"]
            while old_parent and new_parent in created:
                if old_parent not in self.originals:
                    raise ValueError(f"Missing original {self.product} resource page")
                if new_parent in resources and resources[new_parent] != old_parent:
                    raise ValueError(
                        f"{self.product} resource page mapping is ambiguous"
                    )
                resources[new_parent] = old_parent
                old_parent = self.originals[old_parent]["parent"]["uri"]
                new_parent = pages[new_parent]["parent"]["uri"]
        for uri in duplicates.keys() | resources.keys():
            if (pages[uri]["content"].get("body") or "").strip():
                raise ValueError(f"Generated duplicate contains manual content: {uri}")

        def depth(uri):
            level = 0
            parent = self.originals[uri]["parent"]["uri"]
            while parent in self.originals:
                level += 1
                parent = self.originals[parent]["parent"]["uri"]
            return level

        for uri in sorted(self.originals, key=depth):
            page = self.originals[uri]
            payload = {"category": category, "parent": page["parent"]}
            if self._operation(page) in self.operations:
                payload["api"] = {**page["api"], "uri": self.destination}
            self._request("PATCH", uri, json=payload)
        self.verify()

        for uri, page in created.items():
            parent = page["parent"]["uri"]
            if uri not in duplicates and uri not in resources and parent in resources:
                self._request("PATCH", uri, json={"parent": {"uri": resources[parent]}})
        for uri in duplicates:
            self._delete_duplicate(uri, pages[uri])
        remaining = self._summaries()

        def resource_depth(uri):
            level = 0
            parent = pages[uri]["parent"]["uri"]
            while parent in resources:
                level += 1
                parent = pages[parent]["parent"]["uri"]
            return level

        for uri in sorted(resources, key=resource_depth, reverse=True):
            children = [
                page for page in remaining.values() if page["parent"]["uri"] == uri
            ]
            if children:
                raise ValueError(
                    f"Generated {self.product} resource page still has children: {uri}"
                )
            self._delete_duplicate(uri, pages[uri])
            remaining.pop(uri, None)

    def _delete_duplicate(self, uri, expected):
        current = self._page(uri)
        for field in (
            "content",
            "title",
            "type",
            "api",
            "metadata",
            "appearance",
            "privacy",
            "state",
            "category",
            "parent",
        ):
            if current.get(field) != expected.get(field):
                raise ValueError(
                    f"Generated duplicate was edited during migration: {uri}"
                )
        self._request("DELETE", uri, params={"cleanup_definition": "false"})

    def verify(self):
        for uri, original in self.originals.items():
            current = self._page(uri)
            if (
                current["slug"] != original["slug"]
                or current["content"] != original["content"]
            ):
                raise ValueError(
                    f"Existing ReadMe page content changed during migration: {uri}"
                )
            if (
                current["category"] != self.category
                or current["parent"] != original["parent"]
            ):
                raise ValueError(
                    f"Existing ReadMe page navigation changed during migration: {uri}"
                )
            if (
                self._operation(original) in self.operations
                and current["api"]["uri"] != self.destination
            ):
                raise ValueError(
                    f"{self.product} reference page was not reassigned: {uri}"
                )


def run_rollout(
    version, asana_spec, command_spec, *, apply=False, snapshot=None, report=None
):
    if apply and (snapshot is None or report is None):
        raise ValueError("Applying a migration requires snapshot and report paths")
    if apply and snapshot.resolve() == report.resolve():
        raise ValueError("Use different snapshot and report paths")
    for output in (snapshot, report):
        if output is not None and output.exists():
            raise FileExistsError(output)
    api_key = os.environ.get("README_API_KEY")
    if not api_key:
        raise RuntimeError("README_API_KEY is required")
    migration = ReferenceMigration(version, api_key, command_spec, "command")
    with asana_spec.open() as stream:
        asana_operations = migration._operations(yaml.safe_load(stream))
    if (
        not migration.operations
        or not asana_operations
        or migration.operations & asana_operations
    ):
        raise ValueError("Use separate, nonempty Asana and Command specifications")
    migration.capture()
    if not migration.originals:
        raise ValueError(
            "No legacy Command pages found; inspect the previous migration report"
        )
    if not apply:
        return {
            "status": "planned",
            "version": version,
            "pages": len(migration.originals),
        }
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with snapshot.open("x") as stream:
        json.dump(
            {
                "version": version,
                "asana_schema": migration.source_schema,
                "pages": migration.before,
            },
            stream,
            indent=2,
        )
    for product, specification in (("command", command_spec), ("asana", asana_spec)):
        result = subprocess.run(
            [
                "npx",
                "--yes",
                "rdme@v10",
                "openapi",
                "upload",
                str(specification),
                "--slug",
                f"{product}.json",
                "--branch",
                version,
                "--key",
                api_key,
            ],
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                f"ReadMe upload failed for {product}; retain the snapshot and reconcile before retrying"
            )
        if product == "command":
            migration.migrate()
    migration.require_ready("asana")
    migration.verify()
    result = {
        "status": "verified",
        "version": version,
        "pages": {
            uri: {
                "slug": page["slug"],
                "content_sha256": hashlib.sha256(
                    json.dumps(page["content"], sort_keys=True).encode()
                ).hexdigest(),
            }
            for uri, page in migration.originals.items()
        },
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("x") as stream:
        json.dump(result, stream, indent=2)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--asana-spec", type=Path, required=True)
    parser.add_argument("--command-spec", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = run_rollout(
        args.version,
        args.asana_spec,
        args.command_spec,
        apply=args.apply,
        snapshot=args.snapshot,
        report=args.report,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
