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

`defs/` contains the existing consumer artifacts. Codez keeps the Asana REST,
SDK, and Postman inputs Asana-only. App Components retain their separate file.

`docs/` contains generated per-product ReadMe inputs, such as `asana.yaml` and
`command.yaml`, plus `manifest.json`. These documentation inputs are public and
are separate from the files consumed by SDK and Postman generation.

Live API reference publication runs in this repository. Codez maintains and
exports the standalone `readme_publisher/` bundle with each artifact update;
Codez PR previews use the same implementation. Only runtime modules and the
dependency list are exported. Behavioral tests stay in Codez; this repository
checks the exported entry point and manual build handoff. The publisher uploads all
non-Asana products and preserves existing page URLs and manual content before
updating the Asana reference. Interrupted migrations stop for reconciliation.

Before Codez exports the first manifest, the workflow continues publishing
`defs/asana_oas.yaml`. Once `docs/manifest.json` exists, only the manifest path
runs. A malformed manifest fails rather than falling back to the legacy input.

For this transition, merge the Asana/openapi companion first, then Codez's
generation/export change, then the Command `x-product` metadata change. The
Codez export refuses a checkout without the companion publisher installed.

To add products, update the product registry and tag metadata in Codez. The
manifest drives this workflow without product-specific workflow edits. Consumer
allowlists remain an independent decision. The publisher bundle and `docs/`
are generated outputs; update their Codez source rather than editing the copies.
