<!-- #CodeAorBannerStart Auto-generated. Please do not edit -->

For questions and feedback, please reach out to the [OpenAPI Spec, Toolchain, & Automations](https://app.asana.com/1/15793206719/project/77076599077/task/1122503737028047) AoR holder.

<!-- #CodeAorBannerEnd -->

# ReadMe publisher bundle

This package is maintained with the OpenAPI generator in Codez and exported to
Asana/openapi with each specification update. Change the Codez source and tests;
the generated public copy is replaced by the next export.

Live API reference publication runs in Asana/openapi. Codez runs this same package
for PR previews. The package has no Codez imports or private runtime dependencies. Package-local
imports are relative so the bundle works under both repository layouts.

```sh
python -m pip install -r readme_publisher/dependencies.txt
python -m readme_publisher --version 1.1 --manifest docs/manifest.json
python -m unittest discover -s readme_publisher/tests -p 'test_*.py'
```

Keep the module entry point and dependency-list path compatible with the public
workflow; changing those interfaces requires a companion update.

The version 1 manifest lists product slugs and relative YAML filenames. Each
product is uploaded to its stable `<slug>.json` ReadMe definition. All non-Asana
definitions and their page migrations complete before the Asana definition is
updated. Existing page URLs, content, and parent relationships are verified.
Ambiguous partial migrations require reconciliation before retrying. The live
workflow serializes reference publication without cancelling an active migration.

`--legacy-asana-spec defs/asana_oas.yaml` supports the transition before Codez
exports the manifest. It is used only when the manifest is absent; an invalid
manifest fails publication. This permits the Asana/openapi companion change to
merge first without changing the current product set.
