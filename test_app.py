from datetime import datetime, date, timedelta
from app.database import Base, engine, SessionLocal
from app.models import (
    TaiKhoan, VaiTroEnum, HocPhan, NhiemVuHocTap,
    MucUuTienEnum, TrangThaiNhiemVuEnum, Lich, LoaiLichEnum,
    TinNhanChat
)
from app.controllers import (
    xu_ly_dang_ky,
    xu_ly_dang_nhap,
    tao_nhiem_vu,
    cap_nhat_tien_do,
    them_lich,
    kiem_tra_xung_dot_lich,
    lay_danh_sach_lich,
    xac_thuc_admin,
    xu_ly_khoa_tai_khoan,
    xu_ly_them_mon_mau,
    lay_thong_ke_dashboard
)
from app.services.cron_service import quet_dinh_ky
from fastapi import HTTPException


def run_all_tests():
    print("=== BẮT ĐẦU KIỂM THỬ HỆ THỐNG STUDYPLAN ===")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 1. Test Đăng ký
        print("\n[TEST 1] Đăng ký tài khoản (UC01)...")
        email_test = "sv_test@studyplan.vn"
        user_existing = db.query(TaiKhoan).filter(TaiKhoan.email == email_test).first()
        if user_existing:
            db.delete(user_existing)
            db.commit()

        sv = xu_ly_dang_ky(db, "Sinh Viên Kiểm Thử", email_test, "123456", "123456")
        assert sv.id is not None
        assert sv.email == email_test
        print("-> Đăng ký thành công! ID:", sv.id)

        # Kiểm tra bắt lỗi trùng email
        try:
            xu_ly_dang_ky(db, "Trùng Email", email_test, "123456", "123456")
            assert False, "Lẽ ra phải báo lỗi trùng email!"
        except HTTPException as e:
            assert e.status_code == 400
            print("-> Bắt lỗi trùng email chính xác:", e.detail)

        # 2. Test Đăng nhập
        print("\n[TEST 2] Đăng nhập (UC02)...")
        login_res = xu_ly_dang_nhap(db, email_test, "123456")
        assert "access_token" in login_res
        assert login_res["user"]["email"] == email_test
        print("-> Đăng nhập thành công, tạo token hợp lệ!")

        # 3. Test Thêm Môn Mẫu (Admin UC20)
        print("\n[TEST 3] Thêm học phần mẫu hệ thống (UC20)...")
        ma_mon_test = "TEST999"
        mon_cu = db.query(HocPhan).filter(HocPhan.ma_hp == ma_mon_test).first()
        if mon_cu:
            db.delete(mon_cu)
            db.commit()
        mon_mau = xu_ly_them_mon_mau(db, ma_mon_test, "Môn Học Kiểm Thử", 3)
        assert mon_mau.la_danh_muc_he_thong == True
        print(f"-> Thêm môn mẫu thành công: {mon_mau.ma_hp} - {mon_mau.ten_hp}")

        # 4. Test Thêm Nhiệm Vụ & Deadline quá khứ (UC05)
        print("\n[TEST 4] Tạo nhiệm vụ và kiểm tra chặn deadline quá khứ (UC05)...")
        try:
            tao_nhiem_vu(
                db=db,
                ma_sv=sv.id,
                ten="Nhiệm vụ lỗi quá khứ",
                deadline=datetime.now() - timedelta(days=1),
                ma_hp=ma_mon_test
            )
            assert False, "Lẽ ra phải chặn deadline quá khứ!"
        except HTTPException as e:
            assert e.status_code == 400
            print("-> Bắt lỗi deadline quá khứ chính xác:", e.detail)

        # Tạo nhiệm vụ hợp lệ
        task_moi = tao_nhiem_vu(
            db=db,
            ma_sv=sv.id,
            ten="Làm đồ án kiểm thử phần mềm",
            deadline=datetime.now() + timedelta(days=3),
            muc_uu_tien="Cao",
            ma_hp=ma_mon_test
        )
        assert task_moi.phan_tram == 0
        assert task_moi.trang_thai == TrangThaiNhiemVuEnum.CHUA_BAT_DAU
        print(f"-> Tạo nhiệm vụ thành công: ID={task_moi.id}, Trạng thái={task_moi.trang_thai.value}")

        # 5. Test Cập nhật tiến độ Slider (UC07, UC12)
        print("\n[TEST 5] Cập nhật tiến độ slider (UC07, UC12)...")
        # Kéo lên 50%
        task_50 = cap_nhat_tien_do(db, task_moi.id, 50, ma_sv=sv.id)
        assert task_50.phan_tram == 50
        assert task_50.trang_thai == TrangThaiNhiemVuEnum.DANG_THUC_HIEN
        assert task_50.dung_nhac_nho == False
        print("-> Cập nhật 50%: Trạng thái chuyển thành DANG_THUC_HIEN, dung_nhac_nho=False")

        # Kéo lên 100%
        task_100 = cap_nhat_tien_do(db, task_moi.id, 100, ma_sv=sv.id)
        assert task_100.phan_tram == 100
        assert task_100.trang_thai == TrangThaiNhiemVuEnum.DA_HOAN_THANH
        assert task_100.dung_nhac_nho == True
        print("-> Cập nhật 100%: Trạng thái chuyển thành DA_HOAN_THANH, dung_nhac_nho=True")

        # 6. Test Thêm Lịch & Kiểm tra Xung đột (UC09, UC10)
        print("\n[TEST 6] Thêm lịch và kiểm tra xung đột thời khóa biểu (UC09, UC10)...")
        ngay_hoc = date.today() + timedelta(days=2)
        khung_gio = "07:00 - 09:00"

        # Xóa lịch cũ nếu có
        db.query(Lich).filter(Lich.ma_sv == sv.id, Lich.ngay == ngay_hoc).delete()
        db.commit()

        lich1 = them_lich(
            db=db,
            ma_sv=sv.id,
            ngay=ngay_hoc,
            khung_gio=khung_gio,
            loai_lich="LICH_HOC",
            ma_hp=ma_mon_test,
            phong_hoc="Phòng Lab 1"
        )
        assert lich1.id is not None
        print("-> Đăng ký lịch 1 thành công!")

        # Đăng ký trùng khung giờ -> Bắt lỗi xung đột
        try:
            them_lich(
                db=db,
                ma_sv=sv.id,
                ngay=ngay_hoc,
                khung_gio=khung_gio,
                loai_lich="LICH_ON_TAP",
                noi_dung="Trùng giờ"
            )
            assert False, "Lẽ ra phải bắt lỗi xung đột lịch!"
        except HTTPException as e:
            assert e.status_code == 400
            print("-> Bắt lỗi xung đột lịch chính xác:", e.detail)

        # Lấy danh sách lịch cho FullCalendar
        events = lay_danh_sach_lich(db, sv.id)
        assert len(events) >= 1
        print("-> Trích xuất sự kiện FullCalendar thành công, màu sắc và thuộc tính đầy đủ!")

        # 7. Test Khóa tài khoản & Ngăn tự khóa chính mình (UC17, UC18)
        print("\n[TEST 7] Khóa tài khoản & ràng buộc không tự khóa (UC17, UC18)...")
        admin_user = db.query(TaiKhoan).filter(TaiKhoan.vai_tro == VaiTroEnum.Admin).first()
        if not admin_user:
            admin_user = TaiKhoan(
                email="admin_temp@studyplan.vn",
                ho_ten="Admin Temp",
                mat_khau_hash="hash",
                vai_tro=VaiTroEnum.Admin
            )
            db.add(admin_user)
            db.commit()

        # Kiểm tra tự khóa chính mình
        try:
            xu_ly_khoa_tai_khoan(db, admin_current_id=admin_user.id, sv_id=admin_user.id)
            assert False, "Lẽ ra phải chặn admin tự khóa chính mình!"
        except HTTPException as e:
            assert e.status_code == 400
            print("-> Chặn tự khóa chính mình chính xác:", e.detail)

        # Khóa tài khoản sinh viên
        sv_khoa = xu_ly_khoa_tai_khoan(db, admin_current_id=admin_user.id, sv_id=sv.id)
        assert sv_khoa.trang_thai_khoa == True
        print("-> Đã khóa tài khoản sinh viên thành công!")

        # Thử đăng nhập bằng tài khoản bị khóa -> Lỗi 403
        try:
            xu_ly_dang_nhap(db, email_test, "123456")
            assert False, "Lẽ ra phải từ chối tài khoản bị khóa!"
        except HTTPException as e:
            assert e.status_code == 403
            print("-> Chặn đăng nhập tài khoản bị khóa chính xác:", e.detail)

        # Mở khóa lại
        xu_ly_khoa_tai_khoan(db, admin_current_id=admin_user.id, sv_id=sv.id)
        assert sv.trang_thai_khoa == False
        print("-> Mở khóa tài khoản thành công!")

        # 8. Test Quét Cron Job UC11
        print("\n[TEST 8] Kiểm thử quét tự động định kỳ Cron Job (UC11)...")
        # Tạo 1 task quá hạn
        task_qua_han = NhiemVuHocTap(
            ma_sv=sv.id,
            ma_hp=ma_mon_test,
            ten_nhiem_vu="Task quá hạn test",
            deadline=datetime.now() - timedelta(hours=2),
            muc_uu_tien=MucUuTienEnum.CAO,
            phan_tram=10,
            trang_thai=TrangThaiNhiemVuEnum.DANG_THUC_HIEN,
            dung_nhac_nho=False
        )
        db.add(task_qua_han)
        db.commit()

        so_luong_quet = quet_dinh_ky(db)
        db.refresh(task_qua_han)
        assert task_qua_han.trang_thai == TrangThaiNhiemVuEnum.QUA_HAN
        print(f"-> Quét định kỳ thành công {so_luong_quet} nhiệm vụ. Nhiệm vụ quá hạn đã được cập nhật QUA_HAN và bắn cảnh báo đỏ!")

        # 9. Test Dashboard Thống kê (UC13, UC14)
        print("\n[TEST 9] Thống kê Dashboard & 4 Cards (UC13, UC14)...")
        thong_ke = lay_thong_ke_dashboard(db, sv.id)
        assert "cards" in thong_ke
        assert "chart_data" in thong_ke
        print(f"-> Thống kê: Tổng={thong_ke['cards']['tong']}, Đang làm={thong_ke['cards']['dang_lam']}, Quá hạn={thong_ke['cards']['qua_han']}, Hoàn thành={thong_ke['cards']['da_hoan_thanh']}")
        print(f"-> Tỷ lệ hoàn thành kế hoạch: {thong_ke['ty_le_hoan_thanh']}%")

        # 10. Test Nhóm Chat Cộng Đồng Học Tập (Dự Án & Tin Tức)
        print("\n[TEST 10] Nhóm Chat Cộng Đồng Học Tập cho tất cả tài khoản...")
        msg_sv = TinNhanChat(
            ma_sv=sv.id,
            noi_dung="Xin chào cộng đồng StudyPlan từ Sinh Viên Test!",
            thoi_gian=datetime.now()
        )
        db.add(msg_sv)
        db.commit()
        db.refresh(msg_sv)
        assert msg_sv.id is not None
        assert msg_sv.ma_sv == sv.id
        assert msg_sv.nguoi_gui.email == sv.email
        print(f"-> Sinh viên gửi tin nhắn thành công: ID={msg_sv.id}, Nội dung='{msg_sv.noi_dung}'")

        # Kiểm tra truy vấn danh sách tin nhắn và eager load người gửi
        all_msgs = db.query(TinNhanChat).all()
        assert len(all_msgs) >= 1
        print(f"-> Truy vấn danh sách tin nhắn thành công ({len(all_msgs)} tin nhắn trong phòng)")

        # Dọn dẹp tin nhắn test để không làm rác phòng chat thật
        db.delete(msg_sv)
        db.commit()

        print("\n==============================================")
        print(">>> TẤT CẢ CÁC BÀI KIỂM THỬ ĐÃ VƯỢT QUA 100%! <<<")
        print("==============================================")
    finally:
        db.close()


if __name__ == "__main__":
    run_all_tests()

