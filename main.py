"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from src.app import create_app

app = create_app()


if __name__ == "__main__":
    debug = app.config["DEBUG"]
    app.run(host="127.0.0.1", debug=debug, use_reloader=debug)
