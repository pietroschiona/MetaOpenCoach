/* Chrome condiviso: rail, tema, schermo intero, roster laterale. */
(function () {
  const page = document.body.dataset.page || "";
  document.querySelectorAll(".rail-link").forEach((link) => {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
  });

  const body = document.body;
  const saved = localStorage.getItem("theme");
  if (saved === "light") {
    body.classList.add("light-mode");
    document.documentElement.setAttribute("data-theme", "light");
  }

  const themeToggle = document.getElementById("theme-toggle");
  if (themeToggle) {
    themeToggle.setAttribute("aria-label", "Cambia tema");
    themeToggle.addEventListener("click", () => {
      const isLight = body.classList.toggle("light-mode");
      document.documentElement.setAttribute("data-theme", isLight ? "light" : "dark");
      localStorage.setItem("theme", isLight ? "light" : "dark");
    });
  }

  // Un solo listener per lo schermo intero: vive qui, condiviso da tutte le
  // pagine, invece di essere duplicato (e annullato) nei singoli script.
  window.railFullscreenOwned = true;
  const fsToggle = document.getElementById("fullscreen-toggle");
  const updateFS = () => {
    const isActive = !!document.fullscreenElement;
    sessionStorage.setItem("fs_persistence", isActive);
    if (fsToggle) fsToggle.textContent = isActive ? "Riduci" : "Schermo";
  };
  if (fsToggle) {
    fsToggle.setAttribute("aria-label", "Schermo intero");
    fsToggle.addEventListener("click", () => {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {});
      } else {
        document.exitFullscreen?.().catch(() => {});
      }
    });
  }
  document.addEventListener("fullscreenchange", updateFS);
  // Riattivazione al primo click: i browser richiedono un gesto utente.
  document.body.addEventListener("click", () => {
    if (sessionStorage.getItem("fs_persistence") === "true" && !document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    }
  }, { once: true });

  let toastContainer = document.getElementById("toast-container");
  if (!toastContainer) {
    toastContainer = document.createElement("div");
    toastContainer.id = "toast-container";
    toastContainer.setAttribute("role", "status");
    toastContainer.setAttribute("aria-live", "polite");
    document.body.appendChild(toastContainer);
  }
  window.showTabelloneToast = (message, kind) => {
    const toast = document.createElement("div");
    toast.className = "toast" + (kind ? " " + kind : "");
    toast.textContent = message;
    toastContainer.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
  };

  const search = document.getElementById("rail-search");
  const list = document.getElementById("rail-athletes");
  if (search && list) {
    let athletes = [];
    const render = () => {
      const term = search.value.trim().toLowerCase();
      list.innerHTML = "";
      athletes
        .filter((athlete) => athlete.name.toLowerCase().includes(term))
        .slice(0, 6)
        .forEach((athlete) => {
          const item = document.createElement("li");
          const link = document.createElement("a");
          link.className = "rail-athlete";
          link.href = "scheda-atleta.html?id=" + encodeURIComponent(athlete.id);
          link.textContent = athlete.name;
          item.appendChild(link);
          list.appendChild(item);
        });
    };
    fetch("/api/users", { credentials: "same-origin" })
      .then((response) => (response.ok ? response.json() : []))
      .then((data) => {
        athletes = Array.isArray(data) ? data : [];
        render();
      })
      .catch(() => {});
    search.addEventListener("input", render);
  }
})();
