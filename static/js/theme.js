(() => {
  const root = document.documentElement;

  if (!root.dataset.theme) {
    const prefersDark = matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = prefersDark ? "dark" : "light";
  }

  document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.getElementById("theme-toggle");

    function applyTheme(theme) {
      const isDark = theme === "dark";
      root.dataset.theme = theme;
      toggle.value = isDark ? "light" : "dark";
      toggle.setAttribute("aria-pressed", String(isDark));
    }

    applyTheme(root.dataset.theme);
    toggle.addEventListener("click", (event) => {
      event.preventDefault();
      const body = new FormData(toggle.form);
      body.set("theme", toggle.value);
      applyTheme(toggle.value);
      fetch(toggle.form.action, { method: "POST", body, redirect: "manual" });
    });
  });
})();
