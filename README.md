# Asana's OpenAPI Specifications

This repository contains the [OpenAPI Specification](https://swagger.io/specification/) for Asana's APIs.

To learn more about Asana's APIs, [visit our developer documentation](https://developers.asana.com/docs). You may also directly view API references for:

* [Asana's REST API](https://developers.asana.com/reference/rest-api-reference)
* [App components](https://developers.asana.com/reference/ac-api-reference)

# Setup

1. Clone this repository to your local machine. 

2. Navigate to project's root directory via your terminal, then install dependencies:

```
make setup
```

# Usage

To build (i.e., update) the OpenAPI specifications for the REST API (`./defs/asana_oas.yaml`) and for app components (`./defs/app_components_oas.yaml`), create a new branch and run the following:

```
./bin/build_spec.sh
```

_Note for internal Asanas: If you see errors regarding `OPENAPI_DIR` not being set, see this task: [https://app.asana.com/0/0/1200652548580470/f](https://app.asana.com/0/0/1200652548580470/f)_

The script may take a few moments to fully run. When complete, create a pull request in this repository with the result.

# Documentation publication

Codez generates public product documentation under `docs/` and Asana-only consumer
artifacts under `defs/`. Add products to the Codez registry; `docs/manifest.json`
lists their generated files. Manual builds require the updated Codez tooling.

The live workflow selects those files and runs the existing `readmeio/rdme@v10`
action once per product. YAML-to-JSON conversion, the ReadMe API key, and the
`stable` destination are preserved. Before Codez exports the first manifest,
only the legacy Asana file is published. Malformed or missing product inputs fail.
Codez's action policy blocks the third-party ReadMe action. Its previews instead
use `preview_upload.py` from this repository's latest `master`, calling the same
rdme v10 CLI with the shared conversion and input checks. The helper rejects
production destinations and contains no migration logic.

Existing Command pages belong to `asana.json`. Their URLs and manual content are
preserved in a [separate one-time rollout](https://github.com/Asana/openapi/pull/91).
Before `.github/readme-command-migration.json` contains a verified production
report, a manifest containing Command publishes the fresh `docs/combined.yaml`
under the existing `asana` slug and holds the separate Command upload. Asana
updates continue; unrelated products retain their own uploads. The combined file
contains only Asana and Command documentation and receives SDK code samples in
manual builds. Consumer artifacts under `defs/` remain Asana-only.

After verification, the same workflow selects `docs/asana.yaml` and
`docs/command.yaml` for their separate definitions. Missing combined inputs,
malformed reports, and preview-only reports fail validation. Routine publication
performs no page migration. Recreate or migrate older actor previews after the
rollout. Deleting the verified report or rerunning pre-migration publication
commits after the move could restore the combined definition.
Future moves of existing endpoints likewise require a separate migration before activation.

Merge this companion before the Codez tooling PR. Coordinate the Command metadata
change with the rollout owner; the metadata can land before migration because
combined publishing continues. Pause live publication only for the page move,
then commit the verified production report to select split publishing. Retire the
combined-input transition after rollout acceptance. Publisher-specific SDK/CLI enablement remains separate.
