import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

# Đường dẫn CSDL (hỗ trợ PostgreSQL trên Cloud qua biến môi trường DATABASE_URL, mặc định dùng SQLite cục bộ)
_raw_db_url = (os.environ.get("DATABASE_URL") or "sqlite:///./studyplan.db").strip()
if _raw_db_url.startswith("psql "):
    _raw_db_url = _raw_db_url[5:].strip()
_raw_db_url = _raw_db_url.strip("'\"") or "sqlite:///./studyplan.db"
if _raw_db_url.startswith("postgres://"):
    _raw_db_url = _raw_db_url.replace("postgres://", "postgresql://", 1)

DATABASE_URL = _raw_db_url
IS_SQLITE = DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=False,
        pool_recycle=120,
        pool_size=8,
        max_overflow=12,
        connect_args={
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        },
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def ensure_sqlite_schema():
    """Tạo bảng mới trên cả SQLite/PostgreSQL và bổ sung cột còn thiếu khi nâng cấp."""
    Base.metadata.create_all(bind=engine)
    if not IS_SQLITE:
        try:
            with engine.connect() as conn:
                conn.execute(text('ALTER TABLE "TaiKhoan" ADD COLUMN IF NOT EXISTS ma_sinh_vien VARCHAR(32)'))
                conn.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS "ix_TaiKhoan_ma_sinh_vien" ON "TaiKhoan" (ma_sinh_vien)'))
                col_type = conn.execute(text("SELECT data_type FROM information_schema.columns WHERE table_name = 'MucTieu' AND column_name = 'thoi_han'")).scalar()
                if col_type == "date":
                    conn.execute(text('ALTER TABLE "MucTieu" ALTER COLUMN thoi_han TYPE TIMESTAMP WITHOUT TIME ZONE USING thoi_han::timestamp'))
                conn.execute(text('ALTER TABLE "NhiemVuHocTap" ADD COLUMN IF NOT EXISTS loai_muc VARCHAR(20) NOT NULL DEFAULT \'NHIEM_VU\''))
                conn.commit()
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                conn.execute(text("ALTER TYPE trangthaitinhocvuenum ADD VALUE IF NOT EXISTS 'DA_AN'"))
        except Exception as e:
            print(f"[DB Migration Postgres] Error: {e}")
        return
    try:
        with engine.connect() as conn:
            cols_chat = [row[1] for row in conn.execute(text("PRAGMA table_info(TinNhanChat)"))]
            if cols_chat and "reply_to_id" not in cols_chat:
                conn.execute(text("ALTER TABLE TinNhanChat ADD COLUMN reply_to_id INTEGER REFERENCES TinNhanChat(id) ON DELETE SET NULL"))

            cols_tk = [row[1] for row in conn.execute(text("PRAGMA table_info(TaiKhoan)"))]
            if cols_tk:
                if "ma_sinh_vien" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN ma_sinh_vien VARCHAR(32)"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_TaiKhoan_ma_sinh_vien ON TaiKhoan (ma_sinh_vien)"))
                if "lop" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN lop VARCHAR(100)"))
                if "khoa" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN khoa VARCHAR(255)"))
                if "chuyen_nganh" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN chuyen_nganh VARCHAR(255)"))
                conn.execute(text("UPDATE TaiKhoan SET khoa = chuyen_nganh WHERE (khoa IS NULL OR TRIM(khoa) = '') AND chuyen_nganh IS NOT NULL AND TRIM(chuyen_nganh) != ''"))
                if "ngay_sinh" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN ngay_sinh DATE"))
                if "da_thiet_lap" not in cols_tk:
                    conn.execute(text("ALTER TABLE TaiKhoan ADD COLUMN da_thiet_lap BOOLEAN NOT NULL DEFAULT 0"))
                    conn.execute(text("UPDATE TaiKhoan SET da_thiet_lap = 1"))

            cols_svhp = [row[1] for row in conn.execute(text("PRAGMA table_info(SinhVienHocPhan)"))]
            if cols_svhp:
                if "link_slide" not in cols_svhp:
                    conn.execute(text("ALTER TABLE SinhVienHocPhan ADD COLUMN link_slide VARCHAR(500)"))
                if "link_drive" not in cols_svhp:
                    conn.execute(text("ALTER TABLE SinhVienHocPhan ADD COLUMN link_drive VARCHAR(500)"))
                if "link_nhom" not in cols_svhp:
                    conn.execute(text("ALTER TABLE SinhVienHocPhan ADD COLUMN link_nhom VARCHAR(500)"))

            cols_nv = [row[1] for row in conn.execute(text("PRAGMA table_info(NhiemVuHocTap)"))]
            if cols_nv and "loai_muc" not in cols_nv:
                conn.execute(text("ALTER TABLE NhiemVuHocTap ADD COLUMN loai_muc VARCHAR(20) NOT NULL DEFAULT 'NHIEM_VU'"))

            conn.commit()
    except Exception as e:
        print(f"[DB Migration] Error: {e}")


def get_db():
    """Dependency cung cấp session kết nối database cho FastAPI routes"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
