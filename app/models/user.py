import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Date, Enum
from sqlalchemy.orm import relationship
from app.database import Base


class VaiTroEnum(str, enum.Enum):
    SinhVien = "SinhVien"
    Admin = "Admin"


class TaiKhoan(Base):
    __tablename__ = "TaiKhoan"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    mat_khau_hash = Column(String(255), nullable=False)
    ho_ten = Column(String(255), nullable=False)
    ma_sinh_vien = Column(String(32), unique=True, nullable=True, index=True)
    vai_tro = Column(Enum(VaiTroEnum), default=VaiTroEnum.SinhVien, nullable=False)
    trang_thai_khoa = Column(Boolean, default=False, nullable=False)
    ngay_tao = Column(DateTime, default=datetime.utcnow, nullable=False)
    anh_dai_dien = Column(String(500), nullable=True)
    lop = Column(String(100), nullable=True)
    khoa = Column(String(255), nullable=True)
    chuyen_nganh = Column(String(255), nullable=True)
    ngay_sinh = Column(Date, nullable=True)
    da_thiet_lap = Column(Boolean, default=False, nullable=False)

    # Quan hệ
    courses = relationship("HocPhan", back_populates="sinh_vien", cascade="all, delete-orphan")
    goals = relationship("MucTieu", back_populates="sinh_vien", cascade="all, delete-orphan")
    tasks = relationship("NhiemVuHocTap", back_populates="sinh_vien", cascade="all, delete-orphan")
    schedules = relationship("Lich", back_populates="sinh_vien", cascade="all, delete-orphan")
    messages = relationship("TinNhanChat", back_populates="nguoi_gui", cascade="all, delete-orphan")
    registered_courses = relationship("SinhVienHocPhan", back_populates="sinh_vien", cascade="all, delete-orphan")
    chat_reactions = relationship("TinNhanCamXuc", back_populates="nguoi_react", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<TaiKhoan id={self.id} email='{self.email}' vai_tro='{self.vai_tro}'>"

