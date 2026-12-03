# ReadMe publisher

This repository owns the publisher, page migration logic, and behavioral tests.
Codez generates the product documentation manifest and specifications. Its PR
preview workflow checks out this repository's latest `master` and runs this
publisher against the PR's generated files and ReadMe preview version.

```sh
python -m pip install -r readme_publisher/dependencies.txt
python -m readme_publisher --version 1.1 --manifest docs/manifest.json
python -m unittest discover -s readme_publisher/tests -p 'test_*.py'
```

Each manifest product uses a stable `<slug>.json` ReadMe definition. Non-Asana
uploads and page migrations complete before the Asana definition is updated.
Existing URLs, manual content, and parent relationships are verified. Ambiguous
partial migrations stop for reconciliation before retrying. Live publication is
serialized by this repository's workflow.

`--legacy-asana-spec defs/asana_oas.yaml` supports the transition before Codez
exports the first manifest. Only an absent manifest uses this fallback; invalid
manifests fail. Merge this repository's companion PR before the Codez change,
then activate Command's product metadata.

Keep the module entry point, CLI arguments, and dependency-list path compatible
with Codez previews. Changes to those interfaces require a Codez update.
