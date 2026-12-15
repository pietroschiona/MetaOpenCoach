const T = (name, fallback) => (getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback);
// Iniziali ASCII per l'avatar: niente accesso diretto a proprieta' del nome,
// niente lettere accentate (un nome come "Niccolo'" resta ASCII).
const asciiWords = (value) => {
    const words = [];
    let word = '';
    for (const char of String(value || '').normalize('NFD')) {
        const isLetter = (char >= 'A' && char <= 'Z') || (char >= 'a' && char <= 'z');
        if (isLetter) {
            word += char;
        } else if (word) {
            words.push(word);
            word = '';
        }
    }
    if (word) words.push(word);
    return words;
};
const initialsFor = (name) => {
    const words = asciiWords(name);
    if (words.length === 0) return 'AT';
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    return (words[0][0] + words[words.length - 1][0]).toUpperCase();
};
document.addEventListener('DOMContentLoaded', async () => {
            const apiKeyModal = document.getElementById('api-key-modal');
            const modalForm = document.getElementById('modal-api-form');
            const userSelect = document.getElementById('user-select');
            const userSearch = document.getElementById('user-search');
            const userSort = document.getElementById('user-sort');
            const chatBox = document.getElementById('chat-box');
            const chatHint = document.getElementById('chat-hint');
            const chatForm = document.getElementById('chat-form');
            const messageInput = document.getElementById('message-input');
            const loadingIndicator = document.getElementById('loading');
            
            // AI Config Elements
            const modalProvider = document.getElementById('modal-ai-provider');
            const modalKey = document.getElementById('modal-api-key');
            const modalModel = document.getElementById('modal-ai-model');
            const modalUrl = document.getElementById('modal-ai-url');
            const modalUrlGroup = document.getElementById('modal-url-group');
            const keyHelp = document.getElementById('key-help');

            let allUsers = [];
            let currentLoadedUserId = null;

            // Data reale dell'ultimo check-in: weightHistory[].date oppure
            // adherenceHistory[].date; in mancanza, il lunedi' della settimana ISO.
            // Il server salva le date come giorno di calendario UTC ("YYYY-MM-DD"):
            // settimana ISO e "oggi" si calcolano in UTC per non sfasare di un giorno.
            const isoWeekStart = (week) => {
                const match = /^(\d{4})-W(\d{2})$/.exec(String(week || ''));
                if (!match) return null;
                const year = Number(match[1]);
                const weekNumber = Number(match[2]);
                if (!weekNumber || weekNumber > 53) return null;
                const jan4Weekday = (new Date(Date.UTC(year, 0, 4)).getUTCDay() + 6) % 7;
                return new Date(Date.UTC(year, 0, 4 - jan4Weekday + (weekNumber - 1) * 7));
            };
            const lastCheckinDate = (user) => {
                const dates = [];
                const progress = (user && user.progressData) || {};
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

            const aiPresets = {
                google: { url: 'https://generativelanguage.googleapis.com/v1beta/openai', model: 'gemini-1.5-flash', help: 'Inserisci la chiave API di Google Gemini.' },
                lmstudio: { url: 'http://localhost:1234/v1', model: 'qwen3.5-2b', help: 'LM Studio deve essere attivo con il modello qwen3.5-2b.' },
                openai: { url: 'https://api.openai.com/v1', model: 'gpt-4o-mini', help: 'Inserisci la chiave API di OpenAI (sk-...).' },
                ollama: { url: 'http://localhost:11434/v1', model: 'qwen2.5-coder:1.5b', help: 'Lascia vuoto se Ollama non richiede autenticazione.' },
                custom: { url: '', model: '', help: 'Inserisci URL e chiave del provider personalizzato.' }
            };

            modalProvider.addEventListener('change', () => {
                const preset = aiPresets[modalProvider.value];
                modalUrl.value = preset.url;
                modalModel.value = preset.model;
                keyHelp.textContent = preset.help;
                
                // Show/Hide URL and Model based on provider
                const needsUrl = (modalProvider.value === 'custom' || modalProvider.value === 'ollama' || modalProvider.value === 'lmstudio');
                modalUrlGroup.style.display = needsUrl ? 'block' : 'none';
            });

            function validateApiKey(key, provider) {
                if (provider === 'google' || provider === 'openai' || provider === 'custom') {
                    if (!key || key.trim() === '') return { isValid: false, message: 'La chiave API e\' obbligatoria per questo provider.' };
                }
                return { isValid: true };
            }

            modalForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const feedbackEl = document.getElementById('modal-feedback');
                const key = modalKey.value.trim();
                const provider = modalProvider.value;
                const url = modalUrl.value.trim();
                const model = modalModel.value.trim();

                const v = validateApiKey(key, provider);
                if (!v.isValid) {
                    feedbackEl.textContent = v.message;
                    feedbackEl.className = 'feedback visible error';
                    return;
                }

                feedbackEl.className = 'feedback visible';
                feedbackEl.textContent = 'Salvataggio...';
                try {
                    const res = await fetch('/api/settings/ai-config', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ apiKey: key, aiProvider: provider, aiBaseUrl: url, aiModel: model })
                    });
                    if (!res.ok) throw new Error('Errore durante il salvataggio.');
                    feedbackEl.textContent = 'Configurazione completata.';
                    feedbackEl.className = 'feedback visible success';
                    setTimeout(() => location.reload(), 1500);
                } catch(err) {
                    feedbackEl.textContent = err.message;
                    feedbackEl.className = 'feedback visible error';
                }
            });

            // Chat & Users Logic
            // HTML grezzo dell'utente/LLM non deve mai creare nodi: si
            // neutralizzano i tag prima del markdown e si ripuliscono link e
            // attributi evento dal DOM risultante. marked v4 non sanitizza.
            function renderMarkdownHtml(text) {
                const source = String(text == null ? '' : text)
                    .replace(/</g, '&lt;')
                    .replace(/>/g, '&gt;');
                let html;
                if (typeof marked !== 'undefined') {
                    html = marked.parse(source);
                } else {
                    html = source.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
                }
                const template = document.createElement('template');
                template.innerHTML = html;
                template.content.querySelectorAll('*').forEach((el) => {
                    Array.from(el.attributes).forEach((attr) => {
                        const name = attr.name.toLowerCase();
                        if (name.startsWith('on')) {
                            el.removeAttribute(attr.name);
                        } else if (['href', 'src', 'xlink:href'].includes(name)
                            && /^\s*(javascript|data|vbscript):/i.test(attr.value)) {
                            el.removeAttribute(attr.name);
                        }
                    });
                });
                return template.innerHTML;
            }

            const escapeHtml = (value) => String(value == null ? '' : value)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');

            function printMessage(content) {
                const printFrame = document.createElement('iframe');
                printFrame.style.position = 'absolute';
                printFrame.style.width = '0';
                printFrame.style.height = '0';
                printFrame.style.border = '0';
                document.body.appendChild(printFrame);
                const frameDoc = printFrame.contentWindow.document;
                const userName = escapeHtml(userSelect.options[userSelect.selectedIndex]?.text || 'Atleta');
                const safeHtml = renderMarkdownHtml(content || '');
                frameDoc.open();
                frameDoc.write(`<!DOCTYPE html><html><head><title>Stampa</title><link rel="stylesheet" href="css/app.css"><link rel="stylesheet" href="print.css"></head><body><h1>Programma per ${userName}</h1><div class="print-content">${safeHtml}</div></body></html>`);
                frameDoc.close();
                setTimeout(() => { printFrame.contentWindow.focus(); printFrame.contentWindow.print(); document.body.removeChild(printFrame); }, 300);
            }

            function copyMessage(text, btn) {
                const old = btn.textContent;
                const restore = () => setTimeout(() => { btn.textContent = old; }, 1500);
                // In LAN o fuori da un secure context navigator.clipboard manca:
                // senza guardia il click lanciava un'eccezione senza riscontro.
                if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
                    btn.textContent = 'Copia non disponibile';
                    restore();
                    return;
                }
                navigator.clipboard.writeText(text).then(() => {
                    btn.textContent = 'Copiato!';
                    restore();
                }).catch(() => {
                    btn.textContent = 'Copia non riuscita';
                    restore();
                });
            }

            function setChatHint(text) {
                if (!chatHint) return;
                chatHint.textContent = text || '';
                chatHint.hidden = !text;
                chatHint.classList.toggle('error', !!text);
            }

            function addMessage(text, role) {
                const sender = (role === 'user') ? 'user' : 'ai';
                const div = document.createElement('div');
                div.className = `message ${sender}-message`;
                if (sender === 'ai') {
                    const content = document.createElement('div');
                    content.innerHTML = renderMarkdownHtml(text || '');
                    div.appendChild(content);
                    const actions = document.createElement('div');
                    actions.className = 'message-actions';
                    const cpBtn = document.createElement('button'); cpBtn.textContent = 'Copia'; cpBtn.onclick = () => copyMessage(text, cpBtn);
                    const prBtn = document.createElement('button'); prBtn.textContent = 'Stampa'; prBtn.onclick = () => printMessage(text);
                    actions.appendChild(cpBtn); actions.appendChild(prBtn);
                    div.appendChild(actions);
                } else {
                    const content = document.createElement('div');
                    content.innerHTML = renderMarkdownHtml(text || '');
                    div.appendChild(content);
                }
                chatBox.appendChild(div);
                chatBox.scrollTop = chatBox.scrollHeight;
            }

            async function loadChatForUser(userId) {
                if (!userId) return;
                loadingIndicator.classList.remove('hidden');
                chatBox.innerHTML = '';
                try {
                    const res = await fetch(`/api/users/${userId}`);
                    const user = await res.json();
                    if (user.chatHistory?.length) user.chatHistory.forEach(m => addMessage(m.content, m.role));
                    else addMessage(`Ciao ${user.name}! Sono [APP_NAME], come posso aiutarti oggi?`, 'ai');

                } catch(e) {} finally { loadingIndicator.classList.add('hidden'); }
            }

            function renderAndLoadUsers() {
                const search = userSearch.value.toLowerCase();
                const sortMethod = userSort.value;
                const previous = currentLoadedUserId || userSelect.value;
                let filtered = allUsers.filter(u => u.name.toLowerCase().includes(search));

                // Enhanced Sorting Logic
                filtered.sort((a, b) => {
                    switch(sortMethod) {
                        case 'alpha-asc': return a.name.localeCompare(b.name);
                        case 'alpha-desc': return b.name.localeCompare(a.name);
                        case 'date-desc': return (b.createdAt || 0) - (a.createdAt || 0);
                        case 'date-asc': return (a.createdAt || 0) - (b.createdAt || 0);
                        default: return 0;
                    }
                });

                userSelect.innerHTML = '';

                // Se l'atleta attivo e' stato filtrato via, un segnaposto impedisce
                // al browser di selezionare silenziosamente il primo risultato.
                if (previous && !filtered.some(u => u.id === previous)) {
                    const placeholder = document.createElement('option');
                    placeholder.value = '';
                    placeholder.disabled = true;
                    placeholder.textContent = allUsers.length ? 'Atleta attivo fuori dalla ricerca' : 'Nessun atleta in roster';
                    userSelect.appendChild(placeholder);
                }

                filtered.forEach(u => {
                    const opt = document.createElement('option');
                    opt.value = u.id;

                    // Helper to check for missing check-in
                    const needsCheckin = (user) => {
                        const lastCheckin = lastCheckinDate(user);
                        if (!lastCheckin) return true;
                        const diffDays = Math.round((dayNumber(new Date()) - dayNumber(lastCheckin)) / 86400000);
                        return diffDays > 7;
                    };

                    const statusIndicator = needsCheckin(u) ? 'check-in! ' : '';
                    const initials = initialsFor(u.name);
                    const risk = ({ high: 'ALTO', medium: 'MEDIO', low: 'BASSO' })[u.riskFactors?.riskLevel] || 'N/D';

                    opt.textContent = `${statusIndicator}${initials} ${u.name} [${risk}]`;

                    // Risk-based coloration (Browser support varies)
                    const riskLevel = (u.riskFactors?.riskLevel || 'unknown').toLowerCase();
                    if (riskLevel === 'high') opt.style.color = T('--signal-ink', 'gray');
                    else if (riskLevel === 'medium') opt.style.color = T('--signal-ink', 'gray');
                    else if (riskLevel === 'low') opt.style.color = T('--ink-2', 'gray');

                    userSelect.appendChild(opt);
                });

                if (filtered.length === 0) {
                    userSelect.disabled = true;
                    userSelect.value = '';
                    if (allUsers.length === 0) {
                        setChatHint('Nessun atleta in roster: crea un atleta dalla pagina Roster per iniziare la chat.');
                    } else {
                        setChatHint('Nessun atleta corrisponde alla ricerca. Modifica o azzera il campo.');
                    }
                    return;
                }
                userSelect.disabled = false;

                if (previous && filtered.some(u => u.id === previous)) {
                    // L'atleta attivo resta selezionato: nessun cambio di chat.
                    userSelect.value = previous;
                    setChatHint('');
                    if (!currentLoadedUserId) {
                        currentLoadedUserId = previous;
                        loadChatForUser(previous);
                    }
                    return;
                }

                if (previous) {
                    // L'atleta attivo non e' tra i risultati: chat invariata e
                    // nessun caricamento automatico di un altro atleta.
                    userSelect.value = '';
                    setChatHint("L'atleta attivo non e' nella ricerca: la chat resta quella attuale. Scegli un atleta o azzera la ricerca.");
                    return;
                }

                // Primo caricamento: apri il primo atleta disponibile.
                currentLoadedUserId = filtered[0].id;
                userSelect.value = filtered[0].id;
                setChatHint('');
                loadChatForUser(currentLoadedUserId);
            }

            async function fetchUsersAndInit() {
                try {
                    const res = await fetch('/api/users');
                    allUsers = await res.json();
                    renderAndLoadUsers();
                } catch(e) {}
            }

            function handleVisualPromptClick(txt) {
                messageInput.value = txt; messageInput.focus();
            }

            // Quick Commands Wiring
            
// L'etichetta statica non puo' conoscere il prompt iniettato dal coach:
// si deriva dal testo reale, cosi' il bottone non mente mai.
const labelFromPrompt = (text) => {
    let label = text.replace(/\s+/g, " ").trim();
    const bracket = label.indexOf("[");
    if (bracket > 0) label = label.slice(0, bracket).trim();
    label = label.replace(/[.;:,]+$/, "");
    if (label.length > 44) {
        label = label.slice(0, 44);
        const space = label.lastIndexOf(" ");
        if (space > 20) label = label.slice(0, space);
        label += "...";
    }
    return label;
};

// Etichette italiane dei 15 comandi built-in. Il prompt iniettato resta
// invariato: cambia solo cio' che l'utente legge sul bottone.
const QUICK_COMMAND_LABELS = {
    'prompt-btn-full': 'Sessione adattiva',
    'prompt-btn-training': 'Tre varianti',
    'prompt-btn-nutrition': 'Blocco di picco',
    'prompt-btn-plan': 'Sequenza test',
    'prompt-btn-skill': "Prehab e mobilita'",
    'prompt-btn-weekly-analysis': 'Gestione dolore',
    'prompt-btn-recovery': "Recupero: mobilita' leggera",
    'prompt-btn-time-saver': 'Versione breve',
    'prompt-btn-variation': 'Libreria progressioni',
    'prompt-btn-cycle': 'Preparazione mentale',
    'prompt-btn-mind-body': 'Brief settimanale',
    'prompt-btn-injury': 'Checklist seduta',
    'prompt-btn-pre-event': 'Microroutine pre-gara',
    'prompt-btn-body-comp': 'Piano alimentare',
    'prompt-btn-checklist': 'Template messaggi'
};

const bindPrompt = (id, text) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.onclick = () => handleVisualPromptClick(text);
    // I comandi personalizzati non sono nella mappa: si deriva dal prompt.
    btn.textContent = QUICK_COMMAND_LABELS[id] || labelFromPrompt(text);
    // Il title mostra il prompt completo iniettato.
    btn.title = text.length > 160 ? text.slice(0, 157).trimEnd() + "..." : text;
};

// --- QUICK_COMMANDS_START ---
bindPrompt('prompt-btn-full', "Create an adaptive session of [DURATION_min] minutes for goal: [GOAL: planche/strength/skill/conditioning]. Available equipment: extract from context. RPE history last week: [value]. Session technical priority: [text]. Provide: warm-up (minutes and exercises), skill work (exercises + sets x duration/reps), main strength block, accessory work, block timing, and suggested progression for the next 3 sessions.");
bindPrompt('prompt-btn-training', "For the base session described: [BRIEF SESSION DESCRIPTION], generate 3 variants (Light / Standard / Shock). For each variant, specify changes in volume, intensity, rest periods, and expected RPE. Provide clear decision rules for choosing the variant based on average RPE and weekly sleep.");
bindPrompt('prompt-btn-nutrition', "Prepare a peaking block of [Days: 7-10] days to maximize the test [TEST: e.g. best hold planche +2s] with test date [DATE]. Include tapering, daily programming (intensity, rest), nutritional strategy 48h pre-test, and post-test recovery plan.");
bindPrompt('prompt-btn-plan', "Organize the attempt sequence for test day on [SKILL: e.g. Straddle Planche]: detailed warm-up, 5 ramp attempts with times/goals, recommended recovery between attempts, criteria for stopping (pain, technique failure, RPE), and final debrief with metrics to record.");
bindPrompt('prompt-btn-skill', "Generate a daily prehab & mobility protocol of [DURATION_min] minutes for [AREA: wrists/elbows/shoulders], plan duration: [7/14] days, level: [beginner/intermediate/advanced]. For each day, specify exercises (with weekly progression), reps/time, and clear signals to stop.");
bindPrompt('prompt-btn-weekly-analysis', "Create a text-based flowchart for acute pain management at [LOCATION: e.g. wrist] with perceived intensity [1-10], onset [acute/insidious], swelling present [Y/N]. Provide immediate steps (stop/modify), criteria for deload vs. medical consultation, conservative actions (ice, mobility), and return-to-training criteria.");
bindPrompt('prompt-btn-recovery', "Recovery strategy: define light mobility exercises and hydration/nutrition timing based on the last session.");
bindPrompt('prompt-btn-time-saver', "Create a short 'time-saver' version of the last workout, maintaining RPE but cutting non-essential volume (max 30 min).");
bindPrompt('prompt-btn-variation', "Create a minimal progression library for equipment: [extract available equipment from profile]. For each key exercise ([full planche and handstand pushups]) provide 5 progression steps and 2 safe regressions, with criteria for advancing and target RPE per step.");
bindPrompt('prompt-btn-cycle', "Write a mental prep script of [DURATION_s: e.g. 75] seconds for pre-attempt on [SKILL], intent: [calm/motivation/focus]. Include: breathing pattern (timing), 3 specific motor cues, a motivational phrase to repeat, and instructions on posture/physical preparation.");
bindPrompt('prompt-btn-mind-body', "Create a weekly coach-athlete brief: include 1) KPI summary (Weight, Body Fat, Stress, Sleep, Workouts Completed), 2) one technical priority for the week, 3) two practical tasks (e.g. mobility/nutrition/video), 4) requested check-in (day/time), and 5) a brief motivational note.");
bindPrompt('prompt-btn-injury', "Create an A4 checklist for session [Specific sport session]. Include: header with date/time, pre-workout, equipment, step-by-step warm-up, skill work, eccentric strength, core, cool-down, video review, KPIs, and warning signs. Leave fillable spaces for times/notes. Format clearly for print.");
bindPrompt('prompt-btn-pre-event', "Create 7 mental micro-routines to improve focus and stress management: include 1) pre-training 60s breathing + 20s visualization, 2) pre-attempt 90s ritual, 3) post-session debrief journaling with 5 questions. Provide word-for-word scripts and timing suggestions.");
bindPrompt('prompt-btn-body-comp', "Create a weekly meal plan to reach macro targets. Provide 7 days with portions, kcal/macros per meal, and a structured weekly shopping list (proteins, carbs, vegetables, fats, snacks).");
bindPrompt('prompt-btn-checklist', "Create 8 message templates (SMS/email) for accountability: 1) pre-workout reminder, 2) post-session check-in, 3) critical week (deload), 4) milestone celebration. Keep a direct and motivating tone. Also provide recommended sending times.");
// --- QUICK_COMMANDS_END ---


document.querySelectorAll('[id^="prompt-btn-"]').forEach(btn => {
    if (!btn.onclick) {
        console.warn('[BTN] Button without handler:', btn.id);
        btn.onclick = () => handleVisualPromptClick("Comando rapido non ancora configurato: " + btn.textContent);
    }
});


            userSelect.addEventListener('change', () => {
                if (!userSelect.value) return;
                currentLoadedUserId = userSelect.value;
                setChatHint('');
                loadChatForUser(userSelect.value);
            });
            userSearch.addEventListener('input', renderAndLoadUsers);
            userSort.addEventListener('change', renderAndLoadUsers);

            chatForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const msg = messageInput.value.trim();
                const uid = userSelect.value;
                if (!msg) return;
                if (!uid) {
                    setChatHint('Nessun atleta selezionato: crea un atleta dalla pagina Roster per iniziare la chat.');
                    messageInput.focus();
                    return;
                }
                setChatHint('');
                addMessage(msg, 'user');
                messageInput.value = '';
                messageInput.style.height = '60px'; // Reset height
                loadingIndicator.classList.remove('hidden');
                try {
                    const res = await fetch('/api/chat', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ userId: uid, message: msg })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.error || 'Errore dal server LLM.');
                    addMessage(data.reply, 'ai');
                } catch(e) { addMessage(`Errore di comunicazione: ${e.message}`, 'error'); }
                finally { loadingIndicator.classList.add('hidden'); }
            });

            async function checkApiStatusAndInit() {
                const res = await fetch('/api/settings/ai-config');
                if (res.status === 401) return;
                const data = await res.json();
                if (data.configDone) {
                    apiKeyModal.style.display = 'none';
                    await fetchUsersAndInit();
                } else {
                    openApiKeyModal();
                }
            }

            // Dialogo del motore: attributi ARIA nel markup, focus iniziale sul
            // primo campo, Tab confinato e Escape che chiude restituendo il focus.
            let apiKeyPreviousFocus = null;
            const apiKeyFocusables = () => Array.from(apiKeyModal.querySelectorAll(
                'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
            )).filter((element) => element.offsetParent !== null);
            const openApiKeyModal = () => {
                apiKeyPreviousFocus = document.activeElement;
                apiKeyModal.style.display = 'flex';
                const first = apiKeyFocusables()[0];
                if (first) setTimeout(() => first.focus(), 0);
            };
            const closeApiKeyModal = () => {
                apiKeyModal.style.display = 'none';
                const target = apiKeyPreviousFocus;
                apiKeyPreviousFocus = null;
                if (target && typeof target.focus === 'function') target.focus();
            };
            document.addEventListener('keydown', (event) => {
                if (apiKeyModal.style.display !== 'flex') return;
                if (event.key === 'Escape') {
                    event.preventDefault();
                    closeApiKeyModal();
                    return;
                }
                if (event.key !== 'Tab') return;
                const focusables = apiKeyFocusables();
                if (!focusables.length) return;
                const first = focusables[0];
                const last = focusables[focusables.length - 1];
                if (event.shiftKey && document.activeElement === first) {
                    event.preventDefault();
                    last.focus();
                } else if (!event.shiftKey && document.activeElement === last) {
                    event.preventDefault();
                    first.focus();
                }
            });

            function showConnectionBanner(onRetry) {
                if (document.getElementById('connection-banner')) return;
                const banner = document.createElement('div');
                banner.id = 'connection-banner';
                banner.className = 'banner danger connection-banner';
                banner.setAttribute('role', 'alert');
                const text = document.createElement('span');
                text.textContent = 'Connessione al server persa. La pagina resta utilizzabile; i dati potrebbero non aggiornarsi.';
                const retry = document.createElement('button');
                retry.type = 'button';
                retry.className = 'btn btn-small';
                retry.textContent = 'Riprova';
                retry.addEventListener('click', () => {
                    banner.remove();
                    onRetry();
                });
                banner.appendChild(text);
                banner.appendChild(retry);
                document.body.appendChild(banner);
            }

            function setupWebSocket() {
                const ws = new WebSocket(`ws://${window.location.host}`);
                ws.onopen = () => {
                    const banner = document.getElementById('connection-banner');
                    if (banner) banner.remove();
                };
                ws.onmessage = (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        if (data.type === 'heartbeat') ws.send(JSON.stringify({ type: 'heartbeat_ack' }));
                    } catch(e) {}
                };
                ws.onclose = () => {
                    showConnectionBanner(() => {
                        setupWebSocket();
                        fetchUsersAndInit();
                    });
                };
            }

            checkApiStatusAndInit();
            setupWebSocket();

            // Lo schermo intero lo gestisce js/rail.js, caricato prima di questo
            // file. Il blocco sotto resta come fallback per chi apre la pagina
            // senza rail.js: se rail.js c'e', non viene eseguito e il listener
            // non e' doppio.
            if (!window.railFullscreenOwned) {
                const fsToggle = document.getElementById('fullscreen-toggle');
                if (fsToggle) {
                    fsToggle.setAttribute('aria-label', 'Schermo intero');
                    fsToggle.addEventListener('click', () => {
                        if (!document.fullscreenElement) {
                            document.documentElement.requestFullscreen?.().catch(() => {});
                        } else {
                            document.exitFullscreen?.().catch(() => {});
                        }
                    });
                }
                document.addEventListener('fullscreenchange', () => {
                    const isActive = !!document.fullscreenElement;
                    sessionStorage.setItem('fs_persistence', isActive);
                    if (fsToggle) fsToggle.textContent = isActive ? 'Riduci' : 'Schermo';
                });
            }

            // Theme toggle logic (Removed from header but kept in JS for potential future use/settings)
            if (localStorage.getItem('theme') === 'light') {
                document.body.classList.add('light-mode');
            }

            // Tastiera come da suggerimento in pagina: Invio invia,
            // Shift+Invio va a capo, Ctrl+Invio invia. IME-safe.
            if (messageInput) {
                messageInput.addEventListener('keydown', (event) => {
                    if (event.isComposing || event.keyCode === 229) return;
                    if (event.key !== 'Enter') return;
                    if (event.shiftKey) return;
                    event.preventDefault();
                    if (typeof chatForm.requestSubmit === 'function') {
                        chatForm.requestSubmit();
                    } else {
                        chatForm.dispatchEvent(new Event('submit', { cancelable: true }));
                    }
                });
            }

            // Chat input auto-resize (up to 3x)
            if (messageInput) {
                messageInput.style.height = '60px'; // Base height
                messageInput.style.overflowY = 'hidden';
                messageInput.style.maxHeight = '180px'; // Approx 3x base height
                
                messageInput.addEventListener('input', function() {
                    this.style.height = '60px'; // Temporarily reset to recalculate scrollHeight properly
                    const newHeight = Math.min(this.scrollHeight, 180);
                    this.style.height = newHeight + 'px';
                    this.style.overflowY = (this.scrollHeight > 180) ? 'auto' : 'hidden';
                });
            }
        });
