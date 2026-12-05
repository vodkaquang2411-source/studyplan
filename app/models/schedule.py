import enum
from sqlalchemy import Column, Integer, String, Date, Text, Enum, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class LoaiLichEnum(str, enum.Enum):
    LICH_HOC = "LICH_HOC"           # Lịch học trên lớp
    LICH_TU_HOC = "LICH_TU_HOC"     # Lịch tự học
    LICH_ON_TAP = "LICH_ON_TAP"     # Lịch ôn tập
    LICH_LAM_BAI = "LICH_LAM_BAI"   # Lịch làm bài
    MOC_QUAN_TRONG = "MOC_QUAN_TRONG" # Các mốc thời gian quan trọng


class Lich(Base):
    __tablename__ = "Lich"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False)
    ma_hp = Column(String(50), ForeignKey("HocPhan.ma_hp", ondelete="SET NULL"), nullable=True)
    loai_lich = Column(Enum(LoaiLichEnum), nullable=False)
    ngay = Column(Date, nullable=False)
    khung_gio = Column(String(50), nullable=False)  # Ví dụ: '07:00 - 09:00'
    phong_hoc = Column(String(100), nullable=True)
    giang_vien = Column(String(255), nullable=True)
    noi_dung = Column(Text, nullable=True)

    # Quan hệ
    sinh_vien = relationship("TaiKhoan", back_populates="schedules")
    hoc_phan = relationship("HocPhan", back_populates="schedules")

    def __repr__(self) -> str:
        return f"<Lich id={self.id} ngay='{self.ngay}' khung_gio='{self.khung_gio}' loai='{self.loai_lich}'>"

