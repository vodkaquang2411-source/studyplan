from datetime import datetime, date, time
from typing import Optional, List, Union, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import case

from app.models.task import NhiemVuHocTap, NhiemVuCon, MucUuTienEnum, TrangThaiNhiemVuEnum
from app.models.course import HocPhan


def _normalize_loai_muc(val: Optional[str]) -> str:
    cleaned = (val or "NHIEM_VU").strip().upper()
    return "BAI_TAP" if cleaned in ("BAI_TAP", "BAITAP", "ASSIGNMENT") else "NHIEM_VU"


def tao_nhiem_vu(
    db: Session,
    ma_sv: int,
    ten: str,
    deadline: Union[datetime, date, str],
    muc_uu_tien: Optional[str] = None,
    ma_hp: Optional[str] = None,
    ma_muc_tieu: Optional[int] = None,
    mo_ta: Optional[str] = None,
    ngay_bat_dau: Optional[Union[datetime, date, str]] = None,
    ghi_chu: Optional[str] = None,
    loai_muc: Optional[str] = "NHIEM_VU"
) -> NhiemVuHocTap:
    """
    UC05 (2.3.3) - Thêm nhiệm vụ học tập đầy đủ thông tin:
    Tên, mô tả, học phần, mục tiêu, ngày bắt đầu, deadline, mức ưu tiên, ghi chú.
    Hỗ trợ nhập ngày tháng năm (tự động tính hạn chót đến 23:59:59 của ngày đã chọn).
    """
    if not ten or not ten.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên nhiệm vụ không được để trống")

    if not deadline:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Deadline không được để trống")

    # Chuẩn hóa deadline nếu truyền vào là string hoặc date
    deadline_dt = deadline
    if isinstance(deadline_dt, str):
        deadline_dt = deadline_dt.strip()
        if len(deadline_dt) == 10:  # YYYY-MM-DD
            deadline_dt = datetime.strptime(deadline_dt, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        else:
            deadline_dt = datetime.fromisoformat(deadline_dt.replace("Z", "+00:00"))
    elif isinstance(deadline_dt, datetime):
        if deadline_dt.hour == 0 and deadline_dt.minute == 0 and deadline_dt.second == 0:
            deadline_dt = deadline_dt.replace(hour=23, minute=59, second=59)
    elif isinstance(deadline_dt, date) and not isinstance(deadline_dt, datetime):
        deadline_dt = datetime.combine(deadline_dt, time(23, 59, 59))

    # Đảm bảo chuyển về naive datetime trong múi giờ hệ thống (tránh lỗi can't compare offset-naive and offset-aware datetimes)
    if hasattr(deadline_dt, "tzinfo") and deadline_dt.tzinfo is not None:
        deadline_dt = deadline_dt.astimezone().replace(tzinfo=None)

    if deadline_dt < datetime.now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deadline không được ở quá khứ"
        )

    # Chuẩn hóa ngày bắt đầu
    ngay_bat_dau_dt = datetime.now()
    if ngay_bat_dau:
        if isinstance(ngay_bat_dau, str):
            nbd_str = ngay_bat_dau.strip()
            if len(nbd_str) == 10:
                ngay_bat_dau_dt = datetime.strptime(nbd_str, "%Y-%m-%d").replace(hour=0, minute=0, second=0)
            elif nbd_str:
                ngay_bat_dau_dt = datetime.fromisoformat(nbd_str.replace("Z", "+00:00"))
        elif isinstance(ngay_bat_dau, date) and not isinstance(ngay_bat_dau, datetime):
            ngay_bat_dau_dt = datetime.combine(ngay_bat_dau, time(0, 0, 0))
        elif isinstance(ngay_bat_dau, datetime):
            ngay_bat_dau_dt = ngay_bat_dau

        if hasattr(ngay_bat_dau_dt, "tzinfo") and ngay_bat_dau_dt.tzinfo is not None:
            ngay_bat_dau_dt = ngay_bat_dau_dt.astimezone().replace(tzinfo=None)

    # Chuẩn hóa mức ưu tiên
    uu_tien_val = MucUuTienEnum.TRUNG_BINH
    if muc_uu_tien:
        for item in MucUuTienEnum:
            if item.value.lower() == muc_uu_tien.strip().lower() or item.name.lower() == muc_uu_tien.strip().lower():
                uu_tien_val = item
                break

    # Kiểm tra học phần nếu có truyền vào
    if ma_hp:
        course = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp).first()
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần {ma_hp}")
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Vui lòng chọn học phần tương ứng")

    task_moi = NhiemVuHocTap(
        ma_sv=ma_sv,
        ma_hp=ma_hp,
        ma_muc_tieu=ma_muc_tieu,
        ten_nhiem_vu=ten.strip(),
        loai_muc=_normalize_loai_muc(loai_muc),
        mo_ta=mo_ta.strip() if mo_ta else None,
        ngay_bat_dau=ngay_bat_dau_dt,
        deadline=deadline_dt,
        muc_uu_tien=uu_tien_val,
        phan_tram=0,
        trang_thai=TrangThaiNhiemVuEnum.CHUA_BAT_DAU,
        dung_nhac_nho=False,
        ghi_chu=ghi_chu.strip() if ghi_chu else None
    )

    db.add(task_moi)
    db.commit()
    db.refresh(task_moi)
    return task_moi


def cap_nhat_thong_tin_nhiem_vu(
    db: Session,
    task_id: int,
    ma_sv: int,
    ten_nhiem_vu: Optional[str] = None,
    mo_ta: Optional[str] = None,
    ma_hp: Optional[str] = None,
    ma_muc_tieu: Optional[int] = None,
    ngay_bat_dau: Optional[Union[datetime, date, str]] = None,
    deadline: Optional[Union[datetime, date, str]] = None,
    muc_uu_tien: Optional[str] = None,
    phan_tram: Optional[int] = None,
    trang_thai: Optional[str] = None,
    ghi_chu: Optional[str] = None,
    loai_muc: Optional[str] = None
) -> NhiemVuHocTap:
    """
    2.3.3 - Chỉnh sửa thông tin nhiệm vụ học tập
    """
    task = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.id == task_id, NhiemVuHocTap.ma_sv == ma_sv).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ học tập")

    if ten_nhiem_vu is not None:
        if not ten_nhiem_vu.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên nhiệm vụ không được để trống")
        task.ten_nhiem_vu = ten_nhiem_vu.strip()

    if loai_muc is not None:
        task.loai_muc = _normalize_loai_muc(loai_muc)

    if mo_ta is not None:
        task.mo_ta = mo_ta.strip() if mo_ta else None

    if ma_hp is not None and ma_hp.strip():
        hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp.strip()).first()
        if not hp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần {ma_hp}")
        task.ma_hp = ma_hp.strip()

    if ma_muc_tieu is not None:
        task.ma_muc_tieu = ma_muc_tieu

    if ngay_bat_dau is not None:
        if isinstance(ngay_bat_dau, str):
            nbd_str = ngay_bat_dau.strip()
            if len(nbd_str) == 10:
                task.ngay_bat_dau = datetime.strptime(nbd_str, "%Y-%m-%d").replace(hour=0, minute=0, second=0)
            elif nbd_str:
                task.ngay_bat_dau = datetime.fromisoformat(nbd_str.replace("Z", "+00:00"))
        elif isinstance(ngay_bat_dau, date) and not isinstance(ngay_bat_dau, datetime):
            task.ngay_bat_dau = datetime.combine(ngay_bat_dau, time(0, 0, 0))
        elif isinstance(ngay_bat_dau, datetime):
            task.ngay_bat_dau = ngay_bat_dau

        if hasattr(task.ngay_bat_dau, "tzinfo") and task.ngay_bat_dau.tzinfo is not None:
            task.ngay_bat_dau = task.ngay_bat_dau.astimezone().replace(tzinfo=None)

    if deadline is not None:
        deadline_dt = deadline
        if isinstance(deadline_dt, str):
            dl_str = deadline_dt.strip()
            if len(dl_str) == 10:
                deadline_dt = datetime.strptime(dl_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            elif dl_str:
                deadline_dt = datetime.fromisoformat(dl_str.replace("Z", "+00:00"))
        elif isinstance(deadline_dt, date) and not isinstance(deadline_dt, datetime):
            deadline_dt = datetime.combine(deadline_dt, time(23, 59, 59))

        if hasattr(deadline_dt, "tzinfo") and deadline_dt.tzinfo is not None:
            deadline_dt = deadline_dt.astimezone().replace(tzinfo=None)
        task.deadline = deadline_dt

    if muc_uu_tien is not None:
        for item in MucUuTienEnum:
            if item.value.lower() == muc_uu_tien.strip().lower() or item.name.lower() == muc_uu_tien.strip().lower():
                task.muc_uu_tien = item
                break

    if ghi_chu is not None:
        task.ghi_chu = ghi_chu.strip() if ghi_chu else None

    if phan_tram is not None:
        task.phan_tram = phan_tram
        if phan_tram == 100:
            task.trang_thai = TrangThaiNhiemVuEnum.DA_HOAN_THANH
            task.dung_nhac_nho = True
        else:
            task.dung_nhac_nho = False
            if datetime.now() > task.deadline:
                task.trang_thai = TrangThaiNhiemVuEnum.QUA_HAN
            elif phan_tram == 0:
                task.trang_thai = TrangThaiNhiemVuEnum.CHUA_BAT_DAU
            else:
                task.trang_thai = TrangThaiNhiemVuEnum.DANG_THUC_HIEN

    if trang_thai is not None:
        for t_item in TrangThaiNhiemVuEnum:
            if t_item.value == trang_thai.strip():
                task.trang_thai = t_item
                break

    db.commit()
    db.refresh(task)
    return task


def cap_nhat_tien_do(db: Session, task_id: int, phan_tram: int, ma_sv: Optional[int] = None) -> NhiemVuHocTap:
    """
    UC07, UC12 - Cập nhật tiến độ nhiệm vụ (thanh kéo slider):
    - Nhận phan_tram từ 0 đến 100.
    - Nếu phan_tram == 100: Set trang_thai = 'DA_HOAN_THANH', dung_nhac_nho = True.
    - Nếu phan_tram < 100:
      + Nếu datetime.now() > task.deadline: set trang_thai = 'QUA_HAN'
      + Ngược lại: set trang_thai = 'DANG_THUC_HIEN' (hoặc 'CHUA_BAT_DAU' nếu phan_tram == 0)
      + dung_nhac_nho = False (tiếp tục theo dõi nhắc nhở)
    - Commit CSDL và trả về nhiệm vụ đã cập nhật.
    """
    query = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.id == task_id)
    if ma_sv is not None:
        query = query.filter(NhiemVuHocTap.ma_sv == ma_sv)

    task = query.first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ học tập")

    if phan_tram < 0 or phan_tram > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tiến độ phần trăm phải nằm trong khoảng từ 0 đến 100"
        )

    task.phan_tram = phan_tram

    if phan_tram == 100:
        task.trang_thai = TrangThaiNhiemVuEnum.DA_HOAN_THANH
        task.dung_nhac_nho = True
    else:
        task.dung_nhac_nho = False
        if datetime.now() > task.deadline:
            task.trang_thai = TrangThaiNhiemVuEnum.QUA_HAN
        elif phan_tram == 0:
            task.trang_thai = TrangThaiNhiemVuEnum.CHUA_BAT_DAU
        else:
            task.trang_thai = TrangThaiNhiemVuEnum.DANG_THUC_HIEN

    db.commit()
    db.refresh(task)
    return task


def lay_danh_sach_nhiem_vu(
    db: Session,
    ma_sv: int,
    ma_hp: Optional[str] = None,
    trang_thai: Optional[str] = None,
    muc_uu_tien: Optional[str] = None,
    search: Optional[str] = None,
    tu_ngay: Optional[datetime] = None,
    den_ngay: Optional[datetime] = None,
    loai_muc: Optional[str] = None
) -> List[NhiemVuHocTap]:
    """
    2.3.10 - Tìm kiếm và lọc nâng cao:
    Từ khóa tên, học phần, trạng thái, mức ưu tiên, khoảng thời gian deadline, phân loại nhiệm vụ/bài tập.
    """
    query = db.query(NhiemVuHocTap).options(
        joinedload(NhiemVuHocTap.subtasks),
        joinedload(NhiemVuHocTap.hoc_phan)
    ).filter(NhiemVuHocTap.ma_sv == ma_sv)

    if loai_muc and loai_muc.strip():
        query = query.filter(NhiemVuHocTap.loai_muc == _normalize_loai_muc(loai_muc))

    if ma_hp and ma_hp.strip():
        query = query.filter(NhiemVuHocTap.ma_hp == ma_hp.strip())

    if trang_thai and trang_thai.strip():
        query = query.filter(NhiemVuHocTap.trang_thai == trang_thai.strip())

    if muc_uu_tien and muc_uu_tien.strip():
        query = query.filter(NhiemVuHocTap.muc_uu_tien == muc_uu_tien.strip())

    if search and search.strip():
        query = query.filter(
            (NhiemVuHocTap.ten_nhiem_vu.ilike(f"%{search.strip()}%")) |
            (NhiemVuHocTap.mo_ta.ilike(f"%{search.strip()}%")) |
            (NhiemVuHocTap.ghi_chu.ilike(f"%{search.strip()}%"))
        )

    if tu_ngay:
        query = query.filter(NhiemVuHocTap.deadline >= tu_ngay)

    if den_ngay:
        query = query.filter(NhiemVuHocTap.deadline <= den_ngay)

    # Sắp xếp: đưa các nhiệm vụ đã hoàn thành (100% hoặc DA_HOAN_THANH) xuống cuối cùng, các nhiệm vụ chưa hoàn thành theo deadline gần nhất trước
    is_completed = case(
        (NhiemVuHocTap.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH, 1),
        (NhiemVuHocTap.phan_tram >= 100, 1),
        else_=0
    )
    return query.order_by(is_completed.asc(), NhiemVuHocTap.deadline.asc()).all()


def dong_bo_tien_do_tu_subtasks(db: Session, task: NhiemVuHocTap) -> NhiemVuHocTap:
    """Tự động tính % tiến độ và trạng thái từ danh sách việc con nếu có."""
    subtasks = db.query(NhiemVuCon).filter(NhiemVuCon.ma_nhiem_vu == task.id).all()
    if subtasks:
        done_count = sum(1 for s in subtasks if s.hoan_thanh)
        pct = round((done_count / len(subtasks)) * 100)
        task.phan_tram = pct
        if pct == 100:
            task.trang_thai = TrangThaiNhiemVuEnum.DA_HOAN_THANH
            task.dung_nhac_nho = True
        else:
            task.dung_nhac_nho = False
            if datetime.now() > task.deadline:
                task.trang_thai = TrangThaiNhiemVuEnum.QUA_HAN
            elif pct == 0:
                task.trang_thai = TrangThaiNhiemVuEnum.CHUA_BAT_DAU
            else:
                task.trang_thai = TrangThaiNhiemVuEnum.DANG_THUC_HIEN
        db.commit()
        db.refresh(task)
    return task


def tao_subtask(db: Session, task_id: int, ma_sv: int, tieu_de: str) -> Dict[str, Any]:
    task = db.query(NhiemVuHocTap).filter(
        NhiemVuHocTap.id == task_id,
        NhiemVuHocTap.ma_sv == ma_sv
    ).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ học tập")

    title_clean = (tieu_de or "").strip()
    if not title_clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên việc con không được để trống")

    max_order = db.query(NhiemVuCon).filter(NhiemVuCon.ma_nhiem_vu == task.id).count()
    sub = NhiemVuCon(
        ma_nhiem_vu=task.id,
        tieu_de=title_clean,
        hoan_thanh=False,
        thu_tu=max_order + 1
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    dong_bo_tien_do_tu_subtasks(db, task)
    return {"subtask": sub, "task": task}


def cap_nhat_subtask(db: Session, subtask_id: int, ma_sv: int, hoan_thanh: Optional[bool] = None, tieu_de: Optional[str] = None) -> Dict[str, Any]:
    sub = db.query(NhiemVuCon).join(NhiemVuHocTap).filter(
        NhiemVuCon.id == subtask_id,
        NhiemVuHocTap.ma_sv == ma_sv
    ).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy việc con")

    if hoan_thanh is not None:
        sub.hoan_thanh = bool(hoan_thanh)
    if tieu_de is not None and tieu_de.strip():
        sub.tieu_de = tieu_de.strip()

    db.commit()
    db.refresh(sub)

    task = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.id == sub.ma_nhiem_vu).first()
    dong_bo_tien_do_tu_subtasks(db, task)
    return {"subtask": sub, "task": task}


def xoa_subtask(db: Session, subtask_id: int, ma_sv: int) -> NhiemVuHocTap:
    sub = db.query(NhiemVuCon).join(NhiemVuHocTap).filter(
        NhiemVuCon.id == subtask_id,
        NhiemVuHocTap.ma_sv == ma_sv
    ).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy việc con")

    task = db.query(NhiemVuHocTap).filter(NhiemVuHocTap.id == sub.ma_nhiem_vu).first()
    db.delete(sub)
    db.commit()

    if task:
        dong_bo_tien_do_tu_subtasks(db, task)
    return task


def serialize_task(task: NhiemVuHocTap) -> Dict[str, Any]:
    """Chuyển đổi model NhiemVuHocTap sang dict JSON phục vụ cập nhật DOM trực tiếp."""
    subtasks = [
        {
            "id": s.id,
            "tieu_de": s.tieu_de,
            "hoan_thanh": bool(s.hoan_thanh),
            "thu_tu": s.thu_tu
        }
        for s in (task.subtasks or [])
    ]
    now = datetime.now()
    is_overdue = (
        task.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN
        or (task.deadline is not None and now > task.deadline and task.phan_tram < 100)
    )
    return {
        "id": task.id,
        "ten_nhiem_vu": task.ten_nhiem_vu,
        "loai_muc": task.loai_muc or "NHIEM_VU",
        "ma_hp": task.ma_hp,
        "ten_hp": task.hoc_phan.ten_hp if task.hoc_phan else task.ma_hp,
        "ma_muc_tieu": task.ma_muc_tieu,
        "muc_uu_tien": task.muc_uu_tien.value,
        "phan_tram": task.phan_tram,
        "trang_thai": task.trang_thai.value,
        "ngay_bat_dau": task.ngay_bat_dau.strftime("%Y-%m-%dT%H:%M") if task.ngay_bat_dau else "",
        "ngay_bat_dau_display": task.ngay_bat_dau.strftime("%d/%m/%Y %H:%M") if task.ngay_bat_dau else "",
        "deadline": task.deadline.strftime("%Y-%m-%dT%H:%M") if task.deadline else "",
        "deadline_iso": task.deadline.isoformat() if task.deadline else "",
        "deadline_display": task.deadline.strftime("%d/%m/%Y %H:%M") if task.deadline else "",
        "deadline_short": task.deadline.strftime("%d/%m %H:%M") if task.deadline else "",
        "mo_ta": task.mo_ta or "",
        "ghi_chu": task.ghi_chu or "",
        "dung_nhac_nho": bool(task.dung_nhac_nho),
        "is_overdue": is_overdue,
        "subtasks": subtasks,
        "subtask_total": len(subtasks),
        "subtask_done": sum(1 for s in subtasks if s["hoan_thanh"]),
    }


def xoa_nhiem_vu(db: Session, task_id: int, ma_sv: int) -> bool:
    """UC06 - Xóa nhiệm vụ học tập"""
    task = db.query(NhiemVuHocTap).filter(
        NhiemVuHocTap.id == task_id,
        NhiemVuHocTap.ma_sv == ma_sv
    ).first()

    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ học tập cần xóa")

    db.delete(task)
    db.commit()
    return True

