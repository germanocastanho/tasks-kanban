# Operations

### Data Files

The database lives in `DATA_DIR` (see the README). With WAL enabled, SQLite may keep
two extra files next to it while the app runs:

- `kanban.sqlite3`: the database.
- `kanban.sqlite3-wal`: recent writes not yet merged into the database.
- `kanban.sqlite3-shm`: shared-memory index for the WAL file.

Treat the three files as one unit, and never copy only `kanban.sqlite3` while the app
is running. Use `make backup` instead. The data folder is created with `0700`
permissions.

SQLite allows one writer at a time. Concurrent writes wait up to 5 seconds
(`busy_timeout`) before failing. Do not keep the database on a network share.

### Backup

```bash
make backup
```

This writes `DATA_DIR/backups/kanban-<timestamp>.sqlite3` through SQLite's online
backup API, so it is safe while the app is running, and keeps the five newest copies.
`make upgrade` always runs it before applying migrations.

### Restore

1. Stop the application.
2. Move the current `kanban.sqlite3`, `-wal`, and `-shm` files somewhere safe.
3. Copy the chosen backup to `DATA_DIR/kanban.sqlite3`.
4. Run `FLASK_APP=main.py uv run flask db current` and compare the result with
   `flask db heads`. If the backup is older, run `make upgrade`.
5. Start the application and check that `GET /ready` returns `200`.

### Failed Migration

1. Stop the application and read the Alembic error.
2. Restore the backup that `make upgrade` created just before the failure, following
   the steps above.
3. Fix the migration and run `make upgrade` again.

During migrations, foreign keys are disabled, because SQLite batch operations rebuild
tables. They are checked with `PRAGMA foreign_key_check` afterwards, and the migration
fails if any reference is broken.
