/* Pannello parametri dei 15 comandi rapidi: non cambia il testo del comando. */
(function () {
  const input = document.getElementById("message-input");
  if (!input) return;
  let panel = null;

  // I prompt iniettati usano token tecnici ([DURATION_min], [GOAL: ...]).
  // Il pannello mostra etichette umane; la sostituzione resta sul token esatto.
  const LABELS = {
    "DURATION_min": "Durata (minuti)",
    "DURATION_s: e.g. 75": "Durata (secondi, es. 75)",
    "GOAL: planche/strength/skill/conditioning": "Obiettivo (planche, forza, skill o condizionamento)",
    "BRIEF SESSION DESCRIPTION": "Descrizione breve della seduta",
    "Days: 7-10": "Giorni (da 7 a 10)",
    "TEST: e.g. best hold planche +2s": "Test (es. miglior tenuta planche +2s)",
    "DATE": "Data del test",
    "SKILL: e.g. Straddle Planche": "Skill (es. straddle planche)",
    "SKILL": "Skill",
    "AREA: wrists/elbows/shoulders": "Area (polsi, gomiti o spalle)",
    "7/14": "Durata del piano (7 o 14 giorni)",
    "beginner/intermediate/advanced": "Livello (principiante, intermedio o avanzato)",
    "LOCATION: e.g. wrist": "Zona (es. polso)",
    "1-10": "Intensita' (da 1 a 10)",
    "acute/insidious": "Esordio (acuto o graduale)",
    "Y/N": "Gonfiore (si' o no)",
    "calm/motivation/focus": "Intento (calma, motivazione o focus)",
    "value": "Valore",
    "text": "Testo",
    "extract available equipment from profile": "Attrezzatura disponibile (dal profilo)",
    "full planche and handstand pushups": "Esercizi chiave (planche e piegamenti in verticale)",
    "Specific sport session": "Seduta sportiva specifica"
  };
  const humanLabel = (name) => LABELS[name] || name.replace(/_/g, " ").replace(/\s*:\s*.*$/, "").trim();

  const close = () => {
    if (panel) panel.remove();
    panel = null;
  };

  const open = (text) => {
    close();
    const names = [];
    text.replace(/\[([^\]]+)\]/g, (_, name) => {
      if (!names.includes(name)) names.push(name);
      return _;
    });
    if (!names.length) return;
    panel = document.createElement("div");
    panel.id = "command-panel";
    panel.className = "panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Parametri del comando");
    const title = document.createElement("h3");
    title.textContent = "Parametri del comando";
    panel.appendChild(title);
    const fields = {};
    names.forEach((name, index) => {
      const field = document.createElement("div");
      field.className = "field";
      const label = document.createElement("label");
      label.htmlFor = "param-" + index;
      label.textContent = humanLabel(name);
      const control = document.createElement("input");
      control.id = "param-" + index;
      control.type = "text";
      field.append(label, control);
      panel.appendChild(field);
      fields[name] = control;
    });
    const actions = document.createElement("div");
    actions.className = "row";
    const apply = document.createElement("button");
    apply.type = "button";
    apply.className = "btn btn-primary";
    apply.textContent = "Applica";
    apply.addEventListener("click", () => {
      let final = text;
      names.forEach((name) => {
        final = final.split("[" + name + "]").join(fields[name].value.trim() || "[" + name + "]");
      });
      input.value = final;
      close();
      input.focus();
    });
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "btn btn-quiet";
    cancel.textContent = "Annulla";
    cancel.addEventListener("click", close);
    actions.append(apply, cancel);
    panel.appendChild(actions);
    document.querySelector(".quick-commands").appendChild(panel);
  };

  document.addEventListener(
    "click",
    (event) => {
      const button = event.target.closest(".prompt-btn");
      if (!button) return;
      setTimeout(() => open(input.value), 0);
    },
    true
  );
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
  });
})();
