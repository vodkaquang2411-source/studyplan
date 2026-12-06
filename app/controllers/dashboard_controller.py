from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from app.models.task import NhiemVuHocTap, TrangThaiNhiemVuEnum, MucUuTienEnum
from app.models.course import HocPhan


def lay_thong_ke_dashboard(db: Session, ma_sv: int) -> Dict[str, Any]:
    """
    2.3.8 - Tổng hợp dữ liệu Dashboard:
    - Tổng số nhiệm vụ.
    - Số nhiệm vụ đã hoàn thành.
    - Số nhiệm vụ đang thực hiện.
    - Số nhiệm vụ chưa bắt đầu.
    - Số nhiệm vụ quá hạn.
    - Tỷ lệ hoàn thành.
    - Khối lượng nhiệm vụ theo học phần.
    - Các deadline gần nhất.
    """
    all_tasks = (
        db.query(NhiemVuHocTap)
        .options(
            joinedload(NhiemVuHocTap.subtasks),
            joinedload(NhiemVuHocTap.hoc_phan)
        )
        .filter(NhiemVuHocTap.ma_sv == ma_sv)
        .all()
    )
    now = datetime.now()

    tong_nhiem_vu = len(all_tasks)
    da_hoan_thanh = 0
    dang_lam = 0
    chua_bat_dau = 0
    qua_han = 0
    tong_tien_do = 0

    khoi_luong_theo_hp: Dict[str, int] = {}

    for t in all_tasks:
        tong_tien_do += t.phan_tram
        hp_key = t.ma_hp
        khoi_luong_theo_hp[hp_key] = khoi_luong_theo_hp.get(hp_key, 0) + 1

        if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH or t.phan_tram == 100:
            da_hoan_thanh += 1
        elif t.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN or (now > t.deadline and t.phan_tram < 100):
            qua_han += 1
        elif t.trang_thai == TrangThaiNhiemVuEnum.CHUA_BAT_DAU and t.phan_tram == 0:
            chua_bat_dau += 1
        else:
            dang_lam += 1

    ty_le_hoan_thanh = round((tong_tien_do / (tong_nhiem_vu * 100)) * 100) if tong_nhiem_vu > 0 else 0

    # Phân loại thông minh các nhiệm vụ cho giao diện "Hôm nay"
    today = now.date()
    can_lam_ngay = []     # Quá hạn hoặc hạn trong ngày hôm nay
    nen_lam_hom_nay = []  # Hạn trong 1 - 3 ngày tới
    co_the_lam_sau = []   # Hạn > 3 ngày tới
    da_hoan_thanh_list = [] # Đã hoàn thành

    # Thứ trong tuần bằng tiếng Việt
    thu_map = {
        0: "Thứ Hai",
        1: "Thứ Ba",
        2: "Thứ Tư",
        3: "Thứ Năm",
        4: "Thứ Sáu",
        5: "Thứ Bảy",
        6: "Chủ Nhật"
    }
    today_vietnamese = f"{thu_map.get(now.weekday(), 'Hôm nay')}, {now.strftime('%d/%m/%Y')}"

    # Lấy tên học phần trực tiếp từ relationship đã joinedload (tránh query thừa)
    hoc_phan_dict = {
        t.ma_hp: (t.hoc_phan.ten_hp if t.hoc_phan else t.ma_hp)
        for t in all_tasks
    }
    phan_bo_hoc_phan = [
        {"ma_hp": ma_hp, "ten_hp": hoc_phan_dict.get(ma_hp, ma_hp), "so_nhiem_vu": count}
        for ma_hp, count in khoi_luong_theo_hp.items()
    ]

    for t in all_tasks:
        # Gắn tên học phần nếu chưa có
        t.ten_hp_full = hoc_phan_dict.get(t.ma_hp, t.ma_hp)
        
        is_done = (t.phan_tram == 100 or t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH)
        if is_done:
            da_hoan_thanh_list.append(t)
            continue

        dl_date = t.deadline.date()
        diff_days = (dl_date - today).days

        if now > t.deadline or diff_days < 0:
            # Quá hạn
            t.muc_do = "QUA_HAN"
            t.so_ngay_tre = max(1, (today - dl_date).days)
            can_lam_ngay.append(t)
        elif diff_days == 0:
            # Hạn hôm nay
            t.muc_do = "HOM_NAY"
            t.gio_deadline = t.deadline.strftime("%H:%M")
            can_lam_ngay.append(t)
        elif 1 <= diff_days <= 3:
            # 1 - 3 ngày tới
            t.muc_do = "SAP_TOI"
            t.so_ngay_con = diff_days
            nen_lam_hom_nay.append(t)
        else:
            # Còn nhiều thời gian (> 3 ngày)
            t.muc_do = "CON_NHIEU_THOI_GIAN"
            t.so_ngay_con = diff_days
            co_the_lam_sau.append(t)

    # Sắp xếp theo mức độ cấp bách
    can_lam_ngay.sort(key=lambda x: x.deadline)
    nen_lam_hom_nay.sort(key=lambda x: x.deadline)
    co_the_lam_sau.sort(key=lambda x: x.deadline)
    da_hoan_thanh_list.sort(key=lambda x: x.deadline, reverse=True)

    # Danh sách deadline cận kề từ all_tasks (tránh query lần 2)
    deadline_can_ke = sorted(
        (t for t in all_tasks if t.trang_thai != TrangThaiNhiemVuEnum.DA_HOAN_THANH),
        key=lambda x: x.deadline
    )[:6]

    # Dữ liệu 7 ngày gần nhất cho Chart.js
    labels = []
    data_hoan_thanh = []
    data_con_lai = []

    for i in range(6, -1, -1):
        ngay_moc = (now - timedelta(days=i)).date()
        labels.append(ngay_moc.strftime("%d/%m"))
        count_ht = 0
        count_cl = 0
        for t in all_tasks:
            if t.deadline.date() == ngay_moc:
                if t.phan_tram == 100 or t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH:
                    count_ht += 1
                else:
                    count_cl += 1
        data_hoan_thanh.append(count_ht)
        data_con_lai.append(count_cl)

    return {
        "cards": {
            "tong": tong_nhiem_vu,
            "da_hoan_thanh": da_hoan_thanh,
            "dang_lam": dang_lam,
            "chua_bat_dau": chua_bat_dau,
            "qua_han": qua_han,
        },
        "ty_le_hoan_thanh": ty_le_hoan_thanh,
        "khoi_luong_theo_hp": khoi_luong_theo_hp,
        "phan_bo_hoc_phan": phan_bo_hoc_phan,
        "deadline_can_ke": deadline_can_ke,
        "can_lam_ngay": can_lam_ngay,
        "nen_lam_hom_nay": nen_lam_hom_nay,
        "co_the_lam_sau": co_the_lam_sau,
        "da_hoan_thanh_list": da_hoan_thanh_list,
        "today_vietnamese": today_vietnamese,
        "chart_data": {
            "labels": labels,
            "hoan_thanh": data_hoan_thanh,
            "con_lai": data_con_lai
        }
    }


def lay_bao_cao_tuan(db: Session, ma_sv: int, target_date: Optional[date] = None) -> Dict[str, Any]:
    """
    2.3.9 - Báo cáo tuần:
    - Tổng số nhiệm vụ trong tuần.
    - Số nhiệm vụ đã hoàn thành.
    - Số nhiệm vụ đang thực hiện.
    - Số nhiệm vụ quá hạn.
    - Tỷ lệ hoàn thành.
    - Khối lượng nhiệm vụ theo từng học phần.
    """
    if target_date is None:
        target_date = date.today()

    # Tính thứ 2 đầu tuần và Chủ nhật cuối tuần
    start_of_week = target_date - timedelta(days=target_date.weekday())
    end_of_week = start_of_week + timedelta(days=6)

    start_dt = datetime.combine(start_of_week, datetime.min.time())
    end_dt = datetime.combine(end_of_week, datetime.max.time())

    # Lấy các nhiệm vụ có hạn nộp hoặc bắt đầu trong tuần này
    week_tasks = (
        db.query(NhiemVuHocTap)
        .options(joinedload(NhiemVuHocTap.hoc_phan))
        .filter(
            NhiemVuHocTap.ma_sv == ma_sv,
            NhiemVuHocTap.deadline >= start_dt,
            NhiemVuHocTap.deadline <= end_dt
        )
        .order_by(NhiemVuHocTap.deadline.asc())
        .all()
    )

    now = datetime.now()
    tong_tuan = len(week_tasks)
    hoan_thanh_tuan = 0
    dang_lam_tuan = 0
    qua_han_tuan = 0
    tong_tien_do = 0

    khoi_luong_hp: Dict[str, Dict[str, Any]] = {}

    for t in week_tasks:
        tong_tien_do += t.phan_tram
        hp = t.ma_hp
        if hp not in khoi_luong_hp:
            ten_mon = t.hoc_phan.ten_hp if t.hoc_phan else hp
            khoi_luong_hp[hp] = {"ma_hp": hp, "ten_hp": ten_mon, "tong": 0, "hoan_thanh": 0}
        khoi_luong_hp[hp]["tong"] += 1

        if t.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH or t.phan_tram == 100:
            hoan_thanh_tuan += 1
            khoi_luong_hp[hp]["hoan_thanh"] += 1
        elif t.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN or (now > t.deadline and t.phan_tram < 100):
            qua_han_tuan += 1
        else:
            dang_lam_tuan += 1

    ty_le_tuan = round((tong_tien_do / (tong_tuan * 100)) * 100) if tong_tuan > 0 else 0

    # Đánh giá nhận xét tự động theo kết quả
    if tong_tuan == 0:
        nhan_xet = "Tuần này bạn không có bài tập nào cần nộp. Hãy tận dụng thời gian để ôn tập kiến thức nhé!"
    elif ty_le_tuan >= 80:
        nhan_xet = "Xuất sắc! Bạn đã hoàn thành phần lớn khối lượng công việc trong tuần. Tiếp tục duy trì phong độ!"
    elif ty_le_tuan >= 50:
        nhan_xet = "Khá tốt! Bạn đã hoàn thành trên một nửa kế hoạch. Hãy tập trung xử lý nốt các bài còn lại."
    else:
        nhan_xet = "Cần cố gắng hơn! Tiến độ tuần này còn chậm hoặc có bài tập bị trễ hạn. Hãy sắp xếp lại thời gian biểu."

    return {
        "start_of_week": start_of_week,
        "end_of_week": end_of_week,
        "tong_tuan": tong_tuan,
        "hoan_thanh_tuan": hoan_thanh_tuan,
        "dang_lam_tuan": dang_lam_tuan,
        "qua_han_tuan": qua_han_tuan,
        "ty_le_tuan": ty_le_tuan,
        "khoi_luong_hp": list(khoi_luong_hp.values()),
        "week_tasks": week_tasks,
        "nhan_xet": nhan_xet
    }
