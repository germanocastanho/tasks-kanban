(() => {
  const messages = JSON.parse(
    document.getElementById("board-messages").textContent,
  );
  const lists = Array.from(document.querySelectorAll("[data-card-list]"));
  const status = document.getElementById("card-move-status");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
  const isFiltered = Boolean(location.search);
  const sortables = [];
  let dragSnapshot;
  let statusTimer;
  let submitted;
  let moves = Promise.resolve();

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    } else if (form.matches(".card-form")) {
      event.preventDefault();
      saveCard(form);
    } else if (form.closest(".card-keyboard-controls") && !isFiltered) {
      event.preventDefault();
      moves = moves.finally(() => moveCard(form, event.submitter));
    } else {
      submitted = form;
    }
  });

  document.addEventListener("click", (event) => {
    const edit = event.target.closest(".card-edit > summary")?.parentElement;
    if (edit) {
      event.preventDefault();
      edit.open = true;
      edit.querySelector("[name=title]").focus();
    }
  });

  document.addEventListener("reset", (event) => {
    const edit = event.target.closest(".card-edit");
    edit.querySelector(".field-error").textContent = "";
    edit.open = false;
    edit.querySelector("summary").focus();
  });

  window.addEventListener("beforeunload", (event) => {
    const fields = document.querySelectorAll(
      "main :is(input, textarea), .card-form select",
    );
    for (const field of fields) {
      if (field.form !== submitted && isUnsaved(field)) {
        event.preventDefault();
        field.closest(".task-card > details")?.setAttribute("open", "");
      }
    }
    submitted = null;
  });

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

  function isUnsaved(field) {
    return field.options
      ? !field.selectedOptions[0].defaultSelected
      : field.validity.badInput || field.value !== field.defaultValue;
  }

  function showStatus(text) {
    status.textContent = text;
    clearTimeout(statusTimer);
    statusTimer = setTimeout(() => {
      status.textContent = "";
    }, 10000);
  }

  // A replaced or moved card loses the focus, unless the user already left it.
  function recoverFocus(element) {
    if (document.activeElement === document.body) {
      element?.focus();
    }
  }

  async function saveCard(form) {
    const card = form.closest(".task-card");
    const error = form.querySelector(".field-error");
    const body = new FormData(form);
    const focused = document.activeElement;
    error.textContent = "";
    card.inert = true;
    try {
      const response = await fetch(form.action, { method: "POST", body });
      const html = await response.text();
      const page = new DOMParser().parseFromString(html, "text/html");
      if (!response.ok) {
        error.textContent = page.querySelector(".board-errors").textContent;
        return;
      }
      const saved = page.querySelector(
        `[data-card-id="${card.dataset.cardId}"]`,
      );
      if (saved) {
        saved.querySelector("details").open = true;
        saved.querySelector(".card-edit").open = false;
      }
      card.replaceWith(saved ?? "");
      updateCounts();
      recoverFocus(saved?.querySelector("summary"));
      showStatus(messages.saved);
    } catch {
      error.textContent = messages.notSaved;
    } finally {
      card.inert = false;
      recoverFocus(focused);
    }
  }

  async function moveCard(form, button) {
    const item = form.closest(".task-card");
    const { parentElement: from, nextElementSibling: next } = item;
    const snapshot = takeSnapshot();
    if (button.value === "up") {
      item.previousElementSibling?.before(item);
    } else if (button.value === "down") {
      next?.after(item);
    } else {
      const columnId = form.elements.target_column_id.value;
      lists.find((list) => list.dataset.columnId === columnId).append(item);
    }
    recoverFocus(button);
    if (item.parentElement === from && item.nextElementSibling === next) {
      showStatus(messages.unmoved);
      return;
    }
    dragSnapshot = snapshot;
    await persistMove({ item, from, to: item.parentElement });
    recoverFocus(button);
  }

  function takeSnapshot() {
    return {
      orders: new Map(lists.map((list) => [list, Array.from(list.children)])),
    };
  }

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
    showStatus(messages.saving);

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
      showStatus(result.message || messages.moved);
    } catch (error) {
      restoreSnapshot(snapshot);
      const reason =
        error instanceof TypeError ? messages.failed : error.message;
      showStatus(`${reason} ${messages.restored}`);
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
          dragSnapshot = takeSnapshot();
          showStatus(messages.moving);
        },
        onEnd: persistMove,
      }),
    );
  }
})();
