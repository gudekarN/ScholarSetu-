/* superadmin-navbar.js — Profile dropdown */
function toggleDropdown() {
    document.getElementById('profile-dropdown').classList.toggle('open');
}

document.addEventListener('DOMContentLoaded', () => {
    const profileBtn = document.getElementById('profile-btn');
    if (profileBtn) profileBtn.addEventListener('click', toggleDropdown);

    /* Logout button — POSTs to /auth/logout to clear the session before redirecting */
    const logoutBtn = document.getElementById('sa-logout-btn');
    if (logoutBtn) logoutBtn.addEventListener('click', () => {
        const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
        const loginUrl  = document.querySelector('meta[name="superadmin-login-url"]').getAttribute('content');
        fetch('/auth/logout', {
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken }
        })
        .catch((err) => { console.error('Logout request failed:', err); })
        .finally(() => { window.location.href = loginUrl; });
    });

    /* Close dropdown on outside click */
    document.addEventListener('click', (e) => {
        const wrap = document.querySelector('.profile-wrap');
        if (wrap && !wrap.contains(e.target)) {
            document.getElementById('profile-dropdown').classList.remove('open');
        }
    });
});
