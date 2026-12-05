# Hướng dẫn đưa StudyPlan lên Internet để nhiều người nhắn tin & dùng chung

Ứng dụng **StudyPlan** đã được cấu hình sẵn để chạy trên Cloud (hỗ trợ **PostgreSQL** qua biến môi trường `DATABASE_URL`) và kết nối trực tiếp từ App Desktop (`StudyPlan.exe`).

## Bước 1: Tạo Cơ sở dữ liệu miễn phí (PostgreSQL)
Bạn có thể dùng một trong các dịch vụ miễn phí:
- **Neon** (`neon.tech`) hoặc **Supabase** (`supabase.com`) hoặc **Render PostgreSQL**.
- Sau khi tạo xong, sao chép chuỗi kết nối **Database URL** (dạng `postgresql://user:pass@host/dbname`).

## Bước 2: Đưa mã nguồn lên Render (miễn phí, không cần chỉnh code)
1. Đẩy thư mục dự án lên GitHub cá nhân của bạn (hoặc tải file lên repo GitHub).
2. Vào **Render** (`render.com`) -> chọn **New +** -> **Web Service** (hoặc **Blueprint**, Render tự đọc sẵn file `render.yaml`).
3. Điền cấu hình:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Environment Variables**:
     - `DATABASE_URL`: dán chuỗi PostgreSQL URL ở Bước 1.
     - `SECRET_KEY`: nhập một chuỗi bí mật bất kỳ (hoặc để Render tự sinh).
4. Bấm **Deploy**. Sau 2–3 phút bạn sẽ nhận được đường dẫn công khai dạng:
   `https://studyplan-app.onrender.com`

## Bước 3: Kết nối từ App Desktop (`StudyPlan.exe`)
Có **2 cách** để bạn và bạn bè cùng vào chung một phòng chat:

### Cách A: Nhập trực tiếp trong App
1. Mở `StudyPlan.exe` -> tại màn hình **Đăng nhập**, bấm **"Kết nối Máy chủ Internet (Nhắn tin chung)"**.
2. Chọn **"Kết nối Máy chủ Internet chung"**, dán đường dẫn `https://...` ở Bước 2 rồi bấm **Lưu & Kết nối**.
3. Bạn và bạn bè đăng ký mỗi người 1 tài khoản, sau đó vào mục **Nhóm Chat Chung** để nhắn tin trực tiếp với nhau.

### Cách B: Gắn sẵn link trước khi gửi thư mục App cho bạn bè
Tạo file tên `server_config.json` đặt cạnh `StudyPlan.exe` (trong `dist\StudyPlan\server_config.json`) với nội dung:
```json
{
  "mode": "remote",
  "remote_url": "https://studyplan-app.onrender.com"
}
```
Nén thư mục `dist\StudyPlan` gửi cho bạn bè — khi mở `StudyPlan.exe` lên là tự kết nối thẳng tới máy chủ chung luôn.
