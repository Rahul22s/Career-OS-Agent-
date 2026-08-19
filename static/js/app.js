/* ============================================================
   CareerOS — Core JavaScript Utilities (app.js)
   ============================================================ */

'use strict';

/* ---------- API Helper ---------- */

/**
 * Universal API request helper wrapping fetch.
 * @param {string} method - HTTP method (GET, POST, PUT, DELETE)
 * @param {string} url - API endpoint
 * @param {object|FormData|null} data - Request body
 * @returns {Promise<object>} - Parsed JSON response
 */
async function api(method, url, data = null) {
  const opts = {
    method: method.toUpperCase(),
    headers: {},
  };

  if (data instanceof FormData) {
    opts.body = data;
    // Let browser set Content-Type with boundary for FormData
  } else if (data !== null && data !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(data);
  }

  try {
    const resp = await fetch(url, opts);

    // Try to parse JSON regardless of status
    let json = null;
    const contentType = resp.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      json = await resp.json();
    }

    if (!resp.ok) {
      const errMsg = (json && json.error) || (json && json.message) || `HTTP ${resp.status}`;
      throw new Error(errMsg);
    }

    return json;
  } catch (err) {
    // Network errors
    if (err.name === 'TypeError' && err.message === 'Failed to fetch') {
      throw new Error('Network error — server may be offline');
    }
    throw err;
  }
}


/* ---------- Toast Notification System ---------- */

const TOAST_ICONS = {
  success: '✅',
  error: '❌',
  warning: '⚠️',
  info: 'ℹ️',
};

const TOAST_DURATION = 5000; // ms

/**
 * Display a toast notification.
 * @param {string} message - Toast message text
 * @param {'success'|'error'|'warning'|'info'} type - Toast type
 * @param {number} duration - Auto-dismiss duration in ms (0 = manual only)
 */
function showToast(message, type = 'info', duration = TOAST_DURATION) {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${TOAST_ICONS[type] || TOAST_ICONS.info}</span>
    <span class="toast-message">${escapeHtml(message)}</span>
    <button class="toast-close" aria-label="Close">✕</button>
  `;

  // Close on click
  const closeBtn = toast.querySelector('.toast-close');
  closeBtn.addEventListener('click', () => removeToast(toast));
  toast.addEventListener('click', (e) => {
    if (e.target !== closeBtn) removeToast(toast);
  });

  container.appendChild(toast);

  // Auto dismiss
  if (duration > 0) {
    setTimeout(() => removeToast(toast), duration);
  }

  return toast;
}

/**
 * Remove a toast with animation.
 * @param {HTMLElement} toast
 */
function removeToast(toast) {
  if (!toast || toast.classList.contains('toast-removing')) return;
  toast.classList.add('toast-removing');
  setTimeout(() => {
    if (toast.parentNode) toast.parentNode.removeChild(toast);
  }, 300);
}


/* ---------- HTML Escape Helper ---------- */

/**
 * Escape HTML special characters to prevent XSS.
 * @param {string} str
 * @returns {string}
 */
function escapeHtml(str) {
  if (str == null) return '';
  const div = document.createElement('div');
  div.textContent = String(str);
  return div.innerHTML;
}


/* ---------- Date Formatting ---------- */

/**
 * Format a date string or Date object into a human-readable form.
 * @param {string|Date} dateInput
 * @param {object} options - Intl.DateTimeFormat options
 * @returns {string}
 */
function formatDate(dateInput, options = {}) {
  if (!dateInput) return '—';
  try {
    const d = new Date(dateInput);
    if (isNaN(d.getTime())) return String(dateInput);

    const defaults = {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      ...options,
    };
    return new Intl.DateTimeFormat('en-US', defaults).format(d);
  } catch {
    return String(dateInput);
  }
}

/**
 * Format a date into relative time (e.g., "2 hours ago").
 * @param {string|Date} dateInput
 * @returns {string}
 */
function timeAgo(dateInput) {
  if (!dateInput) return '—';
  try {
    const d = new Date(dateInput);
    const now = new Date();
    const diffMs = now - d;
    const diffSec = Math.floor(diffMs / 1000);

    if (diffSec < 60) return 'Just now';
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
    if (diffSec < 604800) return `${Math.floor(diffSec / 86400)}d ago`;
    return formatDate(dateInput);
  } catch {
    return '—';
  }
}


/* ---------- Debounce Utility ---------- */

/**
 * Debounce a function call.
 * @param {Function} fn
 * @param {number} delay - Delay in ms
 * @returns {Function}
 */
function debounce(fn, delay = 300) {
  let timer = null;
  return function (...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), delay);
  };
}


/* ---------- Loading State Management ---------- */

/**
 * Show a loading spinner inside a target element.
 * @param {string|HTMLElement} target - Element or selector
 * @param {string} message - Loading message
 */
function showLoading(target, message = 'Loading…') {
  const el = typeof target === 'string' ? document.querySelector(target) : target;
  if (!el) return;
  el.innerHTML = `
    <div class="loading-container">
      <div class="spinner"></div>
      <div class="loading-text">${escapeHtml(message)}</div>
    </div>
  `;
  el.style.display = '';
}

/**
 * Toggle element visibility.
 * @param {string|HTMLElement} target
 * @param {boolean} visible
 */
function toggleVisible(target, visible) {
  const el = typeof target === 'string' ? document.querySelector(target) : target;
  if (!el) return;
  if (visible) {
    el.classList.remove('hidden');
    el.style.display = '';
  } else {
    el.classList.add('hidden');
  }
}

/**
 * Set a button's loading state.
 * @param {HTMLElement} btn
 * @param {boolean} loading
 * @param {string} loadingText
 */
function setBtnLoading(btn, loading, loadingText = 'Processing…') {
  if (!btn) return;
  if (loading) {
    btn._origText = btn.innerHTML;
    btn.innerHTML = loadingText;
    btn.classList.add('loading');
    btn.disabled = true;
  } else {
    btn.innerHTML = btn._origText || btn.innerHTML;
    btn.classList.remove('loading');
    btn.disabled = false;
  }
}


/* ---------- Score Color Helpers ---------- */

/**
 * Get CSS class for a score value.
 * @param {number} score
 * @returns {string} 'score-high', 'score-medium', or 'score-low'
 */
function scoreClass(score) {
  const n = parseFloat(score) || 0;
  if (n >= 80) return 'score-high';
  if (n >= 60) return 'score-medium';
  return 'score-low';
}

/**
 * Get status badge class.
 * @param {string} status
 * @returns {string}
 */
function statusClass(status) {
  const map = {
    new: 'status-new',
    saved: 'status-saved',
    applied: 'status-applied',
    interview: 'status-interview',
    rejected: 'status-rejected',
  };
  return map[(status || '').toLowerCase()] || 'status-new';
}


/* ---------- Modal Helpers ---------- */

/**
 * Open a modal by ID.
 * @param {string} modalId
 */
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.add('active');
  document.body.style.overflow = 'hidden';
}

/**
 * Close a modal by ID.
 * @param {string} modalId
 */
function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.remove('active');
  document.body.style.overflow = '';
}


/* ---------- Counter Animation ---------- */

/**
 * Animate a number counting up.
 * @param {HTMLElement} el - Target element
 * @param {number} target - Target value
 * @param {number} duration - Animation duration in ms
 * @param {string} suffix - Suffix to append (e.g., '%')
 */
function animateCounter(el, target, duration = 1200, suffix = '') {
  if (!el) return;
  const start = 0;
  const startTime = performance.now();

  function update(currentTime) {
    const elapsed = currentTime - startTime;
    const progress = Math.min(elapsed / duration, 1);
    // Ease out cubic
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = Math.round(start + (target - start) * eased);
    el.textContent = current + suffix;
    if (progress < 1) {
      requestAnimationFrame(update);
    }
  }

  requestAnimationFrame(update);
}


/* ---------- Active Nav Highlighting ---------- */

function highlightActiveNav() {
  const path = window.location.pathname;
  const navItems = document.querySelectorAll('.nav-item');

  navItems.forEach((item) => {
    item.classList.remove('active');
    const navPath = item.getAttribute('data-path');

    if (navPath === '/' && path === '/') {
      item.classList.add('active');
    } else if (navPath !== '/' && path.startsWith(navPath)) {
      item.classList.add('active');
    }
  });
}


/* ---------- Mobile Sidebar Toggle ---------- */

function initSidebar() {
  const toggle = document.getElementById('sidebarToggle');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');

  if (!toggle || !sidebar) return;

  toggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
    overlay.classList.toggle('active');
  });

  if (overlay) {
    overlay.addEventListener('click', () => {
      sidebar.classList.remove('open');
      overlay.classList.remove('active');
    });
  }
}


/* ---------- Global Modal Close Handlers ---------- */

function initModals() {
  // Close buttons with data-modal-close attribute
  document.querySelectorAll('[data-modal-close]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const modalId = btn.getAttribute('data-modal-close');
      closeModal(modalId);
    });
  });

  // Close on backdrop click
  document.querySelectorAll('.modal-backdrop').forEach((backdrop) => {
    backdrop.addEventListener('click', (e) => {
      if (e.target === backdrop) {
        closeModal(backdrop.id);
      }
    });
  });

  // Close on Escape key
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-backdrop.active').forEach((backdrop) => {
        closeModal(backdrop.id);
      });
    }
  });
}


/* ---------- Init on DOM Ready ---------- */

document.addEventListener('DOMContentLoaded', () => {
  highlightActiveNav();
  initSidebar();
  initModals();
});
