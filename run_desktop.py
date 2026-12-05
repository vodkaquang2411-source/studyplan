import ctypes
import json
import os
import socket
import sys
import threading
import time
import urllib.request

PREFERRED_PORT = 18420


def get_application_path() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def setup_stdio_for_noconsole(app_path: str):
    """Redirect stdout/stderr to a log file when launched via PyInstaller --noconsole."""
    if sys.stdout is None or sys.stderr is None:
        log_file = os.path.join(app_path, "studyplan_desktop.log")
        stream = open(log_file, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream


def get_data_dir(app_path: str) -> str:
    local_app_data = os.environ.get("LOCALAPPDATA") or app_path
    data_dir = os.path.join(local_app_data, "StudyPlan")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def load_server_config(app_path: str, data_dir: str) -> dict:
    user_cfg = os.path.join(data_dir, "server_config.json")
    bundled_cfg = os.path.join(app_path, "server_config.json")
    for path in (user_cfg, bundled_cfg):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                mode = data.get("mode", "local")
                remote_url = (data.get("remote_url") or "").strip().rstrip("/")
                if mode == "remote" and remote_url:
                    return {"mode": "remote", "remote_url": remote_url}
                return {"mode": "local", "remote_url": remote_url}
            except Exception:
                pass
    return {"mode": "local", "remote_url": ""}


def save_server_config(data_dir: str, mode: str, remote_url: str):
    cfg_path = os.path.join(data_dir, "server_config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(
            {"mode": mode, "remote_url": (remote_url or "").strip().rstrip("/")},
            f,
            ensure_ascii=False,
            indent=2,
        )


def pick_port(preferred: int = PREFERRED_PORT) -> int:
    """Use a consistent local port so cookies/localStorage persist across restarts."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check_url_reachable(base_url: str, timeout: float = 8.0) -> tuple[bool, str]:
    url = base_url.rstrip("/") + "/login"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "StudyPlanDesktop/1.0"})
        with opener.open(req, timeout=timeout) as resp:
            if 200 <= resp.status < 400:
                return True, ""
            return False, f"Máy chủ trả về mã lỗi HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)


def wait_for_server(port: int, timeout: float = 20.0) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/login"
    while time.time() < deadline:
        try:
            with opener.open(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def show_error_box(title: str, message: str):
    try:
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
    except Exception:
        pass


class DesktopServerManager:
    def __init__(self, app_path: str, data_dir: str):
        self.app_path = app_path
        self.data_dir = data_dir
        self.local_port = None
        self.server = None
        self._lock = threading.Lock()
        self.config = load_server_config(app_path, data_dir)

    def ensure_local_server(self) -> tuple[bool, str]:
        with self._lock:
            if self.local_port is not None:
                return True, f"http://127.0.0.1:{self.local_port}"

            import uvicorn
            from app.main import app as fastapi_app

            port = pick_port(PREFERRED_PORT)
            config = uvicorn.Config(
                fastapi_app,
                host="127.0.0.1",
                port=port,
                log_config=None,
                access_log=False,
            )
            server = uvicorn.Server(config)
            server_error = []

            def run_server():
                try:
                    server.run()
                except Exception as exc:
                    server_error.append(str(exc))

            server_thread = threading.Thread(target=run_server, daemon=True)
            server_thread.start()

            if not wait_for_server(port, timeout=20.0):
                err_msg = server_error[0] if server_error else "Không thể khởi động máy chủ nội bộ StudyPlan."
                return False, err_msg

            self.local_port = port
            self.server = server
            return True, f"http://127.0.0.1:{port}"


class DesktopBridge:
    def __init__(self, manager: DesktopServerManager):
        self._manager = manager
        self._window = None

    def attach_window(self, window):
        self._window = window

    def get_server_config(self) -> dict:
        return {
            "is_desktop": True,
            "mode": self._manager.config.get("mode", "local"),
            "remote_url": self._manager.config.get("remote_url", ""),
        }

    def set_server_config(self, mode: str, remote_url: str = "") -> dict:
        clean_mode = "remote" if mode == "remote" else "local"
        clean_url = (remote_url or "").strip().rstrip("/")
        if clean_mode == "remote":
            if not clean_url:
                return {"ok": False, "error": "Vui lòng nhập đường dẫn máy chủ (VD: https://ten-app.onrender.com)"}
            if not (clean_url.startswith("http://") or clean_url.startswith("https://")):
                clean_url = "https://" + clean_url

            ok, err = check_url_reachable(clean_url, timeout=10.0)
            if not ok:
                return {
                    "ok": False,
                    "error": f"Không thể kết nối tới {clean_url}. Hãy kiểm tra lại link hoặc chờ máy chủ khởi động xong ({err})."
                }

            save_server_config(self._manager.data_dir, "remote", clean_url)
            self._manager.config = {"mode": "remote", "remote_url": clean_url}
            target_url = f"{clean_url}/login"
            if self._window:
                threading.Timer(0.15, lambda: self._window.load_url(target_url)).start()
            return {"ok": True, "mode": "remote", "url": target_url}

        ok, local_or_err = self._manager.ensure_local_server()
        if not ok:
            return {"ok": False, "error": local_or_err}

        prev_remote = self._manager.config.get("remote_url", "")
        save_server_config(self._manager.data_dir, "local", prev_remote)
        self._manager.config = {"mode": "local", "remote_url": prev_remote}
        target_url = f"{local_or_err}/login"
        if self._window:
            threading.Timer(0.15, lambda: self._window.load_url(target_url)).start()
        return {"ok": True, "mode": "local", "url": target_url}


def main():
    app_path = get_application_path()
    os.chdir(app_path)
    if app_path not in sys.path:
        sys.path.insert(0, app_path)

    setup_stdio_for_noconsole(app_path)
    data_dir = get_data_dir(app_path)

    import webview

    manager = DesktopServerManager(app_path, data_dir)
    bridge = DesktopBridge(manager)

    start_url = ""
    if manager.config.get("mode") == "remote" and manager.config.get("remote_url"):
        remote_url = manager.config["remote_url"]
        ok, _ = check_url_reachable(remote_url, timeout=8.0)
        if ok:
            start_url = remote_url
        else:
            ok_local, local_or_err = manager.ensure_local_server()
            if not ok_local:
                show_error_box("StudyPlan - Lỗi khởi động", local_or_err)
                sys.exit(1)
            start_url = f"{local_or_err}/login?remote_error=1"
    else:
        ok_local, local_or_err = manager.ensure_local_server()
        if not ok_local:
            show_error_box("StudyPlan - Lỗi khởi động", local_or_err)
            sys.exit(1)
        start_url = local_or_err

    storage_dir = os.path.join(data_dir, "app_cache")
    os.makedirs(storage_dir, exist_ok=True)

    window = webview.create_window(
        title="StudyPlan - Kế Hoạch Học Tập Cá Nhân",
        url=start_url,
        js_api=bridge,
        width=1280,
        height=820,
        min_size=(860, 620),
        text_select=True,
        background_color="#F8FAFC",
    )
    bridge.attach_window(window)

    try:
        webview.start(
            private_mode=False,
            storage_path=storage_dir,
        )
    finally:
        if manager.server:
            manager.server.should_exit = True


if __name__ == "__main__":
    main()
