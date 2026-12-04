# One-time Command reference migration

This tool is for the initial move of existing Command pages from `asana.json` to
`command.json`. Routine publishing does not run it. API owns execution and verification;
coordinate the release window with Command before publishing its documentation.

Keep automatic split publishing blocked until a production report is committed.
Run the same migration in an isolated ReadMe preview first. Use generated public
Asana and Command specs from the same candidate revision. The Asana input must
exclude the Command operations. Install `requests` and `PyYAML`; Node/npx runs the
same rdme v10 CLI used by the normal ReadMe action. Supply `README_API_KEY` through
the existing credential flow without committing it.

```sh
python -m rollout.command_reference --version PREVIEW_VERSION --asana-spec docs/asana.yaml --command-spec docs/command.yaml
python -m rollout.command_reference --version PREVIEW_VERSION --asana-spec docs/asana.yaml --command-spec docs/command.yaml --apply --snapshot scratch/preview-before.json --report scratch/preview-verified.json
```

The default command only inspects the current pages. `--apply` saves the original
Asana schema and pages before uploading Command, moves the existing pages, uploads
the reduced Asana definition last, and verifies the original URLs, manual content,
and hierarchy again. It only deletes newly generated, unedited, empty duplicates.
A failed upload, changed content, or ambiguous partial migration produces no report.
Retain the snapshot and reconcile the remote state before retrying; the tool does
not promise automatic rollback. Do not overwrite snapshots or commit their contents.

After preview verification and approval of the release window, confirm ReadMe
`stable` still points to `1.1`; stop and revise the rollout if it does not. Repeat
with the explicit production version `1.1`, a new snapshot, and
`--report .github/readme-command-migration.json`. Review and commit only that
verified report to unlock normal split publication. Preview reports cannot unlock
production. The report contains slugs and content hashes, not manual page bodies.
Rerun the gated workflows after the report merges. Recreate or explicitly migrate
older actor previews; preserve the saved migration-evidence previews.

Verify production URLs and manual content once more after normal publication.
Keep the snapshot for recovery. Retire this tooling and its temporary publishing
gate after the rollout is accepted; future moves of already published endpoints
need a new explicit migration, while new endpoints use normal publishing.
