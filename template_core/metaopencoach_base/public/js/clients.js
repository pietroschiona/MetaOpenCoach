const T = (name, fallback) => (getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback);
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

            Date.prototype.getWeek = function () {
                const date = new Date(this.getTime());
                date.setHours(0, 0, 0, 0);
                date.setDate(date.getDate() + 3 - (date.getDay() + 6) % 7);
                const week1 = new Date(date.getFullYear(), 0, 4);
                return 1 + Math.round(((date.getTime() - week1.getTime()) / 86400000 - 3 + (week1.getDay() + 6) % 7) / 7);
            }

            function hasWeeklyCheckin(user) {
                if (!user || !user.progressData || !user.progressData.adherenceHistory) {
                    return false;
                }
                const today = new Date();
                const currentWeekIdentifier = `${today.getFullYear()}-W${String(today.getWeek()).padStart(2, '0')}`;
                return user.progressData.adherenceHistory.some(entry => entry.week === currentWeekIdentifier);
            }

            function generateFormFields() {
                let html = '<details class="profile-fields-details" open><summary>Profilo atleta</summary><div class="profile-fields-grid">';
                let currentSection = '';
                profileQuestions.forEach(q => {
                    if (q.section && q.section !== currentSection) {
                        currentSection = q.section;
                        html += `<h3 class="section-title">${currentSection}</h3>`;
                    }
                    const wide = q.type === 'textarea' ? ' profile-form-group-wide' : '';
                    html += `<div class="profile-form-group${wide}"><label for="${q.key}"><span class="question-title">${q.title}</span><span class="question-text">${q.question}</span></label>`;
                    if (q.type === 'textarea') {
                        html += `<textarea id="${q.key}" class="form-control"></textarea>`;
                    } else if (q.type === 'select') {
                        html += `<select id="${q.key}" class="form-control">`;
                        q.options.forEach(opt => {
                            html += `<option value="${opt}">${opt}</option>`;
                        });
                        html += `</select>`;
                    } else if (q.type === 'number') {
                        html += `<input type="number" id="${q.key}" class="form-control" step="any">`;
                    } else {
                        html += `<input type="text" id="${q.key}" class="form-control">`;
                    }
                    html += `</div>`;
                });
                html += `</div></details>`;
                profileFieldsContainer.insertAdjacentHTML('afterbegin', html);
                const details = profileFieldsContainer.querySelector('.profile-fields-details');
                if (details && window.matchMedia('(max-width: 720px)').matches) details.open = false;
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
                // Create a complete timeline for charts (with gaps)
                const weeklyData = [];
                const currentYear = new Date().getFullYear();
                const currentWeekNum = new Date().getWeek();
                const adherenceMap = new Map((user.progressData?.adherenceHistory || []).map(d => [d.week, d]));
                const weightMap = new Map();
                (user.progressData?.weightHistory || []).forEach(w => {
                    const weightDate = new Date(w.date);
                    const weekId = `${currentYear}-W${String(weightDate.getWeek()).padStart(2, '0')}`;
                    if (!weightMap.has(weekId)) weightMap.set(weekId, w);
                });
                for (let weekNum = 1; weekNum <= 53; weekNum++) {
                    if (weekNum > currentWeekNum + 1 && !adherenceMap.has(`${currentYear}-W${String(weekNum).padStart(2, '0')}`)) break;
                    const weekId = `${currentYear}-W${String(weekNum).padStart(2, '0')}`;
                    weeklyData.push({
                        weekId: weekId,
                        weekLabel: `W${weekNum}`,
                        adherence: adherenceMap.get(weekId),
                        weight: weightMap.get(weekId)
                    });
                }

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
                document.getElementById('insights-strengths').innerHTML = `<li>Insufficient data.</li>`;
                document.getElementById('insights-warnings').innerHTML = `<li>Add weekly reports.</li>`;
                document.getElementById('insights-next-steps').innerHTML = `<li>Start by entering data.</li>`;

                let weightProgress = 0;
                if (hasAnyData) {
                    const firstWeight = dataWithWeight.length > 0 ? dataWithWeight[0].weight.weight : 0;
                    const lastWeight = dataWithWeight.length > 0 ? dataWithWeight[dataWithWeight.length - 1].weight : { weight: 0, bodyFat: null };
                    const firstBodyFat = dataWithWeight.length > 0 ? dataWithWeight[0].weight.bodyFat : null;
                    const lastBodyFat = lastWeight.bodyFat;
                    const weightKey = (profileQuestions && profileQuestions[0]) ? profileQuestions[0].key : '1_weight_goal';


                    const targetWeight = parseFloat(user.profile[weightKey]) || lastWeight.weight;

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

                    // Goal progress logic direction-aware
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

                    document.getElementById('insights-strengths').innerHTML = `<li>Average adherence: <strong>${(adherenceAvg * 100).toFixed(0)}%</strong></li><li>Constant progress towards goal</li>`;
                    document.getElementById('insights-warnings').innerHTML = `<li>Average stress level: <strong>${stressAvg.toFixed(1)}/10</strong></li><li>Average sleep: <strong>${sleepAvg.toFixed(1)}h</strong>. Can improve.</li>`;
                    document.getElementById('insights-next-steps').innerHTML = `<li>Maintain adherence > 85%</li><li>Aim for >7.5h sleep</li>`;
                } // end if (hasAnyData)

                // --- PHASE 3: CHART CREATION (Only if Chart is defined) ---
                if (typeof Chart === 'undefined') return;

                // Rebuild canvases if they were destroyed previously
                if (!document.getElementById('clientCompositeChart')) {
                    const mainGrid = document.querySelector('.client-main-charts-grid');
                    const secGrid = document.querySelector('.client-secondary-charts-grid');
                    if (mainGrid) mainGrid.innerHTML = '<div class="chart-container"><h3>Integrated Multi-Parametric Analysis</h3><canvas id="clientCompositeChart"></canvas></div><div class="chart-container"><h3>Current Profile (Radar)</h3><canvas id="clientRadarChart"></canvas></div>';
                    if (secGrid) secGrid.innerHTML = '<div class="chart-container"><h3>Behavioral Correlations</h3><canvas id="clientBehavioralChart"></canvas></div><div class="chart-container"><h3>Body Composition Progress</h3><canvas id="clientBodyCompositionChart"></canvas></div>';
                }

                // Guard: if no data, show placeholder instead of empty chart
                const weightData = (currentUser.progressData && currentUser.progressData.weightHistory)
                    ? currentUser.progressData.weightHistory : [];
                const adherenceData = (currentUser.progressData && currentUser.progressData.adherenceHistory)
                    ? currentUser.progressData.adherenceHistory : [];

                if (weightData.length === 0 && adherenceData.length === 0) {
                    const grids = document.querySelectorAll('.client-main-charts-grid, .client-secondary-charts-grid');
                    grids.forEach(g => g.innerHTML = `
                    <div style="text-align:center;padding:2rem;color:var(--ink-3);font-size:0.95em;grid-column:1/-1;">
                        <p>📊 No data yet.</p>
                        <p>Add your first <strong>Weekly Check-in</strong> to see charts.</p>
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
                        ctx2d.fillText('Insert at least one complete check-in to view chart',
                            perfCanvas.width / 2, perfCanvas.height / 2);
                    }
                } else {
                    const perfCtx = document.getElementById('clientCompositeChart').getContext('2d');
                    document.getElementById('clientCompositeChart').previousElementSibling.textContent = 'Key Performance Trend (Normalized)';
                    clientCharts.performance = new Chart(perfCtx, {
                        type: 'line',
                        data: {
                            labels: dataForCharts.map(d => d.weekLabel),
                            datasets: [
                                { label: 'Adherence', data: dataForCharts.map(d => (d.adherence.workouts_completed / d.adherence.workouts_planned) * 100), borderColor: chartColors.line1, backgroundColor: chartColors.bg1, fill: true, tension: 0.4, yAxisID: 'y' },
                                {
                                    label: 'Weight Progress', data: dataForCharts.map(d => {
                                        const initialW = dataForCharts[0].weight.weight;
                                        const weightKey = findKeyByMetadata('isWeightGoal') || '3_obiettivo_peso';
                                        const targetW = parseFloat(user.profile[weightKey]);
                                        const currentW = d.weight.weight;
                                        const goalR = targetW > initialW ? targetW - initialW : initialW - targetW;
                                        const madeP = targetW > initialW ? currentW - initialW : initialW - currentW;
                                        return goalR > 0 ? Math.max(0, Math.min(100, (madeP / goalR) * 100)) : (currentW === targetW ? 100 : 0);
                                    }), borderColor: chartColors.line2, tension: 0.4, yAxisID: 'y'
                                },
                                {
                                    label: 'Wellbeing', data: dataForCharts.map(d => {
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
                                if (label === 'Adherence') return `Adherence: ${a.workouts_completed}/${a.workouts_planned} (${context.parsed.y.toFixed(0)}%)`;
                                if (label === 'Weight Progress') return `Goal Progress: ${context.parsed.y.toFixed(0)}% (Weight: ${w.weight} kg)`;
                                if (label === 'Wellbeing') return `Wellbeing: ${context.parsed.y.toFixed(0)}% (Sleep: ${a.sleepHours}h, Stress: ${a.stressLevel}/10)`;
                                return '';
                            }), scales: { y: { min: 0, max: 100, title: { display: true, text: 'Score (0-100)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } }, x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } } }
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
                        ctx2d.fillText('No weight data available',
                            bodyCanvas.width / 2, bodyCanvas.height / 2);
                    }
                } else {
                    const bodyCtx = document.getElementById('clientBodyCompositionChart').getContext('2d');
                    document.getElementById('clientBodyCompositionChart').previousElementSibling.textContent = 'Body Composition Trend';
                    clientCharts.body = new Chart(bodyCtx, {
                        type: 'line',
                        data: {
                            labels: dataWithWeight.map(d => d.weekLabel),
                            datasets: [
                                { label: 'Weight (kg)', data: dataWithWeight.map(d => d.weight.weight), borderColor: chartColors.line1, yAxisID: 'y' },
                                { label: 'Body Fat (%)', data: dataWithWeight.map(d => d.weight.bodyFat), borderColor: chartColors.fatLine, yAxisID: 'y1' }
                            ]
                        },
                        options: {
                            ...commonOptions((context) => `${context.dataset.label}: ${context.parsed.y.toFixed(1)}`), scales: {
                                y: { type: 'linear', position: 'left', title: { display: true, text: 'Weight (kg)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } },
                                y1: { type: 'linear', position: 'right', title: { display: true, text: 'Body Fat (%)', color: T('--ink-3', 'gray') }, ticks: { color: T('--ink-3', 'gray') }, grid: { drawOnChartArea: false } },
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
                        ctx2d.fillText('No check-in data available',
                            behCanvas.width / 2, behCanvas.height / 2);
                    }
                } else {
                    const behaviorCtx = document.getElementById('clientBehavioralChart').getContext('2d');
                    document.getElementById('clientBehavioralChart').previousElementSibling.textContent = 'Behavioral Trend';
                    clientCharts.behavior = new Chart(behaviorCtx, {
                        type: 'line',
                        data: {
                            labels: dataWithAdherence.map(d => d.weekLabel),
                            datasets: [
                                {
                                    label: 'Adherence (%)',
                                    data: dataWithAdherence.map(d => (d.adherence.workouts_completed / d.adherence.workouts_planned) * 100),
                                    borderColor: chartColors.line1,
                                    yAxisID: 'y', // Left axis
                                    tension: 0.3
                                },
                                {
                                    label: 'Sleep (h)',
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
                                    title: { display: true, text: 'Adherence (%)', color: T('--ink-3', 'gray') },
                                    ticks: { color: T('--ink-3', 'gray') },
                                    grid: { color: T('--line', 'gray') }
                                },
                                y1: {
                                    type: 'linear',
                                    position: 'right',
                                    min: 0,
                                    max: 10,
                                    title: { display: true, text: 'Hours / Score', color: T('--ink-3', 'gray') },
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
                        ctx2d.fillText('Insufficient data for radar',
                            radarCanvas.width / 2, radarCanvas.height / 2);
                    }
                } else {
                    const radarCtx = document.getElementById('clientRadarChart').getContext('2d');
                    clientCharts.radar = new Chart(radarCtx, {
                        type: 'radar',
                        data: {
                            labels: ['Adherence', 'Sleep Quality', 'Anti-Stress', 'Goal Progress'],
                            datasets: [{
                                label: 'Historical Average',
                                data: [
                                    dataForCharts.length > 0 ? (dataForCharts.reduce((sum, d) => sum + (d.adherence.workouts_completed / d.adherence.workouts_planned), 0) / dataForCharts.length) * 100 : 0,
                                    dataForCharts.length > 0 ? Math.min(100, (dataForCharts.reduce((sum, d) => sum + d.adherence.sleepHours, 0) / dataForCharts.length / 8) * 100) : 0,
                                    dataForCharts.length > 0 ? ((10 - (dataForCharts.reduce((sum, d) => sum + d.adherence.stressLevel, 0) / dataForCharts.length)) / 9) * 100 : 0,
                                    weightProgress
                                ],
                                backgroundColor: chartColors.bg1,
                                borderColor: chartColors.line1,
                            }]
                        },
                        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: T('--ink-3', 'gray') } } }, scales: { r: { angleLines: { color: T('--line', 'gray') }, grid: { color: T('--line', 'gray') }, pointLabels: { color: T('--ink-3', 'gray') }, ticks: { display: false, backdropColor: 'transparent' }, suggestedMin: 0, suggestedMax: 100 } } }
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
                    clientListEl.innerHTML = `<li class="no-results">No client found.</li>`;
                } else {
                    // Replace entire forEach block with this one
                    filteredClients.forEach(user => {
                        const li = document.createElement('li');
                        li.dataset.id = user.id;

                        // Emoji (Prominent in Grid View)
                        const emojiDiv = document.createElement('div');
                        emojiDiv.className = 'client-card-emoji';
                        emojiDiv.textContent = user.emoji || '👤';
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
                        riskText.textContent = `Status: ${riskLevel.toUpperCase()}`;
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
                renderClientList();
                try {
                    const response = await fetch(`/api/users/${id}`);
                    if (!response.ok) throw new Error('Client not found');
                    const user = await response.json();

                    currentUser = user;

                    formTitleEl.textContent = `Edit Profile: ${user.name}`;
                    nameInputEl.value = user.name;
                    clientEmojiEl.value = user.emoji || '👤';

                    // Titolo e breadcrumb della scheda (prima lo faceva athlete-adapter.js)
                    const athleteTitle = document.getElementById('athlete-title');
                    const breadcrumbName = document.getElementById('breadcrumb-name');
                    if (athleteTitle) athleteTitle.textContent = user.name;
                    if (breadcrumbName) breadcrumbName.textContent = user.name;

                    profileQuestions.forEach(q => {
                        const el = document.getElementById(q.key);
                        if (el) {
                            el.value = (user.profile && user.profile[q.key]) || '';
                        }
                    });

                    deleteBtnEl.style.display = 'inline-block';
                    progressSection.style.display = 'block';

                    const updateBtn = document.getElementById('update-progress-btn');
                    const progressInputs = document.querySelector('.progress-inputs');

                    if (hasWeeklyCheckin(user)) {
                        updateBtn.disabled = true;
                        updateBtn.textContent = 'Weekly Data Already Entered';
                        progressInputs.classList.add('disabled-inputs');
                    } else {
                        updateBtn.disabled = false;
                        updateBtn.textContent = 'Update Weekly Data';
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
                formTitleEl.textContent = 'Add New Client';
                clientEmojiEl.value = '👤';
                deleteBtnEl.style.display = 'none';
                progressSection.style.display = 'none';
                clientAnalyticsSection.style.display = 'none';
                nameInputEl.focus();
                renderClientList();
            }

            if (addNewBtnEl) addNewBtnEl.onclick = clearForm;
            if (clientSearchEl) clientSearchEl.addEventListener('input', renderClientList);
            if (clientSortEl) clientSortEl.addEventListener('change', renderClientList);

            updateProgressBtn.addEventListener('click', async () => {
                const id = hiddenIdEl.value;
                if (!id) return;

                const dynamicData = {};
                const inputs = document.querySelectorAll('.progress-inputs input, .progress-inputs select, .progress-inputs textarea');

                inputs.forEach(input => {
                    const key = input.id || input.name;
                    if (!key) return;
                    const value = input.type === 'number' ? (parseFloat(input.value) || null) : input.value;
                    dynamicData[key] = value;
                });

                const body = {
                    weight: dynamicData['current-weight'] || null,
                    bodyFat: dynamicData['body-fat'] || null,
                    adherence: {
                        workouts_completed: dynamicData['workouts-completed'] || null,
                        workouts_planned: dynamicData['workouts-planned'] || null,
                        stressLevel: dynamicData['stress-level'] || null,
                        sleepHours: dynamicData['sleep-hours'] || null,
                        rpe: dynamicData['rpe-level'] || null,
                    }
                };

                // Include dynamically injected fields that are not in default map
                Object.keys(dynamicData).forEach(k => {
                    if (!['current-weight', 'body-fat', 'workouts-completed', 'workouts-planned', 'stress-level', 'sleep-hours', 'rpe-level'].includes(k)) {
                        body.adherence[k] = dynamicData[k];
                    }
                });

                const originalBtnText = updateProgressBtn.textContent;
                updateProgressBtn.textContent = 'Saving...';
                updateProgressBtn.disabled = true;

                try {
                    const response = await fetch(`/api/users/${id}/progress`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(body)
                    });
                    const result = await response.json();
                    if (!response.ok) throw new Error(result.error || 'Progress save error.');

                    showFeedback(result.message, 'success', progressFeedbackEl);
                    await fetchAndRenderUsers();
                    await selectUser(id);
                    // Immediate update (don't wait for WebSocket)
                    await refreshCurrentUserCharts(id);
                    showToast('Check-in saved! Charts updated.', 'success');

                    inputs.forEach(input => input.value = '');
                } catch (error) {
                    showFeedback(error.message, 'error', progressFeedbackEl);
                } finally {
                    updateProgressBtn.textContent = originalBtnText;
                    updateProgressBtn.disabled = false;
                }
            });

            // --- FORM SAVE HANDLER ---
            formEl.addEventListener('submit', async (e) => {
                e.preventDefault();
                const clientName = nameInputEl.value.trim();
                if (!clientName) {
                    showFeedback('Client name is required.', 'error', profileFeedbackEl);
                    return;
                }
                const id = hiddenIdEl.value;
                const isNewUser = !id;
                const profile = {};
                profileQuestions.forEach(q => {
                    const el = document.getElementById(q.key);
                    if (el) {
                        profile[q.key] = el.value.trim();
                    } else {
                        const val = document.getElementById('field-' + q.key);
                        if (val) profile[q.key] = val.value || '';
                    }
                });
                const body = {
                    id: isNewUser ? `${clientName.toLowerCase().replace(/\s+/g, '_')}_${Date.now()}` : id,
                    name: clientName,
                    emoji: clientEmojiEl.value.trim() || '👤',
                    profile
                };
                const url = isNewUser ? '/api/users' : `/api/users/${id}`;
                const method = isNewUser ? 'POST' : 'PUT';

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
                        throw new Error(result.error || 'Error during save.');
                    }

                    const successMessage = isNewUser ? 'Client created successfully!' : result.message;
                    showFeedback(successMessage, 'success', profileFeedbackEl);

                    await fetchAndRenderUsers();

                    if (isNewUser) {
                        clearForm();
                    } else {
                        // Reload specific user data to update form and dashboard,
                        // especially if name was modified.
                        await selectUser(id);
                    }
                } catch (error) {
                    showFeedback(`Error: ${error.message}`, 'error', profileFeedbackEl);
                }
            });

            deleteBtnEl.onclick = async () => {
                const id = hiddenIdEl.value;
                if (!id || !confirm(`Are you sure you want to delete ${nameInputEl.value}? This action is irreversible.`)) return;
                try {
                    const response = await fetch(`/api/users/${id}`, { method: 'DELETE' });
                    if (!response.ok) throw new Error('Deletion failed.');
                    showFeedback('Client deleted successfully!', 'success', profileFeedbackEl);
                    await fetchAndRenderUsers();
                    clearForm();
                } catch (error) {
                    showFeedback(`Error: ${error.message}`, 'error', profileFeedbackEl);
                }
            };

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
                    document.body.innerHTML = `<div class="shutdown-overlay"><div><h1>Connection Interrupted</h1><p>The local server has been closed. This window can be closed.</p></div></div>`;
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

            // Fullscreen toggle logic with persistence
            const fsToggle = document.getElementById('fullscreen-toggle');
            const updateFS = () => {
                const isActive = !!document.fullscreenElement;
                sessionStorage.setItem('fs_persistence', isActive);
                if (fsToggle) fsToggle.textContent = isActive ? '🗗' : '⛶';
            };

            if (fsToggle) {
                fsToggle.addEventListener('click', () => {
                    if (!document.fullscreenElement) {
                        document.documentElement.requestFullscreen().catch(e => console.error(e));
                    } else {
                        if (document.exitFullscreen) document.exitFullscreen();
                    }
                });
            }

            document.addEventListener('fullscreenchange', updateFS);

            // Auto-reactivation on first interaction (bypasses browser policy)
            document.body.addEventListener('click', () => {
                if (sessionStorage.getItem('fs_persistence') === 'true' && !document.fullscreenElement) {
                    document.documentElement.requestFullscreen().catch(() => {});
                }
            }, { once: true });

            // Sidebar toggle logic
            const sidebarToggle = document.getElementById('sidebar-toggle');
            const clientListContainer = document.querySelector('.client-list-container');
            const clientsGrid = document.querySelector('.clients-grid');
            
            if (sidebarToggle && clientListContainer) {
                sidebarToggle.addEventListener('click', () => {
                    clientListContainer.classList.toggle('collapsed');
                    if (clientsGrid) clientsGrid.classList.toggle('sidebar-collapsed');
                    sidebarToggle.textContent = clientListContainer.classList.contains('collapsed') ? '≫' : '≡';
                });
            }

            // Theme toggle logic (Removed from header but kept in JS)
            if (localStorage.getItem('theme') === 'light') {
                document.body.classList.add('light-mode');
            }

            // Set initial view mode
            setViewMode('grid');
        });
