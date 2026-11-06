# Local PostgreSQL and artifact backup/restore

This runbook covers the local PostgreSQL database and immutable filesystem artifact root configured by `IDP_DATABASE_URL` and `IDP_ARTIFACT_ROOT` (default `.data/artifacts`). Backups may contain sensitive document data. Keep them encrypted and access-controlled; never put them in the repository or sync them to an unapproved service.

## Backup

1. Stop the API and worker so the filesystem snapshot and database dump represent a quiet point. Do not copy a live artifact tree while writes are active.
2. Set a private destination outside the repository, with enough free space. The destination must be new or empty. The helper sets its permissions to `0700` before writing and refuses to overwrite files.
3. Set `IDP_DATABASE_URL` to the intended local database URL and `IDP_ARTIFACT_ROOT` to the configured artifact root. Inspect both values before proceeding.
4. Run the helper:

```sh
uv run python scripts/local_backup.py backup \
  --destination /absolute/path/to/private-backup
```

The backup contains a custom-format `database.dump`, a byte-preserving `artifacts/` copy, and `SHA256SUMS` for all payload files. The helper rejects a symlinked artifact root or symlinks inside it. Keep the manifest with the backup. Do not include `.env`, credentials, or source code.

## Verify a backup

```sh
uv run python scripts/local_backup.py verify \
  --destination /absolute/path/to/private-backup
```

Verification checks the expected top-level entries, artifact file inventory and SHA-256 digests, rejects symlinked payloads, validates the dump with `pg_restore --list`, and checks that artifact files can be read. It does not restore data or prove application-level correctness.

## Restore safely

Restore is deliberately limited to a fresh, empty PostgreSQL database whose name starts with `idp_restore_`. Set the source database as `IDP_DATABASE_URL`, the separate restore database as `IDP_RESTORE_DATABASE_URL`, and the active source artifact root as an absolute `IDP_ARTIFACT_ROOT`. The helper conservatively rejects a target database with the same database name as the configured source, even if its URL uses a different host or username. It also rejects symlinks in the backup and any restore artifact target that already exists or overlaps the repository, backup, or active artifact root.

1. Stop API and worker processes.
2. Verify the backup using the command above.
3. Create a fresh empty database through the local PostgreSQL administrator. For example:

```sh
createdb idp_restore_YYYYMMDD_HHMMSS
```

4. Restore into that database and a new artifact directory:

```sh
IDP_DATABASE_URL='postgresql:///idp' \
IDP_RESTORE_DATABASE_URL='postgresql:///idp_restore_YYYYMMDD_HHMMSS' \
IDP_ARTIFACT_ROOT='/absolute/path/to/active-artifacts' \
  uv run python scripts/local_backup.py restore \
  --destination /absolute/path/to/private-backup \
  --artifact-root /absolute/path/to/restored-artifacts
```

The helper checks the target name and database emptiness, including existing user schemas, relations, functions, types, and non-default extensions. It verifies the backup, then copies and checks artifacts into the new target before running `pg_restore`. If restore fails, the isolated target database and artifact directory may be partially populated; discard them only after confirming their identities and retry with a fresh pair. Never point restore at the active `idp` database or its artifact root.

After restore, use the application’s read-only inspection paths or a separately approved acceptance procedure to validate expected records and artifact references. Do not run migrations or workers against the production/source database as part of this runbook.

## Retention

Choose retention and encryption according to the sensitivity and lifecycle of the stored documents. Periodically perform a restore into isolated targets. A successful dump and checksum verification alone is not a restore exercise.
