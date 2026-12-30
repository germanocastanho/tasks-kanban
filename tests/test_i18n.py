import re
from string import Formatter

from src.board import DEFAULT_COLUMNS
from src.config import BASE_DIR
from src.db import db
from src.i18n import PORTUGUESE
from src.models import BoardColumn

SOURCES = [*BASE_DIR.glob("src/*.py"), *BASE_DIR.glob("templates/*.html")]
MARKED_TEXT = re.compile(r"""\b_\(\s*(["'])(.+?)\1""")
BROWSER = {"Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(text) if name}


def test_catalog_has_exactly_the_marked_texts() -> None:
    marked = set(DEFAULT_COLUMNS)
    for path in SOURCES:
        found = MARKED_TEXT.findall(path.read_text(encoding="utf-8"))
        marked.update(text for _, text in found)

    assert marked == set(PORTUGUESE)


def test_translations_keep_the_fields() -> None:
    for english, portuguese in PORTUGUESE.items():
        assert _fields(portuguese) == _fields(english)


def test_language_follows_the_browser_until_saved(client) -> None:
    page = client.get("/boards/1", headers=BROWSER).text
    assert '<html lang="pt"' in page
    assert "Adicionar cartão" in page

    client.post("/preferences", data={"language": "en"})

    page = client.get("/boards/1", headers=BROWSER).text
    assert '<html lang="en"' in page
    assert "Add card" in page


def test_other_browser_languages_fall_back_to_english(client) -> None:
    page = client.get("/boards/1", headers={"Accept-Language": "fr-FR,fr;q=0.9"}).text

    assert '<html lang="en"' in page


def test_default_columns_are_translated_until_renamed(client) -> None:
    client.post("/preferences", data={"language": "pt"})

    client.post("/columns/1/update", data={"name": "A fazer"})
    assert db.session.get(BoardColumn, 1).name == "To Do"

    client.post("/columns/1/update", data={"name": "High"})
    page = client.get("/boards/1").text
    assert "<h2>High</h2>" in page
    assert "<h2>Em andamento</h2>" in page


def test_messages_are_translated(client) -> None:
    client.post("/preferences", data={"language": "pt"})

    rejected = client.post("/columns/1/cards", data={"title": ""})
    client.post("/columns/1/cards", data={"title": "Tarefa"})
    invalid_move = client.post("/cards/1/move", json={})

    assert "Digite um título válido, com até 200 caracteres." in rejected.text
    assert "Cartão criado." in client.get("/boards/1").text
    assert invalid_move.get_json()["error"] == "Dados de movimento inválidos."
