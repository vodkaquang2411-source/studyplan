from datetime import datetime
from sqlalchemy import Column, Integer, Text, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class TinNhanChat(Base):
    __tablename__ = "TinNhanChat"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False)
    noi_dung = Column(Text, nullable=False)
    thoi_gian = Column(DateTime, default=datetime.now, nullable=False)
    reply_to_id = Column(Integer, ForeignKey("TinNhanChat.id", ondelete="SET NULL"), nullable=True)

    # Quan hệ với người gửi
    nguoi_gui = relationship("TaiKhoan", back_populates="messages")

    # Quan hệ tự tham chiếu cho trả lời tin nhắn
    reply_to = relationship("TinNhanChat", remote_side=[id], foreign_keys=[reply_to_id])

    # Quan hệ với cảm xúc
    cam_xuc = relationship("TinNhanCamXuc", back_populates="tin_nhan", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<TinNhanChat id={self.id} ma_sv={self.ma_sv} thoi_gian='{self.thoi_gian}'>"


class TinNhanCamXuc(Base):
    __tablename__ = "TinNhanCamXuc"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    ma_tin_nhan = Column(Integer, ForeignKey("TinNhanChat.id", ondelete="CASCADE"), nullable=False)
    ma_sv = Column(Integer, ForeignKey("TaiKhoan.id", ondelete="CASCADE"), nullable=False)
    emoji = Column(String(10), nullable=False)

    __table_args__ = (UniqueConstraint("ma_tin_nhan", "ma_sv", name="uq_reaction_per_user"),)

    # Quan hệ
    tin_nhan = relationship("TinNhanChat", back_populates="cam_xuc")
    nguoi_react = relationship("TaiKhoan", back_populates="chat_reactions")

    def __repr__(self) -> str:
        return f"<TinNhanCamXuc id={self.id} ma_tin_nhan={self.ma_tin_nhan} emoji={self.emoji}>"
