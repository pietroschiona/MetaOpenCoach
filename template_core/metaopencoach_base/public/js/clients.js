const T = (name, fallback) => (getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback);
// Iniziali ASCII per l'avatar: il nome puo' mancare (nessun accesso diretto),
// e le lettere accentate vengono ridotte alla forma ASCII.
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
const avatarLabel = (user) => {
    const stored = user && typeof user.emoji === 'string' ? user.emoji : '';
    const storedAscii = asciiWords(stored).join('');
    return storedAscii ? storedAscii.slice(0, 2).toUpperCase() : initialsFor(user && user.name);
};
document.addEventListener('DOMContentLoaded', () => {
            if (typeof Chart !== 'undefined') Chart.defaults.font.family = T('--font-ui', 'sans-serif');
            let clientCharts = {};
            let allClients = [];
            let currentUser = null;
            let currentView = 'grid'; // Default view
// --- PRIMARY_GOAL_KEY_START ---

const PRIMARY_GOAL_KEY = 'weight';
// --- PRIMARY_GOAL_KEY_END ---

// --- PROFILE_QUESTIONS_START ---
const profileQuestions = [

                {
                    key: "1_primary_goal",
                    section: "Goals",
                    title: "Primary Goal",
                    question: "What is the client's main numeric goal? (e.g., number of pull-ups, distance in meters, time per rep)",
                    type: "number"
                },
                {
                    key: "2_specific_goal",
                    section: "Goals",
                    title: "Specific Goal",
                    question: "What is the specific goal to achieve? (e.g., 'Do 10 pull-ups', 'Reach 3 meters with dip')",
                    type: "text"
                },
                {
                    key: "3_experience",
                    section: "Biometric Data",
                    title: "Sport Experience",
                    question: "How many years of practice does the client have?",
                    type: "number"
                },
                {
                    key: "4_health_status",
                    section: "Health",
                    title: "Physical Limitations",
                    question: "Describe any injuries or relevant limitations.",
                    type: "textarea"
                },
                {
                    key: "5_availability_time",
                    section: "Biometric Data",
                    title: "Time Availability",
                    question: "When are they available for training?",
                    type: "select",
                    options: [
                        "Monday-Saturday"
                    ]
                },
                {
                    key: "6_diet_preferences",
                    section: "Nutrition",
                    title: "Food Preferences",
                    question: "What do they prefer for food?",
                    type: "textarea"
                },
                {
                    key: "7_training_preference",
                    section: "Training",
                    title: "Training Style",
                    question: "What is their preferred style?",
                    type: "select",
                    options: [
                        "Focus on volume (number)",
                        "Focus on quality (form)",
                        "Mix"
                    ]
                },
                {
                    key: "8_equipment_logistics",
                    section: "Logistics",
                    title: "Equipment and Logistics",
                    question: "What equipment do they have available?",
                    type: "textarea"
                }
            ];
            // --- PROFILE_QUESTIONS_END ---

            const clientListEl = document.getElementById('client-list'),
                formEl = document.getElementById('client-form'),
                formTitleEl = document.getElementById('form-title'),
                hiddenIdEl = document.getElementById('client-id-hidden'),
                nameInputEl = document.getElementById('client-name'),
                profileFieldsContainer = document.getElementById('profile-fields-container'),
                deleteBtnEl = document.getElementById('delete-btn'),
                addNewBtnEl = document.getElementById('add-new-client-btn'),
                profileFeedbackEl = document.getElementById('profile-feedback'),
                clientSearchEl = document.getElementById('client-search'),
                clientSortEl = document.getElementById('client-sort'),
                clientEmojiEl = document.getElementById('client-emoji'),
                progressSection = document.getElementById('progress-section'),
                updateProgressBtn = document.getElementById('update-progress-btn'),
                progressFeedbackEl = document.getElementById('progress-feedback'),
                clientAnalyticsSection = document.getElementById('client-analytics-section');

            // Stato del form: un click a vuoto non deve registrare un check-in
            // definitivo con 0%, e un doppio submit non deve creare duplicati.
            let progressTouched = false;
            let zeroCheckinConfirmed = false;
            let savingProfile = false;
            let pendingNewId = '';

            // View Filter Buttons
            const btnViewGrid = document.getElementById('btn-view-grid'),
                  btnViewNames = document.getElementById('btn-view-names'),
                  btnViewRecent = document.getElementById('btn-view-recent');

            function setViewMode(mode) {
                currentView = mode;
                [btnViewGrid, btnViewNames, btnViewRecent].forEach(btn => btn && btn.classList.remove('active'));
                if (mode === 'grid' && btnViewGrid) btnViewGrid.classList.add('active');
                else if (mode === 'names' && btnViewNames) btnViewNames.classList.add('active');
                else if (mode === 'recent' && btnViewRecent) btnViewRecent.classList.add('active');

                // Add view mode class to container for CSS rules
                const listContainer = document.querySelector('.client-list-container');
                if (listContainer) listContainer.className = `client-list-container view-${mode}`;
                renderClientList();
            }

            if (btnViewGrid) btnViewGrid.onclick = () => setViewMode('grid');
            if (btnViewNames) btnViewNames.onclick = () => setViewMode('names');
            if (btnViewRecent) btnViewRecent.onclick = () => setViewMode('recent');

            // Helper to find dynamic keys based on AI metadata
            function findKeyByMetadata(metadataFlag) {
                if (!Array.isArray(profileQuestions)) return null;
                const question = profileQuestions.find(q => q[metadataFlag] === true);
                return question ? question.key : null;
            }

            // --- NEW FEEDBACK FUNCTION (WITH TOAST) ---
            function showFeedback(message, type, element) {
                showToast(message, type);
                if (element) {
                    element.textContent = message;
                    element.className = `feedback visible ${type}`;
                    setTimeout(() => {
                        element.className = 'feedback';
                    }, 4000);
                }
            }

            function showToast(message, type = 'info') {
                let container = document.getElementById('toast-container');
                if (!container) {
                    container = document.createElement('div');
                    container.id = 'toast-container';
                    container.className = 'toast-container';
                    document.body.appendChild(container);
                }
                const toast = document.createElement('div');
                toast.className = `toast toast-${type}`;
                toast.textContent = message;
                container.appendChild(toast);
                requestAnimationFrame(() => toast.classList.add('show'));
                setTimeout(() => {
                    toast.classList.remove('show');
                    setTimeout(() => toast.remove(), 400);
                }, 3000);
            }

            // Settimane ISO calcolate in UTC: il server salva date di calendario
            // "YYYY-MM-DD" e identificatori "YYYY-Www". L'anno e' quello ISO
            // (il 31/12/2026 e l'1/1/2027 sono entrambi 2026-W53), non quello
            // di calendario: altrimenti il confine d'anno duplica la settimana.
            const isoWeekId = (date) => {
                const day = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
                const weekday = (day.getUTCDay() + 6) % 7;
                day.setUTCDate(day.getUTCDate() - weekday + 3);
                const isoYear = day.getUTCFullYear();
                const jan4 = new Date(Date.UTC(isoYear, 0, 4));
                const jan4Weekday = (jan4.getUTCDay() + 6) % 7;
                const week1Thursday = new Date(Date.UTC(isoYear, 0, 4 - jan4Weekday + 3));
                const week = 1 + Math.round((day.getTime() - week1Thursday.getTime()) / 604800000);
                return { year: isoYear, week: week };
            };
            const isoWeekKey = (date) => {
                const info = isoWeekId(date);
                return `${info.year}-W${String(info.week).padStart(2, '0')}`;
            };
            const isoWeekMonday = (date) => {
                const day = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
                const weekday = (day.getUTCDay() + 6) % 7;
                day.setUTCDate(day.getUTCDate() - weekday);
                return day;
            };
            const parseEntryDate = (value) => {
                const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ''));
                if (match) return new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
                const parsed = new Date(value);
                return isNaN(parsed.getTime()) ? null : parsed;
            };
            const isoWeekKeyForLocalDate = (date) => isoWeekKey(
                new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()))
            );
            // La data della voce vince sul campo week: le voci salvate dal
            // vecchio server hanno un anno di calendario sbagliato. Senza data
            // resta il week legacy, cosi' le voci vecchie sono ancora lette.
            const entryWeekKey = (entry) => {
                const entryDate = parseEntryDate(entry && entry.date);
                if (entryDate) return isoWeekKey(entryDate);
                return entry && entry.week ? entry.week : null;
            };
            const entryMatchesWeek = (entry, weekId) => Boolean(weekId) && entryWeekKey(entry) === weekId;

            function hasWeeklyCheckin(user) {
                if (!user || !user.progressData || !user.progressData.adherenceHistory) {
                    return false;
                }
                const currentWeekIdentifier = isoWeekKeyForLocalDate(new Date());
                return user.progressData.adherenceHistory.some(
                    entry => entryMatchesWeek(entry, currentWeekIdentifier)
                );
            }

            function generateFormFields() {
                let html = '<div class="profile-fields-grid">';
                let currentSection = '';
                profileQuestions.forEach(q => {
                    if (q.section && q.section !== currentSection) {
                        currentSection = q.section;
                        html += `<h3 class="section-title">${currentSection}</h3>`;
                    }
                    html += `<div class="profile-form-group"><label for="${q.key}"><span class="question-title">${q.title}</span><span class="question-text">${q.question}</span></label>`;
                    if (q.type === 'textarea') {
                        html += `<textarea id="${q.key}" class="form-control"></textarea>`;
                    } else if (q.type === 'select') {
                        html += `<select id="${q.key}" class="form-control">`;
                        q.options.forEach(opt => {
                            html += `<option value="${opt}">${opt}</option>`;
                        });
                        html += `</select>`;
                    } else {
                        // Anche i campi dichiarati numerici ammettono testo
                        // ("10 trazioni", "6 anni"): un type=number azzererebbe
                        // il valore salvato e il PUT perderebbe il profilo.
                        html += `<input type="text" id="${q.key}" class="form-control">`;
                    }
                    html += `</div>`;
                });
                html += `</div>`;
                profileFieldsContainer.insertAdjacentHTML('afterbegin', html);
            }

            function updateClientDashboard(user) {
                currentUser = user;
                clientAnalyticsSection.style.display = 'block';

                if (typeof Chart === 'undefined') {
                    console.warn("Chart.js not loaded: charts will not be shown.");
                    return;
                }

                Object.values(clientCharts).forEach(chart => {
                    if (chart) chart.destroy();
                });
                clientCharts = {};
                // Reset canvas to avoid "Canvas already in use" from Chart.js
                ['clientCompositeChart', 'clientRadarChart',
                    'clientBehavioralChart', 'clientBodyCompositionChart'].forEach(id => {
                        const canvas = document.getElementById(id);
                        if (canvas) { canvas.width = canvas.width; }
                    });

                // --- PHASE 1: DATA PREPARATION ---
                // Finestra mobile di 53 settimane ISO: parte dalla settimana
                // corrente e cammina all'indietro, quindi dicembre resta visibile
                // anche con la data corrente a gennaio dell'anno dopo.
                const weeklyData = [];
                const adherenceMap = new Map();
                (user.progressData?.adherenceHistory || []).forEach(entry => {
                    const weekId = entryWeekKey(entry);
                    if (weekId) adherenceMap.set(weekId, entry);
                });
                const weightMap = new Map();
                (user.progressData?.weightHistory || []).forEach(w => {
                    const weightDate = parseEntryDate(w.date);
                    if (!weightDate) return;
                    const weekId = isoWeekKey(weightDate);
                    if (!weightMap.has(weekId)) weightMap.set(weekId, w);
                });
                const now = new Date();
                const todayUtc = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
                const monday = isoWeekMonday(todayUtc);
                const WINDOW_WEEKS = 53;
                for (let offset = WINDOW_WEEKS - 1; offset >= 0; offset -= 1) {
                    const weekStart = new Date(monday.getTime());
                    weekStart.setUTCDate(monday.getUTCDate() - offset * 7);
                    const info = isoWeekId(weekStart);
                    const weekId = `${info.year}-W${String(info.week).padStart(2, '0')}`;
                    weeklyData.push({
                        weekId: weekId,
                        isoYear: info.year,
                        weekNumber: info.week,
                        adherence: adherenceMap.get(weekId),
                        weight: weightMap.get(weekId)
                    });
                }
                // Nella finestra di 53 settimane lo stesso "Wxx" puo' ripetersi:
                // con l'anno l'etichetta resta univoca anche a cavallo d'anno.
                const windowCrossesYear = weeklyData.length > 0
                    && weeklyData[0].isoYear !== weeklyData[weeklyData.length - 1].isoYear;
                weeklyData.forEach((week) => {
                    week.weekLabel = windowCrossesYear
                        ? `W${week.weekNumber} ${week.isoYear}`
                        : `W${week.weekNumber}`;
                });

                // Create a filtered dataset WITHOUT gaps for continuous line charts and calculations
                // Separate datasets: each chart uses the minimum necessary
                const dataWithWeight = weeklyData.filter(d => d.weight);
                const dataWithAdherence = weeklyData.filter(d => d.adherence);
                const dataForCharts = weeklyData.filter(d => d.adherence && d.weight);
                // Backwards-compatible alias for existing text metrics code
                const hasAnyData = dataWithWeight.length > 0 || dataWithAdherence.length > 0;

                // Hide the section ONLY if there's really no data at all
                if (!hasAnyData) {
                    clientAnalyticsSection.style.display = 'none';
                    return;
                }

                // --- PHASE 2: METRICS & INSIGHTS CALCULATION ---
                document.getElementById('metric-weight-loss').textContent = 'N/D';
                document.getElementById('metric-bodyfat-loss').textContent = 'N/D';
                document.getElementById('metric-adherence').textContent = 'N/D';
                document.getElementById('metric-sleep').textContent = 'N/D';
                document.getElementById('metric-stress').textContent = 'N/D';
                document.getElementById('metric-goal-progress').textContent = 'N/D';
                document.getElementById('insights-strengths').innerHTML = `<li>Dati insufficienti.</li>`;
                document.getElementById('insights-warnings').innerHTML = `<li>Aggiungi i check-in settimanali.</li>`;
                document.getElementById('insights-next-steps').innerHTML = `<li>Inizia inserendo i dati.</li>`;

                let weightProgress = 0;
                // L'obiettivo di peso esiste solo se il profilo ha una domanda
                // marcata isWeightGoal (o la chiave legacy 3_obiettivo_peso).
                const goalKey = findKeyByMetadata('isWeightGoal') ||
                    (profileQuestions.some(q => q.key === '3_obiettivo_peso') ? '3_obiettivo_peso' : null);
                let goalTarget = goalKey && user.profile
                    ? parseFloat(String(user.profile[goalKey] ?? '').replace(',', '.'))
                    : NaN;
                // Senza una domanda marcata come obiettivo di peso vale il
                // target salvato dal server in benchmarkProfile: e' un dato
                // reale, non un valore inventato dalla UI.
                if (!Number.isFinite(goalTarget) && user.benchmarkProfile) {
                    const benchmarkTarget = parseFloat(String(user.benchmarkProfile.targetWeight ?? '').replace(',', '.'));
                    if (Number.isFinite(benchmarkTarget) && benchmarkTarget > 0) goalTarget = benchmarkTarget;
                }
                const hasWeightGoal = Number.isFinite(goalTarget);
                if (hasAnyData) {
                    const firstWeight = dataWithWeight.length > 0 ? dataWithWeight[0].weight.weight : 0;
                    const lastWeight = dataWithWeight.length > 0 ? dataWithWeight[dataWithWeight.length - 1].weight : { weight: 0, bodyFat: null };
                    const firstBodyFat = dataWithWeight.length > 0 ? dataWithWeight[0].weight.bodyFat : null;
                    const lastBodyFat = lastWeight.bodyFat;

                    document.getElementById('metric-weight-loss').textContent = `${(firstWeight - lastWeight.weight).toFixed(1)} kg`;
                    if (firstBodyFat && lastBodyFat) {
                        document.getElementById('metric-bodyfat-loss').textContent = `${(firstBodyFat - lastBodyFat).toFixed(1)} %`;
                    }

                    const lastCheckin = dataWithAdherence.length > 0 ? dataWithAdherence[dataWithAdherence.length - 1].adherence : null;
                    const adherenceAvg = dataWithAdherence.length > 0 ? dataWithAdherence.reduce((sum, d) => sum + ((d.adherence.workouts_completed || 0) / (d.adherence.workouts_planned || 1)), 0) / dataWithAdherence.length : 0;
                    const sleepAvg = dataWithAdherence.length > 0 ? dataWithAdherence.reduce((sum, d) => sum + (d.adherence.sleepHours || 0), 0) / dataWithAdherence.length : 0;
                    const stressAvg = dataWithAdherence.length > 0 ? dataWithAdherence.reduce((sum, d) => sum + (d.adherence.stressLevel || 0), 0) / dataWithAdherence.length : 0;

                    document.getElementById('metric-adherence').textContent = `${(adherenceAvg * 100).toFixed(0)}%`;
                    document.getElementById('metric-sleep').textContent = `${sleepAvg.toFixed(1)} h`;
                    document.getElementById('metric-stress').textContent = `${stressAvg.toFixed(1)}/10`;

                    // Goal progress logic direction-aware; N/D senza obiettivo.
                    if (hasWeightGoal) {
                        const targetWeight = goalTarget;
                        const tolerance = firstWeight * 0.02; // 2% maintenance threshold
                        if (Math.abs(targetWeight - firstWeight) < tolerance) {
                            // MAINTAIN: progress = how close to target
                            const deviation = Math.abs(lastWeight.weight - targetWeight);
                            weightProgress = Math.max(0, 100 - (deviation / (tolerance || 1)) * 100);
                        } else if (targetWeight > firstWeight) {
                            // INCREASE: progress grows approaching target
                            weightProgress = ((lastWeight.weight - firstWeight) / (targetWeight - firstWeight)) * 100;
                        } else {
                            // DECREASE: progress grows approaching target
                            weightProgress = ((firstWeight - lastWeight.weight) / (firstWeight - targetWeight)) * 100;
                        }
                        weightProgress = Math.max(0, Math.min(100, weightProgress));
                        document.getElementById('metric-goal-progress').textContent = `${weightProgress.toFixed(0)} %`;
                    } else {
                        document.getElementById('metric-goal-progress').textContent = 'N/D';
                    }

                    document.getElementById('insights-strengths').innerHTML = `<li>Aderenza media: <strong>${(adherenceAvg * 100).toFixed(0)}%</strong></li><li>Progresso costante verso l obiettivo</li>`;
                    document.getElementById('insights-warnings').innerHTML = `<li>Stress medio: <strong>${stressAvg.toFixed(1)}/10</strong></li><li>Sonno medio: <strong>${sleepAvg.toFixed(1)}h</strong>. Si puo' migliorare.</li>`;
                    document.getElementById('insights-next-steps').innerHTML = `<li>Mantieni l aderenza sopra l 85%</li><li>Punta a piu' di 7.5h di sonno</li>`;
                } // end if (hasAnyData)

                // --- ALTERNATIVA TESTUALE DEI GRAFICI ---
                // Ogni canvas riassume i dati correnti per screen reader e la
                // tabella sotto i grafici contiene gli ultimi valori reali.
                const avgAdherencePct = dataWithAdherence.length
                    ? Math.round(dataWithAdherence.reduce((sum, d) => sum + ((d.adherence.workouts_completed || 0) / (d.adherence.workouts_planned || 1)), 0) / dataWithAdherence.length * 100)
                    : 0;
                const avgSleep = dataWithAdherence.length
                    ? dataWithAdherence.reduce((sum, d) => sum + (d.adherence.sleepHours || 0), 0) / dataWithAdherence.length
                    : 0;
                const avgStress = dataWithAdherence.length
                    ? dataWithAdherence.reduce((sum, d) => sum + (d.adherence.stressLevel || 0), 0) / dataWithAdherence.length
                    : 0;
                const lastWeightEntry = dataWithWeight.length ? dataWithWeight[dataWithWeight.length - 1].weight : null;
                const firstWeightEntry = dataWithWeight.length ? dataWithWeight[0].weight : null;
                const setChartLabel = (id, label) => {
                    const canvas = document.getElementById(id);
                    if (canvas) canvas.setAttribute('aria-label', label);
                };
                const weightPhrase = lastWeightEntry
                    ? `${firstWeightEntry.weight} a ${lastWeightEntry.weight} kg`
                    : 'nessun peso registrato';
                setChartLabel('clientCompositeChart', `Grafico andamento: ${dataForCharts.length} settimane complete, aderenza media ${avgAdherencePct}%, peso ${weightPhrase}.`);
                setChartLabel('clientRadarChart', `Grafico profilo: aderenza ${avgAdherencePct}%, sonno ${avgSleep.toFixed(1)} ore, stress ${avgStress.toFixed(1)} su 10.`);
                setChartLabel('clientBehavioralChart', `Grafico comportamentale: aderenza media ${avgAdherencePct}%, sonno medio ${avgSleep.toFixed(1)} ore, stress medio ${avgStress.toFixed(1)} su 10.`);
                setChartLabel('clientBodyCompositionChart', lastWeightEntry
                    ? `Grafico composizione corporea: peso ${lastWeightEntry.weight} kg, grasso ${lastWeightEntry.bodyFat != null ? lastWeightEntry.bodyFat + '%' : 'non disponibile'}.`
                    : 'Grafico composizione corporea: nessun dato disponibile.');

                const chartTableBody = document.querySelector('#chart-table tbody');
                if (chartTableBody) {
                    chartTableBody.textContent = '';
                    const rows = weeklyData.filter((week) => week.weight || week.adherence).slice(-8);
                    rows.forEach((week) => {
                        const row = document.createElement('tr');
                        const cell = (value, label) => {
                            const td = document.createElement('td');
                            td.setAttribute('data-label', label);
                            td.textContent = value;
                            return td;
                        };
                        const adherenceValue = week.adherence && week.adherence.workouts_planned
                            ? Math.round((week.adherence.workouts_completed || 0) / week.adherence.workouts_planned * 100) + '%'
                            : '--';
                        row.append(
                            cell(week.weekLabel, 'Settimana'),
                            cell(week.weight ? week.weight.weight + ' kg' : '--', 'Peso'),
                            cell(week.weight && week.weight.bodyFat != null ? week.weight.bodyFat + '%' : '--', 'Grasso'),
                            cell(adherenceValue, 'Aderenza')
                        );
                        chartTableBody.appendChild(row);
                    });
                }

                // --- PHASE 3: CHART CREATION (Only if Chart is defined) ---
                if (typeof Chart === 'undefined') return;

                // Rebuild canvases if they were destroyed previously
                if (!document.getElementById('clientCompositeChart')) {
                    const mainGrid = document.querySelector('.client-main-charts-grid');
                    const secGrid = document.querySelector('.client-secondary-charts-grid');
                    if (mainGrid) mainGrid.innerHTML = '<div class="chart-container"><h3>Analisi multi-parametrica</h3><canvas id="clientCompositeChart" role="img" aria-label="Grafico andamento"></canvas></div><div class="chart-container"><h3>Profilo attuale (radar)</h3><canvas id="clientRadarChart" role="img" aria-label="Grafico profilo"></canvas></div>';
                    if (secGrid) secGrid.innerHTML = '<div class="chart-container"><h3>Correlazioni comportamentali</h3><canvas id="clientBehavioralChart" role="img" aria-label="Grafico comportamentale"></canvas></div><div class="chart-container"><h3>Composizione corporea</h3><canvas id="clientBodyCompositionChart" role="img" aria-label="Grafico composizione corporea"></canvas></div>';
                }

                // Guard: if no data, show placeholder instead of empty chart
                const weightData = (currentUser.progressData && currentUser.progressData.weightHistory)
                    ? currentUser.progressData.weightHistory : [];
                const adherenceData = (currentUser.progressData && currentUser.progressData.adherenceHistory)
                    ? currentUser.progressData.adherenceHistory : [];

                if (weightData.length === 0 && adherenceData.length === 0) {
                    const grids = document.querySelectorAll('.client-main-charts-grid, .client-secondary-charts-grid');
                    grids.forEach(g => g.innerHTML = `
                    <div class="charts-empty">
                        <p>Ancora nessun dato.</p>
                        <p>Aggiungi il primo <strong>check-in settimanale</strong> per vedere i grafici.</p>
                    </div>`);
                    return; // Don't initialize Chart.js with empty arrays
                }

                const chartColors = { line1: T('--ink-2', 'gray'), line2: T('--line-strong', 'gray'), line3: T('--signal-ink', 'gray'), bg1: T('--raised', 'rgba(0, 0, 0, 0.06)'), fatLine: T('--signal-ink', 'gray'), scatter: T('--success', 'gray') };
                const commonOptions = (tooltipCallback) => ({
                    responsive: true, maintainAspectRatio: false,
                    scales: { x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } } },
                    plugins: {
                        legend: { labels: { color: T('--ink-3', 'gray') } },
                        tooltip: {
                            enabled: true, mode: 'index', intersect: false,
                            callbacks: { label: tooltipCallback }
                        }
                    },
                    interaction: { mode: 'nearest', axis: 'x', intersect: false }
                });

                // CHART 1: Key Performance Trend (Normalized)
                if (dataForCharts.length === 0) {
                    const perfCanvas = document.getElementById('clientCompositeChart');
                    if (perfCanvas) {
                        const ctx2d = perfCanvas.getContext('2d');
                        ctx2d.clearRect(0, 0, perfCanvas.width, perfCanvas.height);
                        ctx2d.font = '14px ' + T('--font-ui', 'sans-serif');
                        ctx2d.fillStyle = T('--ink-3', 'gray');
                        ctx2d.textAlign = 'center';
                        ctx2d.fillText('Inserisci almeno un check-in completo per vedere il grafico',
                            perfCanvas.width / 2, perfCanvas.height / 2);
                    }
                } else {
                    const perfCtx = document.getElementById('clientCompositeChart').getContext('2d');
                    document.getElementById('clientCompositeChart').previousElementSibling.textContent = 'Andamento principale (normalizzato)';
                    clientCharts.performance = new Chart(perfCtx, {
                        type: 'line',
                        data: {
                            labels: dataForCharts.map(d => d.weekLabel),
                            datasets: [
                                { label: 'Aderenza', data: dataForCharts.map(d => (d.adherence.workouts_completed / d.adherence.workouts_planned) * 100), borderColor: chartColors.line1, backgroundColor: chartColors.bg1, fill: true, tension: 0.4, yAxisID: 'y' },
                                {
                                    label: 'Progresso peso', data: hasWeightGoal ? dataForCharts.map(d => {
                                        const initialW = dataForCharts[0].weight.weight;
                                        const targetW = goalTarget;
                                        const currentW = d.weight.weight;
                                        const goalR = targetW > initialW ? targetW - initialW : initialW - targetW;
                                        const madeP = targetW > initialW ? currentW - initialW : initialW - currentW;
                                        return goalR > 0 ? Math.max(0, Math.min(100, (madeP / goalR) * 100)) : (currentW === targetW ? 100 : 0);
                                    }) : [], borderColor: chartColors.line2, tension: 0.4, yAxisID: 'y'
                                },
                                {
                                    label: 'Benessere', data: dataForCharts.map(d => {
                                        const sleepScore = Math.min(100, (d.adherence.sleepHours / 8) * 100); // 8h = 100%
                                        const stressScore = ((10 - d.adherence.stressLevel) / 9) * 100; // 1=100%, 10=0%
                                        return (sleepScore + stressScore) / 2;
                                    }), borderColor: chartColors.line3, tension: 0.4, yAxisID: 'y'
                                }
                            ]
                        },
                        options: {
                            ...commonOptions((context) => {
                                const label = context.dataset.label || '';
                                const a = dataForCharts[context.dataIndex].adherence;
                                const w = dataForCharts[context.dataIndex].weight;
                                if (label === 'Aderenza') return `Aderenza: ${a.workouts_completed}/${a.workouts_planned} (${context.parsed.y.toFixed(0)}%)`;
                                if (label === 'Progresso peso') return `Progresso obiettivo: ${context.parsed.y.toFixed(0)}% (Peso: ${w.weight} kg)`;
                                if (label === 'Benessere') return `Benessere: ${context.parsed.y.toFixed(0)}% (Sonno: ${a.sleepHours}h, Stress: ${a.stressLevel}/10)`;
                                return '';
                            }), scales: { y: { min: 0, max: 100, title: { display: true, text: 'Punteggio (0-100)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } }, x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } } }
                        }
                    });
                }

                // CHART 2: Body Composition Trend (Dual Axis)
                if (dataWithWeight.length === 0) {
                    const bodyCanvas = document.getElementById('clientBodyCompositionChart');
                    if (bodyCanvas) {
                        const ctx2d = bodyCanvas.getContext('2d');
                        ctx2d.clearRect(0, 0, bodyCanvas.width, bodyCanvas.height);
                        ctx2d.font = '14px ' + T('--font-ui', 'sans-serif');
                        ctx2d.fillStyle = T('--ink-3', 'gray');
                        ctx2d.textAlign = 'center';
                        ctx2d.fillText('Nessun dato sul peso',
                            bodyCanvas.width / 2, bodyCanvas.height / 2);
                    }
                } else {
                    const bodyCtx = document.getElementById('clientBodyCompositionChart').getContext('2d');
                    document.getElementById('clientBodyCompositionChart').previousElementSibling.textContent = 'Andamento composizione corporea';
                    clientCharts.body = new Chart(bodyCtx, {
                        type: 'line',
                        data: {
                            labels: dataWithWeight.map(d => d.weekLabel),
                            datasets: [
                                { label: 'Peso (kg)', data: dataWithWeight.map(d => d.weight.weight), borderColor: chartColors.line1, yAxisID: 'y' },
                                { label: 'Grasso corporeo (%)', data: dataWithWeight.map(d => d.weight.bodyFat), borderColor: chartColors.fatLine, yAxisID: 'y1' }
                            ]
                        },
                        options: {
                            ...commonOptions((context) => `${context.dataset.label}: ${context.parsed.y.toFixed(1)}`), scales: {
                                y: { type: 'linear', position: 'left', title: { display: true, text: 'Peso (kg)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } },
                                y1: { type: 'linear', position: 'right', title: { display: true, text: 'Grasso corporeo (%)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { drawOnChartArea: false } },
                                x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } }
                            }
                        }
                    });
                }

                // CHART 3: Behavioral Trend (with dual Y axis)
                if (dataWithAdherence.length === 0) {
                    const behCanvas = document.getElementById('clientBehavioralChart');
                    if (behCanvas) {
                        const ctx2d = behCanvas.getContext('2d');
                        ctx2d.clearRect(0, 0, behCanvas.width, behCanvas.height);
                        ctx2d.font = '14px ' + T('--font-ui', 'sans-serif');
                        ctx2d.fillStyle = T('--ink-3', 'gray');
                        ctx2d.textAlign = 'center';
                        ctx2d.fillText('Nessun check-in disponibile',
                            behCanvas.width / 2, behCanvas.height / 2);
                    }
                } else {
                    const behaviorCtx = document.getElementById('clientBehavioralChart').getContext('2d');
                    document.getElementById('clientBehavioralChart').previousElementSibling.textContent = 'Andamento comportamentale';
                    clientCharts.behavior = new Chart(behaviorCtx, {
                        type: 'line',
                        data: {
                            labels: dataWithAdherence.map(d => d.weekLabel),
                            datasets: [
                                {
                                    label: 'Aderenza (%)',
                                    data: dataWithAdherence.map(d => (d.adherence.workouts_completed / d.adherence.workouts_planned) * 100),
                                    borderColor: chartColors.line1,
                                    yAxisID: 'y', // Left axis
                                    tension: 0.3
                                },
                                {
                                    label: 'Sonno (h)',
                                    data: dataWithAdherence.map(d => d.adherence.sleepHours),
                                    borderColor: chartColors.line2,
                                    yAxisID: 'y1', // Right axis
                                    tension: 0.3
                                },
                                {
                                    label: 'Stress (1-10)',
                                    data: dataWithAdherence.map(d => d.adherence.stressLevel),
                                    borderColor: chartColors.line3,
                                    yAxisID: 'y1', // Right axis
                                    tension: 0.3
                                }
                            ]
                        },
                        options: {
                            ...commonOptions((context) => {
                                const label = context.dataset.label || '';
                                const value = context.parsed.y.toFixed(1);
                                if (label.includes('%')) return `${label}: ${value}%`;
                                if (label.includes('(h)')) return `${label}: ${value}h`;
                                return `${label}: ${value}/10`;
                            }),
                            scales: {
                                y: {
                                    type: 'linear',
                                    position: 'left',
                                    min: 0,
                                    max: 100,
                                    title: { display: true, text: 'Aderenza (%)', color: T('--ink-3', 'gray') },
                                    ticks: { color: T('--ink-3', 'gray') },
                                    grid: { color: T('--line', 'gray') }
                                },
                                y1: {
                                    type: 'linear',
                                    position: 'right',
                                    min: 0,
                                    max: 10,
                                    title: { display: true, text: 'Ore / punteggio', color: T('--ink-3', 'gray') },
                                    ticks: { color: T('--ink-3', 'gray') },
                                    grid: { drawOnChartArea: false } // Don't draw grid for right axis
                                },
                                x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } }
                            }
                        }
                    });
                }

                // CHART 4: Radar Historical Averages
                if (dataForCharts.length === 0) {
                    const radarCanvas = document.getElementById('clientRadarChart');
                    if (radarCanvas) {
                        const ctx2d = radarCanvas.getContext('2d');
                        ctx2d.clearRect(0, 0, radarCanvas.width, radarCanvas.height);
                        ctx2d.font = '14px ' + T('--font-ui', 'sans-serif');
                        ctx2d.fillStyle = T('--ink-3', 'gray');
                        ctx2d.textAlign = 'center';
                        ctx2d.fillText('Dati insufficienti per il radar',
                            radarCanvas.width / 2, radarCanvas.height / 2);
                    }
                } else {
                    const radarCtx = document.getElementById('clientRadarChart').getContext('2d');
                    // A 390 px la card e' larga 173 px: le due etichette lunghe vanno a capo
                    // e la card mobile e' piu' alta (app.css), altrimenti "Sleep Quality" e
                    // "Goal Progress" escono dal canvas.
                    clientCharts.radar = new Chart(radarCtx, {
                        type: 'radar',
                        data: {
                            labels: ['Aderenza', 'Qualita del sonno', 'Anti-stress', 'Progresso obiettivo'],
                            datasets: [{
                                label: 'Media storica',
                                data: [
                                    dataForCharts.length > 0 ? (dataForCharts.reduce((sum, d) => sum + (d.adherence.workouts_completed / d.adherence.workouts_planned), 0) / dataForCharts.length) * 100 : 0,
                                    dataForCharts.length > 0 ? Math.min(100, (dataForCharts.reduce((sum, d) => sum + d.adherence.sleepHours, 0) / dataForCharts.length / 8) * 100) : 0,
                                    dataForCharts.length > 0 ? ((10 - (dataForCharts.reduce((sum, d) => sum + d.adherence.stressLevel, 0) / dataForCharts.length)) / 9) * 100 : 0,
                                    hasWeightGoal ? weightProgress : 0
                                ],
                                backgroundColor: chartColors.bg1,
                                borderColor: chartColors.line1,
                            }]
                        },
                        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: T('--ink-3', 'gray') } } }, scales: { r: { angleLines: { color: T('--line', 'gray') }, grid: { color: T('--line', 'gray') }, pointLabels: { color: T('--ink-3', 'gray'), callback: function (label) { if (this.chart.width >= 260) return label; return { 'Qualita del sonno': ['Qualita', 'sonno'], 'Progresso obiettivo': ['Progresso', 'obiettivo'] }[label] || label; } }, ticks: { display: false, backdropColor: 'transparent' }, suggestedMin: 0, suggestedMax: 100 } } }
                    });
                }
            }

            function renderClientList() {
                if (!clientListEl) return; // scheda atleta: nessun elenco da disegnare
                const searchTerm = clientSearchEl.value.toLowerCase();
                const sortMethod = clientSortEl.value;
                let filteredClients = allClients.filter(client => client.name.toLowerCase().includes(searchTerm));
                
                if (currentView === 'recent') {
                    filteredClients.sort((a, b) => (b.riskFactors?.lastUpdate || b.createdAt || 0) - (a.riskFactors?.lastUpdate || a.createdAt || 0));
                } else {
                    switch (sortMethod) {
                        case 'alpha-asc': filteredClients.sort((a, b) => a.name.localeCompare(b.name)); break;
                        case 'alpha-desc': filteredClients.sort((a, b) => b.name.localeCompare(a.name)); break;
                        case 'date-desc': filteredClients.sort((a, b) => (b.createdAt || 0) - (a.createdAt || 0)); break;
                        case 'date-asc': filteredClients.sort((a, b) => (a.createdAt || 0) - (b.createdAt || 0)); break;
                    }
                }

                clientListEl.innerHTML = '';
                const selectedClientId = hiddenIdEl.value;
                if (filteredClients.length === 0) {
                    clientListEl.innerHTML = `<li class="no-results">Nessun atleta trovato.</li>`;
                } else {
                    // Replace entire forEach block with this one
                    filteredClients.forEach(user => {
                        const li = document.createElement('li');
                        li.dataset.id = user.id;

                        // Emoji (Prominent in Grid View)
                        const emojiDiv = document.createElement('div');
                        emojiDiv.className = 'client-card-emoji';
                        emojiDiv.textContent = avatarLabel(user);
                        li.appendChild(emojiDiv);

                        // Name and Risk Status
                        const nameContainer = document.createElement('div');
                        nameContainer.className = 'client-name-container';

                        const nameSpan = document.createElement('span');
                        nameSpan.textContent = user.name;
                        const riskLevel = user.riskFactors?.riskLevel || 'unknown';
                        nameSpan.className = `client-name-display risk-color-${riskLevel}`;
                        nameContainer.appendChild(nameSpan);

                        // Risk Text
                        const riskText = document.createElement('small');
                        const riskLabel = { high: 'Alto', medium: 'Medio', low: 'Basso' }[riskLevel] || 'N/D';
                        riskText.textContent = `Stato: ${riskLabel}`;
                        riskText.className = `risk-text risk-color-${riskLevel}`;
                        nameContainer.appendChild(riskText);

                        li.appendChild(nameContainer);

                        // Add notification dot only if needed
                        if (!hasWeeklyCheckin(user)) {
                            const indicator = document.createElement('span');
                            indicator.className = 'checkin-indicator';
                            li.appendChild(indicator);
                        }

                        if (user.id === selectedClientId) {
                            li.classList.add('active');
                        }

                        li.onclick = () => selectUser(user.id);
                        clientListEl.appendChild(li);
                    });
                }
            }

            async function fetchAndRenderUsers() {
                try {
                    const response = await fetch('/api/users');
                    if (response.status === 401) return; // auth.js will handle modal

                    const data = await response.json();
                    if (Array.isArray(data)) {
                        allClients = data;
                        renderClientList();
                    }
                } catch (error) {
                    console.error('Error fetching users:', error);
                }
            }

            async function selectUser(id) {
                hiddenIdEl.value = id;
                progressTouched = false;
                zeroCheckinConfirmed = false;
                renderClientList();
                try {
                    const response = await fetch(`/api/users/${id}`);
                    if (!response.ok) throw new Error('Atleta non trovato');
                    const user = await response.json();

                    currentUser = user;

                    formTitleEl.textContent = `Modifica profilo: ${user.name}`;
                    nameInputEl.value = user.name;
                    clientEmojiEl.value = avatarLabel(user);

                    // Titolo e breadcrumb della scheda (prima lo faceva athlete-adapter.js)
                    const athleteTitle = document.getElementById('athlete-title');
                    const breadcrumbName = document.getElementById('breadcrumb-name');
                    if (athleteTitle) athleteTitle.textContent = user.name;
                    if (breadcrumbName) breadcrumbName.textContent = user.name;

                    profileQuestions.forEach(q => {
                        const el = document.getElementById(q.key);
                        if (!el) return;
                        const saved = user.profile ? user.profile[q.key] : '';
                        const value = saved === null || saved === undefined ? '' : String(saved);
                        if (q.type === 'select') {
                            // Un valore fuori dalle option non deve sparire:
                            // senza una option dedicata il browser azzera la
                            // select e il submit scriverebbe "".
                            el.querySelectorAll('option[data-legacy-value]').forEach(option => option.remove());
                            if (value !== '' && !Array.from(el.options).some(option => option.value === value)) {
                                const option = document.createElement('option');
                                option.value = value;
                                option.textContent = value;
                                option.dataset.legacyValue = 'true';
                                el.appendChild(option);
                            }
                        }
                        // Zero e stringa vuota sono valori diversi: solo
                        // null/undefined diventano campo vuoto.
                        el.value = value;
                    });

                    deleteBtnEl.style.display = 'inline-block';
                    progressSection.style.display = 'block';

                    const updateBtn = document.getElementById('update-progress-btn');
                    const progressInputs = document.querySelector('.progress-inputs');

                    if (hasWeeklyCheckin(user)) {
                        updateBtn.disabled = true;
                        updateBtn.textContent = "Check-in di questa settimana gia' salvato";
                        progressInputs.classList.add('disabled-inputs');
                    } else {
                        updateBtn.disabled = false;
                        updateBtn.textContent = 'Salva check-in';
                        progressInputs.classList.remove('disabled-inputs');
                    }

                    updateClientDashboard(user);
                } catch (error) {
                    showFeedback(error.message, 'error', profileFeedbackEl);
                }
            }

            function clearForm() {
                formEl.reset();
                hiddenIdEl.value = '';
                formTitleEl.textContent = 'Nuovo atleta';
                clientEmojiEl.value = 'AT';
                deleteBtnEl.style.display = 'none';
                hideDeleteConfirm();
                progressSection.style.display = 'none';
                clientAnalyticsSection.style.display = 'none';
                nameInputEl.focus();
                renderClientList();
            }

            if (addNewBtnEl) addNewBtnEl.onclick = clearForm;
            if (clientSearchEl) clientSearchEl.addEventListener('input', renderClientList);
            if (clientSortEl) clientSortEl.addEventListener('change', renderClientList);

            const progressInputsEl = document.querySelector('.progress-inputs');
            if (progressInputsEl) {
                progressInputsEl.addEventListener('input', () => {
                    progressTouched = true;
                    zeroCheckinConfirmed = false;
                });
            }

            const readProgressNumber = (value) => {
                const text = String(value ?? '').trim().replace(',', '.');
                if (text === '') return null;
                const number = Number(text);
                return Number.isFinite(number) ? number : NaN;
            };

            updateProgressBtn.addEventListener('click', async () => {
                const id = hiddenIdEl.value;
                if (!id) return;

                const dynamicData = {};
                const numericKeys = ['current-weight', 'body-fat', 'workouts-completed', 'workouts-planned', 'stress-level', 'sleep-hours', 'rpe-level'];
                const inputs = document.querySelectorAll('.progress-inputs input, .progress-inputs select, .progress-inputs textarea');

                inputs.forEach(input => {
                    const key = input.id || input.name;
                    if (!key) return;
                    dynamicData[key] = numericKeys.includes(key) ? readProgressNumber(input.value) : input.value;
                });

                // Validazione bloccante prima di toccare la rete.
                const errors = [];
                const weight = dynamicData['current-weight'];
                if (weight !== null && (Number.isNaN(weight) || weight <= 0 || weight > 500)) errors.push('Il peso deve essere un numero tra 0 e 500 kg.');
                const bodyFat = dynamicData['body-fat'];
                if (bodyFat !== null && (Number.isNaN(bodyFat) || bodyFat < 0 || bodyFat > 100)) errors.push('Il grasso corporeo deve essere tra 0 e 100.');
                const stress = dynamicData['stress-level'];
                if (stress !== null && (Number.isNaN(stress) || !Number.isInteger(stress) || stress < 1 || stress > 10)) errors.push('Lo stress deve essere un intero tra 1 e 10.');
                const sleep = dynamicData['sleep-hours'];
                if (sleep !== null && (Number.isNaN(sleep) || sleep < 0 || sleep > 24)) errors.push('Il sonno deve essere tra 0 e 24 ore.');
                const completed = dynamicData['workouts-completed'];
                if (completed !== null && (Number.isNaN(completed) || !Number.isInteger(completed) || completed < 0 || completed > 7)) errors.push('Gli allenamenti completati devono essere un intero tra 0 e 7.');
                const planned = dynamicData['workouts-planned'];
                if (planned !== null && (Number.isNaN(planned) || !Number.isInteger(planned) || planned < 0 || planned > 7)) errors.push('Gli allenamenti pianificati devono essere un intero tra 0 e 7.');
                const rpe = dynamicData['rpe-level'];
                if (rpe !== null && (Number.isNaN(rpe) || !Number.isInteger(rpe) || rpe < 1 || rpe > 10)) errors.push('L RPE deve essere un intero tra 1 e 10.');
                if (completed !== null && planned !== null && completed > planned) errors.push('Gli allenamenti completati non possono superare quelli pianificati.');
                if (errors.length) {
                    showFeedback(errors.join(' '), 'error', progressFeedbackEl);
                    return;
                }

                // Il check-in e' definitivo (il server risponde 403 ai retry):
                // un click senza dati registrerebbe 0% per tutta la settimana.
                const completedOrDefault = completed === null ? 0 : completed;
                if (completedOrDefault === 0 && !progressTouched) {
                    showFeedback("Compila almeno un campo: il check-in e' definitivo.", 'error', progressFeedbackEl);
                    return;
                }
                if (completedOrDefault === 0 && !zeroCheckinConfirmed) {
                    zeroCheckinConfirmed = true;
                    showFeedback("Hai indicato 0 allenamenti completati. Premi di nuovo Salva check-in per confermare: il check-in e' definitivo.", 'warning', progressFeedbackEl);
                    return;
                }

                const body = {
                    weight: weight ?? null,
                    bodyFat: bodyFat ?? null,
                    adherence: {
                        workouts_completed: completed ?? null,
                        workouts_planned: planned ?? null,
                        stressLevel: stress ?? null,
                        sleepHours: sleep ?? null,
                        rpe: rpe ?? null,
                    }
                };

                // Include dynamically injected fields that are not in default map
                Object.keys(dynamicData).forEach(k => {
                    if (!numericKeys.includes(k)) {
                        body.adherence[k] = dynamicData[k];
                    }
                });

                const originalBtnText = updateProgressBtn.textContent;
                updateProgressBtn.textContent = 'Salvataggio...';
                updateProgressBtn.disabled = true;

                try {
                    const response = await fetch(`/api/users/${id}/progress`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(body)
                    });
                    const result = await response.json();
                    if (!response.ok) {
                        const error = new Error(
                            response.status === 403
                                ? "Check-in di questa settimana gia' salvato."
                                : (result.error || 'Errore nel salvataggio del check-in.')
                        );
                        error.status = response.status;
                        throw error;
                    }

                    // Il messaggio del server e' in inglese: la UI parla italiano.
                    showFeedback('Check-in salvato.', 'success', progressFeedbackEl);
                    await fetchAndRenderUsers();
                    await selectUser(id);
                    // Immediate update (don't wait for WebSocket)
                    await refreshCurrentUserCharts(id);
                    showToast('Check-in salvato. Grafici aggiornati.', 'success');

                    inputs.forEach(input => input.value = '');

                    // Il check-in settimanale e' definitivo: anche se un campo
                    // cambia, il bottone resta spento e non parte una seconda
                    // richiesta che il server rifiuterebbe con 403.
                    progressTouched = false;
                    zeroCheckinConfirmed = false;
                    updateProgressBtn.disabled = true;
                    updateProgressBtn.textContent = "Check-in di questa settimana gia' salvato";
                } catch (error) {
                    showFeedback(error.message, 'error', progressFeedbackEl);
                    if (error.status === 403) {
                        updateProgressBtn.disabled = true;
                        updateProgressBtn.textContent = "Check-in di questa settimana gia' salvato";
                    } else {
                        updateProgressBtn.disabled = false;
                        updateProgressBtn.textContent = originalBtnText;
                    }
                }
            });

            // --- FORM SAVE HANDLER ---
            formEl.addEventListener('submit', async (e) => {
                e.preventDefault();
                // Un doppio submit non deve creare due atleti: la guardia e'
                // sincrona, prima di qualsiasi await.
                if (savingProfile) return;
                const clientName = nameInputEl.value.trim();
                if (!clientName) {
                    showFeedback("Il nome dell'atleta e' obbligatorio.", 'error', profileFeedbackEl);
                    return;
                }
                const id = hiddenIdEl.value;
                const isNewUser = !id;
                // Id stabile per il form: un retry dopo un errore di rete
                // riusa lo stesso identificatore invece di crearne un altro.
                if (isNewUser && !pendingNewId) {
                    pendingNewId = `${clientName.toLowerCase().replace(/\s+/g, '_')}_${Date.now()}`;
                }
                const targetId = isNewUser ? pendingNewId : id;
                // I campi non presenti nelle domande (es. un obiettivo legacy)
                // restano nel profilo: il PUT sostituisce l'intero oggetto.
                const profile = !isNewUser && currentUser && currentUser.id === id && currentUser.profile
                    ? { ...currentUser.profile }
                    : {};
                const savedProfile = !isNewUser && currentUser && currentUser.id === id && currentUser.profile
                    ? currentUser.profile
                    : null;
                profileQuestions.forEach(q => {
                    const el = document.getElementById(q.key);
                    if (el) {
                        const value = el.value.trim();
                        const previous = savedProfile ? savedProfile[q.key] : '';
                        // Una select vuota non deve cancellare un valore che
                        // esiste: il browser la azzera quando il valore non e'
                        // tra le option, non perche' l'utente l'ha svuotata.
                        profile[q.key] = (q.type === 'select' && value === ''
                            && previous !== undefined && previous !== null)
                            ? String(previous)
                            : value;
                    } else {
                        const val = document.getElementById('field-' + q.key);
                        if (val) profile[q.key] = val.value || '';
                    }
                });
                const body = {
                    id: targetId,
                    name: clientName,
                    emoji: clientEmojiEl.value.trim() || initialsFor(clientName),
                    profile
                };
                const url = isNewUser ? '/api/users' : `/api/users/${id}`;
                const method = isNewUser ? 'POST' : 'PUT';
                const submitButtons = Array.from(document.querySelectorAll('button[type="submit"], button[form="client-form"]'));
                savingProfile = true;
                submitButtons.forEach((button) => { button.disabled = true; });

                try {
                    const response = await fetch(url, {
                        method: method,
                        headers: {
                            'Content-Type': 'application/json',
                            'Authorization': 'Bearer ' + localStorage.getItem('token')
                        },
                        body: JSON.stringify(body)
                    });
                    const result = await response.json();
                    if (!response.ok) {
                        throw new Error(result.error || 'Errore durante il salvataggio.');
                    }

                    const successMessage = isNewUser ? 'Atleta creato.' : 'Profilo aggiornato.';
                    showFeedback(successMessage, 'success', profileFeedbackEl);

                    await fetchAndRenderUsers();

                    if (isNewUser) {
                        pendingNewId = '';
                        // Apri subito la scheda del nuovo atleta: il prossimo
                        // passo e' compilare il profilo, non un form vuoto.
                        window.location.href = `scheda-atleta.html?id=${encodeURIComponent(targetId)}`;
                        return;
                    }
                    // Reload specific user data to update form and dashboard,
                    // especially if name was modified.
                    await selectUser(id);
                } catch (error) {
                    showFeedback(`Errore: ${error.message}`, 'error', profileFeedbackEl);
                } finally {
                    savingProfile = false;
                    submitButtons.forEach((button) => { button.disabled = false; });
                }
            });

            const deleteConfirm = document.getElementById('delete-confirm');
            const deleteConfirmText = document.getElementById('delete-confirm-text');
            const deleteConfirmYes = document.getElementById('delete-confirm-yes');
            const deleteConfirmCancel = document.getElementById('delete-confirm-cancel');
            const hideDeleteConfirm = (restoreFocus) => {
                if (deleteConfirm) deleteConfirm.classList.add('hidden');
                if (restoreFocus && deleteBtnEl) deleteBtnEl.focus();
            };
            // Dialogo modale: Escape annulla, Tab resta tra i due bottoni.
            if (deleteConfirm) {
                deleteConfirm.addEventListener('keydown', (event) => {
                    if (deleteConfirm.classList.contains('hidden')) return;
                    if (event.key === 'Escape') {
                        event.preventDefault();
                        hideDeleteConfirm(true);
                        return;
                    }
                    if (event.key !== 'Tab') return;
                    const focusables = [deleteConfirmYes, deleteConfirmCancel].filter(Boolean);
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
            }

            if (deleteBtnEl) {
                deleteBtnEl.onclick = () => {
                    const id = hiddenIdEl.value;
                    if (!id) return;
                    if (deleteConfirmText) {
                        deleteConfirmText.textContent = 'Eliminare ' + nameInputEl.value.trim() + '? L azione e irreversibile.';
                    }
                    if (deleteConfirm) deleteConfirm.classList.remove('hidden');
                    if (deleteConfirmCancel) deleteConfirmCancel.focus();
                };
            }
            if (deleteConfirmCancel) deleteConfirmCancel.addEventListener('click', () => hideDeleteConfirm(true));
            if (deleteConfirmYes) {
                deleteConfirmYes.addEventListener('click', async () => {
                    const id = hiddenIdEl.value;
                    if (!id) return;
                    deleteConfirmYes.disabled = true;
                    try {
                        const response = await fetch(`/api/users/${id}`, { method: 'DELETE' });
                        if (!response.ok) throw new Error('Eliminazione non riuscita.');
                        hideDeleteConfirm();
                        showFeedback('Atleta eliminato.', 'success', profileFeedbackEl);
                        // Torna al roster invece di lasciare un form nuovo vuoto.
                        window.location.href = 'roster.html';
                    } catch (error) {
                        showFeedback('Errore: ' + error.message, 'error', profileFeedbackEl);
                    } finally {
                        deleteConfirmYes.disabled = false;
                    }
                });
            }

            async function refreshCurrentUserCharts(userId) {
                try {
                    const token = localStorage.getItem('token');
                    const res = await fetch(`/api/users/${userId}`, {
                        headers: { 'Authorization': 'Bearer ' + token }
                    });
                    if (!res.ok) return;
                    const updatedUser = await res.json();

                    currentUser = updatedUser;

                    // Destroy existing charts
                    Object.values(clientCharts).forEach(chart => {
                        if (chart) chart.destroy();
                    });

                    // Reinitialize charts
                    updateClientDashboard(updatedUser);
                    console.log('[CHART] Charts updated in real-time for userId:', userId.slice(0, 8));
                } catch (e) {
                    console.warn('[CHART] Real-time refresh failed:', e.message);
                }
            }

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
                const socket = new WebSocket(`ws://${window.location.host}`);
                socket.onopen = () => console.log('WebSocket: Connection established.');
                socket.onmessage = (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        if (data.type === 'heartbeat') {
                            socket.send(JSON.stringify({ type: 'heartbeat_ack' }));
                            return;
                        }
                        if (data.type === 'analytics_update') {
                            fetchAndRenderUsers();
                            // NEW: real-time update after check-in or chat
                            if (typeof currentUser !== 'undefined' && currentUser && currentUser.id) {
                                refreshCurrentUserCharts(currentUser.id);
                            }
                        }
                    } catch (e) { }
                };
                socket.onclose = () => {
                    showConnectionBanner(() => {
                        setupWebSocket();
                        fetchAndRenderUsers();
                    });
                };
                socket.onerror = (error) => console.error('WebSocket Error:', error);
            }

            // --- NEW PAGE INITIALIZATION LOGIC ---
            async function initializePage() {
                // 1. Always load all users to populate the list on the left
                await fetchAndRenderUsers();

                // 2. Check if there's a client ID in the URL (?id= dalla nuova UI, ?clientId= dal legacy)
                const urlParams = new URLSearchParams(window.location.search);
                const clientIdToSelect = urlParams.get('id') || urlParams.get('clientId');

                // 3. Se c'e' un id, apriamo direttamente quella scheda
                if (clientIdToSelect) {
                    await selectUser(clientIdToSelect);
                } else {
                    // 4. Otherwise, execute default behavior (no user selected)
                    clearForm();
                }
            }

            // Final calls at startup
            generateFormFields();
            document.getElementById('profile-fields-container').addEventListener('change', (event) => {
                if (event.target && event.target.id === '3_obiettivo_peso' && currentUser) {
                    updateClientDashboard(currentUser);
                }
            });

            initializePage();
            setupWebSocket();

            // Lo schermo intero lo gestisce js/rail.js, caricato prima di questo
            // file. Il blocco sotto resta come fallback per chi apre la pagina
            // senza rail.js: se rail.js c'e', non viene eseguito e il toggle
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

            // Sidebar toggle logic
            const sidebarToggle = document.getElementById('sidebar-toggle');
            const clientListContainer = document.querySelector('.client-list-container');
            const clientsGrid = document.querySelector('.clients-grid');
            
            if (sidebarToggle && clientListContainer) {
                sidebarToggle.addEventListener('click', () => {
                    clientListContainer.classList.toggle('collapsed');
                    if (clientsGrid) clientsGrid.classList.toggle('sidebar-collapsed');
                    sidebarToggle.textContent = clientListContainer.classList.contains('collapsed') ? 'Mostra' : 'Nascondi';
                });
            }

            // Theme toggle logic (Removed from header but kept in JS)
            if (localStorage.getItem('theme') === 'light') {
                document.body.classList.add('light-mode');
            }

            // Set initial view mode
            setViewMode('grid');
        });
