/**
 * STUDYPLAN - JAVASCRIPT MICRO-INTERACTIONS & CONTROLLER
 * Minimalist, Fast, Intuitive Student App Experience
 */

function runMainAppInit() {
    initThemeToggle();
    initNotificationDropdown();
    initSliderHandlers();
    initChecklistHandlers();
    initQuickAddHandler();
    initInstantNavigation();
    initQuickSearchShortcut();
    initPomodoroTimer();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', runMainAppInit);
} else {
    runMainAppInit();
}

/* ==========================================================================
   0. SHARED HELPERS (ESCAPE HTML, UNIFIED CONFIRM MODAL, MOBILE SIDEBAR)
   ========================================================================== */
window.escapeHtml = function(text) {
    if (text === null || text === undefined) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
};

window.toggleMobileSidebar = function(forceState) {
    const sidebar = document.getElementById('appSidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    if (!sidebar) return;
    const willShow = typeof forceState === 'boolean' ? forceState : !sidebar.classList.contains('show');
    sidebar.classList.toggle('show', willShow);
    if (backdrop) {
        backdrop.classList.toggle('show', willShow);
    }
};

window.showConfirmModal = function(options) {
    const opts = options || {};
    const title = opts.title || 'Xác nhận thao tác?';
    const message = opts.message || 'Bạn có chắc chắn muốn thực hiện thao tác này không?';
    const confirmText = opts.confirmText || 'Xác nhận';
    const variant = opts.variant || 'danger'; // danger | primary | warning
    const iconClass = opts.iconClass || (variant === 'danger' ? 'bi-trash3-fill' : 'bi-question-circle-fill');
    const onConfirm = opts.onConfirm;

    const modalEl = document.getElementById('modalXacNhanXoa');
    if (!modalEl || typeof bootstrap === 'undefined') {
        if (typeof onConfirm === 'function') onConfirm();
        return;
    }

    const titleEl = document.getElementById('xacNhanXoaTieuDe');
    const descEl = document.getElementById('xacNhanXoaMoTa');
    const btnOk = document.getElementById('btnDongYXoa');
    const iconWrap = document.getElementById('xacNhanIconWrap');
    const iconEl = document.getElementById('xacNhanIcon');

    if (titleEl) titleEl.textContent = title;
    if (descEl) descEl.textContent = message;
    if (iconWrap) {
        iconWrap.className = `d-inline-flex align-items-center justify-content-center bg-${variant}-subtle text-${variant} rounded-circle mb-3`;
    }
    if (iconEl) {
        iconEl.className = `bi ${iconClass} fs-4`;
    }
    if (btnOk) {
        btnOk.textContent = confirmText;
        btnOk.className = `btn btn-sm btn-${variant} rounded-pill w-50 fw-semibold`;
        btnOk.onclick = async function() {
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();
            if (typeof onConfirm === 'function') {
                await onConfirm();
            }
        };
    }

    const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
    modal.show();
};

window.confirmDialog = function(optionsOrTitle, message, onConfirm, variant = 'danger') {
    if (typeof optionsOrTitle === 'object' && optionsOrTitle !== null) {
        return window.showConfirmModal(optionsOrTitle);
    }
    return window.showConfirmModal({
        title: optionsOrTitle || 'Xác nhận thao tác?',
        message: message || 'Bạn có chắc chắn muốn thực hiện thao tác này không?',
        confirmText: 'Xác nhận',
        variant: variant,
        onConfirm: onConfirm
    });
};

window.chonAvatarNhanh = async function(avatarUrl) {
    try {
        const resp = await fetch('/api/user/avatar/select', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ avatar_url: avatarUrl })
        });
        if (resp.ok) {
            const data = await resp.json();
            showToast('Đã chọn ảnh đại diện mới thành công.', 'success');
            // Cập nhật tất cả ảnh đại diện trên giao diện
            document.querySelectorAll('#userCurrentAvatarImg, .user-mini-badge img').forEach(el => {
                if (el.tagName === 'IMG') {
                    el.src = data.avatar_url;
                    el.style.display = 'block';
                }
            });
            document.querySelectorAll('.user-mini-badge .position-relative').forEach(badge => {
                let img = badge.querySelector('img');
                const initial = badge.querySelector('.avatar-initials:not(img)');
                if (!img) {
                    img = document.createElement('img');
                    img.className = 'avatar-initials flex-shrink-0';
                    img.style.cssText = 'width: 38px; height: 38px; object-fit: cover; border-radius: 12px; border: 2px solid var(--bg-surface); box-shadow: 0 2px 6px rgba(0,0,0,0.08);';
                    img.alt = 'Avatar';
                    badge.prepend(img);
                }
                img.src = data.avatar_url;
                img.style.display = 'block';
                if (initial) initial.style.display = 'none';
            });
            const chatWrapper = document.getElementById('userProfileAvatarWrapper');
            if (chatWrapper) {
                let img = chatWrapper.querySelector('img');
                const initial = document.getElementById('userDefaultAvatarInitial');
                if (!img) {
                    img = document.createElement('img');
                    img.id = 'userCurrentAvatarImg';
                    img.style.cssText = 'width: 100%; height: 100%; object-fit: cover;';
                    chatWrapper.prepend(img);
                }
                img.src = data.avatar_url;
                img.style.display = 'block';
                if (initial) initial.style.display = 'none';
            }
            document.querySelectorAll('.avatar-choice-item').forEach(el => {
                el.classList.toggle('active', el.getAttribute('data-url') === avatarUrl);
            });
            const modalEl = document.getElementById('modalChonAvatar');
            if (modalEl && typeof bootstrap !== 'undefined') {
                const m = bootstrap.Modal.getInstance(modalEl);
                if (m) m.hide();
            }
        } else {
            showToast('Không thể cập nhật ảnh đại diện.', 'danger');
        }
    } catch (e) {
        showToast('Lỗi kết nối máy chủ.', 'danger');
    }
};

window.setDashboardCover = function(coverUrl) {
    const img = document.getElementById('dashboardCoverImg');
    if (img) {
        img.style.opacity = '0.35';
        setTimeout(() => {
            img.src = coverUrl;
            img.style.opacity = '1';
        }, 140);
    }
    try {
        localStorage.setItem('studyplan_dashboard_cover', coverUrl);
    } catch (e) {}
};

window.extractApiError = async function(resp, fallbackMsg) {
    let errorMsg = fallbackMsg || 'Thao tác thất bại';
    try {
        const err = await resp.json();
        if (Array.isArray(err.detail)) {
            errorMsg = err.detail.map(d => d.msg || d).join(', ');
        } else if (typeof err.detail === 'string') {
            errorMsg = err.detail;
        }
    } catch (_) {
        try {
            const txt = await resp.text();
            if (txt) errorMsg = txt;
        } catch (__) {}
    }
    return errorMsg;
};

/* ==========================================================================
   1. DARK / LIGHT / SYSTEM MODE THEME CONTROLLER
   ========================================================================== */
function initThemeToggle() {
    const savedMode = localStorage.getItem('studyplan-theme') || 'light';
    if (typeof window.applyTheme === 'function') {
        window.applyTheme(savedMode);
    }
}

window.getThemeChartColors = function() {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    return {
        isDark,
        primary: isDark ? '#818CF8' : '#4F46E5',
        primarySoft: isDark ? 'rgba(129, 140, 248, 0.80)' : 'rgba(79, 70, 229, 0.86)',
        success: isDark ? '#34D399' : '#10B981',
        warning: isDark ? '#FBBF24' : '#F59E0B',
        danger: isDark ? '#F87171' : '#EF4444',
        sky: isDark ? '#38BDF8' : '#0EA5E9',
        muted: isDark ? '#64748B' : '#CBD5E1',
        tick: isDark ? '#A7B2C2' : '#64748B',
        grid: isDark ? 'rgba(148, 163, 184, 0.16)' : 'rgba(226, 232, 240, 0.9)',
        surface: isDark ? '#111827' : '#FFFFFF',
        text: isDark ? '#F1F5F9' : '#0F172A',
        border: isDark ? 'rgba(148, 163, 184, 0.18)' : '#E2E8F0'
    };
};

if (typeof window.applyTheme !== 'function') {
    window.applyTheme = function(theme) {
        const targetTheme = (theme === 'dark') ? 'dark' : 'light';
        document.documentElement.setAttribute('data-theme', targetTheme);
        document.documentElement.setAttribute('data-bs-theme', targetTheme);
    };
}

if (typeof window.toggleAppTheme !== 'function') {
    window.toggleAppTheme = function(e) {
        if (e && e.stopPropagation) e.stopPropagation();
        if (e && e.preventDefault) e.preventDefault();
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
        const nextTheme = currentTheme === 'dark' ? 'light' : 'dark';
        window.applyTheme(nextTheme);
        try { localStorage.setItem('studyplan-theme', nextTheme); } catch (err) {}
    };
}

/* ==========================================================================
   2. WEB AUDIO CHIME & CELEBRATION EFFECTS
   ========================================================================== */
function playDingSound() {
    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;
        const ctx = new AudioContext();

        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.type = 'sine';
        osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
        osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.08); // A5

        gain.gain.setValueAtTime(0.3, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start();
        osc.stop(ctx.currentTime + 0.6);
    } catch (e) {
        console.warn('Audio Context error:', e);
    }
}

function triggerCelebrationConfetti() {
    playDingSound();
    if (typeof confetti === 'function') {
        confetti({
            particleCount: 70,
            spread: 60,
            origin: { y: 0.7 },
            colors: ['#6366f1', '#10b981', '#f59e0b', '#f43f5e', '#0ea5e9']
        });
    }
}

/* ==========================================================================
   3. QUICK-ADD TASK HANDLER (1-CLICK & ENTER KEY, NO FULL PAGE RELOAD)
   ========================================================================== */
function initQuickAddHandler() {
    const input = document.getElementById('quickTaskTitle');
    const courseSelect = document.getElementById('quickTaskCourse');
    const btn = document.getElementById('quickTaskBtn');

    if (!input || !btn) return;

    const executeAdd = async () => {
        const rawTitle = input.value.trim();
        if (!rawTitle) {
            input.focus();
            return;
        }

        let course = courseSelect ? courseSelect.value : '';
        if (!course && courseSelect && courseSelect.options.length > 0) {
            course = courseSelect.options[0].value;
        }

        const lowerTitle = rawTitle.toLowerCase();
        const targetDate = new Date();

        if (lowerTitle.includes('hôm nay')) {
            targetDate.setHours(23, 59, 0, 0);
        } else if (lowerTitle.includes('ngày mai')) {
            targetDate.setDate(targetDate.getDate() + 1);
            targetDate.setHours(23, 59, 0, 0);
        } else if (lowerTitle.includes('3 ngày')) {
            targetDate.setDate(targetDate.getDate() + 3);
            targetDate.setHours(23, 59, 0, 0);
        } else if (lowerTitle.includes('1 tuần') || lowerTitle.includes('tuần tới')) {
            targetDate.setDate(targetDate.getDate() + 7);
            targetDate.setHours(23, 59, 0, 0);
        } else {
            targetDate.setHours(23, 59, 0, 0);
        }

        const yyyy = targetDate.getFullYear();
        const mm = String(targetDate.getMonth() + 1).padStart(2, '0');
        const dd = String(targetDate.getDate()).padStart(2, '0');
        const hh = String(targetDate.getHours()).padStart(2, '0');
        const min = String(targetDate.getMinutes()).padStart(2, '0');
        const ss = String(targetDate.getSeconds()).padStart(2, '0');
        const deadlineLocal = `${yyyy}-${mm}-${dd}T${hh}:${min}:${ss}`;

        const defaultCourse = (courseSelect && courseSelect.options.length > 0) ? courseSelect.options[0].value : 'POL703';

        try {
            btn.disabled = true;
            btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>';

            const resp = await fetch('/api/tasks', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    ten_nhiem_vu: rawTitle,
                    ma_hp: course || defaultCourse,
                    deadline: deadlineLocal,
                    muc_uu_tien: 'Trung bình',
                    phan_tram: 0,
                    loai_muc: window.DEFAULT_LOAI_MUC || 'NHIEM_VU'
                })
            });

            if (resp.ok) {
                const taskData = await resp.json();
                input.value = '';
                showToast('Đã thêm bài tập mới thành công.', 'success');
                if (typeof window.onTaskQuickAdded === 'function') {
                    window.onTaskQuickAdded(taskData);
                }
            } else {
                const errorMsg = await window.extractApiError(resp, 'Không thể thêm nhiệm vụ');
                showToast(errorMsg, 'danger');
            }
        } catch (e) {
            showToast('Lỗi kết nối máy chủ', 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="bi bi-plus-lg"></i> Thêm nhanh';
        }
    };

    btn.addEventListener('click', executeAdd);
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            executeAdd();
        }
    });
}

function moModalThemNhiemVuNhanh() {
    const modalEl = document.getElementById('addTaskModal');
    if (modalEl) {
        const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
        modal.show();
    } else {
        window.location.href = '/tasks';
    }
}

/* Helper: Di chuyển thẻ nhiệm vụ xuống cuối danh sách */
function moveTaskElementToBottom(element) {
    if (!element || !element.parentElement || !element.isConnected) return;
    const parent = element.parentElement;
    element.style.transition = 'all 0.35s cubic-bezier(0.4, 0, 0.2, 1)';
    element.style.opacity = '0.5';
    element.style.transform = 'translateY(10px) scale(0.99)';
    setTimeout(() => {
        if (!element.isConnected || element.parentElement !== parent) return;
        parent.appendChild(element);
        element.classList.add('task-card-completed');
        element.style.transform = 'none';
        element.style.opacity = '';
    }, 200);
}

/* ==========================================================================
   4. CHECKLIST CIRCLE & SLIDER HANDLERS (OPTIMISTIC UI, NO RELOAD)
   ========================================================================== */
function applyOptimisticTaskUI(taskId, pct) {
    const circle = document.querySelector(`.task-checkbox-circle[data-task-id="${taskId}"]`);
    const titleEl = document.getElementById(`task-title-${taskId}`);
    const listCard = document.getElementById(`task-card-${taskId}`);

    document.querySelectorAll(`.task-progress-slider[data-task-id="${taskId}"]`).forEach(s => {
        s.value = pct;
        window.updateSliderTrack(s);
    });
    document.querySelectorAll(`[id="slider-val-${taskId}"], .slider-val-${taskId}`).forEach(el => {
        el.innerText = `${pct}%`;
    });

    if (circle) {
        if (pct === 100) {
            circle.classList.add('checked');
            circle.innerHTML = '<i class="bi bi-check-lg" style="font-size: 0.75rem;"></i>';
        } else {
            circle.classList.remove('checked');
            circle.innerHTML = '';
        }
    }
    if (titleEl) {
        titleEl.classList.toggle('completed', pct === 100);
    }
    if (listCard) {
        if (pct === 100) {
            moveTaskElementToBottom(listCard);
        } else {
            listCard.classList.remove('task-card-completed');
        }
    }
}

function bindChecklistElement(circle) {
    if (!circle || circle.dataset.bound === '1') return;
    circle.dataset.bound = '1';

    circle.addEventListener('click', async (e) => {
        e.stopPropagation();
        const taskId = circle.dataset.taskId;
        if (!taskId) return;

        const wasCompleted = circle.classList.contains('checked');
        const sliderEl = document.querySelector(`.task-progress-slider[data-task-id="${taskId}"]`);
        const prevPct = sliderEl ? parseInt(sliderEl.value, 10) : (wasCompleted ? 100 : 0);
        const newPercentage = wasCompleted ? 0 : 100;

        // Optimistic UI update
        applyOptimisticTaskUI(taskId, newPercentage);
        if (newPercentage === 100) {
            triggerCelebrationConfetti();
            showToast('Hoàn thành 100%! Tiến độ đã được cập nhật.', 'success');
        }

        try {
            const resp = await fetch(`/api/tasks/${taskId}/progress`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ phan_tram: newPercentage })
            });

            if (resp.ok) {
                const taskData = await resp.json();
                applyOptimisticTaskUI(taskId, taskData.phan_tram);
                if (typeof window.onTaskProgressUpdated === 'function') {
                    window.onTaskProgressUpdated(taskData);
                }
            } else {
                applyOptimisticTaskUI(taskId, prevPct);
                const err = await window.extractApiError(resp, 'Không thể cập nhật tiến độ');
                showToast(err, 'danger');
            }
        } catch (err) {
            applyOptimisticTaskUI(taskId, prevPct);
            showToast('Lỗi kết nối máy chủ', 'danger');
        }
    });
}

function bindSliderElement(slider) {
    if (!slider) return;
    window.updateSliderTrack(slider);
    if (slider.dataset.bound === '1') return;
    slider.dataset.bound = '1';

    let lastCommitted = parseInt(slider.value, 10) || 0;

    slider.addEventListener('input', (e) => {
        window.updateSliderTrack(e.target);
        const taskId = e.target.dataset.taskId;
        document.querySelectorAll(`[id="slider-val-${taskId}"], .slider-val-${taskId}`).forEach(el => {
            el.innerText = `${e.target.value}%`;
        });
    });

    slider.addEventListener('change', async (e) => {
        window.updateSliderTrack(e.target);
        const taskId = e.target.dataset.taskId;
        const val = parseInt(e.target.value, 10);
        const prevVal = lastCommitted;

        // Optimistic UI
        applyOptimisticTaskUI(taskId, val);
        if (val === 100 && prevVal < 100) {
            triggerCelebrationConfetti();
            showToast('Hoàn thành 100%! Tiến độ đã được cập nhật.', 'success');
        }

        try {
            const resp = await fetch(`/api/tasks/${taskId}/progress`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ phan_tram: val })
            });

            if (resp.ok) {
                const taskData = await resp.json();
                lastCommitted = taskData.phan_tram;
                applyOptimisticTaskUI(taskId, taskData.phan_tram);
                if (typeof window.onTaskProgressUpdated === 'function') {
                    window.onTaskProgressUpdated(taskData);
                }
            } else {
                applyOptimisticTaskUI(taskId, prevVal);
                const err = await window.extractApiError(resp, 'Lỗi cập nhật tiến độ');
                showToast(err, 'danger');
            }
        } catch (err) {
            applyOptimisticTaskUI(taskId, prevVal);
            showToast('Lỗi cập nhật tiến độ', 'danger');
        }
    });
}

window.bindTaskInteractiveHandlers = function(root) {
    const scope = root || document;
    scope.querySelectorAll('.task-checkbox-circle[data-task-id]').forEach(bindChecklistElement);
    scope.querySelectorAll('.task-progress-slider').forEach(bindSliderElement);
};

function initChecklistHandlers() {
    document.querySelectorAll('.task-checkbox-circle[data-task-id]').forEach(bindChecklistElement);
}

/* ==========================================================================
   5. SLIDER PROGRESS BAR HANDLER & DYNAMIC TRACK FILL
   ========================================================================== */
window.updateSliderTrack = function(slider) {
    if (!slider) return;
    const val = parseFloat(slider.value) || 0;
    const min = parseFloat(slider.min) || 0;
    const max = parseFloat(slider.max) || 100;
    const pct = Math.min(100, Math.max(0, ((val - min) / (max - min)) * 100));
    slider.style.background = `linear-gradient(to right, var(--primary) 0%, var(--primary) ${pct}%, var(--bg-surface-subtle) ${pct}%, var(--bg-surface-subtle) 100%)`;
};

window.updateAllSliderTracks = function() {
    document.querySelectorAll('.custom-range-slider').forEach(slider => {
        window.updateSliderTrack(slider);
    });
};

function initSliderHandlers() {
    window.updateAllSliderTracks();
    document.querySelectorAll('.task-progress-slider').forEach(bindSliderElement);

    const editSlider = document.getElementById('edit_phan_tram');
    if (editSlider) {
        window.updateSliderTrack(editSlider);
        editSlider.addEventListener('input', (e) => {
            window.updateSliderTrack(e.target);
            const valDisplay = document.getElementById('edit_slider_val');
            if (valDisplay) valDisplay.innerText = `${e.target.value}%`;
        });
    }
}

/* ==========================================================================
   6. NOTIFICATION SYSTEM (SYNCED WITH /api/notifications/mark-read & /api/notifications/read)
   ========================================================================== */
function initNotificationDropdown() {
    const markReadBtn = document.getElementById('btnMarkNotificationsRead');
    if (markReadBtn) {
        markReadBtn.addEventListener('click', async () => {
            try {
                let resp = await fetch('/api/notifications/mark-read', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({})
                });
                if (!resp.ok) {
                    resp = await fetch('/api/notifications/read', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({})
                    });
                }
                if (resp.ok) {
                    const badge = document.getElementById('notifUnreadBadge');
                    if (badge) badge.remove();
                    const bell = document.querySelector('.bi-bell.anim-bell-ring');
                    if (bell) bell.classList.remove('anim-bell-ring', 'text-danger');
                    const listGroup = markReadBtn.closest('.dropdown-menu')?.querySelector('.list-group');
                    if (listGroup) {
                        listGroup.innerHTML = `
                            <div class="p-4 text-center text-muted">
                                <i class="bi bi-check2-all text-success fs-3 d-block mb-1"></i>
                                <span class="small">Không có lời nhắc nào chưa đọc!</span>
                            </div>
                        `;
                    }
                    markReadBtn.remove();
                    showToast('Đã đánh dấu đọc tất cả thông báo', 'info');
                }
            } catch (e) {
                console.error(e);
            }
        });
    }
}

/* ==========================================================================
   7. TOAST NOTIFICATIONS
   ========================================================================== */
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-modern-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-modern-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    const bgClass = type === 'success' ? 'bg-success text-white' :
                    type === 'danger' ? 'bg-danger text-white' :
                    type === 'warning' ? 'bg-warning text-dark' : 'bg-dark text-white';

    toast.className = `p-3 rounded-4 shadow-lg d-flex align-items-center gap-2 ${bgClass}`;
    toast.style.minWidth = '280px';
    toast.style.fontSize = '0.86rem';
    toast.style.fontWeight = '600';
    toast.style.animation = 'fadeInUp 0.3s ease';

    const icon = type === 'success' ? 'bi-check-circle-fill' :
                 type === 'danger' ? 'bi-exclamation-triangle-fill' :
                 type === 'warning' ? 'bi-bell-fill' : 'bi-info-circle-fill';

    toast.innerHTML = `
        <i class="bi ${icon} fs-5"></i>
        <span class="flex-grow-1">${window.escapeHtml(message)}</span>
        <button type="button" class="btn-close ${type === 'warning' ? '' : 'btn-close-white'} ms-2" style="font-size: 0.65rem;" onclick="this.parentElement.remove()"></button>
    `;

    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(10px)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

/* ==========================================================================
   8. INSTANT HOVER PREFETCH & TOP PROGRESS BAR
   ========================================================================== */
function initInstantNavigation() {
    const prefetched = new Set();
    let hoverTimer = null;

    let bar = document.getElementById('spTopProgress');
    if (!bar) {
        bar = document.createElement('div');
        bar.id = 'spTopProgress';
        document.body.appendChild(bar);
    }

    const prefetchHref = (href) => {
        if (!href || prefetched.has(href)) return;
        prefetched.add(href);
        const link = document.createElement('link');
        link.rel = 'prefetch';
        link.as = 'document';
        link.href = href;
        document.head.appendChild(link);
    };

    document.querySelectorAll('.app-sidebar a.nav-item-link, .mobile-bottom-nav a.mobile-nav-item').forEach(a => {
        const href = a.getAttribute('href');
        if (!href || !href.startsWith('/') || href === '/logout') return;

        a.addEventListener('pointerenter', () => {
            clearTimeout(hoverTimer);
            hoverTimer = setTimeout(() => prefetchHref(href), 60);
        }, { passive: true });

        a.addEventListener('pointerleave', () => {
            clearTimeout(hoverTimer);
        }, { passive: true });

        a.addEventListener('click', (e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
            bar.style.opacity = '1';
            bar.style.width = '72%';
        });
    });

    window.addEventListener('pageshow', () => {
        bar.style.opacity = '0';
        bar.style.width = '0';
    });
}

/* ==========================================================================
   9. GLOBAL QUICK SEARCH (CTRL + K)
   ========================================================================== */
let quickSearchTimer = null;

window.openQuickSearchModal = function() {
    const modalEl = document.getElementById('modalQuickSearch');
    if (!modalEl || typeof bootstrap === 'undefined') return;
    const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
    modal.show();
    setTimeout(() => {
        const inp = document.getElementById('quickSearchInput');
        if (inp) {
            inp.focus();
            inp.select();
            runQuickSearch(inp.value);
        }
    }, 180);
};

async function runQuickSearch(query) {
    const box = document.getElementById('quickSearchResults');
    if (!box) return;

    box.innerHTML = `
        <div class="p-2">
            <div class="skeleton skeleton-line" style="width: 60%;"></div>
            <div class="skeleton skeleton-line" style="width: 90%;"></div>
            <div class="skeleton skeleton-line" style="width: 75%;"></div>
        </div>
    `;

    try {
        const resp = await fetch(`/api/search?q=${encodeURIComponent(query || '')}`);
        if (!resp.ok) {
            box.innerHTML = '<div class="text-center text-muted small py-3">Không thể tìm kiếm lúc này.</div>';
            return;
        }
        const data = await resp.json();
        const sections = [];

        if (data.tasks && data.tasks.length > 0) {
            sections.push(`
                <div class="text-muted fw-bold px-2 mb-1" style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em;">Bài tập & Nhiệm vụ</div>
                ${data.tasks.map(item => `
                    <a href="${window.escapeHtml(item.url)}" class="cmdk-result-item">
                        <i class="bi bi-check2-circle text-primary fs-5"></i>
                        <div class="overflow-hidden flex-grow-1">
                            <div class="fw-semibold text-truncate small">${window.escapeHtml(item.title)}</div>
                            <div class="text-muted text-truncate" style="font-size: 0.72rem;">${window.escapeHtml(item.subtitle)}</div>
                        </div>
                        <i class="bi bi-arrow-return-left text-muted small"></i>
                    </a>
                `).join('')}
            `);
        }

        if (data.courses && data.courses.length > 0) {
            sections.push(`
                <div class="text-muted fw-bold px-2 mt-2 mb-1" style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em;">Học phần</div>
                ${data.courses.map(item => `
                    <a href="${window.escapeHtml(item.url)}" class="cmdk-result-item">
                        <i class="bi bi-book text-success fs-5"></i>
                        <div class="overflow-hidden flex-grow-1">
                            <div class="fw-semibold text-truncate small">${window.escapeHtml(item.title)}</div>
                            <div class="text-muted text-truncate" style="font-size: 0.72rem;">${window.escapeHtml(item.subtitle)}</div>
                        </div>
                        <i class="bi bi-arrow-return-left text-muted small"></i>
                    </a>
                `).join('')}
            `);
        }

        if (data.schedules && data.schedules.length > 0) {
            sections.push(`
                <div class="text-muted fw-bold px-2 mt-2 mb-1" style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em;">Lịch học sắp tới</div>
                ${data.schedules.map(item => `
                    <a href="${window.escapeHtml(item.url)}" class="cmdk-result-item">
                        <i class="bi bi-calendar3 text-warning fs-5"></i>
                        <div class="overflow-hidden flex-grow-1">
                            <div class="fw-semibold text-truncate small">${window.escapeHtml(item.title)}</div>
                            <div class="text-muted text-truncate" style="font-size: 0.72rem;">${window.escapeHtml(item.subtitle)}</div>
                        </div>
                        <i class="bi bi-arrow-return-left text-muted small"></i>
                    </a>
                `).join('')}
            `);
        }

        if (sections.length === 0) {
            box.innerHTML = '<div class="text-center text-muted small py-4">Không tìm thấy kết quả phù hợp.</div>';
        } else {
            box.innerHTML = sections.join('');
        }
    } catch (e) {
        box.innerHTML = '<div class="text-center text-muted small py-3">Lỗi kết nối máy chủ.</div>';
    }
}

function initQuickSearchShortcut() {
    const inp = document.getElementById('quickSearchInput');
    if (inp) {
        inp.addEventListener('input', () => {
            clearTimeout(quickSearchTimer);
            quickSearchTimer = setTimeout(() => runQuickSearch(inp.value), 180);
        });
        inp.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                const firstLink = document.querySelector('#quickSearchResults .cmdk-result-item');
                if (firstLink) {
                    e.preventDefault();
                    window.location.href = firstLink.getAttribute('href');
                }
            }
        });
    }

    document.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
            if (!document.getElementById('modalQuickSearch')) return;
            e.preventDefault();
            window.openQuickSearchModal();
        }
    });
}

/* ==========================================================================
   10. POMODORO FOCUS TIMER (25m FOCUS / 5m BREAK, PERSISTED ACROSS PAGES)
   ========================================================================== */
const POMODORO_KEY = 'studyplan_pomodoro_state_v1';
let pomoInterval = null;
let pomoState = {
    mode: 'FOCUS', // 'FOCUS' (25m) | 'BREAK' (5m)
    remainingSec: 25 * 60,
    running: false,
    endAt: null,
    taskId: ''
};

function loadPomodoroState() {
    try {
        const raw = localStorage.getItem(POMODORO_KEY);
        if (!raw) return;
        const parsed = JSON.parse(raw);
        pomoState = Object.assign(pomoState, parsed);
        if (pomoState.running && pomoState.endAt) {
            const left = Math.ceil((pomoState.endAt - Date.now()) / 1000);
            if (left > 0) {
                pomoState.remainingSec = left;
            } else {
                pomoState.running = false;
                pomoState.endAt = null;
                pomoState.remainingSec = pomoState.mode === 'FOCUS' ? 25 * 60 : 5 * 60;
            }
        }
    } catch (_) {}
}

function savePomodoroState() {
    try {
        localStorage.setItem(POMODORO_KEY, JSON.stringify(pomoState));
    } catch (_) {}
}

function formatSecMMSS(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function renderPomodoroUI() {
    const topDisplay = document.getElementById('pomodoroDisplay');
    const largeDisplay = document.getElementById('pomodoroLargeDisplay');
    const topBtn = document.getElementById('pomodoroTopbarBtn');
    const toggleBtn = document.getElementById('pomoToggleBtn');
    const focusBtn = document.getElementById('pomoModeFocusBtn');
    const breakBtn = document.getElementById('pomoModeBreakBtn');
    const modeLabel = document.getElementById('pomodoroModeLabel');
    const iconEl = document.getElementById('pomodoroTopbarIcon');

    const text = formatSecMMSS(pomoState.remainingSec);
    if (topDisplay) topDisplay.textContent = text;
    if (largeDisplay) largeDisplay.textContent = text;

    if (topBtn) {
        topBtn.classList.toggle('running', pomoState.running);
        topBtn.classList.toggle('on-break', pomoState.mode === 'BREAK');
    }
    if (iconEl) {
        iconEl.className = pomoState.mode === 'BREAK'
            ? 'bi bi-cup-hot text-success'
            : (pomoState.running ? 'bi bi-stopwatch-fill text-primary' : 'bi bi-stopwatch text-primary');
    }
    if (toggleBtn) {
        toggleBtn.innerHTML = pomoState.running
            ? '<i class="bi bi-pause-fill me-1"></i>Tạm dừng'
            : '<i class="bi bi-play-fill me-1"></i>Bắt đầu';
    }
    if (focusBtn && breakBtn) {
        focusBtn.classList.toggle('active', pomoState.mode === 'FOCUS');
        breakBtn.classList.toggle('active', pomoState.mode === 'BREAK');
    }
    if (modeLabel) {
        modeLabel.textContent = pomoState.mode === 'FOCUS'
            ? 'Phiên học tập trung (25 phút)'
            : 'Nghỉ giải lao ngắn (5 phút)';
    }
}

function updatePomodoroBadges(count) {
    const b1 = document.getElementById('pomodoroTodayBadge');
    const b2 = document.getElementById('pomodoroDropdownCount');
    if (b1) b1.textContent = `${count} phiên`;
    if (b2) b2.textContent = `Hôm nay: ${count} phiên`;
}

async function finishPomodoroSession() {
    pomoState.running = false;
    pomoState.endAt = null;
    clearInterval(pomoInterval);
    pomoInterval = null;

    playDingSound();
    const finishedMode = pomoState.mode;
    const durationMin = finishedMode === 'FOCUS' ? 25 : 5;

    try {
        const resp = await fetch('/api/pomodoro/complete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                ma_nhiem_vu: pomoState.taskId ? parseInt(pomoState.taskId, 10) : null,
                thoi_luong_phut: durationMin,
                loai_phien: finishedMode
            })
        });
        if (resp.ok) {
            const data = await resp.json();
            const cnt = data.today_count || 0;
            updatePomodoroBadges(cnt);
            try {
                sessionStorage.setItem('sp_pomo_today', JSON.stringify({ count: cnt, ts: Date.now() }));
            } catch (_) {}
        }
    } catch (_) {}

    if (finishedMode === 'FOCUS') {
        showToast('Hoàn thành phiên tập trung 25 phút! Chuyển sang 5 phút nghỉ.', 'success');
        pomoState.mode = 'BREAK';
        pomoState.remainingSec = 5 * 60;
    } else {
        showToast('Hết giờ nghỉ 5 phút! Sẵn sàng cho phiên học tiếp theo.', 'info');
        pomoState.mode = 'FOCUS';
        pomoState.remainingSec = 25 * 60;
    }

    savePomodoroState();
    renderPomodoroUI();
}

function startPomodoroTick() {
    if (pomoInterval) clearInterval(pomoInterval);
    pomoInterval = setInterval(() => {
        if (!pomoState.running || !pomoState.endAt) return;
        const left = Math.ceil((pomoState.endAt - Date.now()) / 1000);
        if (left <= 0) {
            pomoState.remainingSec = 0;
            renderPomodoroUI();
            finishPomodoroSession();
        } else {
            pomoState.remainingSec = left;
            renderPomodoroUI();
        }
    }, 500);
}

window.togglePomodoroTimer = function() {
    if (pomoState.running) {
        pomoState.remainingSec = Math.max(1, Math.ceil((pomoState.endAt - Date.now()) / 1000));
        pomoState.running = false;
        pomoState.endAt = null;
        if (pomoInterval) {
            clearInterval(pomoInterval);
            pomoInterval = null;
        }
    } else {
        pomoState.running = true;
        pomoState.endAt = Date.now() + pomoState.remainingSec * 1000;
        startPomodoroTick();
    }
    savePomodoroState();
    renderPomodoroUI();
};

window.resetPomodoroTimer = function() {
    pomoState.running = false;
    pomoState.endAt = null;
    if (pomoInterval) {
        clearInterval(pomoInterval);
        pomoInterval = null;
    }
    pomoState.remainingSec = pomoState.mode === 'FOCUS' ? 25 * 60 : 5 * 60;
    savePomodoroState();
    renderPomodoroUI();
};

window.setPomodoroMode = function(mode) {
    pomoState.running = false;
    pomoState.endAt = null;
    if (pomoInterval) {
        clearInterval(pomoInterval);
        pomoInterval = null;
    }
    pomoState.mode = mode === 'BREAK' ? 'BREAK' : 'FOCUS';
    pomoState.remainingSec = pomoState.mode === 'FOCUS' ? 25 * 60 : 5 * 60;
    savePomodoroState();
    renderPomodoroUI();
};

async function initPomodoroTimer() {
    const topBtn = document.getElementById('pomodoroTopbarBtn');
    if (!topBtn) return;

    loadPomodoroState();
    renderPomodoroUI();
    if (pomoState.running) {
        startPomodoroTick();
    }

    const taskSelect = document.getElementById('pomodoroTaskSelect');
    if (taskSelect) {
        taskSelect.addEventListener('change', () => {
            pomoState.taskId = taskSelect.value;
            savePomodoroState();
        });
    }

    let pomoDataLoaded = false;
    const loadPomodoroTasksLazy = async () => {
        if (pomoDataLoaded) return;
        pomoDataLoaded = true;
        try {
            const tasksResp = await fetch('/api/tasks/active');
            if (tasksResp.ok && taskSelect) {
                const tasks = await tasksResp.json();
                tasks.forEach(t => {
                    const opt = document.createElement('option');
                    opt.value = t.id;
                    opt.textContent = `[${t.ma_hp}] ${t.ten_nhiem_vu}`;
                    if (String(t.id) === String(pomoState.taskId)) opt.selected = true;
                    taskSelect.appendChild(opt);
                });
            }
        } catch (_) {}
    };

    const pomoDropdownParent = topBtn.closest('.dropdown');
    if (pomoDropdownParent) {
        pomoDropdownParent.addEventListener('show.bs.dropdown', loadPomodoroTasksLazy);
    } else {
        topBtn.addEventListener('click', loadPomodoroTasksLazy);
    }

    // Dùng cache 60s cho số phiên hôm nay để chuyển trang không tốn thêm request dư thừa
    try {
        const cachedRaw = sessionStorage.getItem('sp_pomo_today');
        if (cachedRaw) {
            const cached = JSON.parse(cachedRaw);
            if (cached && (Date.now() - cached.ts) < 60000) {
                updatePomodoroBadges(cached.count || 0);
                return;
            }
        }
        const todayResp = await fetch('/api/pomodoro/today');
        if (todayResp.ok) {
            const todayData = await todayResp.json();
            const cnt = todayData.count || 0;
            updatePomodoroBadges(cnt);
            sessionStorage.setItem('sp_pomo_today', JSON.stringify({ count: cnt, ts: Date.now() }));
        }
    } catch (_) {}
}
