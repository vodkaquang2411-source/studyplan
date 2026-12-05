import io
import zipfile
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from xml.sax.saxutils import escape as xml_escape
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.user import TaiKhoan, VaiTroEnum
from app.models.course import HocPhan, SinhVienHocPhan
from app.models.task import NhiemVuHocTap, TrangThaiNhiemVuEnum
from app.models.schedule import Lich
from app.models.pomodoro import PhienTapTrung
from app.models.announcement import TinHocVu, TrangThaiTinHocVuEnum
from app.controllers.auth_controller import bam_mat_khau


def xac_thuc_admin(user: Optional[TaiKhoan]) -> TaiKhoan:
    """
    UC16 - Xác thực quyền quản trị viên:
    Kiểm tra nếu user không tồn tại hoặc user.vai_tro != 'Admin' thì từ chối truy cập.
    """
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu đăng nhập tài khoản Quản trị viên"
        )
    if user.vai_tro != VaiTroEnum.Admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Truy cập bị từ chối: Bạn không có quyền Quản trị viên"
        )
    return user


def xu_ly_khoa_tai_khoan(db: Session, admin_current_id: int, sv_id: int) -> TaiKhoan:
    """
    UC17, UC18 - Khóa / Mở khóa tài khoản:
    1. Ràng buộc: Không được phép tự khóa tài khoản chính mình (admin_current_id == sv_id).
    2. Đảo ngược trạng thái: user.trang_thai_khoa = not user.trang_thai_khoa.
    3. Commit CSDL.
    """
    if admin_current_id == sv_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không được phép tự khóa tài khoản chính mình"
        )

    user = db.query(TaiKhoan).filter(TaiKhoan.id == sv_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy tài khoản với ID {sv_id}"
        )

    # Đảo ngược trạng thái khóa
    user.trang_thai_khoa = not user.trang_thai_khoa
    db.commit()
    db.refresh(user)
    return user


def xu_ly_them_mon_mau(
    db: Session,
    ma_hp: str,
    ten_hp: str,
    so_tin_chi: int = 3
) -> HocPhan:
    """
    UC20 - Thêm học phần mẫu hệ thống:
    Thêm môn với la_danh_muc_he_thong = True, ma_sv = None.
    """
    ma_hp_clean = ma_hp.strip().upper()
    ten_hp_clean = ten_hp.strip()

    if not ma_hp_clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã học phần không được để trống")

    if not ten_hp_clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên học phần không được để trống")

    if so_tin_chi <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Số tín chỉ phải lớn hơn 0")

    mon_ton_tai = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp_clean).first()
    if mon_ton_tai:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Mã học phần '{ma_hp_clean}' đã tồn tại")

    mon_mau = HocPhan(
        ma_hp=ma_hp_clean,
        ten_hp=ten_hp_clean,
        so_tin_chi=so_tin_chi,
        ma_sv=None,
        la_danh_muc_he_thong=True
    )

    db.add(mon_mau)
    db.commit()
    db.refresh(mon_mau)
    return mon_mau


def lay_danh_sach_tai_khoan(db: Session) -> List[TaiKhoan]:
    """Lấy danh sách tất cả tài khoản người dùng"""
    return db.query(TaiKhoan).order_by(TaiKhoan.id.desc()).all()


def lay_danh_sach_mon_mau(db: Session) -> List[HocPhan]:
    """Lấy danh sách học phần mẫu hệ thống"""
    return db.query(HocPhan).filter(HocPhan.la_danh_muc_he_thong == True).order_by(HocPhan.ma_hp.asc()).all()


def xu_ly_xoa_mon_mau(db: Session, ma_hp: str) -> None:
    """Xóa học phần mẫu hệ thống và dọn dẹp các ràng buộc liên quan"""
    from app.models.course import SinhVienHocPhan
    from app.models.task import NhiemVuHocTap
    from app.models.goal import MucTieu
    from app.models.schedule import Lich

    ma_clean = ma_hp.strip().upper()
    hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_clean).first()
    if not hp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần '{ma_clean}'")
    if not hp.la_danh_muc_he_thong:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Chỉ được phép xóa học phần mẫu hệ thống")

    db.query(SinhVienHocPhan).filter(SinhVienHocPhan.ma_hp == ma_clean).delete(synchronize_session=False)
    db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_hp == ma_clean).delete(synchronize_session=False)
    db.query(MucTieu).filter(MucTieu.ma_hp == ma_clean).delete(synchronize_session=False)
    db.query(Lich).filter(Lich.ma_hp == ma_clean).delete(synchronize_session=False)

    db.delete(hp)
    db.commit()


def xu_ly_cap_nhat_mon_mau(
    db: Session,
    ma_hp_cu: str,
    ma_hp_moi: Optional[str],
    ten_hp: str,
    so_tin_chi: int
) -> HocPhan:
    """UC20 - Cập nhật thông tin học phần mẫu hệ thống (hỗ trợ đổi mã học phần không trùng)."""
    from app.models.goal import MucTieu

    old_code = (ma_hp_cu or "").strip().upper()
    new_code = (ma_hp_moi or old_code).strip().upper()
    ten_clean = (ten_hp or "").strip()

    hp = db.query(HocPhan).filter(HocPhan.ma_hp == old_code).first()
    if not hp or not hp.la_danh_muc_he_thong:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần mẫu '{old_code}'")

    if not new_code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã học phần không được để trống")
    if not ten_clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên học phần không được để trống")
    if so_tin_chi <= 0 or so_tin_chi > 15:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Số tín chỉ phải từ 1 đến 15")

    if new_code == old_code:
        hp.ten_hp = ten_clean
        hp.so_tin_chi = so_tin_chi
        db.commit()
        db.refresh(hp)
        return hp

    dup = db.query(HocPhan).filter(HocPhan.ma_hp == new_code).first()
    if dup:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Mã học phần '{new_code}' đã tồn tại")

    # Tạo bản ghi mã mới trước, chuyển toàn bộ khóa ngoại rồi mới xóa bản ghi cũ
    hp_new = HocPhan(
        ma_hp=new_code,
        ten_hp=ten_clean,
        so_tin_chi=so_tin_chi,
        ma_sv=None,
        la_danh_muc_he_thong=True
    )
    db.add(hp_new)
    db.flush()

    db.query(SinhVienHocPhan).filter(SinhVienHocPhan.ma_hp == old_code).update(
        {SinhVienHocPhan.ma_hp: new_code}, synchronize_session=False
    )
    db.query(NhiemVuHocTap).filter(NhiemVuHocTap.ma_hp == old_code).update(
        {NhiemVuHocTap.ma_hp: new_code}, synchronize_session=False
    )
    db.query(MucTieu).filter(MucTieu.ma_hp == old_code).update(
        {MucTieu.ma_hp: new_code}, synchronize_session=False
    )
    db.query(Lich).filter(Lich.ma_hp == old_code).update(
        {Lich.ma_hp: new_code}, synchronize_session=False
    )
    db.delete(hp)
    db.commit()
    db.refresh(hp_new)
    return hp_new


def xu_ly_dat_lai_mat_khau(
    db: Session,
    admin_user: TaiKhoan,
    target_user_id: int,
    new_password: str
) -> TaiKhoan:
    """UC17 - Đặt lại mật khẩu cho người dùng từ trang Quản trị."""
    pw = (new_password or "").strip()
    if len(pw) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mật khẩu mới phải có ít nhất 6 ký tự")

    target = db.query(TaiKhoan).filter(TaiKhoan.id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản người dùng")

    is_target_root = (target.id == 1 or target.email == "admin@studyplan.vn")
    is_actor_root = (admin_user.id == 1 or admin_user.email == "admin@studyplan.vn")
    if is_target_root and not is_actor_root:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Không có quyền đặt lại mật khẩu Quản trị viên gốc")

    target.mat_khau_hash = bam_mat_khau(pw)
    db.commit()
    db.refresh(target)
    return target


def lay_thong_ke_he_thong_chi_tiet(
    db: Session,
    period: str = "week",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> Dict[str, Any]:
    """
    UC19 - Tổng hợp số liệu thống kê toàn hệ thống theo bộ lọc thời gian (Tuần / Tháng / Học kỳ / Tùy chọn).
    """
    today = date.today()
    norm_period = (period or "week").lower()
    if norm_period not in ("week", "month", "semester", "custom"):
        norm_period = "week"

    if norm_period == "custom" and start_date and end_date:
        if start_date > end_date:
            start_date, end_date = end_date, start_date
        range_start = start_date
        range_end = end_date
    elif norm_period == "month":
        range_end = today
        range_start = today - timedelta(days=29)
    elif norm_period == "semester":
        range_end = today
        range_start = today - timedelta(days=119)
    else:
        norm_period = "week"
        range_end = today
        range_start = today - timedelta(days=6)

    # KPI toàn hệ thống
    total_users = db.query(TaiKhoan).count()
    active_users = db.query(TaiKhoan).filter(TaiKhoan.trang_thai_khoa == False).count()
    locked_users = total_users - active_users
    admin_users = db.query(TaiKhoan).filter(TaiKhoan.vai_tro == VaiTroEnum.Admin).count()
    student_users = total_users - admin_users

    total_system_courses = db.query(HocPhan).filter(HocPhan.la_danh_muc_he_thong == True).count()
    total_registrations = db.query(SinhVienHocPhan).count()

    # Nhiệm vụ trong khoảng thời gian lọc (dựa trên deadline hoặc ngay_bat_dau)
    all_tasks = db.query(NhiemVuHocTap).all()
    filtered_tasks = []
    for t in all_tasks:
        ref_dt = t.deadline or t.ngay_bat_dau
        ref_d = ref_dt.date() if isinstance(ref_dt, datetime) else ref_dt
        if ref_d and range_start <= ref_d <= range_end:
            filtered_tasks.append(t)

    # Nếu khoảng lọc chưa có deadline tương lai/quá khứ đủ rộng thì vẫn báo cả số liệu trong kỳ & toàn hệ thống
    total_tasks_all = len(all_tasks)
    completed_tasks_all = sum(1 for t in all_tasks if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH)
    avg_completion_all = round(sum(t.phan_tram or 0 for t in all_tasks) / total_tasks_all, 1) if total_tasks_all else 0.0

    tasks_in_range = len(filtered_tasks)
    completed_in_range = sum(1 for t in filtered_tasks if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH)
    avg_completion_range = round(sum(t.phan_tram or 0 for t in filtered_tasks) / tasks_in_range, 1) if tasks_in_range else avg_completion_all

    status_counts = {
        "CHUA_BAT_DAU": sum(1 for t in all_tasks if t.trang_thai == TrangThaiNhiemVuEnum.CHUA_BAT_DAU),
        "DANG_THUC_HIEN": sum(1 for t in all_tasks if t.trang_thai == TrangThaiNhiemVuEnum.DANG_THUC_HIEN),
        "DA_HOAN_THANH": completed_tasks_all,
        "QUA_HAN": sum(1 for t in all_tasks if t.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN),
    }

    # Lịch & Phiên tập trung trong khoảng lọc
    schedules_rows = db.query(Lich).filter(Lich.ngay >= range_start, Lich.ngay <= range_end).all()
    pomo_rows = db.query(PhienTapTrung).filter(PhienTapTrung.ngay >= range_start, PhienTapTrung.ngay <= range_end).all()
    total_schedules_range = len(schedules_rows)
    total_focus_range = len(pomo_rows)
    total_focus_minutes_range = sum(p.thoi_luong_phut or 0 for p in pomo_rows)

    # Chia bucket cho biểu đồ hoạt động theo tuần / tháng / học kỳ
    total_days = max(1, (range_end - range_start).days + 1)
    buckets: List[Dict[str, Any]] = []
    if total_days <= 14:
        for i in range(total_days):
            d = range_start + timedelta(days=i)
            buckets.append({"start": d, "end": d, "label": d.strftime("%d/%m")})
    elif total_days <= 45:
        step = 5
        cur = range_start
        while cur <= range_end:
            b_end = min(range_end, cur + timedelta(days=step - 1))
            buckets.append({
                "start": cur,
                "end": b_end,
                "label": f"{cur.strftime('%d/%m')}–{b_end.strftime('%d/%m')}"
            })
            cur = b_end + timedelta(days=1)
    else:
        step = 15
        cur = range_start
        while cur <= range_end:
            b_end = min(range_end, cur + timedelta(days=step - 1))
            buckets.append({
                "start": cur,
                "end": b_end,
                "label": f"{cur.strftime('%d/%m')}–{b_end.strftime('%d/%m')}"
            })
            cur = b_end + timedelta(days=1)

    labels = []
    tasks_due_series = []
    tasks_done_series = []
    schedules_series = []
    focus_series = []

    for b in buckets:
        b_start, b_end = b["start"], b["end"]
        labels.append(b["label"])

        t_due = 0
        t_done = 0
        for t in filtered_tasks:
            ref_dt = t.deadline or t.ngay_bat_dau
            ref_d = ref_dt.date() if isinstance(ref_dt, datetime) else ref_dt
            if ref_d and b_start <= ref_d <= b_end:
                t_due += 1
                if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH:
                    t_done += 1

        s_cnt = sum(1 for s in schedules_rows if b_start <= s.ngay <= b_end)
        f_cnt = sum(1 for p in pomo_rows if b_start <= p.ngay <= b_end)

        tasks_due_series.append(t_due)
        tasks_done_series.append(t_done)
        schedules_series.append(s_cnt)
        focus_series.append(f_cnt)

    # Top học phần được đăng ký nhiều nhất
    top_course_rows = (
        db.query(
            HocPhan.ma_hp,
            HocPhan.ten_hp,
            HocPhan.so_tin_chi,
            func.count(SinhVienHocPhan.id).label("so_sv")
        )
        .join(SinhVienHocPhan, SinhVienHocPhan.ma_hp == HocPhan.ma_hp)
        .group_by(HocPhan.ma_hp, HocPhan.ten_hp, HocPhan.so_tin_chi)
        .order_by(func.count(SinhVienHocPhan.id).desc())
        .limit(10)
        .all()
    )
    top_courses = [
        {"ma_hp": r.ma_hp, "ten_hp": r.ten_hp, "so_tin_chi": r.so_tin_chi, "so_sv": r.so_sv}
        for r in top_course_rows
    ]

    # Thống kê tin học vụ
    ann_published = db.query(TinHocVu).filter(TinHocVu.trang_thai == TrangThaiTinHocVuEnum.XUAT_BAN).count()
    ann_draft = db.query(TinHocVu).filter(TinHocVu.trang_thai == TrangThaiTinHocVuEnum.NHAP).count()
    ann_hidden = db.query(TinHocVu).filter(TinHocVu.trang_thai == TrangThaiTinHocVuEnum.DA_AN).count()

    return {
        "period": norm_period,
        "range_start": range_start.isoformat(),
        "range_end": range_end.isoformat(),
        "range_start_display": range_start.strftime("%d/%m/%Y"),
        "range_end_display": range_end.strftime("%d/%m/%Y"),
        "kpi": {
            "total_users": total_users,
            "active_users": active_users,
            "locked_users": locked_users,
            "admin_users": admin_users,
            "student_users": student_users,
            "total_tasks": total_tasks_all,
            "completed_tasks": completed_tasks_all,
            "avg_completion_rate": avg_completion_all,
            "tasks_in_range": tasks_in_range,
            "completed_in_range": completed_in_range,
            "avg_completion_in_range": avg_completion_range,
            "total_system_courses": total_system_courses,
            "total_registrations": total_registrations,
            "total_schedules_range": total_schedules_range,
            "total_focus_range": total_focus_range,
            "total_focus_minutes_range": total_focus_minutes_range,
            "ann_published": ann_published,
            "ann_draft": ann_draft,
            "ann_hidden": ann_hidden,
        },
        "status_counts": status_counts,
        "activity_chart": {
            "labels": labels,
            "tasks_due": tasks_due_series,
            "tasks_done": tasks_done_series,
            "schedules": schedules_series,
            "focus_sessions": focus_series,
        },
        "top_courses": top_courses,
    }


def _col_letter(idx: int) -> str:
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _build_sheet_xml(rows: List[List[Any]]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        '<sheetData>'
    ]
    for r_idx, row in enumerate(rows, start=1):
        lines.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                lines.append(f'<c r="{ref}" t="n"><v>{val}</v></c>')
            else:
                text_val = xml_escape("" if val is None else str(val))
                lines.append(f'<c r="{ref}" t="inlineStr"><is><t>{text_val}</t></is></c>')
        lines.append('</row>')
    lines.append('</sheetData></worksheet>')
    return "".join(lines)


def xuat_bao_cao_thong_ke_xlsx(stats: Dict[str, Any]) -> bytes:
    """Tạo file Excel (.xlsx) chuẩn OOXML chứa báo cáo thống kê toàn hệ thống."""
    kpi = stats["kpi"]
    chart = stats["activity_chart"]
    status_counts = stats["status_counts"]

    sheet1_rows = [
        ["BÁO CÁO THỐNG KÊ TOÀN HỆ THỐNG STUDYPLAN"],
        ["Khoảng thời gian", f"{stats['range_start_display']} - {stats['range_end_display']}"],
        ["Ngày xuất", datetime.now().strftime("%H:%M %d/%m/%Y")],
        [],
        ["Chỉ tiêu", "Giá trị"],
        ["Tổng số tài khoản", kpi["total_users"]],
        ["Số tài khoản đang hoạt động", kpi["active_users"]],
        ["Số tài khoản đã khóa", kpi["locked_users"]],
        ["Tổng số nhiệm vụ toàn hệ thống", kpi["total_tasks"]],
        ["Nhiệm vụ đã hoàn thành", kpi["completed_tasks"]],
        ["Tỷ lệ hoàn thành trung bình (%)", kpi["avg_completion_rate"]],
        ["Số học phần danh mục hệ thống", kpi["total_system_courses"]],
        ["Tổng lượt sinh viên đăng ký học phần", kpi["total_registrations"]],
        ["Số buổi học / lịch trong kỳ", kpi["total_schedules_range"]],
        ["Số phiên tập trung Pomodoro trong kỳ", kpi["total_focus_range"]],
        [],
        ["Phân bố trạng thái nhiệm vụ", "Số lượng"],
        ["Chưa bắt đầu", status_counts["CHUA_BAT_DAU"]],
        ["Đang thực hiện", status_counts["DANG_THUC_HIEN"]],
        ["Đã hoàn thành", status_counts["DA_HOAN_THANH"]],
        ["Quá hạn", status_counts["QUA_HAN"]],
    ]

    sheet2_rows = [["Mốc thời gian", "Nhiệm vụ đến hạn", "Nhiệm vụ hoàn thành", "Lịch học/Ôn tập", "Phiên tập trung"]]
    for i, label in enumerate(chart["labels"]):
        sheet2_rows.append([
            label,
            chart["tasks_due"][i],
            chart["tasks_done"][i],
            chart["schedules"][i],
            chart["focus_sessions"][i],
        ])

    sheet3_rows = [["Mã học phần", "Tên học phần", "Số tín chỉ", "Số sinh viên đăng ký"]]
    for c in stats["top_courses"]:
        sheet3_rows.append([c["ma_hp"], c["ten_hp"], c["so_tin_chi"], c["so_sv"]])

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>'
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets>'
            '<sheet name="TongQuan" sheetId="1" r:id="rId1"/>'
            '<sheet name="HoatDongTheoKy" sheetId="2" r:id="rId2"/>'
            '<sheet name="TopHocPhan" sheetId="3" r:id="rId3"/>'
            '</sheets></workbook>'
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>'
            '</Relationships>'
        )
        zf.writestr("xl/worksheets/sheet1.xml", _build_sheet_xml(sheet1_rows))
        zf.writestr("xl/worksheets/sheet2.xml", _build_sheet_xml(sheet2_rows))
        zf.writestr("xl/worksheets/sheet3.xml", _build_sheet_xml(sheet3_rows))

    return buf.getvalue()

