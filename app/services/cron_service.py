import sys
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from datetime import datetime, timedelta
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.task import NhiemVuHocTap, TrangThaiNhiemVuEnum, MucUuTienEnum
from app.services.notification_service import gui_thong_bao_canh_bao_do, gui_chuong_thong_bao

# Khởi tạo đối tượng BackgroundScheduler
scheduler = BackgroundScheduler()


def quet_dinh_ky(db: Optional[Session] = None) -> int:
    """
    Quét tự động định kỳ các nhiệm vụ học tập (UC11):
    - Lọc nhiệm vụ: trang_thai != 'DA_HOAN_THANH' và dung_nhac_nho == False
    - Nếu quá hạn (datetime.now() > task.deadline):
      + Chuyển trạng thái sang QUA_HAN
      + Gửi cảnh báo đỏ
    - Nếu deadline còn trong 24 giờ tới HOẶC mức ưu tiên Cao:
      + Bắn chuông thông báo nhắc việc
    """
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        now = datetime.now()
        upcoming_threshold = now + timedelta(hours=24)

        tasks = db.query(NhiemVuHocTap).filter(
            NhiemVuHocTap.trang_thai != TrangThaiNhiemVuEnum.DA_HOAN_THANH,
            NhiemVuHocTap.dung_nhac_nho == False
        ).all()

        so_luong_quet = len(tasks)
        print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] [CRON UC11] Bắt đầu quét {so_luong_quet} nhiệm vụ...")

        for task in tasks:
            # 1. Kiểm tra quá hạn
            if now > task.deadline:
                if task.trang_thai != TrangThaiNhiemVuEnum.QUA_HAN:
                    task.trang_thai = TrangThaiNhiemVuEnum.QUA_HAN
                gui_thong_bao_canh_bao_do(
                    task.ma_sv,
                    f"Nhiệm vụ '{task.ten_nhiem_vu}' đã quá hạn ({task.deadline.strftime('%d/%m/%Y %H:%M')})!"
                )
            # 2. Còn trong vòng 24 giờ HOẶC mức ưu tiên là Cao
            elif task.deadline <= upcoming_threshold or task.muc_uu_tien == MucUuTienEnum.CAO:
                gui_chuong_thong_bao(
                    task.ma_sv,
                    f"Nhắc nhở: Nhiệm vụ '{task.ten_nhiem_vu}' sắp đến hạn ({task.deadline.strftime('%d/%m/%Y %H:%M')})."
                )

        db.commit()
        print(f"[CRON UC11] Hoàn tất quét định kỳ. Đã xử lý {so_luong_quet} nhiệm vụ.")
        return so_luong_quet
    except Exception as e:
        db.rollback()
        print(f"[CRON UC11 ERROR] Lỗi khi quét định kỳ: {e}")
        return 0
    finally:
        if should_close:
            db.close()


def khoi_tao_scheduler():
    """
    Khởi động BackgroundScheduler chạy định kỳ mỗi 30 phút.
    Tích hợp trong FastAPI lifespan.
    """
    if not scheduler.running:
        scheduler.add_job(
            func=quet_dinh_ky,
            trigger="interval",
            minutes=30,
            id="job_quet_deadline_uc11",
            name="Quét deadline nhiệm vụ học tập mỗi 30 phút",
            replace_existing=True
        )
        scheduler.start()
        print("[SCHEDULER] BackgroundScheduler đã khởi động thành công (chu kỳ 30 phút).")


def dung_scheduler():
    """Dừng scheduler khi ứng dụng tắt"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        print("[SCHEDULER] BackgroundScheduler đã dừng.")
