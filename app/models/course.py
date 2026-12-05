from sqlalchemy import Column, String, Integer, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class HocPhan(Base):
    __tablename__ = "HocPhan"

    ma_hp = Column(String(50), primary_key=True, index=True)
    ten_hp = Column(String(255), nullable=False)
    so_tin_chi = Column(Integer, default=3, nullable=False)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=True)
    la_danh_muc_he_thong = Column(Boolean, default=False, nullable=False)

    # Quan hệ
    sinh_vien = relationship("TaiKhoan", back_populates="courses")
    goals = relationship("MucTieu", back_populates="hoc_phan", cascade="all, delete-orphan")
    tasks = relationship("NhiemVuHocTap", back_populates="hoc_phan", cascade="all, delete-orphan")
    schedules = relationship("Lich", back_populates="hoc_phan", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<HocPhan ma_hp='{self.ma_hp}' ten_hp='{self.ten_hp}' he_thong={self.la_danh_muc_he_thong}>"


class SinhVienHocPhan(Base):
    __tablename__ = "SinhVienHocPhan"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False, index=True)
    ma_hp = Column(String(50), ForeignKey("HocPhan.ma_hp", ondelete="CASCADE"), nullable=False, index=True)
    ten_lop = Column(String(100), nullable=True, default="Lớp chuẩn")
    link_slide = Column(String(500), nullable=True)
    link_drive = Column(String(500), nullable=True)
    link_nhom = Column(String(500), nullable=True)

    # Quan hệ
    sinh_vien = relationship("TaiKhoan", back_populates="registered_courses")
    hoc_phan = relationship("HocPhan")

    def __repr__(self) -> str:
        return f"<SinhVienHocPhan id={self.id} ma_sv={self.ma_sv} ma_hp='{self.ma_hp}' ten_lop='{self.ten_lop}'>"

