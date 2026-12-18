# 📌 Tasks Kanban

**Tasks Kanban** is a local-first web application for organizing tasks on a single
Kanban board with columns and cards. It is built with Python, Flask, Jinja, and SQLite.

# ✨ Main Features

- **Card management**: create, edit, archive, and restore cards.
- **Card ordering**: drag cards between columns to reorder and move them.
- **Local persistence**: SQLite database stored in `data/kanban.sqlite3`.

# 📐 Architecture

```text
tasks-kanban/
├── data/             # Local SQLite database
├── docs/             # Project documentation
├── migrations/       # Database schema migrations
├── src/              # Application, models, and routes
├── static/           # CSS and browser assets
├── templates/        # Jinja HTML templates
├── tests/            # Automated tests
├── .env.example      # Dotenv example file
├── .gitignore        # Git ignore rules
├── AGENTS.md         # Agents instructions
├── CLAUDE.md         # Claude instructions
├── LICENSE           # GNU GPL v3 license
├── main.py           # Application entry point
├── Makefile          # Makefile for common tasks
├── README.md         # Project README
└── requirements.txt  # Python dependencies
```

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

# Initialize the board
FLASK_APP=main.py uv run flask seed
```

# 🚀 Getting Started

```bash
uv run python main.py
# Access http://127.0.0.1:5000/boards/1
```

# 📜 Libre Software

If you have ideas for improvements or new features, please open an issue or submit a
pull request. Make sure to follow the existing code style and include tests for any new
functionality. Licensed under the GNU GPL v3, so you are free to use, modify, and
distribute this software. Please refer to the [LICENSE](LICENSE) for more!
