(() => {
  const messages = JSON.parse(
    document.getElementById("board-messages").textContent,
  );
  const lists = Array.from(document.querySelectorAll("[data-card-list]"));
  const status = document.getElementById("card-move-status");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;

  for (const form of document.querySelectorAll("[data-confirm]")) {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
      }
    });
  }

  if (!status) {
    return;
  }

  if (!lists.length || !csrfToken) {
    status.textContent = messages.notInitialized;
    return;
  }

  if (!window.Sortable) {
    status.textContent = messages.notLoaded;
    return;
  }

  let dragSnapshot;
  const sortables = [];

  function cardIds(list) {
    return Array.from(list.children, (card) => Number(card.dataset.cardId));
  }

  function updateCounts() {
    for (const list of lists) {
      const count = document.querySelector(
        `[data-card-count="${list.dataset.columnId}"]`,
      );
      if (count) {
        count.textContent = String(list.children.length);
        count.setAttribute(
          "aria-label",
          messages.count.replace("{count}", list.children.length),
        );
      }
    }
  }

  function restoreSnapshot(snapshot) {
    for (const [list, cards] of snapshot.orders) {
      list.replaceChildren(...cards);
    }
    updateCounts();
  }

  async function persistMove(event) {
    const snapshot = dragSnapshot;
    dragSnapshot = null;
    if (!snapshot) {
      return;
    }

    const card = event.item;
    const sourceList = event.from;
    const targetList = event.to;
    const targetIndex = Array.from(targetList.children).indexOf(card);
    const payload = {
      target_column_id: Number(targetList.dataset.columnId),
      target_index: targetIndex,
      expected_source_card_ids: cardIdsFromSnapshot(snapshot, sourceList),
      expected_target_card_ids: cardIdsFromSnapshot(snapshot, targetList),
    };

    for (const sortable of sortables) {
      sortable.option("disabled", true);
    }
    status.textContent = messages.saving;

    try {
      const response = await fetch(card.dataset.moveUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify(payload),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(result.error || messages.failed);
      }

      updateCounts();
      card.querySelector(".keyboard-move-form select").value =
        targetList.dataset.columnId;
      card
        .querySelector(".badge-due")
        ?.classList.toggle("badge-overdue", result.overdue);
      status.textContent = result.message || messages.moved;
    } catch (error) {
      restoreSnapshot(snapshot);
      const reason =
        error instanceof TypeError ? messages.failed : error.message;
      status.textContent = `${reason} ${messages.restored}`;
    } finally {
      for (const sortable of sortables) {
        sortable.option("disabled", false);
      }
    }
  }

  function cardIdsFromSnapshot(snapshot, list) {
    return (snapshot.orders.get(list) || []).map((card) =>
      Number(card.dataset.cardId),
    );
  }

  for (const list of lists) {
    sortables.push(
      new window.Sortable(list, {
        group: "kanban-cards",
        animation: 150,
        handle: ".drag-handle",
        draggable: ".task-card",
        forceFallback: true,
        fallbackOnBody: true,
        fallbackTolerance: 4,
        touchStartThreshold: 4,
        onStart() {
          dragSnapshot = {
            orders: new Map(
              lists.map((cardList) => [
                cardList,
                Array.from(cardList.children),
              ]),
            ),
          };
          status.textContent = messages.moving;
        },
        onEnd: persistMove,
      }),
    );
  }
})();
