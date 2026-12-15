# 🗂️ Tasks Kanban

Tasks Kanban is a local-first web application for organizing projects with boards,
custom columns, and cards. It is built with Python, Flask, Jinja, and SQLite.

# ✨ Main Features

- **Multiple boards**: create, rename, and delete project boards.
- **Custom columns**: add, rename, reorder, and delete columns.
- **Safe column deletion**: move existing cards to another column before deleting.
- **Card management**: create, edit, archive, and restore cards.
- **Card ordering**: drag cards between columns with a mouse or touch screen, or use
  keyboard controls to reorder and move them.
- **Sample board**: load example data with an idempotent seed command.
- **Protected forms**: CSRF protection and server-side input validation.
- **Local persistence**: SQLite database stored in `data/kanban.sqlite3`.

# 🏗️ Architecture

```text
tasks-kanban/
├── migrations/   # Database schema migrations
├── src/          # Flask application, models, and routes
├── static/       # CSS and browser assets
├── templates/    # Jinja HTML templates
├── tests/        # Automated tests
└── data/         # Local SQLite database
```

SortableJS is bundled locally at version 1.15.7 for offline drag-and-drop support; its
MIT license is included alongside the vendored library.

# ✅ Prerequisites

- Python 3.13+ installed on your machine
- Dependency manager `uv` (optional)

# ⚙️ Local Installation

```bash
# Clone the repository
git clone https://github.com/germanocastanho/tasks-kanban
cd tasks-kanban/

# Create a venv (optional)
uv venv .venv
source .venv/bin/activate

# Install dependencies
uv pip install -r requirements.txt

# Set your local configuration
cp .env.example .env
FLASK_APP=main.py uv run flask db upgrade

# Development checks (optional)
uv run pytest -v
uv run ruff check .
uv run ruff format --check .

# Load a sample board
FLASK_APP=main.py uv run flask seed
```

# 🚀 Getting Started

```bash
uv run python main.py
```

After that, open [http://127.0.0.1:5000/boards](http://127.0.0.1:5000/boards) in your
browser. Note that debug mode is disabled by default, so you need to set `FLASK_DEBUG=1`
when developing locally.

For deployment, configure a stable, randomly generated `SECRET_KEY` through the
environment; the generated fallback is intended only for local use and changes when
the application restarts.

# 📜 Libre Software

If you have ideas for improvements or new features, please open an issue or submit a
pull request. Make sure to follow the existing code style and include tests for any new
functionality. Licensed under the GNU GPL v3, so you are free to use, modify, and
distribute this software. Please refer to the [LICENSE](LICENSE) for more!
