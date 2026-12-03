import json
import re
from pathlib import Path

MANIFEST_VERSION = 1


def load_specifications(
    manifest: Path, legacy_asana_spec: Path | None = None
) -> dict[str, Path]:
    if not manifest.exists() and legacy_asana_spec is not None:
        if not legacy_asana_spec.is_file() or legacy_asana_spec.is_symlink():
            raise ValueError(
                "Legacy Asana reference specification is missing or linked"
            )
        return {"asana": legacy_asana_spec}
    data = json.loads(manifest.read_text())
    if (
        not isinstance(data, dict)
        or data.get("version") != MANIFEST_VERSION
        or not isinstance(data.get("products"), list)
    ):
        raise ValueError("Unsupported reference manifest")
    specifications = {}
    for product in data["products"]:
        if not isinstance(product, dict):
            raise ValueError("Invalid product in reference manifest")
        slug = product.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", slug):
            raise ValueError("Invalid product slug in reference manifest")
        if slug in specifications or product.get("file") != f"{slug}.yaml":
            raise ValueError(f"Invalid or duplicate reference file for {slug}")
        specification = manifest.parent / product["file"]
        if not specification.is_file() or specification.is_symlink():
            raise ValueError(
                f"Reference specification is missing or linked: {specification}"
            )
        specifications[slug] = specification
    if "asana" not in specifications:
        raise ValueError("Asana reference specification is missing from the manifest")
    return specifications
