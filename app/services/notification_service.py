from datetime import datetime
from typing import List, Dict, Any

# Lưu trữ danh sách thông báo in-memory cho các sinh viên
# Cấu trúc: { ma_sv: [ { "id": int, "loai": "CANH_BAO_DO" | "CHUONG", "noi_dung": str, "thoi_gian": datetime, "da_doc": bool } ] }
_notifications_store: Dict[int, List[Dict[str, Any]]] = {}
_notification_counter = 0


def gui_thong_bao_canh_bao_do(ma_sv: int, noi_dung: str) -> Dict[str, Any]:
    """Gửi cảnh báo đỏ khi nhiệm vụ bị quá hạn (UC11)"""
    global _notification_counter
    _notification_counter += 1
    item = {
        "id": _notification_counter,
        "loai": "CANH_BAO_DO",
        "noi_dung": noi_dung,
        "thoi_gian": datetime.now(),
        "da_doc": False
    }
    if ma_sv not in _notifications_store:
        _notifications_store[ma_sv] = []
    _notifications_store[ma_sv].insert(0, item)
    print(f"[CANH BAO DO] SinhVien ID {ma_sv}: {noi_dung}")
    return item


def gui_chuong_thong_bao(ma_sv: int, noi_dung: str) -> Dict[str, Any]:
    """Bắn chuông/cảnh báo nhắc việc khi deadline cận kề trong 24h hoặc ưu tiên cao (UC11)"""
    global _notification_counter
    _notification_counter += 1
    item = {
        "id": _notification_counter,
        "loai": "CHUONG",
        "noi_dung": noi_dung,
        "thoi_gian": datetime.now(),
        "da_doc": False
    }
    if ma_sv not in _notifications_store:
        _notifications_store[ma_sv] = []
    _notifications_store[ma_sv].insert(0, item)
    print(f"[CHUONG NHAC NHO] SinhVien ID {ma_sv}: {noi_dung}")
    return item


def lay_thong_bao_sinh_vien(ma_sv: int, include_read: bool = False) -> List[Dict[str, Any]]:
    """Lấy danh sách thông báo chưa đọc (hoặc toàn bộ) của sinh viên"""
    items = _notifications_store.get(ma_sv, [])
    if include_read:
        return items
    return [item for item in items if not item.get("da_doc", False)]


def danh_dau_da_doc(ma_sv: int, notification_id: int = None) -> None:
    """Đánh dấu đã đọc thông báo"""
    if ma_sv in _notifications_store:
        for item in _notifications_store[ma_sv]:
            if notification_id is None or item["id"] == notification_id:
                item["da_doc"] = True

