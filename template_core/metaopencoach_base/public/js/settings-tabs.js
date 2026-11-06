/* Tab delle impostazioni: nessun cambio URL, un pannello alla volta. */
(function () {
  const tabs = document.querySelectorAll("#settings-tabs .tab");
  const panels = document.querySelectorAll(".tab-panel");
  const remember = document.getElementById("login-remember");
  if (remember) {
    remember.checked = localStorage.getItem("rememberUser") === "true";
    remember.addEventListener("change", () => {
      localStorage.setItem("rememberUser", remember.checked ? "true" : "false");
    });
  }
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((other) => other.setAttribute("aria-selected", "false"));
      tab.setAttribute("aria-selected", "true");
      panels.forEach((panel) => {
        panel.hidden = panel.id !== tab.dataset.panel;
      });
    });
  });
})();
