/* Tab delle impostazioni: hash routing (#motore-ai, #account, #dati), un pannello alla volta. */
(function () {
  const tabs = document.querySelectorAll("#settings-tabs .tab");
  const panels = document.querySelectorAll(".tab-panel");

  // Ricordami: l'unico controllo che sposta davvero il token tra
  // localStorage (persistente) e sessionStorage (solo questa sessione).
  const remember = document.getElementById("login-remember");
  if (remember) {
    remember.checked = Boolean(localStorage.getItem("authToken")) ||
      localStorage.getItem("rememberUser") === "true";
    remember.addEventListener("change", () => {
      const token = localStorage.getItem("authToken") || sessionStorage.getItem("authToken");
      if (remember.checked) {
        if (token) {
          localStorage.setItem("authToken", token);
          sessionStorage.removeItem("authToken");
        }
        localStorage.setItem("rememberUser", "true");
      } else {
        if (token) {
          sessionStorage.setItem("authToken", token);
          localStorage.removeItem("authToken");
        }
        localStorage.removeItem("rememberUser");
      }
    });
  }

  const hashByPanel = { "panel-engine": "motore-ai", "panel-account": "account", "panel-data": "dati" };
  const panelByHash = {};
  Object.keys(hashByPanel).forEach((panel) => {
    panelByHash["#" + hashByPanel[panel]] = panel;
  });

  const activate = (panelId, updateHash) => {
    const tab = document.querySelector('#settings-tabs .tab[data-panel="' + panelId + '"]');
    if (!tab) return;
    tabs.forEach((other) => other.setAttribute("aria-selected", other === tab ? "true" : "false"));
    panels.forEach((panel) => { panel.hidden = panel.id !== panelId; });
    if (updateHash && hashByPanel[panelId]) {
      const next = "#" + hashByPanel[panelId];
      if (window.location.hash !== next) window.history.replaceState(null, "", next);
    }
  };

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => activate(tab.dataset.panel, true));
  });

  window.addEventListener("hashchange", () => {
    const panelId = panelByHash[window.location.hash];
    if (panelId) activate(panelId, false);
  });

  activate(panelByHash[window.location.hash] || "panel-engine", false);
})();
