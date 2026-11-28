// Auto-dismiss alerts & global UI helpers
document.addEventListener('DOMContentLoaded', function () {
    setTimeout(function () {
        document.querySelectorAll('.alert-dismissible:not(.alert-permanent)').forEach(function (alert) {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            bsAlert.close();
        });
    }, 5000);

    // Enable Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (el) {
        return new bootstrap.Tooltip(el);
    });
});

// CSRF Token helper
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
const csrfToken = getCookie('csrftoken');

// Sleek Toast notification helper
function showToast(message, type = 'success') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
        container.style.zIndex = '1080';
        document.body.appendChild(container);
    }
    const toastEl = document.createElement('div');
    const bgClass = type === 'danger' ? 'text-bg-danger' : type === 'warning' ? 'text-bg-warning' : 'text-bg-success';
    toastEl.className = `toast align-items-center ${bgClass} border-0 shadow-lg rounded-3`;
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
        <div class="d-flex">
            <div class="toast-body fw-medium"></div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    toastEl.querySelector('.toast-body').textContent = message;
    container.appendChild(toastEl);
    const toast = new bootstrap.Toast(toastEl, { delay: 3000 });
    toast.show();
    toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
}

function copyShareLink(url) {
    const targetUrl = url || window.location.href;
    if (navigator.clipboard) {
        navigator.clipboard.writeText(targetUrl).then(() => showToast('Link copied to clipboard!'));
    } else {
        showToast('Copy failed. Please copy the URL from your address bar.', 'warning');
    }
}

// Like post functionality
function likePost(postId) {
    fetch(`/social/post/${postId}/like/`, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken, 'Content-Type': 'application/json' },
    })
        .then(r => r.json())
        .then(data => {
            const btn = document.getElementById(`like-btn-${postId}`);
            const count = document.getElementById(`like-count-${postId}`);
            if (btn) {
                btn.classList.toggle('text-success', data.liked);
                btn.classList.toggle('fw-bold', data.liked);
            }
            if (count) count.textContent = data.count;
        })
        .catch(() => showToast('Could not update like. Please try again.', 'danger'));
}

// Add comment safely (XSS-safe DOM creation)
function addComment(postId) {
    const input = document.getElementById(`comment-input-${postId}`);
    if (!input || !input.value.trim()) return;
    const formData = new FormData();
    formData.append('comment', input.value.trim());
    formData.append('csrfmiddlewaretoken', csrfToken);
    fetch(`/social/post/${postId}/comment/`, { method: 'POST', body: formData })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                const list = document.getElementById(`comments-list-${postId}`) || document.getElementById(`comments-${postId}`);
                if (list) {
                    const row = document.createElement('div');
                    row.className = 'd-flex gap-2 mb-2 align-items-start';

                    const avatar = document.createElement('div');
                    avatar.className = 'rounded-circle bg-success bg-opacity-10 text-success d-flex align-items-center justify-content-center fw-bold';
                    avatar.style.cssText = 'width:32px;height:32px;font-size:0.8rem;flex-shrink:0';
                    avatar.textContent = (data.user || 'U').charAt(0).toUpperCase();

                    const bubble = document.createElement('div');
                    bubble.className = 'bg-light rounded-3 px-3 py-2 flex-grow-1';

                    const authorEl = document.createElement('div');
                    authorEl.className = 'fw-semibold small';
                    authorEl.textContent = data.user;

                    const textEl = document.createElement('div');
                    textEl.className = 'small text-secondary';
                    textEl.textContent = data.comment;

                    bubble.appendChild(authorEl);
                    bubble.appendChild(textEl);
                    row.appendChild(avatar);
                    row.appendChild(bubble);
                    list.appendChild(row);
                }
                input.value = '';
                const countEl = document.getElementById(`comment-count-${postId}`);
                if (countEl) countEl.textContent = data.count;
            }
        })
        .catch(() => showToast('Could not post comment. Please try again.', 'danger'));
}

// Validate coupon
function validateCoupon() {
    const code = document.getElementById('coupon_code')?.value?.trim();
    const amount = parseFloat(document.getElementById('cart_total')?.value || 0);
    const msg = document.getElementById('coupon-message');
    const discountEl = document.getElementById('discount_amount');
    const totalEl = document.getElementById('final_total');
    if (!code) {
        if (msg) {
            msg.textContent = 'Please enter a coupon code.';
            msg.className = 'text-warning small mt-1';
        }
        return;
    }
    const formData = new FormData();
    formData.append('code', code);
    formData.append('amount', amount);
    formData.append('csrfmiddlewaretoken', csrfToken);
    fetch('/products/validate-coupon/', { method: 'POST', body: formData })
        .then(r => r.json())
        .then(data => {
            if (msg) {
                msg.textContent = data.message;
                msg.className = data.valid ? 'text-success small mt-1 fw-semibold' : 'text-danger small mt-1';
            }
            if (data.valid) {
                if (discountEl) discountEl.textContent = '৳' + Number(data.discount).toFixed(2);
                if (totalEl) totalEl.textContent = '৳' + Math.max(0, amount - data.discount).toFixed(2);
            } else {
                if (discountEl) discountEl.textContent = '৳0.00';
                if (totalEl) totalEl.textContent = '৳' + amount.toFixed(2);
            }
        })
        .catch(() => showToast('Unable to validate coupon right now.', 'danger'));
}
