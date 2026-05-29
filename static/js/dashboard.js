/**
 * SBSI Gateway Monitor - Dashboard JavaScript
 * Handles live monitor functionality
 */

class DashboardManager {
    constructor() {
        this.terminal = document.getElementById('live-terminal');
        this.autoRefresh = true;
        this.refreshInterval = null;
        this.filterCategory = 'all';

        this.init();
    }

    init() {
        this.initAutoRefresh();
        this.initFilters();
        this.initLogControls();
        this.startHealthCheck();
    }

    initAutoRefresh() {
        const toggle = document.getElementById('autoRefreshToggle');
        if (!toggle) return;

        toggle.addEventListener('change', (e) => {
            this.autoRefresh = e.target.checked;
            if (this.autoRefresh) {
                this.startAutoRefresh();
            } else {
                this.stopAutoRefresh();
            }
        });

        this.startAutoRefresh();
    }

    startAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }

        this.refreshInterval = setInterval(() => {
            if (this.autoRefresh) {
                this.refreshLogs();
            }
        }, 3000);
    }

    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
    }

    async refreshLogs() {
        try {
            const response = await fetch('/api/logs/recent?limit=50');
            const data = await response.json();
            this.updateTerminal(data.logs);
        } catch (error) {
            console.error('Failed to refresh logs:', error);
        }
    }

    initFilters() {
        const filterSelect = document.getElementById('logFilter');
        if (!filterSelect) return;

        filterSelect.addEventListener('change', (e) => {
            this.filterCategory = e.target.value;
            this.applyFilter();
        });
    }

    // FIXED: Correctly filter by category
    applyFilter() {
        const entries = document.querySelectorAll('.terminal-entry');

        entries.forEach(entry => {
            const category = entry.dataset.category;
            if (this.filterCategory === 'all' || this.filterCategory === category) {
                entry.style.display = '';
            } else {
                entry.style.display = 'none';
            }
        });
    }

    updateTerminal(logs) {
        if (!this.terminal) return;

        const terminalBody = this.terminal.querySelector('.terminal-body');
        if (!terminalBody) return;

        const wasAtBottom = terminalBody.scrollHeight - terminalBody.scrollTop <= terminalBody.clientHeight + 100;

        terminalBody.innerHTML = '';

        logs.forEach(log => {
            const entry = this.createLogEntry(log);
            terminalBody.appendChild(entry);
        });

        if (wasAtBottom) {
            terminalBody.scrollTop = terminalBody.scrollHeight;
        }

        this.applyFilter();
    }

    createLogEntry(log) {
        const div = document.createElement('div');
        div.className = 'terminal-entry';

        const category = log.category || log.level || 'INFO';
        div.dataset.category = category.toLowerCase();

        const timeSpan = document.createElement('span');
        timeSpan.className = 'entry-time';
        timeSpan.textContent = `[${log.time}]`;

        const categorySpan = document.createElement('span');
        categorySpan.className = `entry-category ${category.toLowerCase()}`;
        categorySpan.textContent = `[${category}]`;

        const messageDiv = document.createElement('div');
        messageDiv.className = 'entry-message';
        messageDiv.textContent = log.message;

        div.appendChild(timeSpan);
        div.appendChild(categorySpan);
        div.appendChild(messageDiv);

        div.style.animation = 'highlight 1s ease';

        return div;
    }

    initLogControls() {
        const clearBtn = document.getElementById('clearLogs');
        if (clearBtn) {
            clearBtn.addEventListener('click', async () => {
                if (confirm('Clear all logs?')) {
                    await this.clearLogs();
                }
            });
        }

        const downloadBtn = document.getElementById('downloadLogs');
        if (downloadBtn) {
            downloadBtn.addEventListener('click', () => {
                this.downloadLogs();
            });
        }
    }

    async clearLogs() {
        try {
            const response = await fetch('/api/logs/clear', {
                method: 'POST'
            });

            if (response.ok) {
                this.updateTerminal([]);
                this.showNotification('Logs cleared successfully', 'success');
            }
        } catch (error) {
            console.error('Failed to clear logs:', error);
            this.showNotification('Failed to clear logs', 'error');
        }
    }

    async downloadLogs() {
        try {
            const category = this.filterCategory !== 'all' ? this.filterCategory : '';
            const url = category ? `/api/logs/download/${category}` : '/api/logs/download';

            const response = await fetch(url);
            const blob = await response.blob();

            const url_blob = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url_blob;
            a.download = `sbsi_logs_${category}_${new Date().toISOString().slice(0,10)}.txt`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url_blob);
        } catch (error) {
            console.error('Failed to download logs:', error);
            this.showNotification('Failed to download logs', 'error');
        }
    }

    startHealthCheck() {
        this.updateHealthStatus();
        setInterval(() => {
            this.updateHealthStatus();
        }, 3000);
    }

    async updateHealthStatus() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();

            const serviceEl = document.getElementById('health-service');
            if (serviceEl) {
                serviceEl.textContent = data.listener_active ? 'ONLINE' : 'OFFLINE';
                serviceEl.style.color = data.listener_active ? 'var(--success)' : 'var(--danger)';
            }

            const dbEl = document.getElementById('health-database');
            if (dbEl) {
                dbEl.textContent = data.database_connected ? 'CONNECTED' : 'DISCONNECTED';
                dbEl.style.color = data.database_connected ? 'var(--success)' : 'var(--danger)';
            }

            const endpointEl = document.getElementById('health-endpoint');
            if (endpointEl) {
                endpointEl.textContent = data.machine_endpoint;
            }
        } catch (error) {
            console.error('Health check failed:', error);
        }
    }

    showNotification(message, type = 'info') {
        const notifications = document.querySelector('.flash-messages');
        if (!notifications) return;

        const notification = document.createElement('div');
        notification.className = `flash-message flash-${type}`;

        const icon = type === 'success' ? 'check-circle' :
                    type === 'error' ? 'exclamation-circle' : 'info-circle';

        notification.innerHTML = `
            <i class="fas fa-${icon}"></i>
            ${message}
            <button class="flash-close"><i class="fas fa-times"></i></button>
        `;

        notifications.appendChild(notification);

        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease forwards';
            setTimeout(() => notification.remove(), 300);
        }, 5000);

        notification.querySelector('.flash-close').addEventListener('click', () => {
            notification.remove();
        });
    }
}

// Initialize dashboard
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('live-terminal')) {
        window.dashboardManager = new DashboardManager();
    }
});