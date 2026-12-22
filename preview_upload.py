import argparse
import os
import subprocess
from pathlib import Path

from convert_yaml_to_json import convert_yaml_to_json
from readme_targets import targets


def upload_preview(version, manifest):
    destination = version.removeprefix("v")
    if (
        not destination
        or destination in {"stable", "1.1", "main"}
        or destination.startswith("main-")
    ):
        raise ValueError("A non-production preview version is required")
    specifications = targets(Path(__file__).resolve().parent, manifest)
    key = os.environ.get("README_API_KEY")
    if not key:
        raise RuntimeError("README_API_KEY is required")
    for product in specifications:
        source = manifest.parent / Path(product["spec"]).name
        convert_yaml_to_json([source])
        result = subprocess.run(
            [
                "npx",
                "--yes",
                "rdme@v10",
                "openapi",
                "upload",
                str(source.with_suffix(".json")),
                "--key",
                key,
                "--slug",
                product["slug"],
                "--branch",
                version,
            ],
            check=False,
        )
        if result.returncode:
            raise RuntimeError(f"ReadMe preview upload failed for {product['slug']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    upload_preview(args.version, args.manifest)
