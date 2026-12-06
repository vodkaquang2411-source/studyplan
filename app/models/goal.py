import enum
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class TrangThaiMucTieuEnum(str, enum.Enum):
    DANG_THUC_HIEN = "DANG_THUC_HIEN"
    DA_HOAN_THANH = "DA_HOAN_THANH"


class MucTieu(Base):
    __tablename__ = "MucTieu"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False)
    ma_hp = Column(String(50), ForeignKey("HocPhan.ma_hp", ondelete="CASCADE"), nullable=False)
    ten_muc_tieu = Column(String(255), nullable=False)
    noi_dung = Column(Text, nullable=True)
    thoi_han = Column(DateTime, nullable=True)
    trang_thai = Column(Enum(TrangThaiMucTieuEnum), default=TrangThaiMucTieuEnum.DANG_THUC_HIEN, nullable=False)

    # Quan hệ
    sinh_vien = relationship("TaiKhoan", back_populates="goals")
    hoc_phan = relationship("HocPhan", back_populates="goals")
    tasks = relationship("NhiemVuHocTap", back_populates="muc_tieu", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<MucTieu id={self.id} ten_muc_tieu='{self.ten_muc_tieu}' trang_thai='{self.trang_thai}'>"

