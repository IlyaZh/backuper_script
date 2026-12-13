# SQLite Backup Guide

`backuper_script` supports consistent online backups for SQLite databases without stopping the running application.

## Why Not Just Add the `.db` File to `targets`?

In WAL (Write-Ahead Logging) mode, SQLite splits data across three files:

- `<name>.db` (main database file)
- `<name>.db-wal` (write-ahead log with recent committed transactions)
- `<name>.db-shm` (shared-memory index)

Copying or archiving these files directly while an application is writing to them can produce a corrupted or incomplete backup. Using `type: "sqlite"` under `backup.databases` uses Python's built-in `sqlite3.Connection.backup()` API (the same underlying SQLite Online Backup API as `sqlite3 ... ".backup ..."`), producing a single, self-contained, consistent `.db` file in the archive.

## Configuration

Add a `sqlite` entry under `backup.databases` in `config.yaml`:

```yaml
backup:
  databases:
    - type: "sqlite"
      enabled: true
      db_path: "data/app.db"       # Path relative to /host_data (or an absolute path)
      dump_filename: "app.db"      # Optional: defaults to the basename of db_path
      weekdays: ["mon", "wed", "fri"] # Optional: omit to back up every day
```

### Fields

- `type`: Must be `"sqlite"`.
- `enabled`: Set to `true` to enable this backup entry.
- `db_path`: Path to the SQLite database file. Relative paths are resolved from `/host_data` inside the container (e.g., `"data/app.db"` resolves to `/host_data/data/app.db`). Absolute paths are used as-is.
- `dump_filename` *(optional)*: Filename of the backup inside the archive. Defaults to the basename of `db_path`.
- `weekdays` *(optional)*: List of days (`mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`) to run the backup. Omit to run every day.

### Backing Up Multiple SQLite Databases

You can list multiple SQLite entries. Make sure each entry has a unique `dump_filename` if their original filenames are the same:

```yaml
backup:
  databases:
    - type: "sqlite"
      enabled: true
      db_path: "app1/data.db"
      dump_filename: "app1_data.db"

    - type: "sqlite"
      enabled: true
      db_path: "app2/data.db"
      dump_filename: "app2_data.db"
```

## Volume Mounts and WAL Mode (`:ro` vs Read-Write)

When backing up a live WAL-mode database on a read-only mount (`/host_data:ro`), SQLite can read the database as long as the `-shm` file already exists (created by the running application).

However, if the application is stopped and SQLite removed `-shm` while a non-empty `-wal` file still exists, opening the database on a `:ro` mount fails because SQLite needs write access to recreate `-shm`.

- If the `-wal` file does not exist or is empty, `backuper_script` automatically falls back to `immutable=1` and completes the backup safely.
- If a non-empty `-wal` file exists without `-shm`, remove `:ro` from the volume mount in `docker-compose.yml` (mount as read-write) so SQLite can recover/read the WAL.

## Restoring a SQLite Backup

1. Extract the backup archive (decrypt with `7z x` first if encryption is enabled, then `tar -xzf`).
2. Stop the target application.
3. Replace the existing `.db` file with the backed-up file from the archive.
4. Remove any old `-wal` and `-shm` files next to the database before starting the application again, since the backup file already contains all committed data.
