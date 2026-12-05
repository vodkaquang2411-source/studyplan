import re

filename = 'app/templates/base.html'
with open(filename, 'r', encoding='utf-8') as f:
    text = f.read()

# Admin Modal HTML
admin_modal_html = '''
    <!-- MODAL ADMIN WELCOME -->
    <div class="modal fade" id="modalAdminWelcome" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content border-0 shadow-lg" style="border-radius: 24px; overflow: hidden;">
                <div class="modal-body p-5 text-center">
                    <div class="mb-4 text-primary">
                        <i class="bi bi-shield-lock-fill" style="font-size: 4rem;"></i>
                    </div>
                    <h3 class="fw-bold mb-3">Xin chào Quản Trị Viên!</h3>
                    <p class="text-muted mb-4">Chào mừng bạn quay trở lại hệ thống quản trị StudyPlan. Bạn có thể quản lý người dùng, học phần và theo dõi trạng thái hệ thống ngay bây giờ.</p>
                    <button type="button" class="btn-modern-primary px-5 py-2" data-bs-dismiss="modal">
                        <i class="bi bi-rocket-takeoff me-2"></i> Bắt đầu làm việc
                    </button>
                </div>
            </div>
        </div>
    </div>
'''

# Find where to inject it. Before <!-- MODAL ĐĂNG XUẤT -->
text = text.replace('<!-- MODAL ĐĂNG XUẤT -->', admin_modal_html + '\n    <!-- MODAL ĐĂNG XUẤT -->')

# Update the JS logic
old_js_pattern = r'\{% if user and user\.vai_tro\.value == \'Admin\' %\}[\s\S]*?\{% endif %\}'

new_js = '''{% if user and user.vai_tro.value == 'Admin' %}
            // Chào mừng riêng cho Admin (Bảng Modal)
            var adminKey = 'studyplan_admin_welcome_' + userId;
            var adminDaXem = sessionStorage.getItem(adminKey);
            
            if (!adminDaXem) {
                sessionStorage.setItem(adminKey, 'true');
                setTimeout(function() {
                    var mEl = document.getElementById('modalAdminWelcome');
                    if (mEl && typeof bootstrap !== 'undefined') {
                        var m = new bootstrap.Modal(mEl);
                        m.show();
                    }
                }, 300);
            }
            return; // Bỏ qua Onboarding sinh viên cho Admin
            {% endif %}'''

text = re.sub(old_js_pattern, new_js, text, flags=re.DOTALL)

with open(filename, 'w', encoding='utf-8') as f:
    f.write(text)
print('Updated base.html with Admin modal')
