# Configuration

### Environment Variables

The application reads its settings from the environment and from a `.env` file at the
repository root. Copy `.env.example` to start.

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_ENV` | `production` | Selects `development`, `testing`, or `production` |
| `SECRET_KEY` | none | Signs sessions and CSRF tokens |
| `DATA_DIR` | per environment | Folder holding `kanban.sqlite3` and `backups/` |
| `DATABASE_URL` | built from `DATA_DIR` | Full database URI; overrides `DATA_DIR` |
| `FLASK_DEBUG` | `0` | Enables debug mode in development |

### Environments

##### Development

Debug mode follows `FLASK_DEBUG`. A missing `SECRET_KEY` is replaced by a random one,
which signs out every session on restart. The database defaults to `data/`.

##### Testing

Uses an in-memory SQLite database, a fixed secret key, and disables CSRF protection.

##### Production

Debug mode and the reloader are always off. Startup fails when `SECRET_KEY` is
missing. The database defaults to the per-user data folder.

### Local Access

The board answers only at `127.0.0.1` and `localhost`. Any other host name gets a `400`
error, so that a website cannot reach the board through DNS rebinding.

### Data Folder

Without `DATA_DIR`, production stores data in the operating system's user folder:

| System | Folder |
|--------|--------|
| Linux | `$XDG_DATA_HOME/tasks-kanban` or `~/.local/share/tasks-kanban` |
| macOS | `~/Library/Application Support/tasks-kanban` |
| Windows | `%APPDATA%\tasks-kanban` |

The folder is created on startup with `0700` permissions.

### Secret Key

Generate a strong key and keep it out of version control:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
