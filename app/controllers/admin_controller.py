from typing import List, Dict, Any, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import TaiKhoan, VaiTroEnum
from app.models.course import HocPhan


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

