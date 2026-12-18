#!/usr/bin/env python3
"""
Convert YAML OpenAPI specification to JSON format.
"""

import json
import sys
from pathlib import Path

import yaml


def convert_yaml_to_json(paths=None):
    """Convert YAML OpenAPI specifications to JSON format."""
    script_dir = Path(__file__).parent

    explicit = paths is not None
    yaml_files = (
        paths
        if explicit
        else [
            script_dir / "defs" / "asana_oas.yaml",
            script_dir / "defs" / "app_components_oas.yaml",
        ]
    )

    for yaml_file in map(Path, yaml_files):
        json_file = yaml_file.with_suffix(".json")

        if not yaml_file.exists():
            if explicit:
                raise FileNotFoundError(yaml_file)
            print(f"Warning: YAML file not found: {yaml_file}")
            continue

        # Load YAML file
        with open(yaml_file, "r", encoding="utf-8") as f:
            yaml_data = yaml.safe_load(f)

        # Write JSON file
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(yaml_data, f, indent=2, ensure_ascii=False)

        print(f"Successfully converted {yaml_file} to {json_file}")


if __name__ == "__main__":
    convert_yaml_to_json(sys.argv[1:] or None)
