import enum
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, Enum, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class MucUuTienEnum(str, enum.Enum):
    CAO = "Cao"
    TRUNG_BINH = "Trung bình"
    THAP = "Thấp"


class TrangThaiNhiemVuEnum(str, enum.Enum):
    CHUA_BAT_DAU = "CHUA_BAT_DAU"
    DANG_THUC_HIEN = "DANG_THUC_HIEN"
    DA_HOAN_THANH = "DA_HOAN_THANH"
    QUA_HAN = "QUA_HAN"


class NhiemVuHocTap(Base):
    __tablename__ = "NhiemVuHocTap"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False)
    ma_hp = Column(String(50), ForeignKey("HocPhan.ma_hp", ondelete="CASCADE"), nullable=False)
    ma_muc_tieu = Column(Integer, ForeignKey("MucTieu.id", ondelete="SET NULL"), nullable=True)
    ten_nhiem_vu = Column(String(255), nullable=False)
    loai_muc = Column(String(20), default="NHIEM_VU", nullable=False)  # NHIEM_VU | BAI_TAP
    mo_ta = Column(Text, nullable=True)  # Mô tả nhiệm vụ (2.3.3)
    ngay_bat_dau = Column(DateTime, nullable=True)  # Ngày bắt đầu (2.3.3)
    deadline = Column(DateTime, nullable=False)
    muc_uu_tien = Column(Enum(MucUuTienEnum), default=MucUuTienEnum.TRUNG_BINH, nullable=False)
    phan_tram = Column(Integer, default=0, nullable=False)  # 0 đến 100
    trang_thai = Column(Enum(TrangThaiNhiemVuEnum), default=TrangThaiNhiemVuEnum.CHUA_BAT_DAU, nullable=False)
    dung_nhac_nho = Column(Boolean, default=False, nullable=False)
    ghi_chu = Column(Text, nullable=True)  # Ghi chú thêm (2.3.3)

    # Quan hệ
    sinh_vien = relationship("TaiKhoan", back_populates="tasks")
    hoc_phan = relationship("HocPhan", back_populates="tasks")
    muc_tieu = relationship("MucTieu", back_populates="tasks")
    subtasks = relationship(
        "NhiemVuCon",
        back_populates="nhiem_vu",
        cascade="all, delete-orphan",
        order_by="NhiemVuCon.thu_tu, NhiemVuCon.id"
    )

    def __repr__(self) -> str:
        return f"<NhiemVuHocTap id={self.id} ten='{self.ten_nhiem_vu}' phan_tram={self.phan_tram}% trang_thai='{self.trang_thai}'>"


class NhiemVuCon(Base):
    __tablename__ = "NhiemVuCon"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_nhiem_vu = Column(Integer, ForeignKey("NhiemVuHocTap.id", ondelete="CASCADE"), nullable=False, index=True)
    tieu_de = Column(String(255), nullable=False)
    hoan_thanh = Column(Boolean, default=False, nullable=False)
    thu_tu = Column(Integer, default=0, nullable=False)

    nhiem_vu = relationship("NhiemVuHocTap", back_populates="subtasks")

    def __repr__(self) -> str:
        return f"<NhiemVuCon id={self.id} tieu_de='{self.tieu_de}' hoan_thanh={self.hoan_thanh}>"

