/* superadmin-reset.js — Academic Year Reset modal flow */

/* ── Helpers ──────────────────────────────────────────────────────────────── */

function getCsrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content || '';
}

function setModalNumbers(data) {
    const set = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.textContent = val;
    };
    set('modal-promote-count',  data.students_to_promote);
    set('modal-alumni-count',   data.students_to_alumni);
    set('modal-notices-count',  data.notices_to_archive);
    set('modal-invites-count',  data.invite_tokens_to_deactivate);
}

/* ── Modal open / close ───────────────────────────────────────────────────── */

function openResetModal() {
    const previewBtn = document.getElementById('btn-preview-reset');
    if (previewBtn) {
        previewBtn.disabled = true;
        previewBtn.textContent = 'Loading preview…';
    }

    fetch('/superadmin/preview-reset', {
        method: 'GET',
        headers: { 'Accept': 'application/json' }
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) throw new Error(data.message || 'Preview failed');

        // Inject live counts into the modal before opening
        setModalNumbers(data);

        // Reset input state and open
        document.getElementById('reset-confirm-input').value = '';
        document.getElementById('btn-modal-confirm').disabled = true;
        document.getElementById('reset-modal').classList.add('open');
    })
    .catch(err => {
        showToast('Could not load preview: ' + err.message, false);
    })
    .finally(() => {
        if (previewBtn) {
            previewBtn.disabled = false;
            previewBtn.textContent = 'Preview Changes';
        }
    });
}

function closeResetModal() {
    document.getElementById('reset-modal').classList.remove('open');
}

/* ── Confirm-text gate ────────────────────────────────────────────────────── */

function checkResetConfirm(val) {
    document.getElementById('btn-modal-confirm').disabled = val.trim() !== 'CONFIRM RESET';
}

function confirmPreview() {
    closeResetModal();
    document.getElementById('btn-execute-reset').disabled = false;
    document.getElementById('preview-badge').classList.add('show');
}

/* ── Execute reset ────────────────────────────────────────────────────────── */

function executeReset() {
    if (!confirm('FINAL WARNING: This will execute the academic year reset across the entire database. This action cannot be undone. Proceed?')) {
        return;
    }

    const btn = document.getElementById('btn-execute-reset');
    btn.disabled = true;
    btn.textContent = 'Resetting platform…';

    fetch('/superadmin/execute-reset', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify({})
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) throw new Error(data.error || 'Reset failed');
        showToast('Academic Year Reset completed successfully!', true);
        setTimeout(() => window.location.reload(), 2000);
    })
    .catch(err => {
        showToast('Reset failed: ' + err.message, false);
        btn.disabled = false;
        btn.textContent = 'Execute Reset';
    });
}

/* ── Event wiring ─────────────────────────────────────────────────────────── */

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('btn-preview-reset')?.addEventListener('click', openResetModal);
    document.getElementById('btn-execute-reset')?.addEventListener('click', executeReset);
    document.getElementById('btn-modal-cancel')?.addEventListener('click', closeResetModal);
    document.getElementById('btn-modal-confirm')?.addEventListener('click', confirmPreview);

    document.getElementById('reset-confirm-input')?.addEventListener('keyup', function () {
        checkResetConfirm(this.value);
    });

    /* Close modal on overlay click */
    document.getElementById('reset-modal')?.addEventListener('click', (e) => {
        if (e.target === document.getElementById('reset-modal')) closeResetModal();
    });
});
