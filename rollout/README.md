# One-time Command reference migration

Existing Command endpoint pages belong to `asana.json`. This tool moves those
same pages to `command.json`, preserving their URLs, manual content, and hierarchy.
Routine publishing does not run it. API owns execution and verification.

Until a verified production report is committed, normal publishing keeps uploading
the fresh Asana/Command `docs/combined.yaml` under the existing Asana definition.
The separate Command upload is held; Asana updates and unrelated products continue.
Command metadata and generated specs can therefore land before this migration.
Consumer artifacts under `defs/` remain Asana-only throughout.

Rehearse in an isolated ReadMe preview first. Use generated public
`docs/asana.yaml` and `docs/command.yaml` from the same candidate revision;
the Asana input must exclude Command operations. Do not use `combined.yaml`
as the migration's Asana input. Install `requests` and `PyYAML`; Node/npx runs
the same rdme v10 CLI used by the normal ReadMe action. Supply `README_API_KEY`
through the existing credential flow without committing it.

```sh
python -m rollout.command_reference --version PREVIEW_VERSION --asana-spec docs/asana.yaml --command-spec docs/command.yaml
python -m rollout.command_reference --version PREVIEW_VERSION --asana-spec docs/asana.yaml --command-spec docs/command.yaml --apply --snapshot scratch/preview-before.json --report scratch/preview-verified.json
```

The default command only inspects current pages. `--apply` saves the original
Asana schema and pages before uploading Command, moves the original pages,
uploads the reduced Asana definition last, and verifies the original URLs,
manual content, and hierarchy again. It only deletes newly generated, unedited,
empty duplicates. A failed upload, changed content, or ambiguous partial migration
produces no report. Retain the snapshot and reconcile remote state before retrying;
there is no automatic rollback. Do not overwrite or commit snapshots.

Before the production move, merge the Codez tooling and Command metadata and
wait for the matching combined and split specs to reach Asana/openapi. Confirm
normal publication still updates `asana.json` from the combined input without a
separate Command upload. After preview verification, schedule a short migration
window: pause Codez's live export/docs workflow and Asana/openapi's live ReadMe
workflow, then wait for in-flight runs to finish. This prevents a concurrent
combined upload from restoring the old page bindings during the move.

Confirm ReadMe `stable` still points to `1.1`; stop and revise the rollout if it
does not. Repeat the migration with explicit production version `1.1`, a new
snapshot, and `--report .github/readme-command-migration.json`. Review the verified
report and confirm the checked-in split specs still match the migration inputs.
The report contains slugs and content hashes, not manual page bodies.

Keep Codez exports paused. Re-enable the public ReadMe workflow immediately before
merging the report as the next publication commit. That fresh push selects
`docs/asana.yaml` and `docs/command.yaml` instead of the combined input. Preview
reports cannot enable production split publishing; malformed reports fail
validation. Verify production URLs and manual content again after normal split
publication, then resume Codez exports. Keep the snapshot for recovery.

Do not delete the verified report or rerun pre-migration publication commits:
either could publish the combined definition again and restore old page bindings.
Recreate or explicitly migrate older actor previews after the production move;
preserve the isolated migration-evidence preview. Routine combined uploads must
not overwrite that migrated preview while production is still pending.

Retire the combined-input transition after rollout acceptance. Future moves of
already published endpoints need a new explicit migration; new endpoints use
normal publishing.
