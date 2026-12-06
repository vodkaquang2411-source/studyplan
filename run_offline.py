import os
import shutil
import socket
import sys
import threading
import time
import urllib.request


def get_bundle_dir() -> str:
    """Thư mục chứa mã nguồn / tài nguyên đã đóng gói bên trong PyInstaller hoặc thư mục gốc."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def get_exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def get_offline_data_dir() -> str:
    import tempfile

    candidates = []
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(os.path.join(os.environ["LOCALAPPDATA"], "StudyPlan_Offline"))
    candidates.append(os.path.join(get_exe_dir(), "StudyPlan_Offline_Data"))
    candidates.append(os.path.join(tempfile.gettempdir(), "StudyPlan_Offline"))

    for cand in candidates:
        try:
            os.makedirs(cand, exist_ok=True)
            probe = os.path.join(cand, ".write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return cand
        except OSError:
            continue
    return get_exe_dir()


def setup_stdio(log_path: str):
    if sys.stdout is None or sys.stderr is None:
        stream = open(log_path, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream


def prepare_offline_database(bundle_dir: str, data_dir: str) -> str:
    """
    Chuẩn bị CSDL SQLite cục bộ có quyền ghi:
    - Nếu người dùng đặt file studyplan_offline.db cạnh file .exe thì ưu tiên dùng trực tiếp.
    - Ngược lại dùng %LOCALAPPDATA%\\StudyPlan_Offline\\studyplan.db (tự sao chép dữ liệu mẫu từ gói .exe ở lần chạy đầu).
    """
    exe_side_db = os.path.join(get_exe_dir(), "studyplan_offline.db")
    if os.path.exists(exe_side_db) and os.path.getsize(exe_side_db) > 0:
        return exe_side_db

    target_db = os.path.join(data_dir, "studyplan.db")
    bundled_db = os.path.join(bundle_dir, "studyplan.db")
    if (not os.path.exists(target_db) or os.path.getsize(target_db) == 0) and os.path.exists(bundled_db):
        shutil.copy2(bundled_db, target_db)
    return target_db


def find_free_port(preferred: int = 8765) -> int:
    for candidate in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", candidate))
                return sock.getsockname()[1]
            except OSError:
                continue
    return 8765


def wait_for_local_server(port: int, timeout_seconds: float = 20.0) -> bool:
    url = f"http://127.0.0.1:{port}/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with opener.open(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


def run_offline_self_test(port: int) -> int:
    """Kiểm thử tự động ngay trên binary đã đóng gói (không dùng mạng)."""
    import http.cookiejar
    import urllib.parse

    base = f"http://127.0.0.1:{port}"
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(cj),
    )

    with opener.open(f"{base}/login", timeout=10) as r:
        assert r.status == 200
        login_html = r.read().decode("utf-8")
        assert "cdn.jsdelivr.net" not in login_html, "Found cdn.jsdelivr.net in offline /login!"
        assert "fonts.googleapis.com" not in login_html, "Found fonts.googleapis.com in offline /login!"
        assert "/static/vendor/bootstrap/bootstrap.min.css" in login_html

    for asset in (
        "/static/vendor/bootstrap/bootstrap.min.css",
        "/static/vendor/bootstrap/bootstrap.bundle.min.js",
        "/static/vendor/bootstrap-icons/bootstrap-icons.min.css",
        "/static/vendor/bootstrap-icons/fonts/bootstrap-icons.woff2",
        "/static/vendor/chartjs/chart.umd.min.js",
        "/static/vendor/fullcalendar/index.global.min.js",
        "/static/vendor/sortablejs/Sortable.min.js",
        "/static/css/style.css?v=6.2.1",
        "/static/js/main.js",
    ):
        with opener.open(f"{base}{asset}", timeout=10) as ar:
            assert ar.status == 200, f"Offline asset {asset} -> {ar.status}"

    data = urllib.parse.urlencode({"email": "sv01.quan@studyplan.vn", "password": "123456"}).encode()
    with opener.open(urllib.request.Request(f"{base}/login", data=data, method="POST"), timeout=10) as r:
        assert r.status == 200

    for path in ("/dashboard", "/tasks", "/assignments", "/courses", "/goals", "/calendar", "/weekly-report", "/announcements", "/chat", "/profile"):
        with opener.open(f"{base}{path}", timeout=10) as pr:
            assert pr.status == 200, f"Offline {path} -> {pr.status}"
            body = pr.read().decode("utf-8")
            assert "cdn.jsdelivr.net" not in body, f"CDN found in offline {path}"
            assert "fonts.googleapis.com" not in body, f"Google Fonts found in offline {path}"

    admin_cj = http.cookiejar.CookieJar()
    admin_opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(admin_cj),
    )
    admin_data = urllib.parse.urlencode({"email": "admin@studyplan.vn", "password": "123456"}).encode()
    with admin_opener.open(urllib.request.Request(f"{base}/login", data=admin_data, method="POST"), timeout=10) as r:
        assert r.status == 200
    for apath in ("/admin", "/admin/users", "/admin/announcements", "/admin/stats", "/admin/courses"):
        with admin_opener.open(f"{base}{apath}", timeout=10) as pr:
            assert pr.status == 200, f"Offline {apath} -> {pr.status}"

    print("OFFLINE_EXE_SELFTEST_OK")
    return 0


def main():
    bundle_dir = get_bundle_dir()
    data_dir = get_offline_data_dir()
    setup_stdio(os.path.join(data_dir, "offline_desktop.log"))

    os.environ["STUDYPLAN_OFFLINE"] = "1"
    db_path = prepare_offline_database(bundle_dir, data_dir)
    os.environ["DATABASE_URL"] = "sqlite:///" + db_path.replace("\\", "/")

    # Trỏ về bundle_dir để FastAPI tìm thấy app/static và app/templates
    os.chdir(bundle_dir)
    if bundle_dir not in sys.path:
        sys.path.insert(0, bundle_dir)

    import uvicorn
    from app.main import app as fastapi_app

    port = find_free_port(8765)
    config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    if not wait_for_local_server(port, timeout_seconds=25.0):
        print("ERROR: Khong khoi dong duoc may chu cuc bo StudyPlan Offline.")
        sys.exit(1)

    if "--self-test" in sys.argv or os.environ.get("STUDYPLAN_OFFLINE_SELFTEST") == "1":
        try:
            code = run_offline_self_test(port)
        finally:
            server.should_exit = True
            server_thread.join(timeout=3.0)
        sys.exit(code)

    local_url = f"http://127.0.0.1:{port}/"
    try:
        import webview

        storage_dir = os.path.join(data_dir, "webview_cache")
        os.makedirs(storage_dir, exist_ok=True)
        webview.create_window(
            title="StudyPlan (Chế Độ Offline Dự Phòng)",
            url=local_url,
            width=1280,
            height=820,
            min_size=(860, 620),
            text_select=True,
            background_color="#F5F7FF",
        )
        webview.start(
            private_mode=False,
            storage_path=storage_dir,
        )
    except Exception as exc:
        print(f"WebView fallback ({exc}), mo trinh duyet cuc bo...")
        import webbrowser

        webbrowser.open(local_url)
        try:
            while server_thread.is_alive():
                time.sleep(1.0)
        except KeyboardInterrupt:
            pass
    finally:
        server.should_exit = True
        server_thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
