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
                    ctx.fillText('Data not available', (left + right) / 2, (top + bottom) / 2);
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
                                     label += `${context.parsed} clients`;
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
    errorEl.style.display = 'none';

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

        // Update at-risk clients (existing logic)
        const riskContainer = document.getElementById('risk-alerts-container');
        riskContainer.innerHTML = '';
        if (data.atRiskClients && data.atRiskClients.length > 0) {
            data.atRiskClients.forEach(client => {
                const card = document.createElement('div');
                card.className = `alert-card ${client.riskFactors.riskLevel}-risk`;
                card.innerHTML = `
                    <h4>${client.name}</h4>
                    <p>Risk: <strong>${client.riskFactors.riskLevel.toUpperCase()}</strong></p>
                    <p>Adherence: ${formatPercentage(client.riskFactors.adherenceScore)}%</p>
                    <p>Prediction: ${client.riskFactors.predictedChurnDate || 'N/A'}</p>
                    <a href="scheda-atleta.html?clientId=${client.id}" class="btn btn-secondary btn-small">View Profile</a>
                `; // Added ?clientId=${client.id} link for direct navigation
                riskContainer.appendChild(card);
            });
        } else {
            riskContainer.innerHTML = `<p class="no-alerts">No clients currently at high risk. Great job!</p>`;
        }

        // Update clients missing check-in
        const inactiveContainer = document.getElementById('inactive-clients-container');
        inactiveContainer.innerHTML = '';
        if (data.clientsMissingCheckin && data.clientsMissingCheckin.length > 0) {
            data.clientsMissingCheckin.forEach(client => {
                const card = document.createElement('div');
                card.className = 'alert-card checkin-warning';
                card.innerHTML = `
                    <h4>${client.name}</h4>
                    <p>Status: <strong>Check-in not received</strong></p>
                    <p>Weekly data needs to be entered.</p>
                    <br>
                    <a href="scheda-atleta.html?clientId=${client.id}" class="btn btn-secondary btn-small">Update Client</a>
                `; // Added ?clientId=${client.id} link for direct navigation
                inactiveContainer.appendChild(card);
            });
        } else {
            inactiveContainer.innerHTML = `<p class="no-alerts">All clients are updated for this week. Excellent!</p>`;
        }

        updateCharts(data.chartData || {});

    } catch (error) {
        console.error('Error updating dashboard:', error);
        errorEl.textContent = 'Unable to load data. Make sure the server is running and data is available.';
        errorEl.style.display = 'block';

        // Reset UI on error
        document.querySelector('#metric-total-clients .big-number').textContent = 'N/D';
        document.querySelector('#metric-active-clients .big-number').textContent = 'N/D';
        document.querySelector('#metric-adherence .big-number').textContent = '--%';
        document.querySelector('#metric-churn .big-number').textContent = '--%';
        document.getElementById('risk-alerts-container').innerHTML = `<p class="no-alerts">Data not available.</p>`;
        document.getElementById('inactive-clients-container').innerHTML = `<p class="no-alerts">Data not available.</p>`;
        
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
                    labels: ['Low', 'Medium', 'High'],
                    datasets: [{
                        label: 'Risk Distribution',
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
                        label: 'Average Adherence',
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
        
        function setupWebSocket() {
            const socket = new WebSocket(`ws://${window.location.host}`);
            socket.onopen = () => console.log('WebSocket (Dashboard): Connection established.');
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
                 document.body.innerHTML = `<div class="shutdown-overlay"><div><h1>Connection Lost</h1><p>The local server has been closed. This window can be closed.</p></div></div>`;
            };
            socket.onerror = (error) => console.error('WebSocket Error:', error);
        }

        updateDashboard();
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

        // Theme check (No toggle, only check localStorage)
        if (localStorage.getItem('theme') === 'light') {
            document.body.classList.add('light-mode');
        }
    });
