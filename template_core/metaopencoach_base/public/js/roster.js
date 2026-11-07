/* Roster: elenco, ricerca, ordinamento, tre viste. Nessun dato inventato. */
(function () {
  const list = document.getElementById("client-list");
  const search = document.getElementById("client-search");
  const sort = document.getElementById("client-sort");
  const summary = document.getElementById("roster-summary");
  const empty = document.getElementById("roster-empty");
  const error = document.getElementById("roster-error");
  let clients = [];
  let view = "grid";

  const source = () => {
    const term = search.value.trim().toLowerCase();
    const sorted = clients.filter((client) => client.name.toLowerCase().includes(term));
    if (view === "recent" || sort.value.startsWith("date")) {
      sorted.sort((a, b) => (b.createdAt || 0) - (a.createdAt || 0));
      if (sort.value === "date-asc") sorted.reverse();
    } else {
      sorted.sort((a, b) => a.name.localeCompare(b.name));
      if (sort.value === "alpha-desc") sorted.reverse();
    }
    return sorted;
  };

  const level = (client) => (client.riskFactors && client.riskFactors.riskLevel) || "medium";
  const levelLabel = (client) => ({ high: "Alto", medium: "Medio", low: "Basso" }[level(client)] || "Medio");
  const adherence = (client) => {
    const history = (client.progressData && client.progressData.adherenceHistory) || [];
    if (!history.length) return "--";
    const last = history[history.length - 1];
    const value = typeof last === "number" ? last : last.adherence ?? last.value;
    return value === undefined ? "--" : Math.round(value * 100) + "%";
  };
  const lastCheck = (client) => {
    const value = client.riskFactors && client.riskFactors.lastUpdate;
    if (!value) return "mai";
    const days = Math.floor((Date.now() - new Date(value).getTime()) / 86400000);
    if (days <= 0) return "oggi";
    return days === 1 ? "ieri" : days + " giorni fa";
  };

  const render = () => {
    const rows = source();
    list.className = view === "names" ? "list-view" : "grid-view";
    list.innerHTML = "";
    if (!rows.length) {
      empty.classList.toggle("hidden", clients.length > 0);
      if (clients.length) {
        list.innerHTML = '<li class="empty-state"><h3>Nessun atleta per questa ricerca.</h3><p>Azzera il campo per vedere tutti.</p></li>';
      }
      summary.textContent = clients.length + " atleti · 0 visibili";
      return;
    }
    empty.classList.add("hidden");
    rows.forEach((client) => {
      const item = document.createElement("li");
      item.className = "client-card";
      item.innerHTML =
        '<div class="client-row"><span class="name"></span><span class="badge"></span></div>' +
        '<div class="client-row meta"><span class="adherence"></span><span class="check"></span></div>';
      item.querySelector(".name").textContent = client.name;
      const badge = item.querySelector(".badge");
      badge.classList.add("badge-" + level(client));
      badge.textContent = levelLabel(client);
      item.querySelector(".adherence").textContent = "Aderenza " + adherence(client);
      item.querySelector(".check").textContent = "Check-in " + lastCheck(client);
      item.addEventListener("click", () => {
        window.location.href = "scheda-atleta.html?id=" + encodeURIComponent(client.id);
      });
      item.tabIndex = 0;
      item.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") item.click();
      });
      list.appendChild(item);
    });
    const risky = clients.filter((client) => level(client) === "high").length;
    summary.textContent = clients.length + " atleti · " + risky + " a rischio";
  };

  const load = () => {
    fetch("/api/users", { credentials: "same-origin" })
      .then((response) => {
        if (response.status === 401) return [];
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then((data) => {
        clients = Array.isArray(data) ? data : [];
        error.classList.add("hidden");
        render();
      })
      .catch(() => {
        error.textContent = "Impossibile leggere il roster. Riprova.";
        error.classList.remove("hidden");
        summary.textContent = "Roster non disponibile.";
      });
  };

  document.querySelectorAll(".view-filter-btn").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".view-filter-btn").forEach((other) => other.setAttribute("aria-selected", "false"));
      button.setAttribute("aria-selected", "true");
      view = button.id === "btn-view-names" ? "names" : button.id === "btn-view-recent" ? "recent" : "grid";
      render();
    });
  });
  search.addEventListener("input", render);
  sort.addEventListener("change", render);
  document.getElementById("add-new-client-btn").addEventListener("click", () => {
    window.location.href = "scheda-atleta.html?new=1";
  });

  const filtersToggle = document.getElementById("sidebar-toggle");
  const filters = document.getElementById("roster-filters");
  if (filtersToggle && filters) {
    filtersToggle.addEventListener("click", () => {
      const collapsing = !filters.hidden;
      filters.hidden = collapsing;
      filtersToggle.setAttribute("aria-expanded", String(!collapsing));
      filtersToggle.textContent = collapsing ? "≫" : "≡";
      filtersToggle.title = collapsing ? "Mostra filtri" : "Nascondi filtri";
    });
  }
  load();
})();
