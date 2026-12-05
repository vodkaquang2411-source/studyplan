import re

filename = 'app/templates/auth/login.html'
with open(filename, 'r', encoding='utf-8') as f:
    text = f.read()

# Remove the block entirely
new_text = re.sub(r'<div class="mt-4 pt-3 text-muted small p-3 rounded-3".*?</div>\s*</div>\s*</div>\s*</div>', '</div>\n    </div>\n</div>', text, flags=re.DOTALL)

with open(filename, 'w', encoding='utf-8') as f:
    f.write(new_text)
print('Removed demo accounts')
