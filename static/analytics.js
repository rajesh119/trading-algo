document.addEventListener('DOMContentLoaded', () => {
    fetchAnalytics();

    function fetchAnalytics() {
        fetch('/api/analytics')
            .then(response => response.json())
            .then(data => {
                if (data.message) {
                    alert(data.message);
                    return;
                }
                displayMetrics(data.metrics);
                renderEquityCurve(data.time_series.equity_curve);
                renderDailyPnl(data.time_series.daily_pnl);
                displayTrades(data.trades);
            })
            .catch(error => console.error('Error fetching analytics:', error));
    }

    function displayMetrics(metrics) {
        document.getElementById('net-pnl').textContent = metrics.net_pnl.toFixed(2);
        document.getElementById('net-pnl').className = 'metric-value ' + (metrics.net_pnl >= 0 ? 'positive' : 'negative');

        document.getElementById('win-rate').textContent = metrics.win_rate.toFixed(1) + '%';
        document.getElementById('profit-factor').textContent = metrics.profit_factor === 'Infinity' ? '∞' : metrics.profit_factor.toFixed(2);

        const avgWinLoss = metrics.avg_loss !== 0 ? Math.abs(metrics.avg_win / metrics.avg_loss).toFixed(2) : metrics.avg_win.toFixed(2);
        document.getElementById('avg-win-loss').textContent = avgWinLoss;

        document.getElementById('total-trades').textContent = metrics.total_trades;
        document.getElementById('max-drawdown').textContent = metrics.max_drawdown.toFixed(2);
    }

    function renderEquityCurve(equityData) {
        const ctx = document.getElementById('equityCurveChart').getContext('2d');
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: equityData.map(d => new Date(d.ts).toLocaleDateString()),
                datasets: [{
                    label: 'Cumulative P&L',
                    data: equityData.map(d => d.pnl),
                    borderColor: '#007bff',
                    backgroundColor: 'rgba(0, 123, 255, 0.1)',
                    fill: true,
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: false
                    }
                }
            }
        });
    }

    function renderDailyPnl(dailyData) {
        const ctx = document.getElementById('dailyPnlChart').getContext('2d');
        new Chart(ctx, {
            type: 'bar',
            data: {
                labels: dailyData.map(d => d.date),
                datasets: [{
                    label: 'Daily P&L',
                    data: dailyData.map(d => d.pnl),
                    backgroundColor: dailyData.map(d => d.pnl >= 0 ? '#28a745' : '#dc3545')
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }

    function displayTrades(trades) {
        const tbody = document.getElementById('trades-tbody');
        tbody.innerHTML = '';
        trades.slice().reverse().forEach(trade => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${trade.symbol}</td>
                <td>${new Date(trade.entry_time).toLocaleString()}</td>
                <td>${new Date(trade.exit_time).toLocaleString()}</td>
                <td><span class="badge ${trade.side === 'BUY' ? 'badge-primary' : 'badge-info'}">${trade.side}</span></td>
                <td>${trade.quantity}</td>
                <td>${trade.entry_price.toFixed(2)}</td>
                <td>${trade.exit_price.toFixed(2)}</td>
                <td class="${trade.pnl >= 0 ? 'positive' : 'negative'} font-weight-bold">${trade.pnl.toFixed(2)}</td>
            `;
            tbody.appendChild(row);
        });
    }
});
