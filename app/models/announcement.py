import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum
from app.database import Base


class TrangThaiTinHocVuEnum(str, enum.Enum):
    NHAP = "NHAP"
    XUAT_BAN = "XUAT_BAN"
    DA_AN = "DA_AN"


class TinHocVu(Base):
    __tablename__ = "TinHocVu"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    tieu_de = Column(String(255), nullable=False)
    noi_dung = Column(Text, nullable=False)
    trang_thai = Column(Enum(TrangThaiTinHocVuEnum), default=TrangThaiTinHocVuEnum.XUAT_BAN, nullable=False)
    ngay_dang = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<TinHocVu id={self.id} tieu_de='{self.tieu_de}' trang_thai='{self.trang_thai}'>"

