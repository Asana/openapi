import argparse
import os
import subprocess
from pathlib import Path

from .manifest import load_specifications
from .migration import ReferenceMigration


def publish_specifications(
    version: str, manifest: Path, legacy_asana_spec: Path | None = None
) -> None:
    specifications = load_specifications(manifest, legacy_asana_spec)
    api_key = os.environ.get("README_API_KEY")
    if not api_key:
        raise RuntimeError(
            "README_API_KEY is required to publish reference specifications"
        )
    migrations = {
        product: ReferenceMigration(version, api_key, specification, product)
        for product, specification in specifications.items()
        if product != "asana"
    }
    for migration in migrations.values():
        migration.capture()
    for product in (*migrations, "asana"):
        result = subprocess.run(
            [
                "npx",
                "--yes",
                "rdme@10.10.1",
                "openapi",
                "upload",
                str(specifications[product]),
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
            raise RuntimeError(f"ReadMe reference upload failed for {product}")
        if product != "asana":
            migrations[product].migrate()
        elif migrations:
            next(iter(migrations.values())).require_ready("asana")
            for migration in migrations.values():
                migration.verify()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--legacy-asana-spec", type=Path)
    args = parser.parse_args()
    publish_specifications(args.version, args.manifest, args.legacy_asana_spec)
