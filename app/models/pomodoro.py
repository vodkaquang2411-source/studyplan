from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey
from app.database import Base


class PhienTapTrung(Base):
    __tablename__ = "PhienTapTrung"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False, index=True)
    ma_nhiem_vu = Column(Integer, ForeignKey("NhiemVuHocTap.id", ondelete="SET NULL"), nullable=True)
    thoi_luong_phut = Column(Integer, default=45, nullable=False)
    loai_phien = Column(String(20), default="FOCUS", nullable=False)
    ngay = Column(Date, default=date.today, nullable=False, index=True)
    hoan_thanh_luc = Column(DateTime, default=datetime.utcnow, nullable=False)
