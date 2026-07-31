document.addEventListener('DOMContentLoaded', () => {
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const settingsBtn = document.getElementById('dd-settings');
    const modal = document.getElementById('settings-modal');
    const closeBtn = document.getElementById('settings-modal-close');
    const saveBtn = document.getElementById('settings-save-btn');
    const msgBox = document.getElementById('settings-message');
    const newPassEl = document.getElementById('set-new-pass');

    const showMsg = (text, isError = true) => {
        msgBox.textContent = text;
        msgBox.style.display = 'block';
        msgBox.style.backgroundColor = isError ? '#fee2e2' : '#dcfce7';
        msgBox.style.color = isError ? '#991b1b' : '#166534';
    };

    /* Password strength meter */
    function checkStrength(val) {
        const wrap = document.getElementById('set-strength-wrap');
        if (!wrap) return;
        if (!val) { wrap.style.display = 'none'; return; }
        wrap.style.display = 'block';

        let score = 0;
        if (val.length >= 8) score++;
        if (/[A-Z]/.test(val)) score++;
        if (/[0-9]/.test(val)) score++;
        if (/[^A-Za-z0-9]/.test(val)) score++;

        const colors = ['#DC2626', '#F97316', '#EAB308', '#22C55E'];
        const labels = ['Weak', 'Fair', 'Good', 'Strong'];

        for (let i = 1; i <= 4; i++) {
            const bar = document.getElementById('set-sb-' + i);
            if (bar) bar.style.background = i <= score ? colors[score - 1] : 'var(--border)';
        }
        const lbl = document.getElementById('set-strength-label');
        if (lbl) {
            lbl.textContent = labels[score - 1] || '';
            lbl.style.color = colors[score - 1] || 'var(--text-light)';
        }
    }

    newPassEl.addEventListener('input', function () {
        checkStrength(this.value);
    });

    settingsBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        msgBox.style.display = 'none';
        document.getElementById('set-curr-pass').value = '';
        document.getElementById('set-new-pass').value = '';
        document.getElementById('set-conf-pass').value = '';
        document.getElementById('set-strength-wrap').style.display = 'none';
        modal.classList.add('open');
        document.getElementById('profile-dropdown').classList.remove('open');
        document.getElementById('profile-btn').setAttribute('aria-expanded', false);
    });

    closeBtn.addEventListener('click', () => {
        modal.classList.remove('open');
    });

    modal.addEventListener('click', (e) => {
        if (e.target === modal) modal.classList.remove('open');
    });

    saveBtn.addEventListener('click', async () => {
        const currPass = document.getElementById('set-curr-pass').value;
        const newPass = document.getElementById('set-new-pass').value;
        const confPass = document.getElementById('set-conf-pass').value;

        /* Client-side password validation */
        if (currPass || newPass || confPass) {
            if (!currPass) { showMsg('Current password is required'); return; }
            if (newPass.length < 8) { showMsg('New password must be at least 8 characters'); return; }
            if (!/[A-Z]/.test(newPass)) { showMsg('Password must contain at least one uppercase letter'); return; }
            if (!/[0-9]/.test(newPass)) { showMsg('Password must contain at least one number'); return; }
            if (!/[^A-Za-z0-9]/.test(newPass)) { showMsg('Password must contain at least one special character'); return; }
            if (newPass !== confPass) { showMsg('Passwords do not match'); return; }
        }

        const data = {
            admin_name: document.getElementById('set-admin-name').value,
            admin_phone: document.getElementById('set-admin-phone').value,
            current_password: currPass,
            new_password: newPass,
            confirm_password: confPass
        };

        saveBtn.disabled = true;
        saveBtn.textContent = 'Saving...';

        try {
            const resp = await fetch('/admin/update_profile', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
                body: JSON.stringify(data)
            });
            const res = await resp.json();

            if (res.success) {
                showMsg(res.message, false);
                setTimeout(() => window.location.reload(), 1000);
            } else {
                showMsg(res.message || 'Update failed');
                saveBtn.disabled = false;
                saveBtn.textContent = 'Save Changes';
            }
        } catch (err) {
            showMsg('Connection error');
            saveBtn.disabled = false;
            saveBtn.textContent = 'Save Changes';
        }
    });
});