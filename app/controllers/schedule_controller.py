from datetime import date, timedelta
from typing import Optional, List, Dict, Any
import re
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.schedule import Lich, LoaiLichEnum
from app.models.course import HocPhan

COURSE_PALETTES = ['#315E9E', '#0284C7', '#16865B', '#D99A29', '#6D5BD0', '#0D9488', '#D9534F']


def get_course_color(ma_hp: Optional[str]) -> str:
    if not ma_hp:
        return COURSE_PALETTES[0]
    total = sum(ord(c) for c in ma_hp.strip().upper())
    return COURSE_PALETTES[total % len(COURSE_PALETTES)]


def parse_time_component(s: str) -> Optional[tuple[int, int]]:
    """Tách (giờ, phút) từ chuỗi giờ bất kỳ: '6:00', '06:00', '6h30', '6h', '13:00', '13h', '8'"""
    s = s.strip().lower()
    m = re.match(r'^(\d{1,2})(?:[:h](\d{1,2}))?', s)
    if not m:
        return None
    h = int(m.group(1))
    minute = int(m.group(2)) if m.group(2) else 0
    return (h, minute)


def parse_khung_gio(khung_gio: str) -> tuple[str, str]:
    """
    Trích xuất (gio_bat_dau, gio_ket_thuc) dạng HH:MM:00 từ chuỗi khung_gio bất kỳ.
    Hỗ trợ linh hoạt:
    - '06:00 - 08:30', '06:00-8:00', '6:00 - 8:30', '6h - 8h30'
    - '13:00 - 15:30', '13h - 17h', '1h - 5h', '1:00 - 5:00'
    - '01:00 - 05:00' (nếu có số 0 ở đầu là 1h sáng, nếu '1h - 5h' là ca chiều 13:00 - 17:00)
    """
    if not khung_gio or '-' not in khung_gio:
        return '08:00:00', '10:00:00'

    parts = khung_gio.split('-')
    start_tuple = parse_time_component(parts[0])
    end_tuple = parse_time_component(parts[1])

    if not start_tuple:
        start_tuple = (8, 0)
    if not end_tuple:
        end_tuple = (start_tuple[0] + 2, start_tuple[1])

    sh, sm = start_tuple
    eh, em = end_tuple

    raw_start = parts[0].strip()
    raw_end = parts[1].strip()

    # Nếu người dùng nhập dạng 1h - 5h hoặc 1:00 - 5:00 (không có số 0 phía trước, hiểu là ca chiều 13:00 - 17:00)
    if 1 <= sh <= 5 and not raw_start.startswith('0'):
        if eh <= 6 or eh <= 12:
            sh += 12
            eh += 12
    elif 1 <= eh <= 5 and not raw_end.startswith('0') and sh > eh:
        eh += 12

    sh = max(0, min(23, sh))
    sm = max(0, min(59, sm))
    em = max(0, min(59, em))

    # Hỗ trợ mốc kết thúc nửa đêm (00:00 hoặc 24:00 -> 24:00:00 = 1440 phút)
    if (eh == 24 and em == 0) or (eh == 0 and em == 0 and sh > 0):
        return f'{sh:02d}:{sm:02d}:00', '24:00:00'

    eh = max(0, min(23, eh))
    return f'{sh:02d}:{sm:02d}:00', f'{eh:02d}:{em:02d}:00'


def chuan_hoa_khung_gio(khung_gio_raw: str) -> str:
    """Chuẩn hóa chuỗi khung giờ về định dạng chuẩn 'HH:MM - HH:MM' (nửa đêm hiển thị 00:00)"""
    if not khung_gio_raw:
        return ""
    if '-' not in khung_gio_raw:
        return khung_gio_raw.strip()
    s_iso, e_iso = parse_khung_gio(khung_gio_raw)
    end_str = "00:00" if e_iso == "24:00:00" else e_iso[:5]
    return f"{s_iso[:5]} - {end_str}"



def time_str_to_minutes(hms: str) -> int:
    """Chuyển chuỗi 'HH:MM:SS' hoặc 'HH:MM' thành tổng số phút từ 00:00."""
    parts = hms.split(':')
    return int(parts[0]) * 60 + int(parts[1])


def parse_khung_gio_minutes(khung_gio: str) -> tuple[int, int]:
    """Trả về (start_minutes, end_minutes) từ chuỗi khung giờ."""
    s_iso, e_iso = parse_khung_gio(khung_gio)
    return time_str_to_minutes(s_iso), time_str_to_minutes(e_iso)


def kiem_tra_khoang_gio_hop_le(khung_gio: str) -> None:
    """Kiểm tra khung giờ phải có dạng bắt đầu < kết thúc."""
    if not khung_gio or '-' not in khung_gio:
        return
    s_min, e_min = parse_khung_gio_minutes(khung_gio)
    if e_min <= s_min:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khung giờ không hợp lệ: Giờ kết thúc phải sau giờ bắt đầu"
        )


def tim_lich_xung_dot(
    db: Session,
    ma_sv: int,
    ngay: date,
    khung_gio: str,
    exclude_id: Optional[int] = None
) -> Optional[Lich]:
    """
    UC09 - Tìm lịch bị xung đột theo khoảng thời gian giao nhau [start, end) trong cùng ngày.
    Hai buổi nối tiếp nhau (VD: 07:00 - 09:30 và 09:30 - 12:00) được phép, không tính là trùng.
    """
    query = db.query(Lich).filter(
        Lich.ma_sv == ma_sv,
        Lich.ngay == ngay
    )
    if exclude_id is not None:
        query = query.filter(Lich.id != exclude_id)

    lich_trong_ngay = query.all()
    if not lich_trong_ngay:
        return None

    target_clean = khung_gio.strip()
    has_range = '-' in target_clean
    if has_range:
        s1, e1 = parse_khung_gio_minutes(target_clean)

    for item in lich_trong_ngay:
        existing_kg = (item.khung_gio or "").strip()
        if existing_kg == target_clean:
            return item
        if has_range and '-' in existing_kg:
            s2, e2 = parse_khung_gio_minutes(existing_kg)
            if s1 < e2 and s2 < e1:
                return item

    return None


def kiem_tra_xung_dot_lich(db: Session, ma_sv: int, ngay: date, khung_gio: str, exclude_id: Optional[int] = None) -> bool:
    """
    UC09 - Kiểm tra xung đột lịch:
    Trả về True nếu sinh viên đã có lịch giao nhau về thời gian trong cùng ngày.
    """
    return tim_lich_xung_dot(db, ma_sv, ngay, khung_gio, exclude_id=exclude_id) is not None


def them_lich(
    db: Session,
    ma_sv: int,
    ngay: date,
    khung_gio: str,
    loai_lich: str,
    ma_hp: Optional[str] = None,
    phong_hoc: Optional[str] = None,
    giang_vien: Optional[str] = None,
    noi_dung: Optional[str] = None,
    lap_lai: bool = False,
    ngay_ket_thuc: Optional[date] = None,
    lap_theo_thu: Optional[List[int]] = None
) -> Lich:
    """
    UC09, UC10 - Thêm lịch học / ôn tập:
    1. Kiểm tra dữ liệu đầu vào & khoảng giờ hợp lệ (bắt đầu < kết thúc).
    2. Gọi tim_lich_xung_dot(ma_sv, ngay, khung_gio) kiểm tra giao khoảng thời gian.
    3. Nếu trùng -> raise HTTPException(400, "Xung đột lịch: Trùng khung giờ đã đăng ký...").
    4. Không trùng -> INSERT vào bảng Lich.
    5. Nếu lap_lai=True và có ngay_ket_thuc: tự động tạo lịch cho các thứ đã chọn (mặc định là thứ của ngay bắt đầu) đến ngày kết thúc.
    """
    if not ngay:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ngày không được để trống")

    khung_gio_clean = chuan_hoa_khung_gio(khung_gio) if '-' in khung_gio else khung_gio.strip()
    if not khung_gio_clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khung giờ không được để trống")
    kiem_tra_khoang_gio_hop_le(khung_gio_clean)

    # Chuẩn hóa loại lịch
    try:
        loai_lich_enum = LoaiLichEnum(loai_lich)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Loại lịch không hợp lệ (chọn LICH_HOC hoặc LICH_ON_TAP)")

    if loai_lich_enum == LoaiLichEnum.LICH_HOC and ngay.weekday() in (5, 6):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thứ 7 và Chủ nhật không xếp lịch học trên lớp (chỉ xếp Ôn thi, Tự học, Làm bài hoặc Mốc quan trọng)"
        )

    if lap_lai and ngay_ket_thuc and ngay_ket_thuc < ngay:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ngày kết thúc lặp lại phải từ ngày bắt đầu trở đi"
        )

    # Kiểm tra xung đột lịch cho ngày đầu tiên
    lich_trung = tim_lich_xung_dot(db, ma_sv, ngay, khung_gio_clean)
    if lich_trung:
        ten_trung = lich_trung.ma_hp or lich_trung.noi_dung or "Buổi khác"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Xung đột lịch: Trùng khung giờ đã đăng ký ({ten_trung} lúc {lich_trung.khung_gio})"
        )

    # Kiểm tra mã học phần nếu có
    clean_ma_hp = ma_hp.strip() if ma_hp and ma_hp.strip() else None
    if clean_ma_hp:
        hp = db.query(HocPhan).filter(HocPhan.ma_hp == clean_ma_hp).first()
        if not hp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần {ma_hp}")

    lich_moi = Lich(
        ma_sv=ma_sv,
        ma_hp=clean_ma_hp,
        loai_lich=loai_lich_enum,
        ngay=ngay,
        khung_gio=khung_gio_clean,
        phong_hoc=phong_hoc.strip() if phong_hoc else None,
        giang_vien=giang_vien.strip() if giang_vien else None,
        noi_dung=noi_dung.strip() if noi_dung else None
    )

    db.add(lich_moi)

    # Tự động lặp lại hàng tuần theo các thứ được chọn
    so_buoi_tao = 1
    so_buoi_bo_qua = 0
    if lap_lai and ngay_ket_thuc and ngay_ket_thuc > ngay:
        valid_weekdays = {w for w in (lap_theo_thu or []) if isinstance(w, int) and 0 <= w <= 6}
        if not valid_weekdays:
            valid_weekdays = {ngay.weekday()}
        else:
            valid_weekdays.add(ngay.weekday())

        max_end = min(ngay_ket_thuc, ngay + timedelta(days=365))
        cur_d = ngay + timedelta(days=1)
        while cur_d <= max_end:
            if cur_d.weekday() in valid_weekdays:
                if loai_lich_enum == LoaiLichEnum.LICH_HOC and cur_d.weekday() in (5, 6):
                    cur_d += timedelta(days=1)
                    continue
                if not kiem_tra_xung_dot_lich(db, ma_sv, cur_d, khung_gio_clean):
                    lich_tuan = Lich(
                        ma_sv=ma_sv,
                        ma_hp=clean_ma_hp,
                        loai_lich=loai_lich_enum,
                        ngay=cur_d,
                        khung_gio=khung_gio_clean,
                        phong_hoc=phong_hoc.strip() if phong_hoc else None,
                        giang_vien=giang_vien.strip() if giang_vien else None,
                        noi_dung=noi_dung.strip() if noi_dung else None
                    )
                    db.add(lich_tuan)
                    so_buoi_tao += 1
                else:
                    so_buoi_bo_qua += 1
            cur_d += timedelta(days=1)

    db.commit()
    db.refresh(lich_moi)
    setattr(lich_moi, "so_buoi_da_tao", so_buoi_tao)
    setattr(lich_moi, "so_buoi_bo_qua", so_buoi_bo_qua)
    return lich_moi


def lay_danh_sach_lich(db: Session, ma_sv: int) -> List[Dict[str, Any]]:
    """
    Lấy danh sách lịch của sinh viên được định dạng sẵn cho FullCalendar.js:
    - LICH_HOC: Màu xanh lam (#0d6efd)
    - LICH_ON_TAP: Màu cam (#fd7e14)
    """
    danh_sach = (
        db.query(Lich)
        .options(joinedload(Lich.hoc_phan))
        .filter(Lich.ma_sv == ma_sv)
        .order_by(Lich.ngay.asc())
        .all()
    )
    danh_sach.sort(key=lambda item: (item.ngay, parse_khung_gio_minutes(item.khung_gio)[0]))
    events = []

    color_map = {
        LoaiLichEnum.LICH_HOC: ("#0d6efd", "[Lịch học]"),
        LoaiLichEnum.LICH_TU_HOC: ("#8b5cf6", "[Tự học]"),
        LoaiLichEnum.LICH_ON_TAP: ("#f97316", "[Ôn tập]"),
        LoaiLichEnum.LICH_LAM_BAI: ("#10b981", "[Làm bài]"),
        LoaiLichEnum.MOC_QUAN_TRONG: ("#ef4444", "[Quan trọng]")
    }

    for item in danh_sach:
        color, title_prefix = color_map.get(item.loai_lich, ("#4f46e5", "[Lịch]"))
        ten_hp = item.hoc_phan.ten_hp if item.hoc_phan else ""
        event_title = f"{title_prefix} {ten_hp or item.noi_dung or item.khung_gio}"

        # Tách giờ bắt đầu và kết thúc từ khung_gio dạng linh hoạt
        gio_bat_dau, gio_ket_thuc = parse_khung_gio(item.khung_gio)
        start_min = time_str_to_minutes(gio_bat_dau)
        end_min = time_str_to_minutes(gio_ket_thuc)

        start_iso = f"{item.ngay.isoformat()}T{gio_bat_dau}"
        if gio_ket_thuc == '24:00:00':
            end_iso = f"{(item.ngay + timedelta(days=1)).isoformat()}T00:00:00"
        else:
            end_iso = f"{item.ngay.isoformat()}T{gio_ket_thuc}"

        events.append({
            "id": str(item.id),
            "title": event_title,
            "start": start_iso,
            "end": end_iso,
            "backgroundColor": color,
            "borderColor": color,
            "extendedProps": {
                "ngay_iso": item.ngay.isoformat(),
                "start_min": start_min,
                "end_min": end_min,
                "ma_hp": item.ma_hp,
                "ten_hp": ten_hp,
                "course_color": get_course_color(item.ma_hp),
                "loai_lich": item.loai_lich.value,
                "khung_gio": item.khung_gio,
                "phong_hoc": item.phong_hoc or "Chưa có",
                "giang_vien": item.giang_vien or "Chưa có",
                "noi_dung": item.noi_dung or ""
            }
        })

    return events


def xoa_lich(db: Session, lich_id: int, ma_sv: int, xoa_tat_ca_tuan: bool = False) -> bool:
    """
    Xóa lịch học/ôn tập:
    - xoa_tat_ca_tuan = False: chỉ xóa buổi hiện tại.
    - xoa_tat_ca_tuan = True: xóa buổi này và tất cả các buổi tiếp theo cùng khung giờ (và cùng môn nếu có) của sinh viên này.
    """
    lich = db.query(Lich).filter(Lich.id == lich_id, Lich.ma_sv == ma_sv).first()
    if not lich:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy lịch cần xóa")

    if xoa_tat_ca_tuan:
        query = db.query(Lich).filter(
            Lich.ma_sv == ma_sv,
            Lich.ngay >= lich.ngay,
            Lich.khung_gio == lich.khung_gio
        )
        if lich.ma_hp:
            query = query.filter(Lich.ma_hp == lich.ma_hp)
        else:
            query = query.filter(Lich.loai_lich == lich.loai_lich)
        query.delete(synchronize_session=False)
        db.commit()
        return True

    db.delete(lich)
    db.commit()
    return True


def cap_nhat_lich(
    db: Session,
    lich_id: int,
    ma_sv: int,
    ngay: Optional[date] = None,
    khung_gio: Optional[str] = None,
    loai_lich: Optional[str] = None,
    ma_hp: Optional[str] = None,
    phong_hoc: Optional[str] = None,
    giang_vien: Optional[str] = None,
    noi_dung: Optional[str] = None
) -> Lich:
    """Cập nhật chi tiết lịch học/ôn tập"""
    lich = db.query(Lich).filter(Lich.id == lich_id, Lich.ma_sv == ma_sv).first()
    if not lich:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy lịch học cần cập nhật")

    ngay_moi = ngay if ngay is not None else lich.ngay
    if khung_gio is not None:
        khung_gio_moi = chuan_hoa_khung_gio(khung_gio) if '-' in khung_gio else khung_gio.strip()
        if not khung_gio_moi:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khung giờ không được để trống")
        kiem_tra_khoang_gio_hop_le(khung_gio_moi)
    else:
        khung_gio_moi = lich.khung_gio

    lich_trung = tim_lich_xung_dot(db, ma_sv, ngay_moi, khung_gio_moi, exclude_id=lich_id)
    if lich_trung:
        ten_trung = lich_trung.ma_hp or lich_trung.noi_dung or "Buổi khác"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Xung đột lịch: Trùng khung giờ với buổi ({ten_trung} lúc {lich_trung.khung_gio})"
        )

    lich.ngay = ngay_moi
    lich.khung_gio = khung_gio_moi

    if loai_lich is not None:
        try:
            lich.loai_lich = LoaiLichEnum(loai_lich)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Loại lịch không hợp lệ")

    if lich.loai_lich == LoaiLichEnum.LICH_HOC and ngay_moi.weekday() in (5, 6):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thứ 7 và Chủ nhật không xếp lịch học trên lớp (chỉ xếp Ôn thi, Tự học, Làm bài hoặc Mốc quan trọng)"
        )

    if ma_hp is not None:
        if ma_hp.strip():
            hp = db.query(HocPhan).filter(HocPhan.ma_hp == ma_hp.strip()).first()
            if not hp:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy học phần {ma_hp}")
            lich.ma_hp = ma_hp.strip()
        else:
            lich.ma_hp = None

    if phong_hoc is not None:
        lich.phong_hoc = phong_hoc.strip() if phong_hoc else None

    if giang_vien is not None:
        lich.giang_vien = giang_vien.strip() if giang_vien else None

    if noi_dung is not None:
        lich.noi_dung = noi_dung.strip() if noi_dung else None

    db.commit()
    db.refresh(lich)
    return lich


