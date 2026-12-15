(function() {
    // 1. Override fetch IMMEDIATELY to catch any early requests
    const originalFetch = window.fetch;
    window.fetch = async function() {
        let [resource, config] = arguments;
        if (typeof resource === 'string' && resource.startsWith('/api/') && !resource.startsWith('/api/auth')) {
            config = config || {};
            config.headers = config.headers || {};
            const token = sessionStorage.getItem('authToken') || localStorage.getItem('authToken');
            if (token) {
                config.headers['Authorization'] = `Bearer ${token}`;
            }
        }
        
        const response = await originalFetch(resource, config);
        
        if (response.status === 401) {
            // Clone the response because reading body consumes it
            const clonedResponse = response.clone();
            const data = await clonedResponse.json().catch(()=>({}));
            
            if (data.code === 'FIRST_RUN') {
                showAuthModal('register', true);
            } else {
                showAuthModal('login');
            }
            // Return the original response so calling code can handle the status
            return response;
        }
        return response;
    };

    function revealUI() {
        document.querySelectorAll('.auth-gated').forEach(el => {
            el.classList.add('auth-visible');
        });
    }

    let authMode = 'login';

    function showAuthModal(mode, isFirstRunLocal = false) {
        ensureModalInjected();
        const authModal = document.getElementById('auth-modal');
        const authTitle = document.getElementById('auth-title');
        const authSubmitBtn = document.getElementById('auth-submit-btn');

        authMode = (mode === 'register' || isFirstRunLocal) ? 'register' : 'login';
        authModal.classList.add('visible');

        if (authMode === 'register') {
            authTitle.textContent = 'Crea il primo account';
            authSubmitBtn.textContent = 'Registra';
        } else {
            authTitle.textContent = 'Accedi';
            authSubmitBtn.textContent = 'Accedi';
        }
        const firstField = document.getElementById('auth-username');
        if (firstField) setTimeout(() => firstField.focus(), 0);
    }

    // Focus trap del dialogo di autenticazione: Tab resta dentro, Escape non
    // lo chiude (senza account la pagina non e' utilizzabile).
    document.addEventListener('keydown', (event) => {
        const modal = document.getElementById('auth-modal');
        if (!modal || !modal.classList.contains('visible')) return;
        if (event.key === 'Escape') {
            event.preventDefault();
            return;
        }
        if (event.key !== 'Tab') return;
        const focusables = Array.from(modal.querySelectorAll(
            'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )).filter((element) => element.offsetParent !== null);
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

    function ensureModalInjected() {
        if (!document.getElementById('auth-modal')) {
            const modalHtml = `
            <div id="auth-modal" class="modal auth-modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
                <div class="modal-content">
                    <h2 id="auth-title" class="auth-title">Accedi</h2>
                    <form id="auth-form">
                        <div class="form-group">
                            <label for="auth-username">Nome utente</label>
                            <input type="text" id="auth-username" class="form-control" required>
                        </div>
                        <div class="form-group">
                            <label for="auth-password">Password</label>
                            <input type="password" id="auth-password" class="form-control" required>
                        </div>
                        <div class="form-group auth-remember">
                            <input type="checkbox" id="auth-remember" ${localStorage.getItem('rememberUser') === 'true' ? 'checked' : ''}>
                            <label for="auth-remember">Ricordami</label>
                        </div>
                        <button type="submit" class="btn btn-primary auth-submit" id="auth-submit-btn">Accedi</button>
                        <div id="auth-feedback" class="feedback auth-feedback"></div>
                    </form>
                </div>
            </div>
            `;
            document.body.insertAdjacentHTML('beforeend', modalHtml);
            
            document.getElementById('auth-form').addEventListener('submit', async (e) => {
                e.preventDefault();
                const username = document.getElementById('auth-username').value;
                const password = document.getElementById('auth-password').value;
                const remember = document.getElementById('auth-remember').checked;
                const feedback = document.getElementById('auth-feedback');
                
                const mode = authMode;

                feedback.classList.remove('error');
                feedback.classList.add('visible');
                feedback.textContent = 'Attendi...';

                try {
                    const res = await originalFetch(`/api/auth/${mode}`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ username, password })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.error);

                    if (remember) {
                        localStorage.setItem('authToken', data.token);
                        localStorage.setItem('rememberUser', 'true');
                    } else {
                        sessionStorage.setItem('authToken', data.token);
                        localStorage.removeItem('authToken'); // Make sure we don't have conflicts with old tokens
                        localStorage.removeItem('rememberUser');
                    }

                    document.getElementById('auth-modal').classList.remove('visible');
                    location.reload(); 
                } catch (e) {
                    feedback.classList.add('error');
                    feedback.textContent = e.message;
                }
            });
        }
    }

    // Check status on load
    document.addEventListener('DOMContentLoaded', () => {
        ensureModalInjected();
        
        originalFetch('/api/auth/status').then(res => res.json()).then(data => {
            if (!data.hasUsers) {
                // Primo avvio: il percorso italiano e' onboarding.html.
                if (!/onboarding\.html$/.test(window.location.pathname)) {
                    window.location.replace('onboarding.html');
                    return;
                }
                showAuthModal('register', true);
            } else {
                const token = sessionStorage.getItem('authToken') || localStorage.getItem('authToken');
                if (!token) {
                    showAuthModal('login');
                } else {
                    revealUI();
                }
            }
        }).catch(err => {
            console.error("Auth status check failed", err);
        });
    });

    // Handle logout
    window.logoutUser = () => {
        originalFetch('/api/auth/logout', { method: 'POST' }).catch(() => {});
        localStorage.removeItem('authToken');
        localStorage.removeItem('rememberUser');
        sessionStorage.removeItem('authToken');
        console.log("[AUTH] Logout executed, tokens and preferences removed.");
        location.reload();
    };
})();
