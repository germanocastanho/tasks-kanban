(() => {
  const toggle = document.getElementById("theme-toggle");
  if (!toggle) {
    return;
  }

  if (!document.documentElement.dataset.theme) {
    const savedTheme = localStorage.getItem("tasks-kanban-theme");
    const theme =
      savedTheme ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light");
    document.documentElement.dataset.theme = theme;
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const isDark = theme === "dark";
    toggle.setAttribute("aria-pressed", String(isDark));
    toggle.setAttribute(
      "aria-label",
      isDark ? "Activate light theme" : "Activate dark theme",
    );
    toggle.querySelector("span").textContent = isDark ? "☀" : "☾";
  }

  applyTheme(document.documentElement.dataset.theme || "light");
  toggle.addEventListener("click", () => {
    const nextTheme =
      document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("tasks-kanban-theme", nextTheme);
    applyTheme(nextTheme);
  });
})();
