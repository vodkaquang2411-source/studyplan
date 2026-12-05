import re

filename = 'app/templates/base.html'
with open(filename, 'r', encoding='utf-8') as f:
    text = f.read()

# Replace the condition in tuDongMoOnboarding
old_js = '''        // Tự động kích hoạt Onboarding cho tài khoản mới lần đầu đăng nhập (chỉ mở đúng 1 lần duy nhất)
        (function tuDongMoOnboarding() {
            var userId = window.currentUserId;
            if (!userId) return;

            var storageKey = 'studyplan_onboarded_' + userId;'''

new_js = '''        // Tự động kích hoạt Onboarding cho tài khoản mới lần đầu đăng nhập (chỉ mở đúng 1 lần duy nhất)
        (function tuDongMoOnboarding() {
            var userId = window.currentUserId;
            if (!userId) return;
            
            var storageKey = 'studyplan_onboarded_' + userId;
            var daXem = localStorage.getItem(storageKey);
            
            {% if user and user.vai_tro.value == 'Admin' %}
            // ADMIN WELCOME MESSAGE
            if (!daXem) {
                localStorage.setItem(storageKey, 'true');
                if (typeof showToast === 'function') {
                    showToast('👋 Chào mừng Quản trị viên đã đăng nhập vào hệ thống!', 'success');
                }
            }
            return; // Không hiện form onboarding cho Admin
            {% endif %}'''

if old_js in text:
    # Also we need to modify the daXem definition since we moved it up.
    # Actually, we can just replace the whole function content up to 'var daXem'
    pass

# Let's use regex instead
pattern = r'(// Tự động kích hoạt Onboarding.*?if \(!userId\) return;\s*)(var storageKey = .*?;)(\s*var daXem = localStorage\.getItem\(storageKey\);)'
replacement = r'''\1\2\3
            
            {% if user and user.vai_tro.value == 'Admin' %}
            // Chào mừng riêng cho Admin (Bỏ qua Onboarding form)
            if (!daXem) {
                localStorage.setItem(storageKey, 'true');
                if (typeof showToast === 'function') {
                    setTimeout(function() {
                        var toast = document.createElement('div');
                        toast.innerHTML = '<div style="position: fixed; top: 40px; left: 50%; transform: translateX(-50%); z-index: 9999; background: #6366f1; color: white; padding: 18px 40px; border-radius: 50px; font-size: 1.1rem; font-weight: bold; box-shadow: 0 10px 25px rgba(99, 102, 241, 0.4); text-align: center; animation: slideDown 0.3s ease-out;"><i class="bi bi-shield-check me-2"></i> Chào mừng Quản trị viên đã trở lại!</div>';
                        document.body.appendChild(toast);
                        setTimeout(function() { toast.style.opacity = "0"; toast.style.transition = "opacity 0.5s"; setTimeout(function(){toast.remove();}, 500); }, 3500);
                    }, 500);
                }
            }
            return; // Bỏ qua Onboarding cho Admin
            {% endif %}
'''

text = re.sub(pattern, replacement, text, flags=re.DOTALL)

with open(filename, 'w', encoding='utf-8') as f:
    f.write(text)
print('Updated base.html with Admin welcome logic')
