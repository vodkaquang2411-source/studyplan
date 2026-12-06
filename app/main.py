import os
import re
import sys

# Đảm bảo mã hóa UTF-8 an toàn cho console trên Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from contextlib import asynccontextmanager
from datetime import datetime, date, timedelta, time
import time as pytime
from typing import Optional, List, Union

from fastapi import FastAPI, Depends, Request, Response, Form, HTTPException, status, UploadFile, File, Query, Body
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db, SessionLocal, ensure_sqlite_schema
from app.models import (
    TaiKhoan, VaiTroEnum,
    HocPhan, SinhVienHocPhan,
    MucTieu, TrangThaiMucTieuEnum,
    NhiemVuHocTap, MucUuTienEnum, TrangThaiNhiemVuEnum,
    Lich, LoaiLichEnum,
    TinHocVu, TrangThaiTinHocVuEnum,
    TinNhanChat,
    TinNhanCamXuc,
    PhienTapTrung
)
from app.controllers.auth_controller import (
    xu_ly_dang_ky,
    xu_ly_dang_nhap,
    giai_ma_token,
    bam_mat_khau,
    kiem_tra_mat_khau,
    tao_ma_sinh_vien_tu_dong
)
from app.controllers.task_controller import (
    tao_nhiem_vu,
    cap_nhat_tien_do,
    cap_nhat_thong_tin_nhiem_vu,
    lay_danh_sach_nhiem_vu,
    xoa_nhiem_vu,
    tao_subtask,
    cap_nhat_subtask,
    xoa_subtask,
    serialize_task
)
from app.controllers.schedule_controller import (
    them_lich,
    lay_danh_sach_lich,
    xoa_lich,
    cap_nhat_lich,
    get_course_color,
    parse_khung_gio_minutes
)
from app.controllers.admin_controller import (
    xac_thuc_admin,
    xu_ly_them_mon_mau,
    xu_ly_xoa_mon_mau,
    xu_ly_cap_nhat_mon_mau,
    xu_ly_dat_lai_mat_khau,
    lay_danh_sach_tai_khoan,
    lay_danh_sach_mon_mau,
    lay_thong_ke_he_thong_chi_tiet,
    xuat_bao_cao_thong_ke_xlsx
)
from app.controllers.dashboard_controller import lay_thong_ke_dashboard, lay_bao_cao_tuan
from app.services.cron_service import khoi_tao_scheduler, dung_scheduler, quet_dinh_ky
from app.services.notification_service import lay_thong_bao_sinh_vien, danh_dau_da_doc


# Seed dữ liệu mẫu để người dùng có thể trải nghiệm ngay
def seed_sample_data():
    db = SessionLocal()
    try:
        admin_email = "admin@studyplan.vn"
        student_email = "student@studyplan.vn"

        admin_user = db.query(TaiKhoan).filter(TaiKhoan.email == admin_email).first()
        if not admin_user:
            admin_user = TaiKhoan(
                email=admin_email,
                ho_ten="Quản Trị Viên Hệ Thống",
                mat_khau_hash=bam_mat_khau("123456"),
                vai_tro=VaiTroEnum.Admin,
                trang_thai_khoa=False,
                da_thiet_lap=True,
                ngay_tao=datetime.utcnow()
            )
            db.add(admin_user)

        student_user = db.query(TaiKhoan).filter(TaiKhoan.email == student_email).first()
        if not student_user:
            student_user = TaiKhoan(
                email=student_email,
                ho_ten="Nguyễn Văn Sinh Viên",
                ma_sinh_vien=tao_ma_sinh_vien_tu_dong(db),
                mat_khau_hash=bam_mat_khau("123456"),
                vai_tro=VaiTroEnum.SinhVien,
                trang_thai_khoa=False,
                da_thiet_lap=True,
                ngay_tao=datetime.utcnow()
            )
            db.add(student_user)

        db.commit()
        if student_user:
            db.refresh(student_user)

        # Khởi tạo học phần mẫu chuẩn của chương trình đào tạo khi danh mục hệ thống còn trống
        if db.query(HocPhan).filter(HocPhan.la_danh_muc_he_thong == True).count() == 0:
            courses_data = [
                ("POL703.16", "Chủ nghĩa xã hội khoa học", 2),
                ("POL702.20", "Kinh tế chính trị Mác - Lênin", 2),
                ("POL705", "Lịch sử Đảng cộng sản Việt Nam", 2),
                ("POL706.2", "Pháp luật đại cương", 2),
                ("POL701.9", "Triết học Mác - Lênin", 3),
                ("POL704.3", "Tư tưởng Hồ Chí Minh", 2),
                ("LSS701.3", "Tiếng Việt thực hành", 2),
                ("INF704.2", "Tin học cơ sở (Chuẩn MOS)", 3),
                ("MAS709.2", "Toán cao cấp 1", 2),
                ("MAS710.2", "Toán cao cấp 2", 2),
                ("INF705.2", "Tổng quan về Công nghệ thông tin và định hướng nghề nghiệp", 2),
                ("MAS708.2", "Xác suất thống kê", 3),
                ("PHY701.19", "Giáo dục Thể chất 1*", 1),
            ]
            for ma_hp, ten_hp, tc in courses_data:
                if not db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp).first():
                    db.add(HocPhan(ma_hp=ma_hp, ten_hp=ten_hp, so_tin_chi=tc, la_danh_muc_he_thong=True))
            db.commit()

        # Thêm nhiệm vụ mẫu cho student_user nếu chưa có
        if student_user and db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_sv == student_user.id).count() == 0:
            now = datetime.now()
            tasks = [
                NhiemVuHocTap(
                    ma_sv=student_user.id,
                    ma_hp="INF704.2",
                    ten_nhiem_vu="Luyện thi thực hành chuẩn MOS Excel & Word",
                    deadline=now + timedelta(days=2, hours=4),
                    muc_uu_tien=MucUuTienEnum.CAO,
                    phan_tram=60,
                    trang_thai=TrangThaiNhiemVuEnum.DANG_THUC_HIEN
                ),
                NhiemVuHocTap(
                    ma_sv=student_user.id,
                    ma_hp="INF705.2",
                    ten_nhiem_vu="Báo cáo tìm hiểu các vị trí việc làm ngành Công nghệ thông tin",
                    deadline=now + timedelta(days=5),
                    muc_uu_tien=MucUuTienEnum.TRUNG_BINH,
                    phan_tram=100,
                    trang_thai=TrangThaiNhiemVuEnum.DA_HOAN_THANH,
                    dung_nhac_nho=True
                ),
                NhiemVuHocTap(
                    ma_sv=student_user.id,
                    ma_hp="MAS709.2",
                    ten_nhiem_vu="Ôn tập ma trận, định thức và giới hạn hàm số",
                    deadline=now - timedelta(days=1),
                    muc_uu_tien=MucUuTienEnum.CAO,
                    phan_tram=20,
                    trang_thai=TrangThaiNhiemVuEnum.QUA_HAN
                ),
            ]
            db.add_all(tasks)

            # Lịch mẫu cố định học kỳ: Lịch học chỉ xếp Thứ 2 - Thứ 6; Thứ 7 & CN dành cho Ôn tập / Mốc quan trọng
            sem_start = date(2026, 9, 15)
            sem_end = date(2027, 1, 1)
            sem_template = {
                0: [ # Thứ 2
                    ("POL701.9", LoaiLichEnum.LICH_HOC, "07:30 - 09:30", "Phòng A1-301", "TS. Nguyễn Văn Hùng", "Lý luận triết học Mác - Lênin"),
                    ("MAS709.2", LoaiLichEnum.LICH_HOC, "13:30 - 15:30", "Phòng A1-302", "PGS. Trần Đình Toán", "Phép tính vi phân và tích phân"),
                ],
                1: [ # Thứ 3
                    ("INF704.2", LoaiLichEnum.LICH_HOC, "08:00 - 10:00", "Phòng Máy C201", "ThS. Lê Hoàng Long", "Kỹ năng thực hành tin học văn phòng MOS"),
                    ("POL702.20", LoaiLichEnum.LICH_HOC, "13:30 - 15:30", "Phòng B2-205", "TS. Đặng Thu Hà", "Lý luận kinh tế chính trị"),
                    ("INF705.2", LoaiLichEnum.LICH_HOC, "15:45 - 17:45", "Hội trường C101", "TS. Vũ Đức Trí", "Tổng quan CNTT và định hướng nghề nghiệp"),
                ],
                2: [ # Thứ 4
                    ("POL703.16", LoaiLichEnum.LICH_HOC, "08:00 - 10:00", "Phòng B2-206", "ThS. Phạm Minh Châu", "Sứ mệnh lịch sử của giai cấp công nhân"),
                    ("MAS710.2", LoaiLichEnum.LICH_HOC, "14:00 - 16:00", "Phòng A1-303", "PGS. Trần Đình Toán", "Đại số tuyến tính và ma trận"),
                ],
                3: [ # Thứ 5
                    ("POL704.3", LoaiLichEnum.LICH_HOC, "07:30 - 09:30", "Phòng B1-102", "TS. Hoàng Văn Nam", "Tư tưởng Hồ Chí Minh về độc lập dân tộc"),
                    ("MAS708.2", LoaiLichEnum.LICH_HOC, "13:30 - 15:30", "Phòng A1-304", "TS. Bùi Xuân Quang", "Biến ngẫu nhiên và quy luật phân phối"),
                ],
                4: [ # Thứ 6
                    ("POL705", LoaiLichEnum.LICH_HOC, "08:00 - 10:00", "Phòng B2-208", "ThS. Nguyễn Thị Lan", "Sự ra đời và vai trò lãnh đạo của Đảng"),
                    ("LSS701.3", LoaiLichEnum.LICH_HOC, "14:00 - 16:00", "Phòng A2-201", "TS. Phạm Thanh Hương", "Kỹ năng soạn thảo văn bản và giao tiếp học thuật"),
                    ("POL706.2", LoaiLichEnum.LICH_HOC, "16:15 - 18:00", "Phòng B1-105", "ThS. Đỗ Tuấn Anh", "Hệ thống pháp luật Việt Nam đại cương"),
                ],
                5: [ # Thứ 7: Chỉ có Ôn tập / Tự học / Mốc quan trọng
                    ("INF704.2", LoaiLichEnum.LICH_ON_TAP, "08:30 - 10:30", "Tự học / Thư viện", None, "Ôn tập thực hành chuẩn MOS Word & Excel"),
                    ("MAS709.2", LoaiLichEnum.LICH_LAM_BAI, "14:30 - 16:30", "Tại nhà", None, "Làm bài tập tổng hợp Toán cao cấp 1"),
                ],
                6: [ # Chủ nhật: Chỉ có Ôn tập / Mốc kiểm tra
                    ("PHY701.19", LoaiLichEnum.MOC_QUAN_TRONG, "09:00 - 10:30", "Sân Vận Động", None, "Kiểm tra thể lực & chuẩn đầu ra định kỳ"),
                    ("INF705.2", LoaiLichEnum.LICH_TU_HOC, "19:30 - 21:00", "Tại nhà", None, "Hệ thống hóa kiến thức chuẩn bị tuần mới"),
                ],
            }
            schedules = []
            cur_d = sem_start
            while cur_d <= sem_end:
                wd = cur_d.weekday()
                if wd in sem_template:
                    for ma_hp, loai_l, khung_gio, phong, gv, nd in sem_template[wd]:
                        schedules.append(
                            Lich(
                                ma_sv=student_user.id,
                                ma_hp=ma_hp,
                                loai_lich=loai_l,
                                ngay=cur_d,
                                khung_gio=khung_gio,
                                phong_hoc=phong,
                                giang_vien=gv,
                                noi_dung=nd
                            )
                        )
                cur_d += timedelta(days=1)
            db.add_all(schedules)
            db.commit()

        # Thêm mục tiêu mẫu cho sinh viên
        if student_user and db.query(MucTieu).filter(MucTieu.ma_sv == student_user.id).count() == 0:
            goals = [
                MucTieu(
                    ma_sv=student_user.id,
                    ma_hp="INF704.2",
                    ten_muc_tieu="Đạt chứng chỉ MOS điểm số trên 900",
                    noi_dung="Luyện đề Gmetrix mỗi ngày 1 bài test",
                    thoi_han=datetime.now() + timedelta(days=30),
                    trang_thai=TrangThaiMucTieuEnum.DANG_THUC_HIEN
                ),
                MucTieu(
                    ma_sv=student_user.id,
                    ma_hp="MAS709.2",
                    ten_muc_tieu="Đạt điểm A môn Toán cao cấp 1",
                    noi_dung="Làm hết bài tập cuối chương và bài tập nhóm",
                    thoi_han=datetime.now() + timedelta(days=45),
                    trang_thai=TrangThaiMucTieuEnum.DANG_THUC_HIEN
                )
            ]
            db.add_all(goals)
            db.commit()

        # Thêm thông báo học vụ mẫu
        if db.query(TinHocVu).count() == 0:
            tin_tuc = [
                TinHocVu(
                    tieu_de="Kế hoạch thi kết thúc học phần & Lịch nộp đồ án Kỳ 1",
                    noi_dung="Phòng Đào tạo thông báo: Sinh viên kiểm tra kỹ thời khóa biểu thi trên hệ thống. Yêu cầu có mặt trước giờ thi 15 phút và mang theo Thẻ sinh viên.",
                    ngay_dang=datetime.now() - timedelta(days=1)
                ),
                TinHocVu(
                    tieu_de="Mở cổng đăng ký học phần bổ sung học kỳ tới",
                    noi_dung="Hệ thống đăng ký tín chỉ trực tuyến sẽ chính thức mở vào ngày 15 tháng tới. Sinh viên lưu ý kiểm tra điều kiện học phần tiên quyết trước khi đăng ký.",
                    ngay_dang=datetime.now() - timedelta(days=3)
                )
            ]
            db.add_all(tin_tuc)
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Khởi tạo CSDL & Migration SQLite
    ensure_sqlite_schema()

    seed_sample_data()
    # Khởi động BackgroundScheduler (UC11)
    khoi_tao_scheduler()
    yield
    # Dừng BackgroundScheduler khi tắt server
    dung_scheduler()


app = FastAPI(
    title="StudyPlan - Quản lý Kế hoạch Học tập",
    description="Ứng dụng hỗ trợ sinh viên lập kế hoạch học tập, quản lý nhiệm vụ và thời khóa biểu tự động",
    version="1.0.0",
    lifespan=lifespan
)

# Nén GZip giúp giảm 70-85% dung lượng HTML & JSON qua mạng
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def add_static_cache_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if response.status_code == 200 and path.startswith("/static/"):
        if path.startswith("/static/uploads/"):
            response.headers.setdefault("Cache-Control", "public, max-age=300")
        else:
            response.headers.setdefault("Cache-Control", "public, max-age=604800")
    return response

# Cấu hình Static Files & Jinja2 Templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["is_offline"] = (os.environ.get("STUDYPLAN_OFFLINE") == "1")


@app.get("/health")
def health_check():
    return {"status": "ok"}


# Helper lấy user hiện tại từ Cookie hoặc Authorization Header
def get_current_user_optional(request: Request, db: Session = Depends(get_db)) -> Optional[TaiKhoan]:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

    if not token:
        return None

    payload = giai_ma_token(token)
    if not payload:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    user = db.query(TaiKhoan).filter(TaiKhoan.id == int(user_id)).first()
    if user and user.trang_thai_khoa:
        return None
    return user


def get_current_user_required(request: Request, db: Session = Depends(get_db)) -> TaiKhoan:
    user = get_current_user_optional(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu đăng nhập để truy cập"
        )
    return user


def _sanitize_resource_url(url: Optional[str]) -> Optional[str]:
    """Chuẩn hóa và kiểm tra URL tài liệu học phần (chỉ cho phép http/https)."""
    if not url:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    lower = cleaned.lower()
    if lower.startswith("javascript:") or lower.startswith("data:") or lower.startswith("vbscript:"):
        raise HTTPException(status_code=400, detail="Đường dẫn tài liệu không hợp lệ")
    if not (lower.startswith("http://") or lower.startswith("https://")):
        cleaned = "https://" + cleaned
    return cleaned[:500]


class CourseViewDTO:
    def __init__(
        self,
        ma_hp: str,
        ten_hp: str,
        so_tin_chi: int,
        ten_lop: str = "Lớp chuẩn",
        la_danh_muc_he_thong: bool = False,
        co_the_xoa: bool = True,
        link_slide: str = "",
        link_drive: str = "",
        link_nhom: str = "",
    ):
        self.ma_hp = ma_hp
        self.ten_hp = ten_hp
        self.so_tin_chi = so_tin_chi
        self.ten_lop = ten_lop
        self.la_danh_muc_he_thong = la_danh_muc_he_thong
        self.co_the_xoa = co_the_xoa
        self.link_slide = link_slide or ""
        self.link_drive = link_drive or ""
        self.link_nhom = link_nhom or ""
        self.color = get_course_color(ma_hp)
        total_ord = sum(ord(c) for c in (ma_hp or "A").strip().upper())
        self.cover = f"/static/img/covers/cover{(total_ord % 4) + 1}.webp"


def lay_danh_sach_hoc_phan_sinh_vien(db: Session, ma_sv: int) -> List[CourseViewDTO]:
    """
    Lấy danh sách học phần riêng biệt của tài khoản sinh viên.
    Tài khoản mới tạo sẽ bắt đầu trống (không tự thêm học phần mẫu).
    """
    sv_records = (
        db.query(SinhVienHocPhan)
        .options(joinedload(SinhVienHocPhan.hoc_phan))
        .filter(SinhVienHocPhan.ma_sv == ma_sv)
        .all()
    )

    result = []
    for item in sv_records:
        hp = item.hoc_phan
        if hp:
            result.append(CourseViewDTO(
                ma_hp=hp.ma_hp,
                ten_hp=hp.ten_hp,
                so_tin_chi=hp.so_tin_chi,
                ten_lop=item.ten_lop or "Lớp chuẩn",
                la_danh_muc_he_thong=False,
                co_the_xoa=True,
                link_slide=item.link_slide or "",
                link_drive=item.link_drive or "",
                link_nhom=item.link_nhom or "",
            ))
    return result


# =========================================================================
# WEB PAGES ROUTERS (RENDER JINJA2 TEMPLATES)
# =========================================================================

@app.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        dest_url = "/admin" if user.vai_tro == VaiTroEnum.Admin else "/dashboard"
        return RedirectResponse(url=dest_url, status_code=status.HTTP_302_FOUND)
    return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        dest_url = "/admin" if user.vai_tro == VaiTroEnum.Admin else "/dashboard"
        return RedirectResponse(url=dest_url, status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(request, "auth/login.html", {"request": request, "user": None})


@app.post("/login", response_class=HTMLResponse)
def handle_login_form(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    try:
        result = xu_ly_dang_nhap(db, email, password)
        user_role = result["user"].get("vai_tro")
        dest_url = "/admin" if user_role in ("Admin", VaiTroEnum.Admin) else "/dashboard"
        response = RedirectResponse(url=dest_url, status_code=status.HTTP_303_SEE_OTHER)
        response.set_cookie(
            key="access_token",
            value=result["access_token"],
            httponly=True,
            max_age=86400,
            samesite="lax"
        )
        return response
    except HTTPException as e:
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {"request": request, "error": e.detail, "user": None}
        )


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(request, "auth/register.html", {"request": request, "user": None})


@app.post("/register", response_class=HTMLResponse)
def handle_register_form(
    request: Request,
    ho_ten: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    ma_sinh_vien: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    try:
        xu_ly_dang_ky(db, ho_ten, email, password, confirm_password, ma_sinh_vien=ma_sinh_vien)
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {"request": request, "success": "Đăng ký tài khoản thành công! Vui lòng đăng nhập.", "user": None}
        )
    except HTTPException as e:
        return templates.TemplateResponse(
            request,
            "auth/register.html",
            {"request": request, "error": e.detail, "user": None}
        )


@app.get("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    response.delete_cookie("access_token")
    return response


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    thong_ke = lay_thong_ke_dashboard(db, user.id)
    notifications = lay_thong_bao_sinh_vien(user.id)
    hoc_phan_list = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    today_schedules = (
        db.query(Lich)
        .options(joinedload(Lich.hoc_phan))
        .filter(
            Lich.ma_sv == user.id,
            Lich.ngay == date.today()
        )
        .all()
    )

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "thong_ke": thong_ke,
            "hoc_phan_list": hoc_phan_list,
            "today_schedules": today_schedules,
            "notifications": notifications,
            "active_page": "dashboard"
        }
    )


def _render_task_list_page(
    request: Request,
    db: Session,
    *,
    loai_muc: str,
    page_mode: str,
    page_title: str,
    page_subtitle: str,
    item_label: str,
    form_action: str,
    active_page: str,
    ma_hp: Optional[str] = None,
    trang_thai: Optional[str] = None,
    muc_uu_tien: Optional[str] = None,
    search: Optional[str] = None,
):
    """Helper dùng chung cho trang Nhiệm vụ (/tasks) và Bài tập (/assignments)."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    tasks = lay_danh_sach_nhiem_vu(
        db, user.id, ma_hp=ma_hp, trang_thai=trang_thai, muc_uu_tien=muc_uu_tien, search=search, loai_muc=loai_muc
    )
    hoc_phan_list = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "tasks.html",
        {
            "request": request,
            "user": user,
            "tasks": tasks,
            "hoc_phan_list": hoc_phan_list,
            "notifications": notifications,
            "current_ma_hp": ma_hp,
            "current_trang_thai": trang_thai,
            "current_muc_uu_tien": muc_uu_tien,
            "current_search": search,
            "page_mode": page_mode,
            "default_loai_muc": loai_muc,
            "page_title": page_title,
            "page_subtitle": page_subtitle,
            "item_label": item_label,
            "form_action": form_action,
            "active_page": active_page,
            "now": datetime.now()
        }
    )


@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(
    request: Request,
    ma_hp: Optional[str] = None,
    trang_thai: Optional[str] = None,
    muc_uu_tien: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    return _render_task_list_page(
        request,
        db,
        loai_muc="NHIEM_VU",
        page_mode="tasks",
        page_title="Nhiệm Vụ Học Tập",
        page_subtitle="Quản lý các đầu việc cần làm, kế hoạch ôn tập, kéo thả Kanban và theo dõi tiến độ",
        item_label="nhiệm vụ",
        form_action="/tasks",
        active_page="tasks",
        ma_hp=ma_hp,
        trang_thai=trang_thai,
        muc_uu_tien=muc_uu_tien,
        search=search,
    )


@app.get("/assignments", response_class=HTMLResponse)
def assignments_page(
    request: Request,
    ma_hp: Optional[str] = None,
    trang_thai: Optional[str] = None,
    muc_uu_tien: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    return _render_task_list_page(
        request,
        db,
        loai_muc="BAI_TAP",
        page_mode="assignments",
        page_title="Bài Tập & Tiểu Luận",
        page_subtitle="Theo dõi bài tập về nhà, bài thực hành, báo cáo cá nhân/nhóm và hạn nộp cụ thể",
        item_label="bài tập",
        form_action="/assignments",
        active_page="assignments",
        ma_hp=ma_hp,
        trang_thai=trang_thai,
        muc_uu_tien=muc_uu_tien,
        search=search,
    )


@app.get("/weekly-report", response_class=HTMLResponse)
def weekly_report_page(
    request: Request,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    target_date = date.today() + timedelta(weeks=offset)
    report = lay_bao_cao_tuan(db, user.id, target_date)
    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "weekly_report.html",
        {
            "request": request,
            "user": user,
            "report": report,
            "offset": offset,
            "notifications": notifications,
            "active_page": "weekly_report"
        }
    )


@app.get("/scrum-plan", response_class=HTMLResponse)
def scrum_plan_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "scrum.html",
        {
            "request": request,
            "user": user,
            "notifications": notifications,
            "active_page": "scrum"
        }
    )


@app.get("/calendar", response_class=HTMLResponse)
def calendar_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    hoc_phan_list = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "calendar.html",
        {
            "request": request,
            "user": user,
            "hoc_phan_list": hoc_phan_list,
            "today_display": date.today().strftime("%d/%m/%Y"),
            "notifications": notifications,
            "active_page": "calendar"
        }
    )



@app.get("/courses", response_class=HTMLResponse)
def courses_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    hoc_phan_list = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    tong_tin_chi = sum(hp.so_tin_chi for hp in hoc_phan_list)
    total_goals_count = db.query(MucTieu).filter(MucTieu.ma_sv == user.id).count()
    total_resources_count = sum(1 for hp in hoc_phan_list if hp.link_slide or hp.link_drive or hp.link_nhom)
    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "courses.html",
        {
            "request": request,
            "user": user,
            "hoc_phan_list": hoc_phan_list,
            "tong_tin_chi": tong_tin_chi,
            "total_goals_count": total_goals_count,
            "total_resources_count": total_resources_count,
            "notifications": notifications,
            "active_page": "courses"
        }
    )


@app.get("/goals", response_class=HTMLResponse)
def goals_page(
    request: Request,
    ma_hp: Optional[str] = None,
    trang_thai: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    hoc_phan_list = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    all_goals = db.query(MucTieu).filter(MucTieu.ma_sv == user.id).order_by(MucTieu.id.desc()).all()
    notifications = lay_thong_bao_sinh_vien(user.id)

    user_tasks = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_sv == user.id).all()
    tasks_by_hp = {}
    for t in user_tasks:
        tasks_by_hp.setdefault(t.ma_hp, []).append(t)

    goal_stats = {}
    done_count = 0
    active_count = 0
    for g in all_goals:
        course_tasks = tasks_by_hp.get(g.ma_hp, [])
        tong_nv = len(course_tasks)
        tien_do = round(sum(t.phan_tram for t in course_tasks) / tong_nv) if tong_nv > 0 else 0
        is_done = (tien_do == 100 or g.trang_thai == TrangThaiMucTieuEnum.DA_HOAN_THANH)
        if is_done:
            done_count += 1
        else:
            active_count += 1
        goal_stats[g.id] = {
            "tong_nhiem_vu": tong_nv,
            "tien_do": tien_do,
            "is_done": is_done,
        }

    q_clean = (search or "").strip().lower()
    filtered_goals = []
    for g in all_goals:
        if ma_hp and g.ma_hp != ma_hp:
            continue
        is_done = goal_stats[g.id]["is_done"]
        if trang_thai == "DA_HOAN_THANH" and not is_done:
            continue
        if trang_thai == "DANG_THUC_HIEN" and is_done:
            continue
        if q_clean and q_clean not in f"{g.ten_muc_tieu} {g.noi_dung or ''} {g.ma_hp}".lower():
            continue
        filtered_goals.append(g)

    avg_goal_progress = round(
        sum(goal_stats[g.id]["tien_do"] for g in all_goals) / len(all_goals)
    ) if all_goals else 0

    return templates.TemplateResponse(
        request,
        "goals.html",
        {
            "request": request,
            "user": user,
            "goals": filtered_goals,
            "total_goals_all": len(all_goals),
            "done_goals_count": done_count,
            "active_goals_count": active_count,
            "avg_goal_progress": avg_goal_progress,
            "goal_stats": goal_stats,
            "hoc_phan_list": hoc_phan_list,
            "current_ma_hp": ma_hp or "",
            "current_trang_thai": trang_thai or "",
            "current_search": search or "",
            "notifications": notifications,
            "active_page": "goals"
        }
    )


@app.get("/announcements", response_class=HTMLResponse)
def announcements_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    # Sinh viên chỉ nhìn thấy các thông báo đã Xuất bản (không hiện Bản nháp hoặc Đã ẩn)
    announcements = db.query(TinHocVu).filter(
        TinHocVu.trang_thai == TrangThaiTinHocVuEnum.XUAT_BAN
    ).order_by(TinHocVu.ngay_dang.desc()).all()
    notifications = lay_thong_bao_sinh_vien(user.id)

    return templates.TemplateResponse(
        request,
        "announcements.html",
        {
            "request": request,
            "user": user,
            "announcements": announcements,
            "notifications": notifications,
            "active_page": "announcements"
        }
    )


def _parse_announcement_status(raw_status: Optional[str]) -> TrangThaiTinHocVuEnum:
    val = (raw_status or "XUAT_BAN").strip().upper()
    mapping = {
        "NHAP": TrangThaiTinHocVuEnum.NHAP,
        "XUAT_BAN": TrangThaiTinHocVuEnum.XUAT_BAN,
        "DA_AN": TrangThaiTinHocVuEnum.DA_AN,
    }
    if val not in mapping:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Trạng thái bản tin không hợp lệ")
    return mapping[val]


class AnnouncementCreateSchema(BaseModel):
    tieu_de: str
    noi_dung: str
    trang_thai: Optional[str] = "XUAT_BAN"


class AnnouncementUpdateSchema(BaseModel):
    tieu_de: Optional[str] = None
    noi_dung: Optional[str] = None
    trang_thai: Optional[str] = None


class AnnouncementStatusSchema(BaseModel):
    trang_thai: str


@app.post("/api/announcements", status_code=status.HTTP_201_CREATED)
def api_create_announcement(
    payload: AnnouncementCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Chỉ Quản trị viên mới có quyền đăng bản tin học vụ"
        )
    
    if not payload.tieu_de or not payload.tieu_de.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tiêu đề không được để trống")
    if not payload.noi_dung or not payload.noi_dung.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nội dung không được để trống")

    status_enum = _parse_announcement_status(payload.trang_thai)
    tin_moi = TinHocVu(
        tieu_de=payload.tieu_de.strip(),
        noi_dung=payload.noi_dung.strip(),
        trang_thai=status_enum,
        ngay_dang=datetime.now()
    )
    db.add(tin_moi)
    db.commit()
    db.refresh(tin_moi)
    return {
        "message": "Đã lưu bản tin nháp!" if status_enum == TrangThaiTinHocVuEnum.NHAP else "Đăng bản tin học vụ thành công!",
        "id": tin_moi.id,
        "tieu_de": tin_moi.tieu_de,
        "noi_dung": tin_moi.noi_dung,
        "trang_thai": tin_moi.trang_thai.value,
        "ngay_dang": tin_moi.ngay_dang.strftime("%H:%M - %d/%m/%Y")
    }


@app.put("/api/announcements/{tin_id}")
def api_update_announcement(
    tin_id: int,
    payload: AnnouncementUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    tin = db.query(TinHocVu).filter(TinHocVu.id == tin_id).first()
    if not tin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bản tin học vụ")

    if payload.tieu_de is not None:
        clean_title = payload.tieu_de.strip()
        if not clean_title:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tiêu đề không được để trống")
        tin.tieu_de = clean_title
    if payload.noi_dung is not None:
        clean_body = payload.noi_dung.strip()
        if not clean_body:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nội dung không được để trống")
        tin.noi_dung = clean_body
    if payload.trang_thai is not None:
        tin.trang_thai = _parse_announcement_status(payload.trang_thai)

    db.commit()
    db.refresh(tin)
    return {
        "message": "Cập nhật bản tin học vụ thành công!",
        "id": tin.id,
        "tieu_de": tin.tieu_de,
        "noi_dung": tin.noi_dung,
        "trang_thai": tin.trang_thai.value,
        "ngay_dang": tin.ngay_dang.strftime("%H:%M - %d/%m/%Y")
    }


@app.patch("/api/announcements/{tin_id}/status")
def api_change_announcement_status(
    tin_id: int,
    payload: AnnouncementStatusSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    tin = db.query(TinHocVu).filter(TinHocVu.id == tin_id).first()
    if not tin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bản tin học vụ")
    tin.trang_thai = _parse_announcement_status(payload.trang_thai)
    if tin.trang_thai == TrangThaiTinHocVuEnum.XUAT_BAN:
        tin.ngay_dang = datetime.now()
    db.commit()
    db.refresh(tin)
    labels = {
        TrangThaiTinHocVuEnum.XUAT_BAN: "Đã xuất bản thông báo!",
        TrangThaiTinHocVuEnum.NHAP: "Đã chuyển thông báo về bản nháp.",
        TrangThaiTinHocVuEnum.DA_AN: "Đã ẩn thông báo khỏi trang sinh viên.",
    }
    return {
        "message": labels.get(tin.trang_thai, "Đã cập nhật trạng thái"),
        "id": tin.id,
        "trang_thai": tin.trang_thai.value,
        "ngay_dang": tin.ngay_dang.strftime("%H:%M - %d/%m/%Y")
    }


@app.delete("/api/announcements/{tin_id}")
def api_delete_announcement(
    tin_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Chỉ Quản trị viên mới có quyền xóa bản tin"
        )
    tin = db.query(TinHocVu).filter(TinHocVu.id == tin_id).first()
    if not tin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bản tin học vụ")
    db.delete(tin)
    db.commit()
    return {"message": "Đã xóa bản tin học vụ thành công"}


def _serialize_chat_message(msg: TinNhanChat, user_id: int) -> dict:
    sender_name = msg.nguoi_gui.ho_ten if msg.nguoi_gui else "Người dùng"
    is_admin = bool(msg.nguoi_gui and msg.nguoi_gui.vai_tro == VaiTroEnum.Admin)
    sender_role = "Quản trị viên" if is_admin else "Sinh viên"
    sender_avatar = msg.nguoi_gui.anh_dai_dien if (msg.nguoi_gui and msg.nguoi_gui.anh_dai_dien) else ""
    is_me = (msg.ma_sv == user_id)

    # Thống kê cảm xúc: {emoji: {"count": int, "reacted_by_me": bool}}
    reactions = {}
    for cx in (msg.cam_xuc or []):
        if cx.emoji not in reactions:
            reactions[cx.emoji] = {"count": 0, "reacted_by_me": False, "reactors": []}
        reactions[cx.emoji]["count"] += 1
        reactor_name = cx.nguoi_react.ho_ten if cx.nguoi_react else "Ai đó"
        reactions[cx.emoji]["reactors"].append(reactor_name)
        if cx.ma_sv == user_id:
            reactions[cx.emoji]["reacted_by_me"] = True

    # Trích xuất thông tin tin nhắn được trả lời (nếu có)
    reply_to_info = None
    if msg.reply_to_id and msg.reply_to:
        rt = msg.reply_to
        rt_sender = rt.nguoi_gui.ho_ten if rt.nguoi_gui else "Người dùng"
        snippet = rt.noi_dung[:60] + ("..." if len(rt.noi_dung) > 60 else "")
        reply_to_info = {
            "id": rt.id,
            "sender_name": rt_sender,
            "noi_dung": snippet
        }

    return {
        "id": msg.id,
        "ma_sv": msg.ma_sv,
        "sender_name": sender_name,
        "sender_role": sender_role,
        "sender_avatar": sender_avatar,
        "is_me": is_me,
        "is_admin": is_admin,
        "noi_dung": msg.noi_dung,
        "thoi_gian": msg.thoi_gian.strftime("%H:%M - %d/%m/%Y") if msg.thoi_gian else "",
        "reply_to": reply_to_info,
        "reactions": reactions
    }


@app.get("/chat", response_class=HTMLResponse)
def chat_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    notifications = lay_thong_bao_sinh_vien(user.id)

    # Lấy tối đa 100 tin nhắn mới nhất trực tiếp từ CSDL (tránh tải toàn bộ lịch sử)
    raw_messages = (
        db.query(TinNhanChat)
        .options(
            joinedload(TinNhanChat.nguoi_gui),
            joinedload(TinNhanChat.cam_xuc),
            joinedload(TinNhanChat.reply_to).joinedload(TinNhanChat.nguoi_gui)
        )
        .order_by(TinNhanChat.id.desc())
        .limit(100)
        .all()
    )
    raw_messages.reverse()

    initial_messages = [_serialize_chat_message(msg, user.id) for msg in raw_messages]

    return templates.TemplateResponse(
        request,
        "chat.html",
        {
            "request": request,
            "user": user,
            "notifications": notifications,
            "initial_messages": initial_messages,
            "active_page": "chat"
        }
    )


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    recent_users = db.query(TaiKhoan).order_by(TaiKhoan.id.desc()).limit(6).all()
    recent_announcements = db.query(TinHocVu).order_by(TinHocVu.ngay_dang.desc()).limit(5).all()
    mon_mau_list = lay_danh_sach_mon_mau(db)
    stats_detail = lay_thong_ke_he_thong_chi_tiet(db, period="week")

    system_stats = {
        "tong_nguoi_dung": stats_detail["kpi"]["total_users"],
        "tai_khoan_hoat_dong": stats_detail["kpi"]["active_users"],
        "tong_nhiem_vu": stats_detail["kpi"]["total_tasks"],
        "nhiem_vu_hoan_thanh": stats_detail["kpi"]["completed_tasks"],
        "ty_le_hoan_thanh": stats_detail["kpi"]["avg_completion_rate"],
        "tong_hoc_phan": stats_detail["kpi"]["total_system_courses"],
        "tong_dang_ky_hp": stats_detail["kpi"]["total_registrations"],
    }

    return templates.TemplateResponse(
        request,
        "admin/index.html",
        {
            "request": request,
            "user": user,
            "recent_users": recent_users,
            "recent_announcements": recent_announcements,
            "mon_mau_list": mon_mau_list,
            "notifications": [],
            "system_stats": system_stats,
            "stats_detail": stats_detail,
            "la_admin_goc": bool(user.id == 1 or user.email == "admin@studyplan.vn"),
            "active_page": "admin"
        }
    )


@app.get("/admin/users", response_class=HTMLResponse)
def admin_users_page(
    request: Request,
    q: str = Query("", description="Từ khóa tìm kiếm tên, email hoặc mã SV"),
    role: str = Query("all", description="Lọc theo vai trò"),
    status_filter: str = Query("all", description="Lọc theo trạng thái khóa"),
    page: int = Query(1, ge=1),
    per_page: int = Query(12, ge=5, le=50),
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    all_users = lay_danh_sach_tai_khoan(db)
    q_clean = (q or "").strip().lower()
    filtered = []
    for u in all_users:
        if role in ("Admin", "SinhVien") and u.vai_tro.value != role:
            continue
        if status_filter == "active" and u.trang_thai_khoa:
            continue
        if status_filter == "locked" and not u.trang_thai_khoa:
            continue
        if q_clean:
            haystack = f"{u.ho_ten or ''} {u.email or ''} {u.ma_sinh_vien or ''} {u.lop or ''} {u.khoa or ''}".lower()
            if q_clean not in haystack:
                continue
        filtered.append(u)

    total_filtered = len(filtered)
    total_pages = max(1, (total_filtered + per_page - 1) // per_page)
    safe_page = min(page, total_pages)
    start_idx = (safe_page - 1) * per_page
    end_idx = start_idx + per_page
    paged_users = filtered[start_idx:end_idx]

    return templates.TemplateResponse(
        request,
        "admin/users.html",
        {
            "request": request,
            "user": user,
            "users": paged_users,
            "total_all": len(all_users),
            "total_active": sum(1 for u in all_users if not u.trang_thai_khoa),
            "total_locked": sum(1 for u in all_users if u.trang_thai_khoa),
            "total_filtered": total_filtered,
            "page": safe_page,
            "per_page": per_page,
            "total_pages": total_pages,
            "start_item": start_idx + 1 if total_filtered > 0 else 0,
            "end_item": min(end_idx, total_filtered),
            "q": q or "",
            "role_filter": role or "all",
            "status_filter": status_filter or "all",
            "notifications": [],
            "la_admin_goc": bool(user.id == 1 or user.email == "admin@studyplan.vn"),
            "active_page": "admin_users"
        }
    )


@app.get("/admin/announcements", response_class=HTMLResponse)
def admin_announcements_page(
    request: Request,
    status_filter: str = Query("all"),
    q: str = Query(""),
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    all_ann = db.query(TinHocVu).order_by(TinHocVu.ngay_dang.desc()).all()
    q_clean = (q or "").strip().lower()
    filtered_ann = []
    for tin in all_ann:
        if status_filter in ("XUAT_BAN", "NHAP", "DA_AN") and tin.trang_thai.value != status_filter:
            continue
        if q_clean and q_clean not in f"{tin.tieu_de} {tin.noi_dung}".lower():
            continue
        filtered_ann.append(tin)

    counts = {
        "all": len(all_ann),
        "XUAT_BAN": sum(1 for a in all_ann if a.trang_thai == TrangThaiTinHocVuEnum.XUAT_BAN),
        "NHAP": sum(1 for a in all_ann if a.trang_thai == TrangThaiTinHocVuEnum.NHAP),
        "DA_AN": sum(1 for a in all_ann if a.trang_thai == TrangThaiTinHocVuEnum.DA_AN),
    }

    return templates.TemplateResponse(
        request,
        "admin/announcements.html",
        {
            "request": request,
            "user": user,
            "announcements": filtered_ann,
            "counts": counts,
            "status_filter": status_filter or "all",
            "q": q or "",
            "notifications": [],
            "active_page": "admin_announcements"
        }
    )


@app.get("/admin/stats", response_class=HTMLResponse)
def admin_stats_page(
    request: Request,
    period: str = Query("week"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    stats = lay_thong_ke_he_thong_chi_tiet(db, period=period, start_date=start_date, end_date=end_date)
    return templates.TemplateResponse(
        request,
        "admin/stats.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "notifications": [],
            "active_page": "admin_stats"
        }
    )


@app.get("/admin/stats/export/excel")
def admin_stats_export_excel(
    period: str = Query("week"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    stats = lay_thong_ke_he_thong_chi_tiet(db, period=period, start_date=start_date, end_date=end_date)
    xlsx_bytes = xuat_bao_cao_thong_ke_xlsx(stats)
    filename = f"bao_cao_thong_ke_{stats['period']}_{date.today().strftime('%Y%m%d')}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@app.get("/admin/stats/export/pdf", response_class=HTMLResponse)
def admin_stats_export_pdf(
    request: Request,
    period: str = Query("week"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    stats = lay_thong_ke_he_thong_chi_tiet(db, period=period, start_date=start_date, end_date=end_date)
    return templates.TemplateResponse(
        request,
        "admin/stats_pdf.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "exported_at": datetime.now().strftime("%H:%M - %d/%m/%Y"),
        }
    )


@app.get("/admin/courses", response_class=HTMLResponse)
def admin_courses_page(
    request: Request,
    q: str = Query(""),
    db: Session = Depends(get_db)
):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới được truy cập")

    mon_mau_list = lay_danh_sach_mon_mau(db)
    reg_counts = dict(
        db.query(SinhVienHocPhan.ma_hp, func.count(SinhVienHocPhan.id))
        .group_by(SinhVienHocPhan.ma_hp)
        .all()
    )
    q_clean = (q or "").strip().lower()
    if q_clean:
        mon_mau_filtered = [
            hp for hp in mon_mau_list
            if q_clean in f"{hp.ma_hp} {hp.ten_hp}".lower()
        ]
    else:
        mon_mau_filtered = mon_mau_list

    return templates.TemplateResponse(
        request,
        "admin/courses.html",
        {
            "request": request,
            "user": user,
            "mon_mau_list": mon_mau_filtered,
            "total_system_courses": len(mon_mau_list),
            "existing_codes": [hp.ma_hp for hp in mon_mau_list],
            "reg_counts": reg_counts,
            "q": q or "",
            "notifications": [],
            "active_page": "admin_courses"
        }
    )


# =========================================================================
# REST API ROUTERS (CHO AJAX / FETCH TỪ FRONTEND VÀ SWAGGER UI)
# =========================================================================

class TaskCreateSchema(BaseModel):
    ten_nhiem_vu: str
    ma_hp: str
    deadline: Union[datetime, date, str]
    muc_uu_tien: Optional[str] = "Trung bình"
    ma_muc_tieu: Optional[int] = None
    mo_ta: Optional[str] = None
    ngay_bat_dau: Optional[Union[datetime, date, str]] = None
    ghi_chu: Optional[str] = None
    loai_muc: Optional[str] = "NHIEM_VU"


class TaskProgressSchema(BaseModel):
    phan_tram: int = Field(ge=0, le=100)


class ScheduleCreateSchema(BaseModel):
    loai_lich: str
    ngay: date
    khung_gio: str
    ma_hp: Optional[str] = None
    phong_hoc: Optional[str] = None
    giang_vien: Optional[str] = None
    noi_dung: Optional[str] = None
    lap_lai_hang_tuan: bool = False
    ngay_ket_thuc: Optional[date] = None
    lap_theo_thu: Optional[List[int]] = None


class ScheduleUpdateSchema(BaseModel):
    loai_lich: Optional[str] = None
    ngay: Optional[date] = None
    khung_gio: Optional[str] = None
    ma_hp: Optional[str] = None
    phong_hoc: Optional[str] = None
    giang_vien: Optional[str] = None
    noi_dung: Optional[str] = None


class CourseCreateSchema(BaseModel):
    ma_hp: str
    ten_hp: str
    so_tin_chi: int = 3
    ten_lop: Optional[str] = "Lớp chuẩn"
    link_slide: Optional[str] = None
    link_drive: Optional[str] = None
    link_nhom: Optional[str] = None


class SubtaskCreateSchema(BaseModel):
    tieu_de: str


class SubtaskUpdateSchema(BaseModel):
    hoan_thanh: Optional[bool] = None
    tieu_de: Optional[str] = None


class PomodoroCompleteSchema(BaseModel):
    ma_nhiem_vu: Optional[int] = None
    thoi_luong_phut: int = 45
    loai_phien: str = "FOCUS"


class TaskUpdateSchema(BaseModel):
    ten_nhiem_vu: Optional[str] = None
    mo_ta: Optional[str] = None
    ma_hp: Optional[str] = None
    ma_muc_tieu: Optional[int] = None
    ngay_bat_dau: Optional[Union[datetime, date, str]] = None
    deadline: Optional[Union[datetime, date, str]] = None
    muc_uu_tien: Optional[str] = None
    phan_tram: Optional[int] = None
    trang_thai: Optional[str] = None
    ghi_chu: Optional[str] = None
    loai_muc: Optional[str] = None


# Task APIs

@app.get("/api/tasks/overdue/count")
def api_get_overdue_tasks_count(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return {"count": 0}
    
    from app.models.task import NhiemVuHocTap, TrangThaiNhiemVuEnum
    from datetime import datetime
    now = datetime.now()
    
    count = db.query(NhiemVuHocTap).filter(
        NhiemVuHocTap.ma_sv == user.id,
        NhiemVuHocTap.phan_tram < 100,
        (NhiemVuHocTap.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN) | (NhiemVuHocTap.deadline < now)
    ).count()
    
    return {"count": count}

@app.get("/api/tasks/active")
def api_get_active_tasks(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    tasks = (
        db.query(NhiemVuHocTap)
        .filter(
            NhiemVuHocTap.ma_sv == user.id,
            NhiemVuHocTap.phan_tram < 100
        )
        .order_by(NhiemVuHocTap.deadline.asc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": t.id,
            "ten_nhiem_vu": t.ten_nhiem_vu,
            "ma_hp": t.ma_hp,
            "phan_tram": t.phan_tram
        }
        for t in tasks
    ]


@app.get("/api/tasks/{task_id}")
def api_get_task_detail(
    task_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == task_id, NhiemVuHocTap.ma_sv == user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhiệm vụ học tập")
    return serialize_task(task)


class OnboardingInitSchema(BaseModel):
    ho_ten: Optional[str] = None
    ma_sinh_vien: Optional[str] = None
    lop: Optional[str] = None
    khoa: Optional[str] = None
    chuyen_nganh: Optional[str] = None
    quan_ly_bai_tap: bool = True
    quan_ly_lich_hoc: bool = True
    quan_ly_deadline: bool = True
    quan_ly_muc_tieu: bool = True


@app.post("/api/onboarding/dismiss")
def api_onboarding_dismiss(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    """Đánh dấu tài khoản đã hiển thị Onboarding 1 lần duy nhất."""
    if not user.da_thiet_lap:
        user.da_thiet_lap = True
        db.commit()
    return {"status": "ok"}


@app.post("/api/onboarding/init-data")
def api_onboarding_init_data(
    payload: OnboardingInitSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    """Lưu thông tin cá nhân sau bước Onboarding cho tài khoản mới (không tự tạo học phần, thời khóa biểu, nhiệm vụ hay mục tiêu sẵn)."""

    if payload.ho_ten:
        user.ho_ten = payload.ho_ten.strip()
    if user.vai_tro != VaiTroEnum.Admin and payload.ma_sinh_vien and payload.ma_sinh_vien.strip():
        raw_msv = payload.ma_sinh_vien.strip()
        if not re.match(r"^[A-Za-z0-9]{6,20}$", raw_msv):
            raise HTTPException(status_code=400, detail="Mã sinh viên chỉ gồm 6–20 ký tự chữ hoặc số")
        dup = db.query(TaiKhoan).filter(TaiKhoan.ma_sinh_vien == raw_msv, TaiKhoan.id != user.id).first()
        if dup:
            raise HTTPException(status_code=400, detail="Mã sinh viên đã tồn tại trong hệ thống")
        user.ma_sinh_vien = raw_msv
    if payload.lop:
        user.lop = payload.lop.strip()
    khoa_val = (payload.khoa or payload.chuyen_nganh or "").strip()
    if khoa_val:
        user.khoa = khoa_val

    user.da_thiet_lap = True
    db.commit()
    return {"status": "success", "message": "Đã lưu thông tin cá nhân thành công!"}


@app.post("/api/tasks", status_code=status.HTTP_201_CREATED)
def api_create_task(
    payload: TaskCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = tao_nhiem_vu(
        db=db,
        ma_sv=user.id,
        ten=payload.ten_nhiem_vu,
        deadline=payload.deadline,
        muc_uu_tien=payload.muc_uu_tien,
        ma_hp=payload.ma_hp,
        ma_muc_tieu=payload.ma_muc_tieu,
        mo_ta=payload.mo_ta,
        ngay_bat_dau=payload.ngay_bat_dau,
        ghi_chu=payload.ghi_chu,
        loai_muc=payload.loai_muc
    )
    return serialize_task(task)


@app.put("/api/tasks/{task_id}")
def api_update_task_full(
    task_id: int,
    payload: TaskUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = cap_nhat_thong_tin_nhiem_vu(
        db=db,
        task_id=task_id,
        ma_sv=user.id,
        ten_nhiem_vu=payload.ten_nhiem_vu,
        mo_ta=payload.mo_ta,
        ma_hp=payload.ma_hp,
        ma_muc_tieu=payload.ma_muc_tieu,
        ngay_bat_dau=payload.ngay_bat_dau,
        deadline=payload.deadline,
        muc_uu_tien=payload.muc_uu_tien,
        phan_tram=payload.phan_tram,
        trang_thai=payload.trang_thai,
        ghi_chu=payload.ghi_chu,
        loai_muc=payload.loai_muc
    )
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == task.id)
        .first()
    )
    return serialize_task(task)


@app.patch("/api/tasks/{task_id}/progress")
def api_update_task_progress(
    task_id: int,
    payload: TaskProgressSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = cap_nhat_tien_do(db, task_id, payload.phan_tram, ma_sv=user.id)
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == task.id)
        .first()
    )
    return serialize_task(task)


@app.delete("/api/tasks/{task_id}")
def api_delete_task(
    task_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xoa_nhiem_vu(db, task_id, user.id)
    return {"message": "Đã xóa nhiệm vụ thành công"}


# Subtasks APIs (Checklist việc con tự tính % tiến độ)
@app.get("/api/tasks/{task_id}/subtasks")
def api_get_task_subtasks(
    task_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == task_id, NhiemVuHocTap.ma_sv == user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhiệm vụ học tập")
    return serialize_task(task)


@app.post("/api/tasks/{task_id}/subtasks", status_code=status.HTTP_201_CREATED)
def api_create_subtask(
    task_id: int,
    payload: SubtaskCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    res = tao_subtask(db, task_id, user.id, payload.tieu_de)
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == res["task"].id)
        .first()
    )
    return {
        "subtask": {
            "id": res["subtask"].id,
            "tieu_de": res["subtask"].tieu_de,
            "hoan_thanh": res["subtask"].hoan_thanh,
            "thu_tu": res["subtask"].thu_tu,
        },
        "task": serialize_task(task),
    }


@app.patch("/api/subtasks/{subtask_id}")
def api_update_subtask(
    subtask_id: int,
    payload: SubtaskUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    res = cap_nhat_subtask(db, subtask_id, user.id, hoan_thanh=payload.hoan_thanh, tieu_de=payload.tieu_de)
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == res["task"].id)
        .first()
    )
    return {
        "subtask": {
            "id": res["subtask"].id,
            "tieu_de": res["subtask"].tieu_de,
            "hoan_thanh": res["subtask"].hoan_thanh,
            "thu_tu": res["subtask"].thu_tu,
        },
        "task": serialize_task(task),
    }


@app.delete("/api/subtasks/{subtask_id}")
def api_delete_subtask(
    subtask_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task = xoa_subtask(db, subtask_id, user.id)
    task = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.subtasks))
        .filter(NhiemVuHocTap.id == task.id)
        .first()
    )
    return {"task": serialize_task(task)}


@app.get("/api/dashboard/data")
def api_dashboard_data(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    thong_ke = lay_thong_ke_dashboard(db, user.id)

    def _serialize_dash_task(t: NhiemVuHocTap) -> dict:
        d = serialize_task(t)
        d["ten_hp_full"] = getattr(t, "ten_hp_full", t.ma_hp)
        d["muc_do"] = getattr(t, "muc_do", "")
        d["so_ngay_tre"] = getattr(t, "so_ngay_tre", 0)
        d["so_ngay_con"] = getattr(t, "so_ngay_con", 0)
        d["gio_deadline"] = getattr(t, "gio_deadline", "")
        return d

    return {
        "cards": thong_ke["cards"],
        "ty_le_hoan_thanh": thong_ke["ty_le_hoan_thanh"],
        "chart_data": thong_ke["chart_data"],
        "can_lam_ngay": [_serialize_dash_task(t) for t in thong_ke["can_lam_ngay"]],
        "nen_lam_hom_nay": [_serialize_dash_task(t) for t in thong_ke["nen_lam_hom_nay"]],
        "co_the_lam_sau": [_serialize_dash_task(t) for t in thong_ke["co_the_lam_sau"]],
        "da_hoan_thanh_list": [_serialize_dash_task(t) for t in thong_ke["da_hoan_thanh_list"][:5]],
    }


# Schedule APIs
@app.get("/api/schedules")
def api_get_schedules(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    return lay_danh_sach_lich(db, user.id)


@app.get("/api/schedules/upcoming")
def api_get_upcoming_schedules(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    schedules = db.query(Lich).filter(
        Lich.ma_sv == user.id,
        Lich.ngay == date.today()
    ).all()
    schedules.sort(key=lambda s: parse_khung_gio_minutes(s.khung_gio)[0])
    return [
        {
            "id": s.id,
            "ma_hp": s.ma_hp or "",
            "ten_hp": s.hoc_phan.ten_hp if s.hoc_phan else "",
            "course_color": get_course_color(s.ma_hp),
            "loai_lich": s.loai_lich.value,
            "ngay_iso": s.ngay.isoformat(),
            "ngay_display": s.ngay.strftime("%d/%m/%Y"),
            "khung_gio": s.khung_gio,
            "phong_hoc": s.phong_hoc or "",
            "giang_vien": s.giang_vien or "",
            "noi_dung": s.noi_dung or "",
        }
        for s in schedules
    ]


@app.get("/api/schedules/export.ics")
def api_export_schedules_ics(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    """Xuất thời khóa biểu sinh viên ra định dạng chuẩn iCalendar (.ics) để nhập vào Google Calendar / Outlook."""
    schedules = db.query(Lich).filter(Lich.ma_sv == user.id).order_by(Lich.ngay.asc()).all()
    hp_map = {hp.ma_hp: hp.ten_hp for hp in db.query(HocPhan).all()}

    def _ics_escape(val: str) -> str:
        return (val or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//StudyPlan//Student Schedule//VI",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:StudyPlan - Thoi Khoa Bieu",
    ]

    for s in schedules:
        start_hm = "07:00"
        end_hm = "09:00"
        if s.khung_gio and "-" in s.khung_gio:
            parts = [p.strip() for p in s.khung_gio.split("-", 1)]
            if len(parts[0]) >= 4:
                start_hm = parts[0][:5]
            if len(parts[1]) >= 4:
                end_hm = parts[1][:5]
        try:
            sh, sm = [int(x) for x in start_hm.split(":")]
            eh, em = [int(x) for x in end_hm.split(":")]
            dt_start = datetime.combine(s.ngay, time(sh, sm))
            if (eh == 24 and em == 0) or (eh == 0 and em == 0 and sh > 0):
                dt_end = datetime.combine(s.ngay + timedelta(days=1), time(0, 0))
            else:
                dt_end = datetime.combine(s.ngay, time(eh, em))
        except Exception:
            dt_start = datetime.combine(s.ngay, time(7, 0))
            dt_end = datetime.combine(s.ngay, time(9, 0))

        course_name = hp_map.get(s.ma_hp, s.ma_hp or "Tự học")
        summary = f"[{s.ma_hp}] {course_name}" if s.ma_hp else course_name
        desc_parts = []
        if s.giang_vien:
            desc_parts.append(f"Giảng viên: {s.giang_vien}")
        if s.noi_dung:
            desc_parts.append(s.noi_dung)
        description = " | ".join(desc_parts)

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:studyplan-lich-{s.id}-{user.id}@studyplan.local",
            f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART:{dt_start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND:{dt_end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"LOCATION:{_ics_escape(s.phong_hoc or '')}",
            f"DESCRIPTION:{_ics_escape(description)}",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")
    ics_content = "\r\n".join(lines) + "\r\n"
    return Response(
        content=ics_content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="studyplan_schedule.ics"'}
    )


@app.post("/api/schedules", status_code=status.HTTP_201_CREATED)
def api_create_schedule(
    payload: ScheduleCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    lich = them_lich(
        db=db,
        ma_sv=user.id,
        ngay=payload.ngay,
        khung_gio=payload.khung_gio,
        loai_lich=payload.loai_lich,
        ma_hp=payload.ma_hp,
        phong_hoc=payload.phong_hoc,
        giang_vien=payload.giang_vien,
        noi_dung=payload.noi_dung,
        lap_lai=payload.lap_lai_hang_tuan,
        ngay_ket_thuc=payload.ngay_ket_thuc,
        lap_theo_thu=payload.lap_theo_thu
    )
    return {
        "id": lich.id,
        "ngay": lich.ngay.isoformat(),
        "khung_gio": lich.khung_gio,
        "loai_lich": lich.loai_lich.value,
        "so_buoi_da_tao": getattr(lich, "so_buoi_da_tao", 1),
        "so_buoi_bo_qua": getattr(lich, "so_buoi_bo_qua", 0)
    }


@app.delete("/api/schedules/{schedule_id}")
def api_delete_schedule(
    schedule_id: int,
    xoa_tat_ca_tuan: bool = Query(False),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xoa_lich(db, schedule_id, user.id, xoa_tat_ca_tuan=xoa_tat_ca_tuan)
    return {"message": "Đã xóa lịch thành công"}


@app.get("/api/schedules/{schedule_id}")
def api_get_schedule_detail(
    schedule_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    lich = db.query(Lich).filter(Lich.id == schedule_id, Lich.ma_sv == user.id).first()
    if not lich:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch học")
    return {
        "id": lich.id,
        "ma_hp": lich.ma_hp or "",
        "ngay": lich.ngay.strftime("%Y-%m-%d"),
        "khung_gio": lich.khung_gio,
        "loai_lich": lich.loai_lich.value,
        "phong_hoc": lich.phong_hoc or "",
        "giang_vien": lich.giang_vien or "",
        "noi_dung": lich.noi_dung or ""
    }


@app.put("/api/schedules/{schedule_id}")
def api_update_schedule(
    schedule_id: int,
    payload: ScheduleUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    lich = cap_nhat_lich(
        db=db,
        lich_id=schedule_id,
        ma_sv=user.id,
        ngay=payload.ngay,
        khung_gio=payload.khung_gio,
        loai_lich=payload.loai_lich,
        ma_hp=payload.ma_hp,
        phong_hoc=payload.phong_hoc,
        giang_vien=payload.giang_vien,
        noi_dung=payload.noi_dung
    )
    return {
        "id": lich.id,
        "ngay": lich.ngay.isoformat(),
        "khung_gio": lich.khung_gio,
        "loai_lich": lich.loai_lich.value
    }


# Helper kiểm tra Quản trị viên tối cao (Root Admin)
def la_admin_toi_cao(user: Optional[TaiKhoan]) -> bool:
    if not user:
        return False
    return user.id == 1 or user.email == "admin@studyplan.vn"


# Admin APIs: Khóa / Mở khóa tài khoản
@app.post("/api/admin/users/{user_id}/lock")
@app.post("/api/admin/users/{user_id}/unlock")
@app.post("/api/admin/users/{user_id}/toggle-lock")
def api_toggle_user_lock(
    user_id: int,
    request: Request,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    if user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không được phép tự khóa tài khoản chính mình"
        )
    target = db.query(TaiKhoan).filter(TaiKhoan.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản người dùng")
    if la_admin_toi_cao(target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không được phép khóa tài khoản Quản trị viên tối cao"
        )

    path = request.url.path
    if path.endswith("/lock"):
        target.trang_thai_khoa = True
    elif path.endswith("/unlock"):
        target.trang_thai_khoa = False
    else:
        target.trang_thai_khoa = not target.trang_thai_khoa

    db.commit()
    db.refresh(target)
    return {
        "id": target.id,
        "email": target.email,
        "trang_thai_khoa": target.trang_thai_khoa
    }


# Admin APIs: Cấp quyền quản trị viên (Chỉ Admin tối cao mới được thực hiện)
@app.post("/api/admin/users/{user_id}/grant-admin")
def api_grant_admin_role(
    user_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    if not la_admin_toi_cao(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ Quản trị viên tối cao mới có quyền cấp quyền quản trị hệ thống cho người khác"
        )
    if user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không được phép tự cấp quyền cho chính mình"
        )
    target_user = db.query(TaiKhoan).filter(TaiKhoan.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản người dùng")

    target_user.vai_tro = VaiTroEnum.Admin
    target_user.ma_sinh_vien = None
    db.commit()
    db.refresh(target_user)
    return {
        "message": f"Đã cấp quyền Quản trị viên cho tài khoản {target_user.ho_ten} thành công!",
        "user_id": target_user.id,
        "vai_tro": target_user.vai_tro.value
    }


# Admin APIs: Thu hồi quyền quản trị viên (Chỉ Admin tối cao mới được thực hiện)
@app.post("/api/admin/users/{user_id}/revoke-admin")
def api_revoke_admin_role(
    user_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    if not la_admin_toi_cao(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ Quản trị viên tối cao mới có quyền thu hồi quyền quản trị"
        )
    if user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không được phép tự hạ quyền của chính mình"
        )
    target_user = db.query(TaiKhoan).filter(TaiKhoan.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản người dùng")

    target_user.vai_tro = VaiTroEnum.SinhVien
    if not target_user.ma_sinh_vien:
        target_user.ma_sinh_vien = tao_ma_sinh_vien_tu_dong(db)
    db.commit()
    db.refresh(target_user)
    return {
        "message": f"Đã thu hồi quyền Quản trị viên của {target_user.ho_ten}, chuyển về Sinh viên.",
        "user_id": target_user.id,
        "vai_tro": target_user.vai_tro.value
    }


class ResetPasswordSchema(BaseModel):
    new_password: str


@app.post("/api/admin/users/{user_id}/reset-password")
def api_admin_reset_password(
    user_id: int,
    payload: ResetPasswordSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    target = xu_ly_dat_lai_mat_khau(db, user, user_id, payload.new_password)
    return {
        "message": f"Đã đặt lại mật khẩu cho tài khoản {target.ho_ten} ({target.email}) thành công!",
        "user_id": target.id
    }


@app.get("/api/admin/stats")
def api_admin_stats(
    period: str = Query("week"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    return lay_thong_ke_he_thong_chi_tiet(db, period=period, start_date=start_date, end_date=end_date)


class SystemCourseUpdateSchema(BaseModel):
    ma_hp: Optional[str] = None
    ten_hp: str
    so_tin_chi: int = 3


@app.get("/api/admin/courses/check-duplicate")
@app.get("/api/admin/system-courses/check-duplicate")
def api_check_duplicate_course_code(
    ma_hp: str = Query(...),
    exclude_ma_hp: Optional[str] = Query(None),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    clean_code = (ma_hp or "").strip().upper()
    clean_exclude = (exclude_ma_hp or "").strip().upper()
    exists = False
    if clean_code and clean_code != clean_exclude:
        exists = db.query(HocPhan).filter(HocPhan.ma_hp == clean_code).first() is not None
    return {"ma_hp": clean_code, "exists": exists}


# Admin APIs: Thêm học phần mẫu hệ thống (hỗ trợ cả /courses và /system-courses)
@app.post("/api/admin/courses", status_code=status.HTTP_201_CREATED)
@app.post("/api/admin/system-courses", status_code=status.HTTP_201_CREATED)
def api_create_sample_course(
    payload: CourseCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    mon_mau = xu_ly_them_mon_mau(
        db=db,
        ma_hp=payload.ma_hp,
        ten_hp=payload.ten_hp,
        so_tin_chi=payload.so_tin_chi
    )
    _invalidate_course_catalog_cache()
    return {
        "ma_hp": mon_mau.ma_hp,
        "ten_hp": mon_mau.ten_hp,
        "so_tin_chi": mon_mau.so_tin_chi,
        "la_danh_muc_he_thong": mon_mau.la_danh_muc_he_thong
    }


@app.put("/api/admin/courses/{ma_hp}")
@app.put("/api/admin/system-courses/{ma_hp}")
def api_update_sample_course(
    ma_hp: str,
    payload: SystemCourseUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    updated = xu_ly_cap_nhat_mon_mau(
        db=db,
        ma_hp_cu=ma_hp,
        ma_hp_moi=payload.ma_hp,
        ten_hp=payload.ten_hp,
        so_tin_chi=payload.so_tin_chi
    )
    _invalidate_course_catalog_cache()
    return {
        "message": f"Đã cập nhật học phần mẫu {updated.ma_hp} thành công!",
        "ma_hp": updated.ma_hp,
        "ten_hp": updated.ten_hp,
        "so_tin_chi": updated.so_tin_chi,
        "la_danh_muc_he_thong": updated.la_danh_muc_he_thong
    }


# Admin APIs: Xóa học phần mẫu hệ thống (hỗ trợ cả /courses và /system-courses)
@app.delete("/api/admin/courses/{ma_hp}")
@app.delete("/api/admin/system-courses/{ma_hp}")
def api_delete_sample_course(
    ma_hp: str,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    xu_ly_xoa_mon_mau(db, ma_hp)
    _invalidate_course_catalog_cache()
    return {"message": f"Đã xóa môn học mẫu {ma_hp.upper()} khỏi hệ thống thành công"}


# Admin APIs: Xem chi tiết học phần, nhiệm vụ và tiến độ học tập của từng tài khoản
@app.get("/api/admin/users/{user_id}/progress")
def api_admin_get_user_progress(
    user_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    xac_thuc_admin(user)
    target = db.query(TaiKhoan).filter(TaiKhoan.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản người dùng")

    # Lấy danh sách học phần sinh viên đăng ký
    reg_courses = db.query(SinhVienHocPhan).options(joinedload(SinhVienHocPhan.hoc_phan)).filter(
        SinhVienHocPhan.ma_sv == user_id
    ).all()

    courses_data = []
    tong_tin_chi = 0
    for reg in reg_courses:
        ten_hp = reg.hoc_phan.ten_hp if reg.hoc_phan else ""
        so_tin_chi = reg.hoc_phan.so_tin_chi if reg.hoc_phan else 0
        tong_tin_chi += so_tin_chi
        courses_data.append({
            "ma_hp": reg.ma_hp,
            "ten_hp": ten_hp,
            "so_tin_chi": so_tin_chi,
            "ten_lop": reg.ten_lop or "Lớp chuẩn"
        })

    # Lấy danh sách nhiệm vụ học tập
    tasks = db.query(NhiemVuHocTap).options(joinedload(NhiemVuHocTap.hoc_phan)).filter(
        NhiemVuHocTap.ma_sv == user_id
    ).order_by(NhiemVuHocTap.deadline.asc()).all()

    tasks_data = []
    so_hoan_thanh = 0
    so_dang_lam = 0
    so_chua_lam = 0
    so_qua_han = 0
    tong_phan_tram = 0

    for t in tasks:
        if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH:
            so_hoan_thanh += 1
        elif t.trang_thai == TrangThaiNhiemVuEnum.DANG_THUC_HIEN:
            so_dang_lam += 1
        elif t.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN:
            so_qua_han += 1
        else:
            so_chua_lam += 1

        tong_phan_tram += (t.phan_tram or 0)

        tasks_data.append({
            "id": t.id,
            "ten_nhiem_vu": t.ten_nhiem_vu,
            "ma_hp": t.ma_hp,
            "ten_hp": t.hoc_phan.ten_hp if t.hoc_phan else t.ma_hp,
            "deadline": t.deadline.strftime("%H:%M %d/%m/%Y") if t.deadline else "",
            "muc_uu_tien": t.muc_uu_tien.value if hasattr(t.muc_uu_tien, 'value') else str(t.muc_uu_tien),
            "phan_tram": t.phan_tram or 0,
            "trang_thai": t.trang_thai.value if hasattr(t.trang_thai, 'value') else str(t.trang_thai)
        })

    tong_nhiem_vu = len(tasks)
    phan_tram_tb = round(tong_phan_tram / tong_nhiem_vu) if tong_nhiem_vu > 0 else 0

    # Lấy danh sách mục tiêu
    goals = db.query(MucTieu).filter(MucTieu.ma_sv == user_id).all()
    goals_data = []
    for g in goals:
        goals_data.append({
            "id": g.id,
            "ten_muc_tieu": g.ten_muc_tieu,
            "ma_hp": g.ma_hp,
            "thoi_han": g.thoi_han.strftime("%d/%m/%Y %H:%M") if g.thoi_han else "",
            "trang_thai": g.trang_thai.value if hasattr(g.trang_thai, 'value') else str(g.trang_thai)
        })

    return {
        "user": {
            "id": target.id,
            "ho_ten": target.ho_ten,
            "ma_sinh_vien": target.ma_sinh_vien or "",
            "email": target.email,
            "vai_tro": target.vai_tro.value if hasattr(target.vai_tro, 'value') else str(target.vai_tro),
            "trang_thai_khoa": target.trang_thai_khoa,
            "anh_dai_dien": target.anh_dai_dien or "/static/img/avatars/avatar1.webp",
            "ngay_tao": target.ngay_tao.strftime("%d/%m/%Y") if target.ngay_tao else ""
        },
        "stats": {
            "tong_hoc_phan": len(courses_data),
            "tong_tin_chi": tong_tin_chi,
            "tong_nhiem_vu": tong_nhiem_vu,
            "hoan_thanh": so_hoan_thanh,
            "dang_lam": so_dang_lam,
            "chua_lam": so_chua_lam,
            "qua_han": so_qua_han,
            "phan_tram_trung_binh": phan_tram_tb,
            "tong_muc_tieu": len(goals_data)
        },
        "courses": courses_data,
        "tasks": tasks_data,
        "goals": goals_data
    }


class GoalCreateSchema(BaseModel):
    ten_muc_tieu: str
    ma_hp: str
    noi_dung: Optional[str] = None
    thoi_han: Optional[Union[datetime, date, str]] = None


class CourseUpdateSchema(BaseModel):
    ten_hp: Optional[str] = None
    so_tin_chi: Optional[int] = None
    ten_lop: Optional[str] = None
    link_slide: Optional[str] = None
    link_drive: Optional[str] = None
    link_nhom: Optional[str] = None


class GoalUpdateSchema(BaseModel):
    ten_muc_tieu: Optional[str] = None
    ma_hp: Optional[str] = None
    noi_dung: Optional[str] = None
    thoi_han: Optional[Union[datetime, date, str]] = None
    trang_thai: Optional[str] = None


_COURSE_CATALOG_CACHE: Optional[List[dict]] = None
_COURSE_CATALOG_CACHE_TS: float = 0.0
_COURSE_CATALOG_TTL: float = 300.0


def _invalidate_course_catalog_cache():
    global _COURSE_CATALOG_CACHE, _COURSE_CATALOG_CACHE_TS
    _COURSE_CATALOG_CACHE = None
    _COURSE_CATALOG_CACHE_TS = 0.0


# Student Courses API
@app.get("/api/courses/catalog")
def api_get_course_catalog(
    response: Response,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    """Lấy danh mục học phần chuẩn hệ thống để sinh viên chọn gợi ý khi thêm môn"""
    global _COURSE_CATALOG_CACHE, _COURSE_CATALOG_CACHE_TS
    now_ts = pytime.monotonic()
    if _COURSE_CATALOG_CACHE is None or (now_ts - _COURSE_CATALOG_CACHE_TS) > _COURSE_CATALOG_TTL:
        courses = db.query(HocPhan).filter(
            HocPhan.la_danh_muc_he_thong == True
        ).order_by(HocPhan.ma_hp.asc()).all()
        _COURSE_CATALOG_CACHE = [
            {"ma_hp": c.ma_hp, "ten_hp": c.ten_hp, "so_tin_chi": c.so_tin_chi}
            for c in courses
        ]
        _COURSE_CATALOG_CACHE_TS = now_ts
    response.headers["Cache-Control"] = "private, max-age=120"
    return _COURSE_CATALOG_CACHE


@app.get("/api/courses/{ma_hp}")
def api_get_course_detail(
    ma_hp: str,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    sv_hp = db.query(SinhVienHocPhan).filter(
        SinhVienHocPhan.ma_sv == user.id,
        SinhVienHocPhan.ma_hp == ma_hp
    ).first()
    hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp).first()
    if not hp:
        raise HTTPException(status_code=404, detail="Không tìm thấy học phần")
    return {
        "ma_hp": hp.ma_hp,
        "ten_hp": hp.ten_hp,
        "so_tin_chi": hp.so_tin_chi,
        "ten_lop": sv_hp.ten_lop if sv_hp else "Lớp chuẩn",
        "link_slide": (sv_hp.link_slide or "") if sv_hp else "",
        "link_drive": (sv_hp.link_drive or "") if sv_hp else "",
        "link_nhom": (sv_hp.link_nhom or "") if sv_hp else "",
        "la_danh_muc_he_thong": False,
        "co_the_xoa": True
    }


@app.put("/api/courses/{ma_hp}")
def api_update_course(
    ma_hp: str,
    payload: CourseUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    sv_hp = db.query(SinhVienHocPhan).filter(
        SinhVienHocPhan.ma_sv == user.id,
        SinhVienHocPhan.ma_hp == ma_hp
    ).first()
    if not sv_hp:
        sv_hp = SinhVienHocPhan(ma_sv=user.id, ma_hp=ma_hp, ten_lop="Lớp chuẩn")
        db.add(sv_hp)

    if payload.ten_lop is not None and payload.ten_lop.strip():
        sv_hp.ten_lop = payload.ten_lop.strip()
    if payload.link_slide is not None:
        sv_hp.link_slide = _sanitize_resource_url(payload.link_slide)
    if payload.link_drive is not None:
        sv_hp.link_drive = _sanitize_resource_url(payload.link_drive)
    if payload.link_nhom is not None:
        sv_hp.link_nhom = _sanitize_resource_url(payload.link_nhom)

    hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp).first()
    if hp:
        if payload.ten_hp is not None and payload.ten_hp.strip():
            hp.ten_hp = payload.ten_hp.strip()
        if payload.so_tin_chi is not None:
            hp.so_tin_chi = payload.so_tin_chi

    db.commit()
    return {
        "ma_hp": ma_hp,
        "ten_hp": hp.ten_hp if hp else "",
        "so_tin_chi": hp.so_tin_chi if hp else 3,
        "ten_lop": sv_hp.ten_lop,
        "link_slide": sv_hp.link_slide or "",
        "link_drive": sv_hp.link_drive or "",
        "link_nhom": sv_hp.link_nhom or "",
    }


@app.post("/api/courses", status_code=status.HTTP_201_CREATED)
def api_student_create_course(
    payload: CourseCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    ma_clean = payload.ma_hp.strip().upper()
    ten_lop_clean = (payload.ten_lop or "Lớp chuẩn").strip()

    # Kiểm tra xem sinh viên này đã có học phần này trong kế hoạch chưa
    existing_sv = db.query(SinhVienHocPhan).filter(
        SinhVienHocPhan.ma_sv == user.id,
        SinhVienHocPhan.ma_hp == ma_clean
    ).first()
    if existing_sv:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Mã học phần {ma_clean} đã có trong kế hoạch của bạn")

    # Kiểm tra trong HocPhan chung
    hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_clean).first()
    if not hp:
        hp = HocPhan(
            ma_hp=ma_clean,
            ten_hp=payload.ten_hp.strip(),
            so_tin_chi=payload.so_tin_chi,
            ma_sv=user.id,
            la_danh_muc_he_thong=False
        )
        db.add(hp)
        db.flush()
    else:
        if hp.ma_sv == user.id:
            hp.ten_hp = payload.ten_hp.strip()
            hp.so_tin_chi = payload.so_tin_chi

    new_sv_hp = SinhVienHocPhan(
        ma_sv=user.id,
        ma_hp=ma_clean,
        ten_lop=ten_lop_clean,
        link_slide=_sanitize_resource_url(payload.link_slide),
        link_drive=_sanitize_resource_url(payload.link_drive),
        link_nhom=_sanitize_resource_url(payload.link_nhom),
    )
    db.add(new_sv_hp)
    db.commit()
    db.refresh(new_sv_hp)

    return {
        "ma_hp": hp.ma_hp,
        "ten_hp": hp.ten_hp,
        "so_tin_chi": hp.so_tin_chi,
        "ten_lop": new_sv_hp.ten_lop,
        "link_slide": new_sv_hp.link_slide or "",
        "link_drive": new_sv_hp.link_drive or "",
        "link_nhom": new_sv_hp.link_nhom or "",
    }


def _parse_goal_datetime(raw_val: Optional[Union[datetime, date, str]]) -> Optional[datetime]:
    """Chuẩn hóa thời hạn mục tiêu hỗ trợ cả ngày (YYYY-MM-DD) và ngày+giờ (YYYY-MM-DDTHH:MM)."""
    if raw_val is None:
        return None
    if isinstance(raw_val, datetime):
        dt = raw_val
    elif isinstance(raw_val, date):
        dt = datetime.combine(raw_val, time(23, 59, 0))
    else:
        s = str(raw_val).strip()
        if not s:
            return None
        if len(s) == 10:
            dt = datetime.strptime(s, "%Y-%m-%d").replace(hour=23, minute=59, second=0)
        else:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if hasattr(dt, "tzinfo") and dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


# Student Goals API
@app.get("/api/goals/{goal_id}")
def api_get_goal_detail(
    goal_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    goal = db.query(MucTieu).filter(MucTieu.id == goal_id, MucTieu.ma_sv == user.id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục tiêu")
    return {
        "id": goal.id,
        "ten_muc_tieu": goal.ten_muc_tieu,
        "ma_hp": goal.ma_hp,
        "noi_dung": goal.noi_dung or "",
        "thoi_han": goal.thoi_han.strftime("%Y-%m-%dT%H:%M") if goal.thoi_han else "",
        "thoi_han_display": goal.thoi_han.strftime("%d/%m/%Y %H:%M") if goal.thoi_han else "",
        "trang_thai": goal.trang_thai.value
    }


def _compute_goal_progress(db: Session, user_id: int, ma_hp: str) -> tuple[int, int]:
    hp_tasks = db.query(NhiemVuHocTap).filter(
        NhiemVuHocTap.ma_sv == user_id,
        NhiemVuHocTap.ma_hp == ma_hp
    ).all()
    tong = len(hp_tasks)
    tien_do = round(sum(t.phan_tram for t in hp_tasks) / tong) if tong > 0 else 0
    return tong, tien_do


@app.put("/api/goals/{goal_id}")
def api_update_goal(
    goal_id: int,
    payload: GoalUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    goal = db.query(MucTieu).filter(MucTieu.id == goal_id, MucTieu.ma_sv == user.id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục tiêu")
    if payload.ten_muc_tieu is not None and payload.ten_muc_tieu.strip():
        goal.ten_muc_tieu = payload.ten_muc_tieu.strip()
    if payload.ma_hp is not None and payload.ma_hp.strip():
        goal.ma_hp = payload.ma_hp.strip()
    if payload.noi_dung is not None:
        goal.noi_dung = payload.noi_dung.strip() if payload.noi_dung else None
    if payload.thoi_han is not None:
        goal.thoi_han = _parse_goal_datetime(payload.thoi_han)
    if payload.trang_thai is not None:
        for t_item in TrangThaiMucTieuEnum:
            if t_item.value == payload.trang_thai:
                goal.trang_thai = t_item
                break
    db.commit()
    db.refresh(goal)
    tong_nv, tien_do = _compute_goal_progress(db, user.id, goal.ma_hp)
    return {
        "id": goal.id,
        "ten_muc_tieu": goal.ten_muc_tieu,
        "ma_hp": goal.ma_hp,
        "noi_dung": goal.noi_dung or "",
        "thoi_han": goal.thoi_han.strftime("%Y-%m-%dT%H:%M") if goal.thoi_han else "",
        "thoi_han_display": goal.thoi_han.strftime("%d/%m/%Y %H:%M") if goal.thoi_han else "",
        "trang_thai": goal.trang_thai.value,
        "tong_nhiem_vu": tong_nv,
        "tien_do": tien_do,
    }


@app.post("/api/goals", status_code=status.HTTP_201_CREATED)
def api_student_create_goal(
    payload: GoalCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    goal = MucTieu(
        ma_sv=user.id,
        ma_hp=payload.ma_hp.strip(),
        ten_muc_tieu=payload.ten_muc_tieu.strip(),
        noi_dung=payload.noi_dung.strip() if payload.noi_dung else None,
        thoi_han=_parse_goal_datetime(payload.thoi_han),
        trang_thai=TrangThaiMucTieuEnum.DANG_THUC_HIEN
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    tong_nv, tien_do = _compute_goal_progress(db, user.id, goal.ma_hp)
    return {
        "id": goal.id,
        "ten_muc_tieu": goal.ten_muc_tieu,
        "ma_hp": goal.ma_hp,
        "noi_dung": goal.noi_dung or "",
        "thoi_han": goal.thoi_han.strftime("%Y-%m-%dT%H:%M") if goal.thoi_han else "",
        "thoi_han_display": goal.thoi_han.strftime("%d/%m/%Y %H:%M") if goal.thoi_han else "",
        "trang_thai": goal.trang_thai.value,
        "tong_nhiem_vu": tong_nv,
        "tien_do": tien_do,
    }


@app.delete("/api/courses/{ma_hp}")
def api_delete_course(
    ma_hp: str,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    sv_hp = db.query(SinhVienHocPhan).filter(
        SinhVienHocPhan.ma_sv == user.id,
        SinhVienHocPhan.ma_hp == ma_hp
    ).first()

    custom_hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp, HocPhan.ma_sv == user.id).first()

    if not sv_hp and not custom_hp:
        raise HTTPException(status_code=404, detail="Không tìm thấy học phần trong danh sách của bạn")

    if sv_hp:
        db.delete(sv_hp)

    if custom_hp:
        other_sv_count = db.query(SinhVienHocPhan).filter(SinhVienHocPhan.ma_hp == ma_hp).count()
        if other_sv_count == 0:
            db.delete(custom_hp)

    # Dọn dẹp dữ liệu lịch học, mục tiêu, nhiệm vụ của sinh viên này đối với môn đã xóa
    db.query(Lich).filter(Lich.ma_sv == user.id, Lich.ma_hp == ma_hp).delete(synchronize_session=False)
    db.query(MucTieu).filter(MucTieu.ma_sv == user.id, MucTieu.ma_hp == ma_hp).delete(synchronize_session=False)
    db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_sv == user.id, NhiemVuHocTap.ma_hp == ma_hp).delete(synchronize_session=False)

    db.commit()
    return {"message": f"Đã xóa học phần {ma_hp} khỏi kế hoạch học tập thành công"}


@app.delete("/api/goals/{goal_id}")
def api_delete_goal(
    goal_id: int,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    goal = db.query(MucTieu).filter(MucTieu.id == goal_id, MucTieu.ma_sv == user.id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục tiêu cần xóa")
    db.delete(goal)
    db.commit()
    return {"message": "Đã xóa mục tiêu thành công"}


# Notifications API
@app.post("/api/notifications/read")
@app.post("/api/notifications/mark-read")
def api_mark_notifications_read(
    payload: Optional[dict] = Body(default=None),
    user: TaiKhoan = Depends(get_current_user_required)
):
    notif_id = (payload or {}).get("id")
    danh_dau_da_doc(user.id, notif_id)
    return {"message": "Đã đánh dấu đã đọc tất cả thông báo"}


# Pomodoro Focus Session APIs
@app.get("/api/pomodoro/today")
def api_get_pomodoro_today(
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    today = date.today()
    sessions = (
        db.query(PhienTapTrung)
        .filter(
            PhienTapTrung.ma_sv == user.id,
            PhienTapTrung.ngay == today,
            PhienTapTrung.loai_phien == "FOCUS"
        )
        .all()
    )
    return {
        "count": len(sessions),
        "total_minutes": sum(s.thoi_luong_phut for s in sessions),
    }


@app.post("/api/pomodoro/complete", status_code=status.HTTP_201_CREATED)
def api_complete_pomodoro(
    payload: PomodoroCompleteSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    task_id = payload.ma_nhiem_vu
    if task_id is not None:
        task = db.query(NhiemVuHocTap).filter(
            NhiemVuHocTap.id == task_id,
            NhiemVuHocTap.ma_sv == user.id
        ).first()
        if not task:
            task_id = None

    session_item = PhienTapTrung(
        ma_sv=user.id,
        ma_nhiem_vu=task_id,
        thoi_luong_phut=max(1, min(180, payload.thoi_luong_phut)),
        loai_phien="BREAK" if payload.loai_phien == "BREAK" else "FOCUS",
        ngay=date.today(),
        hoan_thanh_luc=datetime.utcnow()
    )
    db.add(session_item)
    db.commit()

    today_count = db.query(PhienTapTrung).filter(
        PhienTapTrung.ma_sv == user.id,
        PhienTapTrung.ngay == date.today(),
        PhienTapTrung.loai_phien == "FOCUS"
    ).count()
    return {"id": session_item.id, "today_count": today_count}


# Global Quick Search API (Ctrl + K)
@app.get("/api/search")
def api_global_search(
    q: str = Query("", max_length=100),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    keyword = (q or "").strip()
    kw_lower = keyword.lower()

    courses = lay_danh_sach_hoc_phan_sinh_vien(db, user.id)
    matched_courses = []
    for c in courses:
        if not kw_lower or kw_lower in c.ma_hp.lower() or kw_lower in c.ten_hp.lower():
            matched_courses.append({
                "type": "course",
                "id": c.ma_hp,
                "title": f"{c.ma_hp} - {c.ten_hp}",
                "subtitle": f"{c.so_tin_chi} tín chỉ • {c.ten_lop}",
                "url": "/courses"
            })
        if len(matched_courses) >= 5:
            break

    task_query = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_sv == user.id)
    if keyword:
        task_query = task_query.filter(
            (NhiemVuHocTap.ten_nhiem_vu.ilike(f"%{keyword}%")) |
            (NhiemVuHocTap.ma_hp.ilike(f"%{keyword}%")) |
            (NhiemVuHocTap.mo_ta.ilike(f"%{keyword}%"))
        )
    tasks = task_query.order_by(NhiemVuHocTap.deadline.asc()).limit(8).all()
    matched_tasks = [
        {
            "type": "task",
            "id": t.id,
            "title": t.ten_nhiem_vu,
            "subtitle": f"{t.ma_hp} • {t.phan_tram}% • Hạn {t.deadline.strftime('%d/%m/%Y')}",
            "url": f"/{'assignments' if t.loai_muc == 'BAI_TAP' else 'tasks'}?search={t.ten_nhiem_vu}"
        }
        for t in tasks
    ]

    sched_query = db.query(Lich).filter(Lich.ma_sv == user.id, Lich.ngay >= date.today())
    if keyword:
        sched_query = sched_query.filter(
            (Lich.ma_hp.ilike(f"%{keyword}%")) |
            (Lich.phong_hoc.ilike(f"%{keyword}%")) |
            (Lich.noi_dung.ilike(f"%{keyword}%"))
        )
    scheds = sched_query.order_by(Lich.ngay.asc()).limit(5).all()
    matched_schedules = [
        {
            "type": "schedule",
            "id": s.id,
            "title": f"{s.ma_hp or 'Lịch'} ({s.khung_gio})",
            "subtitle": f"{s.ngay.strftime('%d/%m/%Y')} • {s.phong_hoc or 'Chưa có phòng'}",
            "url": "/calendar"
        }
        for s in scheds
    ]

    return {
        "courses": matched_courses,
        "tasks": matched_tasks,
        "schedules": matched_schedules
    }


# Cron Trigger Test API
@app.post("/api/cron/trigger")
def api_trigger_cron(db: Session = Depends(get_db)):
    so_luong = quet_dinh_ky(db)
    return {"message": f"Đã quét thành công {so_luong} nhiệm vụ"}


# Chat API (Phòng Chat Cộng Đồng Học Tập)
class ChatMessageCreateSchema(BaseModel):
    noi_dung: str
    reply_to_id: Optional[int] = None


class ChatReactSchema(BaseModel):
    emoji: str


@app.get("/api/chat/messages")
def api_get_chat_messages(
    limit: int = 50,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    messages = (
        db.query(TinNhanChat)
        .options(
            joinedload(TinNhanChat.nguoi_gui),
            joinedload(TinNhanChat.cam_xuc),
            joinedload(TinNhanChat.reply_to).joinedload(TinNhanChat.nguoi_gui)
        )
        .order_by(TinNhanChat.id.asc())
        .all()
    )
    if len(messages) > limit:
        messages = messages[-limit:]

    return [_serialize_chat_message(msg, user.id) for msg in messages]


@app.post("/api/chat/messages", status_code=status.HTTP_201_CREATED)
def api_send_chat_message(
    payload: ChatMessageCreateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    noi_dung = payload.noi_dung.strip()
    if not noi_dung:
        raise HTTPException(status_code=400, detail="Nội dung tin nhắn không được để trống")

    # Kiểm tra tin nhắn được reply có tồn tại không
    reply_to_id = payload.reply_to_id
    if reply_to_id:
        parent = db.query(TinNhanChat).filter(TinNhanChat.id == reply_to_id).first()
        if not parent:
            reply_to_id = None

    msg = TinNhanChat(
        ma_sv=user.id,
        noi_dung=noi_dung,
        thoi_gian=datetime.utcnow() + timedelta(hours=7),
        reply_to_id=reply_to_id
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    # Nạp quan hệ để serialize
    msg = (
        db.query(TinNhanChat)
        .options(
            joinedload(TinNhanChat.nguoi_gui),
            joinedload(TinNhanChat.cam_xuc),
            joinedload(TinNhanChat.reply_to).joinedload(TinNhanChat.nguoi_gui)
        )
        .filter(TinNhanChat.id == msg.id)
        .first()
    )
    return _serialize_chat_message(msg, user.id)


@app.post("/api/chat/messages/{msg_id}/react")
def api_react_to_message(
    msg_id: int,
    payload: ChatReactSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    emoji = payload.emoji.strip()
    if not emoji:
        raise HTTPException(status_code=400, detail="Emoji không được để trống")

    msg = db.query(TinNhanChat).filter(TinNhanChat.id == msg_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Không tìm thấy tin nhắn")

    existing = db.query(TinNhanCamXuc).filter(
        TinNhanCamXuc.ma_tin_nhan == msg_id,
        TinNhanCamXuc.ma_sv == user.id
    ).first()

    if existing:
        if existing.emoji == emoji:
            db.delete(existing)
        else:
            existing.emoji = emoji
    else:
        new_rx = TinNhanCamXuc(ma_tin_nhan=msg_id, ma_sv=user.id, emoji=emoji)
        db.add(new_rx)

    db.commit()

    # Tính toán lại reactions
    all_reactions = db.query(TinNhanCamXuc).options(joinedload(TinNhanCamXuc.nguoi_react)).filter(TinNhanCamXuc.ma_tin_nhan == msg_id).all()
    reactions = {}
    for cx in all_reactions:
        if cx.emoji not in reactions:
            reactions[cx.emoji] = {"count": 0, "reacted_by_me": False, "reactors": []}
        reactions[cx.emoji]["count"] += 1
        reactor_name = cx.nguoi_react.ho_ten if cx.nguoi_react else "Ai đó"
        reactions[cx.emoji]["reactors"].append(reactor_name)
        if cx.ma_sv == user.id:
            reactions[cx.emoji]["reacted_by_me"] = True

    return {"msg_id": msg_id, "reactions": reactions}


# Avatar API - Upload hoặc đổi ảnh đại diện
@app.post("/api/user/avatar")
async def api_upload_avatar(
    file: UploadFile = File(...),
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    filename = file.filename.lower()
    allowed = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
    ext = os.path.splitext(filename)[1]
    if ext not in allowed:
        raise HTTPException(status_code=400, detail="Chỉ chấp nhận file ảnh (.jpg, .jpeg, .png, .webp, .gif)")

    os.makedirs("app/static/uploads/avatars", exist_ok=True)
    new_filename = f"avatar_user_{user.id}_{int(datetime.now().timestamp())}{ext}"
    file_path = os.path.join("app/static/uploads/avatars", new_filename)

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Dung lượng ảnh tối đa là 5MB")

    with open(file_path, "wb") as f:
        f.write(content)

    avatar_url = f"/static/uploads/avatars/{new_filename}"
    user.anh_dai_dien = avatar_url
    db.commit()
    db.refresh(user)

    return {"message": "Cập nhật ảnh đại diện thành công", "avatar_url": avatar_url}


class AvatarSelectSchema(BaseModel):
    avatar_url: str


@app.post("/api/user/avatar/select")
def api_select_avatar(
    payload: AvatarSelectSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    url = payload.avatar_url.strip()
    if not url or not (url.startswith("/static/img/avatars/") or url.startswith("/static/uploads/avatars/")):
        raise HTTPException(status_code=400, detail="Đường dẫn ảnh không hợp lệ")
    user.anh_dai_dien = url
    db.commit()
    db.refresh(user)
    return {"message": "Đã chọn ảnh đại diện thành công", "avatar_url": url}


# Upload ảnh bìa cá nhân
@app.post("/api/user/media")
async def api_upload_user_media(
    file: UploadFile = File(...),
    kind: str = Form("cover"),
    user: TaiKhoan = Depends(get_current_user_required),
):
    filename = (file.filename or "").lower()
    allowed = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
    ext = os.path.splitext(filename)[1]
    if ext not in allowed:
        raise HTTPException(status_code=400, detail="Chỉ chấp nhận file ảnh (.jpg, .jpeg, .png, .webp, .gif)")

    safe_kind = "cover"
    os.makedirs("app/static/uploads/themes", exist_ok=True)
    new_filename = f"user_{user.id}_{safe_kind}_{int(datetime.now().timestamp() * 1000)}{ext}"
    file_path = os.path.join("app/static/uploads/themes", new_filename)

    content = await file.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Dung lượng ảnh tối đa là 8MB")

    with open(file_path, "wb") as f:
        f.write(content)

    media_url = f"/static/uploads/themes/{new_filename}"
    return {"message": "Tải ảnh thành công", "url": media_url, "kind": safe_kind}


# ==========================================
# HỒ SƠ & TÀI KHOẢN CÁ NHÂN (/profile)
# ==========================================
class ProfileUpdateSchema(BaseModel):
    ho_ten: str
    ma_sinh_vien: Optional[str] = None
    ngay_sinh: Optional[date] = None
    lop: Optional[str] = None
    khoa: Optional[str] = None
    chuyen_nganh: Optional[str] = None


class PasswordChangeSchema(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)

    notifications = lay_thong_bao_sinh_vien(user.id) if user.vai_tro == VaiTroEnum.SinhVien else []
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "request": request,
            "user": user,
            "notifications": notifications,
            "active_page": "profile"
        }
    )


@app.put("/api/user/profile")
def api_update_user_profile(
    payload: ProfileUpdateSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    clean_name = (payload.ho_ten or "").strip()
    if len(clean_name) < 2:
        raise HTTPException(status_code=400, detail="Họ và tên phải có ít nhất 2 ký tự")

    if payload.ngay_sinh and payload.ngay_sinh > date.today():
        raise HTTPException(status_code=400, detail="Ngày sinh không được ở tương lai")

    user.ho_ten = clean_name
    if user.vai_tro != VaiTroEnum.Admin:
        if payload.ma_sinh_vien is not None:
            raw_msv = payload.ma_sinh_vien.strip()
            if raw_msv:
                if not re.match(r"^[A-Za-z0-9]{6,20}$", raw_msv):
                    raise HTTPException(status_code=400, detail="Mã sinh viên chỉ gồm 6–20 ký tự chữ hoặc số")
                dup_msv = db.query(TaiKhoan).filter(TaiKhoan.ma_sinh_vien == raw_msv, TaiKhoan.id != user.id).first()
                if dup_msv:
                    raise HTTPException(status_code=400, detail="Mã sinh viên đã tồn tại trong hệ thống")
                user.ma_sinh_vien = raw_msv
            elif not user.ma_sinh_vien:
                user.ma_sinh_vien = tao_ma_sinh_vien_tu_dong(db)
    else:
        user.ma_sinh_vien = None

    user.ngay_sinh = payload.ngay_sinh
    user.lop = payload.lop.strip() if payload.lop and payload.lop.strip() else None
    user.khoa = payload.khoa.strip() if payload.khoa and payload.khoa.strip() else None
    user.chuyen_nganh = payload.chuyen_nganh.strip() if payload.chuyen_nganh and payload.chuyen_nganh.strip() else None
    db.commit()
    db.refresh(user)

    return {
        "message": "Cập nhật thông tin tài khoản thành công!",
        "user": {
            "id": user.id,
            "email": user.email,
            "ho_ten": user.ho_ten,
            "ma_sinh_vien": user.ma_sinh_vien or "",
            "ngay_sinh": user.ngay_sinh.isoformat() if user.ngay_sinh else "",
            "lop": user.lop or "",
            "khoa": user.khoa or "",
            "chuyen_nganh": user.chuyen_nganh or "",
            "anh_dai_dien": user.anh_dai_dien or "",
        }
    }


@app.post("/api/user/password")
def api_change_user_password(
    payload: PasswordChangeSchema,
    user: TaiKhoan = Depends(get_current_user_required),
    db: Session = Depends(get_db)
):
    if not kiem_tra_mat_khau(payload.current_password, user.mat_khau_hash):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác")
    if len(payload.new_password or "") < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải có ít nhất 6 ký tự")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Xác nhận mật khẩu mới không khớp")

    user.mat_khau_hash = bam_mat_khau(payload.new_password)
    db.commit()
    return {"message": "Đổi mật khẩu thành công!"}





