import os
import re
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
import bcrypt
from jose import jwt, JWTError

from app.models.user import TaiKhoan, VaiTroEnum

# Cấu hình Secret & Algorithm cho Token
SECRET_KEY = os.environ.get("SECRET_KEY", "studyplan-super-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 ngày


def bam_mat_khau(mat_khau: str) -> str:
    """Băm mật khẩu bằng thuật toán bcrypt"""
    pw_bytes = mat_khau.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def kiem_tra_mat_khau(mat_khau_thuong: str, mat_khau_hash: str) -> bool:
    """So khớp mật khẩu nhập vào với mã hash"""
    try:
        return bcrypt.checkpw(
            mat_khau_thuong.encode("utf-8"),
            mat_khau_hash.encode("utf-8")
        )
    except Exception:
        return False


def tao_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Tạo JWT Token phục vụ xác thực người dùng"""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def giai_ma_token(token: str) -> Optional[Dict[str, Any]]:
    """Giải mã token để lấy thông tin xác thực"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def kiem_tra_email_ton_tai(db: Session, email: str) -> bool:
    """Kiểm tra xem email đã được đăng ký trong hệ thống chưa"""
    user = db.query(TaiKhoan).filter(TaiKhoan.email == email.strip().lower()).first()
    return user is not None


def kiem_tra_dinh_dang_email(email: str) -> bool:
    """Kiểm tra định dạng email hợp lệ"""
    pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    return bool(re.match(pattern, email.strip()))


def tao_ma_sinh_vien_tu_dong(db: Session, prefix: str = "233148201") -> str:
    """Sinh mã sinh viên 12 chữ số duy nhất theo mẫu 233148201xxx cho tài khoản sinh viên mới."""
    existing = {
        row[0]
        for row in db.query(TaiKhoan.ma_sinh_vien).filter(TaiKhoan.ma_sinh_vien.isnot(None)).all()
    }
    seq = 1
    while True:
        candidate = f"{prefix}{seq:03d}"
        if candidate not in existing:
            return candidate
        seq += 1


def xu_ly_dang_ky(
    db: Session,
    ho_ten: str,
    email: str,
    mat_khau: str,
    xac_nhan_mk: str,
    vai_tro: VaiTroEnum = VaiTroEnum.SinhVien,
    ma_sinh_vien: Optional[str] = None
) -> TaiKhoan:
    """
    UC01 - Đăng ký tài khoản:
    1. Kiểm tra email đúng định dạng.
    2. Kiểm tra mat_khau == xac_nhan_mk.
    3. Kiểm tra email tồn tại -> HTTPException(400, "Email đã tồn tại").
    4. Băm mật khẩu và lưu vào CSDL.
    """
    email_clean = email.strip().lower()

    if not ho_ten or not ho_ten.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Họ và tên không được để trống")

    if not kiem_tra_dinh_dang_email(email_clean):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Định dạng email không hợp lệ")

    if len(mat_khau) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mật khẩu phải có ít nhất 6 ký tự")

    if mat_khau != xac_nhan_mk:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mật khẩu và xác nhận mật khẩu không khớp")

    if kiem_tra_email_ton_tai(db, email_clean):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email đã tồn tại")

    msv_clean: Optional[str] = None
    if vai_tro != VaiTroEnum.Admin:
        raw_msv = (ma_sinh_vien or "").strip()
        if raw_msv:
            if not re.match(r"^[A-Za-z0-9]{6,20}$", raw_msv):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã sinh viên chỉ gồm 6–20 ký tự chữ hoặc số")
            dup_msv = db.query(TaiKhoan).filter(TaiKhoan.ma_sinh_vien == raw_msv).first()
            if dup_msv:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã sinh viên đã tồn tại trong hệ thống")
            msv_clean = raw_msv
        else:
            msv_clean = tao_ma_sinh_vien_tu_dong(db)

    tai_khoan_moi = TaiKhoan(
        email=email_clean,
        ho_ten=ho_ten.strip(),
        ma_sinh_vien=msv_clean,
        mat_khau_hash=bam_mat_khau(mat_khau),
        vai_tro=vai_tro,
        trang_thai_khoa=False,
        da_thiet_lap=False,
        ngay_tao=datetime.utcnow()
    )

    db.add(tai_khoan_moi)
    db.commit()
    db.refresh(tai_khoan_moi)
    return tai_khoan_moi


def xu_ly_dang_nhap(db: Session, email: str, mat_khau: str) -> Dict[str, Any]:
    """
    UC02 - Đăng nhập tài khoản:
    1. Query theo email.
    2. Nếu không tồn tại hoặc sai mật khẩu -> lỗi xác thực 401.
    3. Nếu trang_thai_khoa == True -> lỗi tài khoản bị khóa 403.
    4. Nếu hợp lệ -> tạo access token và trả về thông tin user cùng vai_tro.
    """
    email_clean = email.strip().lower()
    user = db.query(TaiKhoan).filter(TaiKhoan.email == email_clean).first()

    if not user or not kiem_tra_mat_khau(mat_khau, user.mat_khau_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác"
        )

    if user.trang_thai_khoa:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản của bạn đã bị khóa bởi Quản trị viên"
        )

    token_data = {
        "sub": str(user.id),
        "email": user.email,
        "ho_ten": user.ho_ten,
        "vai_tro": user.vai_tro.value
    }
    access_token = tao_access_token(token_data)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "ho_ten": user.ho_ten,
            "vai_tro": user.vai_tro.value
        }
    }
