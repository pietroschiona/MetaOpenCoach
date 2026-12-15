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
    if (view === "recent") {
      // "Ultimo check-in" deve ordinare per data reale del check-in, non per
      // la data di creazione dell'account.
      const checkinTime = (client) => {
        const progress = (client && client.progressData) || {};
        const dates = [];
        (progress.weightHistory || []).forEach((entry) => {
          const parsed = entry && entry.date ? new Date(entry.date) : null;
          if (parsed && !isNaN(parsed.getTime())) dates.push(parsed.getTime());
        });
        (progress.adherenceHistory || []).forEach((entry) => {
          if (!entry) return;
          const parsed = entry.date ? new Date(entry.date) : isoWeekStart(entry.week);
          if (parsed && !isNaN(parsed.getTime())) dates.push(parsed.getTime());
        });
        return dates.length ? Math.max.apply(null, dates) : 0;
      };
      sorted.sort((a, b) => checkinTime(b) - checkinTime(a));
    } else if (sort.value.startsWith("date")) {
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

  // Le voci salvate hanno workouts_completed / workouts_planned: l'aderenza
  // e' il rapporto, non un campo adherence/value che non esiste. Si accettano
  // anche le chiavi camelCase usate da alcuni import.
  const adherence = (client) => {
    const history = (client.progressData && client.progressData.adherenceHistory) || [];
    if (!history.length) return "--";
    const last = history[history.length - 1];
    if (typeof last === "number") return Math.round(last * 100) + "%";
    const completed = last.workouts_completed ?? last.workoutsCompleted;
    const planned = last.workouts_planned ?? last.workoutsPlanned;
    if (completed === undefined || completed === null || !planned) return "--";
    return Math.round((completed / planned) * 100) + "%";
  };

  // Un check-in ha una data vera: weightHistory[].date oppure adherenceHistory[].date.
  // Se manca la data, la settimana ISO "YYYY-Www" vale come lunedi' di quella settimana.
  // Il server salva le date come giorno di calendario UTC ("YYYY-MM-DD"), quindi sia
  // il lunedi' ISO sia il "oggi" si calcolano in UTC: altrimenti vicino a mezzanotte
  // (o in fusi a ovest di Greenwich) un check-in di oggi verrebbe mostrato come "ieri".
  const isoWeekStart = (week) => {
    const match = /^(\d{4})-W(\d{2})$/.exec(String(week || ""));
    if (!match) return null;
    const year = Number(match[1]);
    const weekNumber = Number(match[2]);
    if (!weekNumber || weekNumber > 53) return null;
    const jan4Weekday = (new Date(Date.UTC(year, 0, 4)).getUTCDay() + 6) % 7;
    return new Date(Date.UTC(year, 0, 4 - jan4Weekday + (weekNumber - 1) * 7));
  };
  const lastCheckinDate = (client) => {
    const dates = [];
    const progress = (client && client.progressData) || {};
    (progress.weightHistory || []).forEach((entry) => {
      const parsed = entry && entry.date ? new Date(entry.date) : null;
      if (parsed && !isNaN(parsed.getTime())) dates.push(parsed.getTime());
    });
    (progress.adherenceHistory || []).forEach((entry) => {
      if (!entry) return;
      const parsed = entry.date ? new Date(entry.date) : isoWeekStart(entry.week);
      if (parsed && !isNaN(parsed.getTime())) dates.push(parsed.getTime());
    });
    if (!dates.length) return null;
    return new Date(Math.max.apply(null, dates));
  };
  const dayNumber = (date) => Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate());
  const lastCheck = (client) => {
    const date = lastCheckinDate(client);
    if (!date) return "mai";
    const days = Math.round((dayNumber(new Date()) - dayNumber(date)) / 86400000);
    if (days <= 0) return "oggi";
    return days === 1 ? "ieri" : days + " giorni fa";
  };

  const render = () => {
    const rows = source();
    // Con il roster vuoto l'azione primaria e' la CTA dello stato vuoto:
    // il pulsante in testata resta nascosto per non duplicarla.
    const addButton = document.getElementById("add-new-client-btn");
    if (addButton) addButton.classList.toggle("hidden", clients.length === 0);
    list.className = view === "names" ? "list-view" : "grid-view";
    list.innerHTML = "";
    if (!rows.length) {
      empty.classList.toggle("hidden", clients.length > 0);
      if (clients.length) {
        list.innerHTML = '<li class="empty-state"><h3>Nessun atleta per questa ricerca.</h3><p>Azzera il campo per vedere tutti.</p></li>';
      }
      summary.textContent = clients.length + " atleti - 0 visibili";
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
    summary.textContent = clients.length + " atleti - " + risky + " a rischio";
  };

  const showError = (message) => {
    error.textContent = "";
    const text = document.createElement("span");
    text.textContent = message;
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "btn btn-small";
    retry.textContent = "Riprova";
    retry.addEventListener("click", load);
    error.appendChild(text);
    error.appendChild(retry);
    error.classList.remove("hidden");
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
        showError("Impossibile leggere il roster.");
        summary.textContent = "Roster non disponibile.";
      });
  };

  // Nella vista "Ultimo check-in" l'ordine e' la data del check-in: il select
  // "Ordina" sarebbe inerte, quindi si toglie dalla vista invece di lasciarlo
  // li' senza effetto.
  const syncSortControl = () => {
    sort.hidden = view === "recent";
  };

  document.querySelectorAll(".view-filter-btn").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".view-filter-btn").forEach((other) => other.setAttribute("aria-selected", "false"));
      button.setAttribute("aria-selected", "true");
      view = button.id === "btn-view-names" ? "names" : button.id === "btn-view-recent" ? "recent" : "grid";
      syncSortControl();
      render();
    });
  });
  syncSortControl();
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
      filtersToggle.textContent = collapsing ? "Mostra" : "Nascondi";
      filtersToggle.title = collapsing ? "Mostra filtri" : "Nascondi filtri";
    });
  }
  load();
})();
