const T = (name, fallback) => (getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback);
document.addEventListener('DOMContentLoaded', () => {
        if (typeof Chart !== 'undefined') Chart.defaults.font.family = T('--font-ui', 'sans-serif');
        const charts = {};

        const noDataPlugin = {
            id: 'noData',
            afterDraw: (chart) => {
                if (chart.data.datasets.every(ds => ds.data.length === 0)) {
                    const { ctx, chartArea: { left, top, right, bottom } } = chart;
                    ctx.save();
                    ctx.font = '16px ' + T('--font-ui', 'sans-serif');
                    ctx.fillStyle = T('--ink-3', 'gray');
                    ctx.textAlign = 'center';
                    ctx.textBaseline = 'middle';
                    ctx.fillText('Dati non disponibili', (left + right) / 2, (top + bottom) / 2);
                    ctx.restore();
                }
            }
        };

        function formatPercentage(value) {
            if (typeof value !== 'number' || isNaN(value)) return '--';
            return `${(value * 100).toFixed(0)}`;
        }

        function getCommonChartOptions() {
            return {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: { color: T('--ink-2', 'gray'), font: { size: 14 } }
                    },
                    tooltip: {
                        backgroundColor: T('--surface', 'gray'),
                        titleColor: T('--ink', 'gray'),
                        bodyColor: T('--ink-2', 'gray'),
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {
                            label: function(context) {
                                let label = context.dataset.label || context.label || '';
                                if (label) {
                                    label += ': ';
                                }
                                if (context.parsed.y !== undefined) {
                                     label += `${context.parsed.y.toFixed(1)}%`;
                                } else if (context.parsed !== null) {
                                     label += `${context.parsed} atleti`;
                                }
                                return label;
                            }
                        }
                    }
                }
            };
        }
        async function updateDashboard() {
    const errorEl = document.getElementById('dashboard-error');
    errorEl.classList.add('hidden');
    errorEl.textContent = '';

    try {
        const response = await fetch('/api/analytics/dashboard');
        if (response.status === 401) return; // auth.js will handle modal
        if (!response.ok) throw new Error(`HTTP Error ${response.status}: Unable to load data.`);
        const data = await response.json();

        // Update metrics (existing logic)
        const metrics = data.globalMetrics || {};
        document.querySelector('#metric-total-clients .big-number').textContent = metrics.totalClients || 0;
        document.querySelector('#metric-active-clients .big-number').textContent = `${metrics.activeClients || 0}/${metrics.totalClients || 0}`;
        document.querySelector('#metric-adherence .big-number').textContent = `${formatPercentage(metrics.averageAdherence)}%`;
        document.querySelector('#metric-churn .big-number').textContent = `${formatPercentage(metrics.churnRate)}%`;

        // Ora dell'ultimo aggiornamento riuscito.
        const updated = document.getElementById('dashboard-updated');
        if (updated) {
            const now = new Date();
            const time = String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0');
            updated.textContent = 'Aggiornato alle ' + time;
        }

        // Update at-risk clients (existing logic)
        const riskContainer = document.getElementById('risk-alerts-container');
        riskContainer.innerHTML = '';
        if (data.atRiskClients && data.atRiskClients.length > 0) {
            data.atRiskClients.forEach(client => {
                const card = document.createElement('div');
                const riskLevel = String(client.riskFactors?.riskLevel || 'unknown').toLowerCase().replace(/[^a-z0-9_-]/g, '') || 'unknown';
                card.className = `alert-card ${riskLevel}-risk`;
                const heading = document.createElement('h4');
                heading.textContent = client.name;
                const riskLine = document.createElement('p');
                riskLine.append('Rischio: ');
                const riskStrong = document.createElement('strong');
                const riskLevelText = String(client.riskFactors?.riskLevel || '').toLowerCase();
                const riskLevelItalian = { high: 'ALTO', medium: 'MEDIO', low: 'BASSO' }[riskLevelText] || 'NON NOTO';
                riskStrong.textContent = riskLevelItalian;
                riskLine.append(riskStrong);
                const adherenceLine = document.createElement('p');
                adherenceLine.textContent = `Aderenza: ${formatPercentage(client.riskFactors?.adherenceScore)}%`;
                const predictionLine = document.createElement('p');
                predictionLine.textContent = `Abbandono previsto: ${client.riskFactors?.predictedChurnDate || 'non disponibile'}`;
                const profileLink = document.createElement('a');
                profileLink.className = 'btn btn-secondary btn-small';
                profileLink.href = 'scheda-atleta.html?clientId=' + encodeURIComponent(client.id == null ? '' : client.id);
                profileLink.textContent = 'Apri scheda';
                card.append(heading, riskLine, adherenceLine, predictionLine, profileLink);
                riskContainer.appendChild(card);
            });
        } else {
            riskContainer.innerHTML = `<p class="no-alerts">Nessun atleta ad alto rischio.</p>`;
        }

        // Update clients missing check-in
        const inactiveContainer = document.getElementById('inactive-clients-container');
        inactiveContainer.innerHTML = '';
        if (data.clientsMissingCheckin && data.clientsMissingCheckin.length > 0) {
            data.clientsMissingCheckin.forEach(client => {
                const card = document.createElement('div');
                card.className = 'alert-card checkin-warning';
                const heading = document.createElement('h4');
                heading.textContent = client.name;
                const statusLine = document.createElement('p');
                statusLine.append('Stato: ');
                const statusStrong = document.createElement('strong');
                statusStrong.textContent = 'Check-in non ricevuto';
                statusLine.append(statusStrong);
                const hint = document.createElement('p');
                hint.textContent = 'Inserisci i dati di questa settimana.';
                const updateLink = document.createElement('a');
                updateLink.className = 'btn btn-secondary btn-small';
                updateLink.href = 'scheda-atleta.html?clientId=' + encodeURIComponent(client.id == null ? '' : client.id);
                updateLink.textContent = 'Aggiorna atleta';
                card.append(heading, statusLine, hint, document.createElement('br'), updateLink);
                inactiveContainer.appendChild(card);
            });
        } else {
            inactiveContainer.innerHTML = `<p class="no-alerts">Tutti gli atleti hanno il check-in di questa settimana.</p>`;
        }

        updateCharts(data.chartData || {});

    } catch (error) {
        console.error('Error updating dashboard:', error);
        errorEl.textContent = '';
        const message = document.createElement('span');
        message.textContent = 'Impossibile caricare i dati della panoramica. Verifica che il server sia attivo e riprova.';
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'btn btn-small';
        retry.textContent = 'Riprova';
        retry.addEventListener('click', updateDashboard);
        errorEl.appendChild(message);
        errorEl.appendChild(retry);
        errorEl.classList.remove('hidden');

        // Reset UI on error
        document.querySelector('#metric-total-clients .big-number').textContent = 'N/D';
        document.querySelector('#metric-active-clients .big-number').textContent = 'N/D';
        document.querySelector('#metric-adherence .big-number').textContent = '--%';
        document.querySelector('#metric-churn .big-number').textContent = '--%';
        document.getElementById('risk-alerts-container').innerHTML = `<p class="no-alerts">Dati non disponibili.</p>`;
        document.getElementById('inactive-clients-container').innerHTML = `<p class="no-alerts">Dati non disponibili.</p>`;
        const updated = document.getElementById('dashboard-updated');
        if (updated) updated.textContent = '';
        
        const emptyChartData = {
            riskDistribution: [],
            adherenceTrend: { labels: [], data: [] }
        };
        updateCharts(emptyChartData);
    }
}
        function updateCharts(chartData) {
            if (typeof Chart === 'undefined') {
                console.warn("Chart.js not loaded: dashboard charts will not be displayed.");
                return;
            }
            // Alternativa testuale: ogni canvas espone un riassunto nei dati
            // correnti e una tabella nascosta contiene gli ultimi valori.
            const trend = chartData.adherenceTrend || { labels: [], data: [] };
            const trendLabels = trend.labels || [];
            const trendValues = trend.data || [];
            const lastTrend = trendValues.length ? Math.round(trendValues[trendValues.length - 1] * 100) : null;
            const adherenceCanvas = document.getElementById('adherenceChart');
            if (adherenceCanvas) {
                adherenceCanvas.setAttribute(
                    'aria-label',
                    lastTrend === null
                        ? 'Grafico aderenza: nessun dato disponibile.'
                        : `Grafico aderenza: ${lastTrend}% nell'ultima settimana su ${trendLabels.length} settimane.`
                );
            }
            const risk = chartData.riskDistribution || [];
            const riskCanvas = document.getElementById('riskDistributionChart');
            if (riskCanvas) {
                riskCanvas.setAttribute(
                    'aria-label',
                    `Grafico rischio: ${risk[0] || 0} basso, ${risk[1] || 0} medio, ${risk[2] || 0} alto.`
                );
            }
            const tableBody = document.querySelector('#dashboard-chart-table tbody');
            if (tableBody) {
                tableBody.textContent = '';
                const start = Math.max(0, trendLabels.length - 8);
                for (let index = start; index < trendLabels.length; index += 1) {
                    const row = document.createElement('tr');
                    const week = document.createElement('td');
                    week.textContent = String(trendLabels[index]);
                    const value = document.createElement('td');
                    value.textContent = `${Math.round((trendValues[index] || 0) * 100)}%`;
                    row.append(week, value);
                    tableBody.appendChild(row);
                }
            }
            const chartColors = {
                low: T('--success', 'teal'),
                medium: T('--warning', 'goldenrod'),
                high: T('--danger', 'crimson'),
                primary: T('--signal-ink', 'crimson'),
                primaryFill: T('--signal-soft', 'rgba(0, 0, 0, 0.06)')
            };
            
            const riskCtx = document.getElementById('riskDistributionChart').getContext('2d');
            if (charts.risk) charts.risk.destroy();
            charts.risk = new Chart(riskCtx, {
                type: 'doughnut',
                data: {
                    labels: ['Basso', 'Medio', 'Alto'],
                    datasets: [{
                        label: 'Distribuzione del rischio',
                        data: chartData.riskDistribution || [],
                        backgroundColor: [chartColors.low, chartColors.medium, chartColors.high],
                        borderColor: T('--ink', 'gray'),
                        borderWidth: 4
                    }]
                },
                // The 'options' section is modified
                options: {
                    ...getCommonChartOptions(),
                    cutout: '60%', // Slightly thinner for improved appearance
                    // --- Key fix for doughnut chart ---
                    plugins: {
                        ...getCommonChartOptions().plugins, // Keep existing tooltips
                        legend: {
                            position: 'bottom', // Move legend below, giving more space to chart
                            labels: { color: T('--ink-2', 'gray'), font: { size: 14 } }
                        }
                    }
                },
                plugins: [noDataPlugin]
            });

            const adherenceCtx = document.getElementById('adherenceChart').getContext('2d');
            if (charts.adherence) charts.adherence.destroy();
            charts.adherence = new Chart(adherenceCtx, {
                type: 'line',
                data: {
                    labels: chartData.adherenceTrend ? chartData.adherenceTrend.labels : [],
                    datasets: [{
                        label: 'Aderenza media',
                        data: chartData.adherenceTrend ? chartData.adherenceTrend.data.map(d => d * 100) : [],
                        borderColor: chartColors.primary,
                        backgroundColor: chartColors.primaryFill,
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    ...getCommonChartOptions(),
                    scales: {
                        y: { beginAtZero: true, max: 100, ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } },
                        x: { ticks: { color: T('--ink-3', 'gray') }, grid: { color: T('--line', 'gray') } }
                    },
                    plugins: { 
                        ...getCommonChartOptions().plugins,
                        legend: { display: false } 
                    }
                },
                plugins: [noDataPlugin]
            });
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
            socket.onopen = () => {
                const banner = document.getElementById('connection-banner');
                if (banner) banner.remove();
                console.log('WebSocket (Dashboard): Connection established.');
            };
            socket.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    if (data.type === 'heartbeat') {
                        socket.send(JSON.stringify({ type: 'heartbeat_ack' }));
                    } else if (data.type === 'analytics_update') {
                        console.log('Analytics update received, reloading dashboard...');
                        updateDashboard();
                    }
                } catch(e) {}
            };
            socket.onclose = () => {
                showConnectionBanner(() => {
                    setupWebSocket();
                    updateDashboard();
                });
            };
            socket.onerror = (error) => console.error('WebSocket Error:', error);
        }

        updateDashboard();
        setupWebSocket();

        // Lo schermo intero lo gestisce js/rail.js, caricato prima di questo
        // file. Il blocco sotto resta come fallback per chi apre la pagina
        // senza rail.js: se rail.js c'e', non viene eseguito e il toggle non
        // e' doppio.
        if (!window.railFullscreenOwned) {
            const fsToggle = document.getElementById('fullscreen-toggle');
            const updateFS = () => {
                const isActive = !!document.fullscreenElement;
                sessionStorage.setItem('fs_persistence', isActive);
                if (fsToggle) fsToggle.textContent = isActive ? 'Riduci' : 'Schermo';
            };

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

            document.addEventListener('fullscreenchange', updateFS);

            // Auto-reactivation on first interaction (bypasses browser policy)
            document.body.addEventListener('click', () => {
                if (sessionStorage.getItem('fs_persistence') === 'true' && !document.fullscreenElement) {
                    document.documentElement.requestFullscreen?.().catch(() => {});
                }
            }, { once: true });
        }

        // Theme check (No toggle, only check localStorage)
        if (localStorage.getItem('theme') === 'light') {
            document.body.classList.add('light-mode');
        }
    });
