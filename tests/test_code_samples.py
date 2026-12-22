import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


class TestCodeSamples(unittest.TestCase):
    def test_existing_and_combined_docs_receive_samples_without_changing_other_specs(
        self,
    ):
        script = Path(__file__).resolve().parents[1] / "add_code_samples_to_oas.py"
        for selected in (None, "docs/combined.yaml"):
            with (
                self.subTest(selected=selected),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                sample = root / "build/java/samples/tasks.yaml"
                sample.parent.mkdir(parents=True)
                sample.write_text("tasks:\n  get_tasks: client.tasks.getTasks()\n")
                spec = {"paths": {"/tasks": {"get": {"operationId": "getTasks"}}}}
                for name in ("defs/asana_oas.yaml", "docs/combined.yaml"):
                    path = root / name
                    path.parent.mkdir(exist_ok=True)
                    path.write_text(json.dumps(spec))
                subprocess.run(
                    [sys.executable, str(script), *([selected] if selected else [])],
                    cwd=root,
                    check=True,
                    capture_output=True,
                )
                target = selected or "defs/asana_oas.yaml"
                document = yaml.safe_load((root / target).read_text())
                self.assertEqual(
                    document["paths"]["/tasks"]["get"]["x-readme"]["code-samples"][0][
                        "code"
                    ],
                    "client.tasks.getTasks()",
                )
                other = "defs/asana_oas.yaml" if selected else "docs/combined.yaml"
                self.assertEqual(yaml.safe_load((root / other).read_text()), spec)
