# StudyPlan - Hệ Thống Quản Lý Kế Hoạch Học Tập Cá Nhân (Phiên Bản 2.0)

Ứng dụng web quản lý kế hoạch học tập cá nhân dành riêng cho học sinh, sinh viên với giao diện **tối giản, trẻ trung, dễ hiểu (Bento Grid & Pastel Theme)** lấy cảm hứng từ Notion, Linear và Craft.

Dự án được xây dựng chuẩn hóa theo kiến trúc phân tầng trên **Visual Studio Code**:

- **Backend API**: Python 3.10+, FastAPI (tự sinh Swagger UI docs)
- **Cơ sở dữ liệu**: SQLAlchemy ORM + SQLite (`studyplan.db`)
- **Background Scheduler**: APScheduler quét deadline tự động mỗi 30 phút (UC11)
- **Frontend & Giao diện**: Jinja2 Templates, Bootstrap 5, CSS Bento Grid tùy biến, FullCalendar 6, Chart.js, Canvas-Confetti, Web Audio API

---

## 1. Cấu trúc Thư mục Chuẩn Hóa Trên VS Code

```plaintext
StudyPlan_Python/
├── .vscode/
│   └── settings.json               # Cấu hình môi trường Python trên VS Code
├── app/
│   ├── models/                     # SQLAlchemy ORM Models
│   │   ├── __init__.py
│   │   ├── user.py                 # TaiKhoan (Sinh viên, Quản trị viên)
│   │   ├── course.py               # HocPhan (Môn học mẫu, môn cá nhân)
│   │   ├── goal.py                 # MucTieu (Mục tiêu GPA, điểm số)
│   │   ├── task.py                 # NhiemVuHocTap (Deadline, Ưu tiên, Slider %)
│   │   ├── schedule.py             # Lich (5 loại lịch học, tự học, ôn thi)
│   │   └── announcement.py         # TinHocVu (Thông báo nhà trường)
│   ├── controllers/                # Logic xử lý nghiệp vụ Use Cases
│   │   ├── __init__.py
│   │   ├── auth_controller.py      # UC01 - UC03 (Bcrypt, JWT Token, Đăng nhập)
│   │   ├── task_controller.py      # UC05 - UC07, UC12 (Nhiệm vụ, Slider, Bộ lọc)
│   │   ├── schedule_controller.py  # UC09 - UC10 (Thời khóa biểu, Chống trùng lịch)
│   │   ├── dashboard_controller.py # UC13 - UC15 (Thống kê 5 cards, Báo cáo tuần)
│   │   └── admin_controller.py     # UC16 - UC20 (Khóa user, Môn mẫu hệ thống)
│   ├── services/                   # Dịch vụ nền & Thông báo
│   │   ├── __init__.py
│   │   ├── cron_service.py         # BackgroundScheduler quét deadline tự động (UC11)
│   │   └── notification_service.py # Chuông âm thanh & Cảnh báo đỏ
│   ├── templates/                  # Giao diện Bento Grid & Tối giản (Jinja2)
│   │   ├── base.html               # Khung sườn ứng dụng, Dark/Light mode, Bottom bar di động
│   │   ├── dashboard.html          # Bento Grid, 5 thẻ thống kê, Hôm nay học gì?, Chart.js
│   │   ├── tasks.html              # Quick-Add 1 dòng, Chuyển đổi Checklist / Kanban 4 cột
│   │   ├── task_card_partial.html  # Thẻ Kanban tái sử dụng
│   │   ├── calendar.html           # FullCalendar 5 loại lịch pastel, cảnh báo xung đột
│   │   ├── courses.html            # Thống kê tín chỉ, danh sách môn, mục tiêu điểm số
│   │   ├── weekly_report.html      # Báo cáo tuần theo học phần (UC 2.3.9), nhận xét AI
│   │   ├── scrum.html              # Kế hoạch Scrum Master Plan (Scrum Master Vũ Trọng Đức)
│   │   ├── announcements.html      # Góc tin học vụ và mẹo học tập hiệu quả
│   │   ├── auth/                   # Đăng nhập & Đăng ký tối giản
│   │   └── admin/                  # Quản trị viên khóa/mở tài khoản, thêm môn mẫu
│   ├── static/                     # CSS, JS hiện đại
│   │   ├── css/style.css           # Design System Pastel, Bento Grid, Dark mode
│   │   └── js/main.js              # Theme switcher, Quick-Add, Audio ding, Confetti
│   ├── database.py                 # Cấu hình SQLite Engine & Session
│   └── main.py                     # Entrypoint FastAPI & Lifespan Scheduler
├── test_app.py                     # Bộ kiểm thử tự động toàn diện (UC01 - UC20)
├── requirements.txt                # Danh sách thư viện Python
└── README.md
```

---

## 2. Đáp ứng 10 Module Nghiệp Vụ Cốt Lõi (Phần 2)

1. **2.3.1 Quản lý học phần**: Đăng ký môn học, theo dõi tổng số tín chỉ tích lũy, thư viện môn học mẫu hệ thống.
2. **2.3.2 Quản lý mục tiêu học tập**: Đặt mục tiêu điểm số (GPA > 3.6, điểm A) gắn với từng học phần.
3. **2.3.3 Quản lý nhiệm vụ học tập**: Đầy đủ thuộc tính (_Tên, mô tả, học phần, mục tiêu, ngày bắt đầu, deadline, mức ưu tiên, %, ghi chú_).
4. **2.3.4 Phân loại theo thời hạn & ưu tiên**: Chặn hạn chót quá khứ, đếm ngược hạn chót, phân cấp màu sắc Cao/Vừa/Thấp.
5. **2.3.5 Lịch học & ôn tập (FullCalendar)**: 5 loại lịch (_Học chính khóa, Tự học, Ôn tập, Làm bài/Đồ án, Mốc thi cử_), phát hiện và chặn trùng khung giờ.
6. **2.3.6 Nhắc việc tự động (APScheduler & Web Audio)**: Chạy nền mỗi 30 phút, phát chuông Web Audio Ding và gửi cảnh báo đỏ cho nhiệm vụ quá hạn hoặc gấp <24h.
7. **2.3.7 Theo dõi tiến độ**: Thanh trượt kéo thả slider 0–100%, tự chuyển trạng thái, pháo hoa ăn mừng khi đạt 100%.
8. **2.3.8 Bảng điều khiển (Dashboard Bento)**: 5 thẻ thống kê tối giản, thanh tiến độ học kỳ, checklist _"Hôm nay học gì?"_, 2 biểu đồ Chart.js bo góc.
9. **2.3.9 Báo cáo học tập tuần**: Bộ chọn chuyển tuần (Trước/Này/Sau), bảng phân bổ khối lượng theo môn, lời khuyên và đánh giá tuần tự động.
10. **2.3.10 Tìm kiếm & lọc nâng cao**: Tìm kiếm từ khóa thời gian thực, lọc đa tiêu chí (Học phần, Mức ưu tiên, Trạng thái, Khoảng ngày).

---

## 3. Kế Hoạch Dự Án Scrum (Phần 3)

- **Trang Kế hoạch Scrum (`/scrum-plan`)**:
  - Vai trò: **Product Owner** và **Scrum Master: Vũ Trọng Đức**.
  - 10 Product Backlog Items (PBI-01 đến PBI-10).
  - Lộ trình 4 Sprint phát triển lặp và tăng trưởng đạt 100% nghiệm thu.

---

## 4. Hướng Dẫn Khởi Chạy Ứng Dụng

### Bước 1: Cài đặt thư viện

```bash
pip install -r requirements.txt
```

### Bước 2: Chạy kiểm thử tự động

```bash
python test_app.py
```

_(Kết quả: 9/9 test suite vượt qua 100%)_

### Bước 3: Khởi động Web Server

```bash
uvicorn app.main:app --reload --port 8000
```

### Bước 4: Mở trình duyệt

- Giao diện người dùng: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- Tài liệu API tự động (Swagger UI): [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Tài khoản thử nghiệm có sẵn:

- **Sinh viên**: `student@studyplan.vn` / Mật khẩu: `123456`
- **Quản trị viên**: `admin@studyplan.vn` / Mật khẩu: `123456`
