import json
import os
import re
import sys
from pathlib import Path


def targets(root, manifest=None):
    legacy = manifest is None
    manifest = manifest or root / os.environ.get(
        "README_DOCS_MANIFEST", "docs/manifest.json"
    )
    if not manifest.exists() and legacy:
        if any((root / "docs").glob("*.yaml")):
            raise ValueError("Product documentation exists without its manifest")
        return [{"spec": "defs/asana_oas.yaml", "slug": "asana"}]
    data = json.loads(manifest.read_text())
    if data.get("version") != 1:
        raise ValueError("Unsupported documentation manifest")
    result = []
    seen = set()
    for product in data["products"]:
        slug = product["slug"]
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", slug):
            raise ValueError("Invalid product slug")
        name = product["file"]
        path = manifest.parent / name
        if (
            name != f"{slug}.yaml"
            or slug in seen
            or not path.is_file()
            or path.is_symlink()
        ):
            raise ValueError("Invalid product specification")
        seen.add(slug)
        result.append({"spec": f"docs/{name}", "slug": slug})
    if "asana" not in seen:
        raise ValueError("The Asana specification is required")
    if "command" in seen:
        report = root / ".github/readme-command-migration.json"
        if not report.exists():
            combined = manifest.parent / "combined.yaml"
            if not combined.is_file() or combined.is_symlink():
                raise ValueError(
                    "The combined documentation specification is required before migration"
                )
            return [
                {"spec": "docs/combined.yaml", "slug": "asana"},
                *(
                    product
                    for product in result
                    if product["slug"] not in {"asana", "command"}
                ),
            ]
        proof = json.loads(report.read_text())
        if (
            proof.get("status") != "verified"
            or proof.get("version") != "1.1"
            or not isinstance(proof.get("pages"), dict)
            or not proof.get("pages")
        ):
            raise ValueError(
                "Invalid Command migration report; a verified production report is required for split publishing"
            )
    return result


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    manifest = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    print(json.dumps({"include": targets(root, manifest)}))
