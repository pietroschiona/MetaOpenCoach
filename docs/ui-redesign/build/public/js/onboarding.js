/* Primo avvio: motore, poi account. Le chiavi non finiscono mai nel DOM di altri. */
(function () {
  const presets = {
    google: { url: "https://generativelanguage.googleapis.com/v1beta/openai", model: "gemini-1.5-flash", help: "Inserisci la chiave Gemini." },
    lmstudio: { url: "http://localhost:1234/v1", model: "qwen3.5-2b", help: "LM Studio deve essere attivo." },
    openai: { url: "https://api.openai.com/v1", model: "gpt-4o-mini", help: "Inserisci la chiave OpenAI (sk-...)." },
    anthropic: { url: "https://api.anthropic.com/v1", model: "claude-sonnet-4-20250514", help: "Inserisci la chiave Anthropic." },
    deepseek: { url: "https://api.deepseek.com/v1", model: "deepseek-chat", help: "Inserisci la chiave DeepSeek." },
    qwen: { url: "https://dashscope.aliyuncs.com/compatible-mode/v1", model: "qwen-plus", help: "Inserisci la chiave Qwen." },
    ollama: { url: "http://localhost:11434/v1", model: "qwen2.5-coder:1.5b", help: "Ollama non richiede chiave di solito." },
    custom: { url: "", model: "", help: "Inserisci URL e chiave del provider." }
  };
  const provider = document.getElementById("modal-ai-provider");
  const key = document.getElementById("modal-api-key");
  const url = document.getElementById("modal-ai-url");
  const model = document.getElementById("modal-ai-model");
  const help = document.getElementById("key-help");
  const feedback = document.getElementById("modal-feedback");
  const engine = document.getElementById("step-engine");
  const account = document.getElementById("step-account");
  const labelEngine = document.getElementById("step-engine-label");
  const labelAccount = document.getElementById("step-account-label");
  let pendingConfig = null;

  const sync = () => {
    const preset = presets[provider.value] || presets.custom;
    url.value = preset.url;
    model.value = preset.model;
    help.textContent = preset.help;
    const needsUrl = ["custom", "ollama", "lmstudio"].includes(provider.value);
    document.getElementById("modal-url-group").style.display = needsUrl ? "" : "none";
  };
  provider.addEventListener("change", sync);
  sync();

  // Senza account le pagine della rail rimandano tutte all'onboarding: le voci
  // restano visibili ma disabilitate, con la spiegazione accanto. L'unica
  // azione possibile e' completare il flusso account.
  const lockRail = () => {
    document.querySelectorAll(".rail-link").forEach((link) => {
      link.setAttribute("aria-disabled", "true");
      link.setAttribute("aria-describedby", "rail-lock-note");
      link.setAttribute("tabindex", "-1");
      link.title = "Crea prima l'account";
      // Non basta il click sinistro: tasto centrale, menu contestuale e
      // tastiera (Enter/Spazio) aprirebbero comunque il link.
      const block = (event) => {
        event.preventDefault();
        event.stopPropagation();
      };
      link.addEventListener("click", block);
      link.addEventListener("auxclick", block);
      link.addEventListener("contextmenu", block);
      link.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " " || event.key === "Spacebar") {
          block(event);
        }
      });
    });
    const note = document.getElementById("rail-lock-note");
    if (note) note.classList.remove("hidden");
  };
  fetch("/api/auth/status")
    .then((response) => (response.ok ? response.json() : null))
    .then((data) => {
      if (data && data.hasUsers === false) lockRail();
    })
    .catch(() => {});

  document.getElementById("modal-api-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (["google", "openai", "anthropic", "deepseek", "qwen", "custom"].includes(provider.value) && !key.value.trim()) {
      feedback.className = "feedback error visible";
      feedback.textContent = "La chiave e' obbligatoria per questo provider.";
      key.setAttribute("aria-invalid", "true");
      return;
    }
    key.removeAttribute("aria-invalid");
    pendingConfig = {
      apiKey: key.value.trim(),
      aiProvider: provider.value,
      aiBaseUrl: url.value.trim(),
      aiModel: model.value.trim()
    };
    feedback.className = "feedback success visible";
    feedback.textContent = "Motore impostato: verra' salvato con l'account.";
    engine.hidden = true;
    account.hidden = false;
    labelEngine.setAttribute("aria-selected", "false");
    labelAccount.setAttribute("aria-selected", "true");
    document.getElementById("register-username").focus();
  });

  document.getElementById("register-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const username = document.getElementById("register-username").value.trim();
    const password = document.getElementById("register-password").value;
    const remember = document.getElementById("auth-remember").checked;
    const out = document.getElementById("register-feedback");
    const continueLink = document.getElementById("register-continue");
    out.className = "feedback visible";
    out.textContent = "Creazione account...";
    let created;
    try {
      // Su un'installazione gia' avviata il server accetta un nuovo account
      // solo da una sessione autenticata: se il token c'e', si manda.
      const sessionToken = sessionStorage.getItem("authToken") || localStorage.getItem("authToken");
      const response = await fetch("/api/auth/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(sessionToken ? { "Authorization": "Bearer " + sessionToken } : {})
        },
        body: JSON.stringify({ username, password })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || "HTTP " + response.status);
      created = data;
      sessionStorage.setItem("authToken", data.token);
      if (remember) localStorage.setItem("authToken", data.token);
      localStorage.setItem("rememberUser", remember ? "true" : "false");
    } catch (error) {
      out.className = "feedback error visible";
      out.textContent = "Account non creato: " + error.message;
      return;
    }
    if (pendingConfig) {
      // L'account esiste gia': un errore di salvataggio del motore non deve
      // farlo sembrare perso. Si mostra il motivo vero e si prosegue.
      const configResponse = await fetch("/api/settings/ai-config", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer " + created.token
        },
        body: JSON.stringify(pendingConfig)
      });
      if (!configResponse.ok) {
        const configData = await configResponse.json().catch(() => ({}));
        const reason = configData.error || "HTTP " + configResponse.status;
        out.className = "feedback error visible";
        out.textContent = "Account creato. Motore non salvato: " + reason +
          ". Puoi configurarlo da Impostazioni.";
        if (continueLink) continueLink.classList.remove("hidden");
        return;
      }
    }
    window.location.href = "assistente.html";
  });
})();
