"""
Copyleft 2026, Germano Castanho
Licensed under the GNU GPL v3.0
"""

from flask import g, request

LANGUAGES = ("en", "pt")
PORTUGUESE = {
    "Add card": "Adicionar cartão",
    "Archive": "Arquivar",
    "Archive this card?": "Arquivar este cartão?",
    "Archived cards ({count})": "Cartões arquivados ({count})",
    "Archived cards cannot be moved.": "Cartões arquivados não podem ser movidos.",
    "Assignee": "Responsável",
    "Board": "Quadro",
    "Board columns": "Colunas do quadro",
    "Card archived.": "Cartão arquivado.",
    "Card created.": "Cartão criado.",
    "Card description": "Descrição do cartão",
    "Card metadata for {title}": "Dados do cartão {title}",
    "Card moved.": "Cartão movido.",
    "Card restored.": "Cartão restaurado.",
    "Card title": "Título do cartão",
    "Card updated.": "Cartão atualizado.",
    "Cards in {name}": "Cartões da coluna {name}",
    "Cards: {count}": "Cartões: {count}",
    "Choose a low, medium, or high priority.": (
        "Escolha prioridade baixa, média ou alta."
    ),
    "Column updated.": "Coluna atualizada.",
    "Could not move the card.": "Não foi possível mover o cartão.",
    "Dark theme": "Tema escuro",
    "Description": "Descrição",
    "Description (optional)": "Descrição (opcional)",
    "Description preview": "Prévia da descrição",
    "Destination column for {title}": "Coluna de destino de {title}",
    "Done": "Concluído",
    "Drag card {title}": "Arrastar o cartão {title}",
    "Drag to reorder": "Arraste para reordenar",
    "Drag-and-drop movement was not initialized. Use the keyboard controls.": (
        "O arrastar e soltar não foi ativado. Use os controles de teclado."
    ),
    "Drag-and-drop support did not load. Use the keyboard controls.": (
        "O arrastar e soltar não carregou. Use os controles de teclado."
    ),
    "Due date": "Prazo",
    "Enter a description with up to {max:,} characters.": (
        "Digite uma descrição com até {max} caracteres."
    ),
    "Enter a name with up to 80 characters.": "Digite um nome com até 80 caracteres.",
    "Enter a valid due date and time.": "Digite uma data e uma hora válidas.",
    "Enter a valid title with up to {max} characters.": (
        "Digite um título válido, com até {max} caracteres."
    ),
    "Enter an assignee with up to {max} characters.": (
        "Digite um responsável com até {max} caracteres."
    ),
    "High": "Alta",
    "In Progress": "Em andamento",
    "Invalid JSON body.": "Corpo JSON inválido.",
    "Invalid movement data.": "Dados de movimento inválidos.",
    "Low": "Baixa",
    "Mark as done: its cards are never overdue": (
        "Marcar como concluída: seus cartões nunca ficam atrasados"
    ),
    "Mark {name} as done": "Marcar a coluna {name} como concluída",
    "Medium": "Média",
    "Move": "Mover",
    "Move {name} to the left": "Mover a coluna {name} para a esquerda",
    "Move {name} to the right": "Mover a coluna {name} para a direita",
    "Move {title} down": "Mover {title} para baixo",
    "Move {title} up": "Mover {title} para cima",
    "Moving card.": "Movendo o cartão.",
    "New card description": "Descrição do novo cartão",
    "New card title": "Título do novo cartão",
    "Not saved: this card changed in the meantime. Go back to copy your text.": (
        "Nada foi salvo: este cartão mudou depois que você abriu a página. "
        "Volte à página anterior para copiar seu texto."
    ),
    "Organize work, one task at a time.": (
        "Organize o trabalho, uma tarefa de cada vez."
    ),
    "Priority": "Prioridade",
    "Rename": "Renomear",
    "Rename column": "Renomear coluna",
    "Restore": "Restaurar",
    "Save card": "Salvar cartão",
    "Saving the new position…": "Salvando a nova posição…",
    "The board changed. Refresh and try again.": (
        "O quadro mudou. Atualize a página e tente de novo."
    ),
    "The card is already in this position.": "O cartão já está nesta posição.",
    "The change could not be saved. Try again.": (
        "Não foi possível salvar a alteração. Tente de novo."
    ),
    "The column is already in this position.": "A coluna já está nesta posição.",
    "The database is missing or outdated. Run `make upgrade`.": (
        "O banco de dados não existe ou está desatualizado. Rode `make upgrade`."
    ),
    "The destination column does not belong to this board.": (
        "A coluna de destino não pertence a este quadro."
    ),
    "The previous position was restored.": "A posição anterior foi restaurada.",
    "The requested position is invalid.": "A posição pedida é inválida.",
    "This board does not have columns yet.": "Este quadro ainda não tem colunas.",
    "To Do": "A fazer",
}


def language() -> str:
    """Returns the saved language, or the closest one the browser asks for."""

    saved = g.get("preferences", {}).get("language")
    return saved or request.accept_languages.best_match(LANGUAGES, "en")


def _(text: str, **values: object) -> str:
    """Translates an interface text and fills its `{fields}`.

    The English text is the key, so a missing translation shows up in English.
    """

    if language() == "pt":
        text = PORTUGUESE.get(text, text)
    return text.format(**values) if values else text
