# 📌 Tasks Kanban

**Tasks Kanban** is a local-first web application for organizing tasks on a single
Kanban board with columns and cards. Cards support Markdown descriptions, priorities,
assignees, and due dates, and can be filtered, archived, and restored. Built with
Python, Flask, Jinja, and SQLite, it keeps every piece of data on your own machine.

# ✨ Main Features

- **Card management**: create, edit, archive, and restore cards.
- **Card ordering**: drag cards between columns to reorder and move them.
- **Local persistence**: SQLite database with automatic backups before migrations.
- **Two languages**: English and Portuguese interface, in light and dark themes.

# 📐 Architecture

```text
tasks-kanban/
├── .github/          # CI workflows
├── data/             # Development database
├── docs/             # Project documentation
├── migrations/       # Database migrations
├── src/              # Application modules
├── static/           # CSS and JavaScript
├── templates/        # Jinja templates
├── tests/            # Automated tests
├── .env.example      # Environment example
├── .gitignore        # Git ignore rules
├── AGENTS.md         # Agent instructions
├── CLAUDE.md         # Claude instructions
├── LICENSE           # GNU GPL v3 license
├── main.py           # Entry point
├── Makefile          # Common tasks
├── README.md         # Project overview
└── requirements.txt  # Pinned dependencies
```

# ✅ Prerequisites

- Python 3.13+ installed on your machine
- Dependency manager `uv` (optional)
- Google Chrome, used only by the tests

# ⚙️ Local Installation

```bash
# Clone the repository
git clone https://github.com/germanocastanho/tasks-kanban
cd tasks-kanban/

# Install dependencies
make install

# Create local settings
cp .env.example .env

# Back up and migrate
make upgrade

# Seed sample cards
make seed

# Run lint and tests
make check
```

# 🚀 Getting Started

```bash
make run
# Access http://127.0.0.1:5000/
```

# 📜 Libre Software

If you have ideas for improvements or new features, please open an issue or submit a
pull request. Make sure to follow the existing code style and include tests for any new
functionality. Licensed under the GNU GPL v3, so you are free to use, modify, and
distribute this software. Please refer to the [LICENSE](LICENSE) for more!
