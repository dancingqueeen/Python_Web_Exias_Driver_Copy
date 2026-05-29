/**
 * SBSI Gateway Monitor - Core JavaScript
 * Handles theme switching, sidebar toggle, and global functionality
 */

class SBSIApp {
    constructor() {
        this.initTheme();
        this.initSidebar();
        this.initFlashMessages();
        this.initTooltips();
        this.initEventListeners();
    }

    /**
     * Initialize theme from localStorage or system preference
     */
    initTheme() {
        const themeToggle = document.getElementById('darkModeToggle');
        if (!themeToggle) return;

        // Check for saved theme
        const savedTheme = localStorage.getItem('sbsi-theme');
        const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;

        if (savedTheme === 'dark' || (!savedTheme && systemPrefersDark)) {
            document.documentElement.setAttribute('data-theme', 'dark');
            themeToggle.checked = true;
        }

        // Theme toggle handler
        themeToggle.addEventListener('change', (e) => {
            if (e.target.checked) {
                document.documentElement.setAttribute('data-theme', 'dark');
                localStorage.setItem('sbsi-theme', 'dark');
            } else {
                document.documentElement.removeAttribute('data-theme');
                localStorage.setItem('sbsi-theme', 'light');
            }
        });
    }

    /**
     * Initialize collapsible sidebar
     */
    initSidebar() {
        const sidebar = document.getElementById('sidebar');
        const toggleBtn = document.getElementById('sidebarToggle');

        if (!sidebar || !toggleBtn) return;

        // Check for saved state
        const sidebarCollapsed = localStorage.getItem('sbsi-sidebar') === 'collapsed';
        if (sidebarCollapsed) {
            sidebar.classList.add('collapsed');
        }

        toggleBtn.addEventListener('click', () => {
            sidebar.classList.toggle('collapsed');

            // Save state
            if (sidebar.classList.contains('collapsed')) {
                localStorage.setItem('sbsi-sidebar', 'collapsed');
            } else {
                localStorage.setItem('sbsi-sidebar', 'expanded');
            }
        });
    }

    /**
     * Initialize flash message auto-dismiss
     */
    initFlashMessages() {
        const flashMessages = document.querySelectorAll('.flash-message');

        flashMessages.forEach(message => {
            // Auto dismiss after 5 seconds
            setTimeout(() => {
                this.dismissFlash(message);
            }, 5000);

            // Manual dismiss
            const closeBtn = message.querySelector('.flash-close');
            if (closeBtn) {
                closeBtn.addEventListener('click', () => {
                    this.dismissFlash(message);
                });
            }
        });
    }

    /**
     * Dismiss a flash message
     */
    dismissFlash(message) {
        message.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(() => {
            message.remove();
        }, 300);
    }

    /**
     * Initialize tooltips
     */
    initTooltips() {
        const tooltips = document.querySelectorAll('[data-tooltip]');

        tooltips.forEach(element => {
            element.addEventListener('mouseenter', (e) => {
                const tooltip = e.target.getAttribute('data-tooltip');
                if (tooltip) {
                    // Tooltip styling is handled by CSS
                }
            });
        });
    }

    /**
     * Initialize global event listeners
     */
    initEventListeners() {
        // Handle keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            // Ctrl+Enter for form submission
            if (e.ctrlKey && e.key === 'Enter') {
                const form = document.querySelector('form');
                if (form) {
                    form.submit();
                }
            }

            // Escape key to close modals/popups
            if (e.key === 'Escape') {
                this.closeModals();
            }
        });

        // Handle window resize for responsive behavior
        window.addEventListener('resize', this.debounce(() => {
            this.handleResize();
        }, 250));
    }

    /**
     * Close all modals
     */
    closeModals() {
        const modals = document.querySelectorAll('.modal.show');
        modals.forEach(modal => {
            modal.classList.remove('show');
        });
    }

    /**
     * Handle window resize
     */
    handleResize() {
        const sidebar = document.getElementById('sidebar');
        if (!sidebar) return;

        if (window.innerWidth <= 768) {
            sidebar.classList.add('collapsed');
        }
    }

    /**
     * Debounce function for performance
     */
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}

// Initialize app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.sbsiApp = new SBSIApp();
});