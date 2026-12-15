document.addEventListener('DOMContentLoaded', () => {
            // --- Sezione Visualizzatore DB (Elementi e Logica) ---
            const dbSortEl = document.getElementById('db-sort');
            const dbClientSearchEl = document.getElementById('db-client-search');
            const dbClientChecklistEl = document.getElementById('db-client-checklist');
            const dbClearFilterBtn = document.getElementById('db-clear-filter-btn');
            const dbContentWrapper = document.getElementById('db-content-wrapper');
            const copyDbBtn = document.getElementById('copy-db-btn');
            const printDbBtn = document.getElementById('print-db-btn');
            let fullDbData = null;
            let currentFilteredData = null;

            const formatDate = (timestamp) => timestamp ? new Date(timestamp).toLocaleString('it-IT') : 'N/D';

            // Dati utente/LLM non devono mai creare DOM: ogni valore interpolato
            // in una stringa HTML passa da qui.
            const escapeHtml = (value) => String(value == null ? '' : value)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
            // Un token di classe non puo' contenere spazi, virgolette o markup.
            const safeClassToken = (value) => String(value == null ? '' : value)
                .toLowerCase().replace(/[^a-z0-9_-]/g, '') || 'unknown';

            function getFilteredData() {
                if (!fullDbData) return null;
                let viewData = JSON.parse(JSON.stringify(fullDbData));
                const selectedClientIds = Array.from(dbClientChecklistEl.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value);
                if (selectedClientIds.length > 0) {
                    viewData.users = viewData.users.filter(user => selectedClientIds.includes(user.id));
                }
                const sortMethod = dbSortEl.value;
                if (sortMethod !== 'default') {
                    viewData.users.sort((a, b) => {
                        switch(sortMethod) {
                            case 'alpha-asc': return a.name.localeCompare(b.name);
                            case 'alpha-desc': return b.name.localeCompare(a.name);
                            case 'date-desc': return (b.createdAt || 0) - (a.createdAt || 0);
                            case 'date-asc': return (a.createdAt || 0) - (b.createdAt || 0);
                            default: return 0;
                        }
                    });
                }
                return viewData;
            }

            function renderDatabaseView() {
                currentFilteredData = getFilteredData();
                if (!currentFilteredData || !currentFilteredData.users || !currentFilteredData.users.length) {
                    const selectedCount = dbClientChecklistEl.querySelectorAll('input:checked').length;
                    const totalUsers = fullDbData && Array.isArray(fullDbData.users) ? fullDbData.users.length : 0;
                    const emptyMessage = totalUsers === 0
                        ? 'Nessun atleta nel database.'
                        : selectedCount > 0
                            ? 'Nessun atleta corrisponde ai filtri selezionati.'
                            : 'Seleziona almeno un atleta per vedere i dettagli.';
                    dbContentWrapper.innerHTML = `<p class="no-alerts">${emptyMessage}</p>`;
                    dbContentWrapper.dataset.copyContent = JSON.stringify({ ...currentFilteredData, users: [] }, null, 2);
                    return;
                }

                const cardsHTML = currentFilteredData.users.map(user => {
                    const profileHTML = Object.entries(user.profile || {}).map(([key, value]) => `
                        <dt>${escapeHtml(key.replace(/_/g, ' '))}</dt>
                        <dd>${value ? escapeHtml(value) : '<em>Non specificato</em>'}</dd>
                    `).join('');
                    const weightHistoryHTML = (user.progressData?.weightHistory || []).slice(-5).reverse().map(entry => `
                        <li>${escapeHtml(new Date(entry.date).toLocaleDateString('it-IT'))}: <strong>${escapeHtml(entry.weight)} kg</strong> / ${entry.bodyFat ? escapeHtml(entry.bodyFat) : 'N/D'}% BF</li>
                    `).join('');
                    const adherenceHistoryHTML = (user.progressData?.adherenceHistory || []).slice(-5).reverse().map(entry => `
                        <li>${escapeHtml(entry.week)}: <strong>${escapeHtml(entry.workouts_completed)}/${escapeHtml(entry.workouts_planned)}</strong> workouts | Stress: ${escapeHtml(entry.stressLevel)}/10 | Sleep: ${escapeHtml(entry.sleepHours)}h</li>
                    `).join('');
                    const chatHistoryHTML = (user.chatHistory || []).slice(-10).map(msg => `
                        <div class="chat-entry ${msg.role === 'assistant' ? 'ai' : 'user'}">
                            <strong>${escapeHtml(msg.role === 'user' ? user.name : 'AI')}:</strong>
                            <p>${escapeHtml(msg.content.substring(0, 500))}${msg.content.length > 500 ? '...' : ''}</p>
                        </div>
                    `).join('');
                    const riskFactorsHTML = Object.entries(user.riskFactors || {}).map(([key, value]) => {
                        let displayValue;
                        if (key === 'lastUpdate' && value) displayValue = escapeHtml(formatDate(value));
                        else if (typeof value === 'number' && value < 1 && value > 0) displayValue = escapeHtml(`${(value * 100).toFixed(1)}%`);
                        else if (value === null || value === undefined) displayValue = '<em>N/D</em>';
                        else displayValue = escapeHtml(value);
                        return `<dt>${escapeHtml(key)}</dt><dd>${displayValue}</dd>`;
                    }).join('');
                    return `
                        <div class="db-user-card">
                            <div class="card-header">
                               <h2>${escapeHtml(user.name)}</h2>
                               <span class="risk-label risk-${safeClassToken(user.riskFactors?.riskLevel || 'unknown')}">${escapeHtml(({ high: 'Alto', medium: 'Medio', low: 'Basso' })[user.riskFactors?.riskLevel] || 'N/D')}</span>
                            </div>
                            <div class="card-body">
                                <div class="db-section">
                                    <h4>Profilo e contesto</h4>
                                    <dl>${profileHTML}</dl>
                                    <h4 class="db-history-title">Storico peso</h4>
                                    <ul>${weightHistoryHTML || '<li>Nessun dato.</li>'}</ul>
                                </div>
                                <div class="db-section">
                                    <h4>Fattori di rischio</h4>
                                    <dl>${riskFactorsHTML}</dl>
                                </div>
                                <div class="db-section">
                                    <h4>Conversazioni recenti</h4>
                                    <div class="chat-history-preview">${chatHistoryHTML || '<p>Nessuna conversazione disponibile.</p>'}</div>
                                </div>
                            </div>
                        </div>
                    `;
                }).join('');
                dbContentWrapper.innerHTML = `<div class="db-cards-container">${cardsHTML}</div>`;
                dbContentWrapper.dataset.copyContent = JSON.stringify(currentFilteredData, null, 2);
            }

            async function initializeDatabaseViewer() {
                try {
                    const token = localStorage.getItem('token');
                    const response = await fetch('/api/database', {
                        headers: { 'Authorization': `Bearer ${token}` }
                    });
                    if (!response.ok) throw new Error(`Server error: ${response.statusText}`);
                    fullDbData = await response.json();
                    
                    dbClientChecklistEl.innerHTML = '';
                    if (fullDbData.users && fullDbData.users.length > 0) {
                        fullDbData.users.sort((a,b) => a.name.localeCompare(b.name)).forEach(user => {
                            const item = document.createElement('div');
                            item.className = 'checklist-item';
                            item.innerHTML = `
                                <input type="checkbox" id="user-cb-${escapeHtml(user.id)}" value="${escapeHtml(user.id)}">
                                <label for="user-cb-${escapeHtml(user.id)}">${escapeHtml(user.name)}</label>
                            `;
                            dbClientChecklistEl.appendChild(item);
                        });
                    } else {
                        dbClientChecklistEl.innerHTML = '<p class="no-alerts">Nessun atleta nel database.</p>';
                    }
                    renderDatabaseView();
                } catch (error) {
                    dbContentWrapper.innerHTML = `<p class="no-alerts db-error">Impossibile caricare il database: ${escapeHtml(error.message)}</p>`;
                }
            }

            dbSortEl.addEventListener('change', renderDatabaseView);
            dbClientChecklistEl.addEventListener('change', renderDatabaseView);

            dbClientSearchEl.addEventListener('input', () => {
                const searchTerm = dbClientSearchEl.value.toLowerCase();
                const items = dbClientChecklistEl.querySelectorAll('.checklist-item');
                items.forEach(item => {
                    const label = item.querySelector('label').textContent.toLowerCase();
                    item.style.display = label.includes(searchTerm) ? 'flex' : 'none';
                });
            });

            dbClearFilterBtn.addEventListener('click', () => {
                dbClientSearchEl.value = '';
                dbClientChecklistEl.querySelectorAll('input:checked').forEach(cb => cb.checked = false);
                dbClientSearchEl.dispatchEvent(new Event('input'));
                renderDatabaseView();
            });
            
            copyDbBtn.addEventListener('click', () => {
                const contentToCopy = dbContentWrapper.dataset.copyContent;
                if (!contentToCopy) return;
                const originalText = copyDbBtn.textContent;
                const showCopyFeedback = (message, kind) => {
                    copyDbBtn.textContent = message;
                    setTimeout(() => { copyDbBtn.textContent = originalText; }, 2000);
                    // Il testo del bottone non e' una live region: chi usa uno
                    // screen reader deve sentire l'esito della copia.
                    if (typeof window.showTabelloneToast === 'function') {
                        window.showTabelloneToast(message, kind || 'success');
                    }
                };
                // In LAN o fuori da un secure context navigator.clipboard manca,
                // e il permesso puo' essere negato: il click non deve lanciare.
                if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
                    showCopyFeedback('Copia non disponibile', 'error');
                    return;
                }
                navigator.clipboard.writeText(contentToCopy).then(() => {
                    showCopyFeedback('Copiato!');
                }).catch(() => {
                    showCopyFeedback('Copia non riuscita', 'error');
                });
            });

            printDbBtn.addEventListener('click', () => {
                const contentToPrint = dbContentWrapper.innerHTML;
                const printFrame = document.createElement('iframe');
                printFrame.style.position = 'absolute'; printFrame.style.width = '0'; printFrame.style.height = '0'; printFrame.style.border = '0';
                document.body.appendChild(printFrame);
                const frameDoc = printFrame.contentWindow.document;
                frameDoc.open();
                frameDoc.write(`<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"><title>Stampa database</title><link rel="stylesheet" href="css/app.css"><link rel="stylesheet" href="print.css"></head><body><h1>Vista database atleti</h1>${contentToPrint}</body></html>`);
                frameDoc.close();
                setTimeout(() => {
                    printFrame.contentWindow.focus();
                    printFrame.contentWindow.print();
                    document.body.removeChild(printFrame);
                }, 300);
            });

            initializeDatabaseViewer();

            document.getElementById('logout-btn').addEventListener('click', () => {
                if (window.logoutUser) window.logoutUser();
            });

            // Il server parla inglese: la UI traduce i casi noti e lascia
            // intatto il resto, senza inventare una causa.
            const translateAccountError = (message) => {
                const text = String(message || 'Registrazione non riuscita.');
                if (/username already exists/i.test(text)) return "Nome utente gia' esistente.";
                if (/unauthorized/i.test(text)) return 'Sessione scaduta: accedi di nuovo.';
                if (/username and password required/i.test(text)) return 'Inserisci nome utente e password.';
                if (/invalid dek/i.test(text)) return 'Sessione non valida: accedi di nuovo.';
                return text;
            };

            let creatingAccount = false;
            const createAccountBtn = document.getElementById('submit-new-user');
            createAccountBtn.addEventListener('click', async () => {
                // Un doppio click non deve inviare due POST: la guardia e'
                // sincrona e il bottone resta spento durante la richiesta.
                if (creatingAccount) return;
                const username = document.getElementById('new-username').value;
                const password = document.getElementById('new-password').value;
                const feedback = document.getElementById('new-user-feedback');
                creatingAccount = true;
                createAccountBtn.disabled = true;
                feedback.className = 'feedback visible';
                feedback.textContent = 'Creazione account...';

                try {
                    // /api/auth* is excluded from the fetch override: with users
                    // already present the server requires the coach session here.
                    const sessionToken = sessionStorage.getItem('authToken') ||
                        localStorage.getItem('authToken');
                    const res = await fetch('/api/auth/register', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            ...(sessionToken ? { 'Authorization': `Bearer ${sessionToken}` } : {})
                        },
                        body: JSON.stringify({ username, password })
                    });
                    const data = await res.json().catch(() => ({}));
                    if (!res.ok) throw new Error(data.error || `Registrazione non riuscita (HTTP ${res.status}).`);

                    feedback.className = 'feedback visible success';
                    feedback.textContent = 'Account creato. Ora puoi accedere con queste credenziali.';
                } catch (e) {
                    feedback.className = 'feedback visible error';
                    feedback.textContent = translateAccountError(e.message);
                } finally {
                    creatingAccount = false;
                    createAccountBtn.disabled = false;
                }
            });

            const aiForm = document.getElementById('settings-ai-form');
            const aiProvider = document.getElementById('ai-provider');
            const aiBaseUrl = document.getElementById('ai-base-url');
            const aiModel = document.getElementById('ai-model');
            const aiApiKey = document.getElementById('ai-api-key');
            const feedback = document.getElementById('settings-feedback');
            const testAiBtn = document.getElementById('test-ai-btn');

            const aiPresets = {
                google: { url: 'https://generativelanguage.googleapis.com/v1beta/openai', model: 'gemini-1.5-flash' },
                lmstudio: { url: 'http://localhost:1234/v1', model: 'qwen3.5-2b' },
                openai: { url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
                anthropic: { url: 'https://api.anthropic.com/v1', model: 'claude-3-5-sonnet-20241022' },
                deepseek: { url: 'https://api.deepseek.com', model: 'deepseek-chat' },
                qwen: { url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-plus' },
                ollama: { url: 'http://localhost:11434/v1', model: 'qwen2.5-coder:1.5b' },
                custom: { url: '', model: '' }
            };

            async function loadAiConfig() {
                try {
                    const token = localStorage.getItem('token');
                    const res = await fetch('/api/settings/ai-config', {
                        headers: { 'Authorization': `Bearer ${token}` }
                    });
                    const config = await res.json();
                    aiProvider.value = config.aiProvider || 'openai';
                    aiBaseUrl.value = config.aiBaseUrl || '';
                    aiModel.value = config.aiModel || '';
                    // The API never returns the stored key: only a placeholder
                    // tells the user a key exists. An empty save keeps it.
                    aiApiKey.value = '';
                    aiApiKey.placeholder = config.hasApiKey
                        ? 'Chiave salvata: lascia vuoto per non cambiarla'
                        : 'Inserisci la chiave...';
                } catch (e) {
                    console.error('Error loading AI config:', e);
                }
            }

            aiProvider.addEventListener('change', () => {
                const preset = aiPresets[aiProvider.value];
                if (preset) {
                    if (preset.url) aiBaseUrl.value = preset.url;
                    if (preset.model) aiModel.value = preset.model;
                }
            });

            aiForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                feedback.className = 'feedback visible';
                feedback.textContent = 'Salvataggio...';
                try {
                    const token = localStorage.getItem('token');
                    const res = await fetch('/api/settings/ai-config', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Authorization': `Bearer ${token}`
                        },
                        body: JSON.stringify({
                            aiProvider: aiProvider.value,
                            aiBaseUrl: aiBaseUrl.value,
                            aiModel: aiModel.value,
                            apiKey: aiApiKey.value
                        })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.error || `Salvataggio non riuscito (HTTP ${res.status}).`);
                    feedback.className = 'feedback visible success';
                    feedback.textContent = 'Configurazione salvata.';
                    // Changing provider/base URL discards a key that belonged to
                    // the old service: ask for the new one explicitly.
                    aiApiKey.value = '';
                    aiApiKey.placeholder = data.hasApiKey
                        ? 'Chiave salvata: lascia vuoto per non cambiarla'
                        : 'Inserisci la chiave per il nuovo provider...';
                } catch (e) {
                    feedback.className = 'feedback visible error';
                    feedback.textContent = e.message;
                }
            });

            testAiBtn.addEventListener('click', async () => {
                feedback.className = 'feedback visible';
                feedback.textContent = 'Verifica in corso...';
                try {
                    const res = await fetch('/api/settings/test-ai', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            aiProvider: aiProvider.value,
                            aiBaseUrl: aiBaseUrl.value,
                            aiModel: aiModel.value,
                            apiKey: aiApiKey.value
                        })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.error || 'Errore durante la verifica.');
                    
                    feedback.className = 'feedback visible success';
                    feedback.textContent = data.message;
                } catch (e) {
                    feedback.className = 'feedback visible error';
                    feedback.textContent = 'Verifica non riuscita: ' + e.message;
                }
            });

            loadAiConfig();

            // Schermo intero e tema li gestisce solo js/rail.js: un secondo
            // listener qui raddoppiava il toggle.
        });
