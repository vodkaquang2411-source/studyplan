import ctypes
import os
import sys
import threading
import time
import urllib.request

DEFAULT_SERVER_URL = "https://studyplan-1-bnkh.onrender.com"

SPLASH_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
  body {
    margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #eef2ff 0%, #f8fafc 50%, #e0e7ff 100%);
    color: #0f172a;
  }
  .card {
    background: #ffffff; border-radius: 24px; padding: 36px 40px; max-width: 440px; width: 90%;
    text-align: center; box-shadow: 0 20px 50px rgba(79, 70, 229, 0.12);
    border: 1px solid rgba(79, 70, 229, 0.12);
  }
  .spinner {
    width: 48px; height: 48px; margin: 0 auto 20px; border-radius: 50%;
    border: 4px solid #e0e7ff; border-top-color: #4f46e5;
    animation: spin 0.9s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  h2 { margin: 0 0 8px; font-size: 1.25rem; font-weight: 700; }
  p { margin: 0; font-size: 0.9rem; color: #64748b; line-height: 1.5; }
  .err { display: none; margin-top: 18px; }
  .btn {
    margin-top: 14px; border: none; border-radius: 999px; padding: 10px 22px;
    background: #4f46e5; color: #fff; font-weight: 600; font-size: 0.9rem; cursor: pointer;
  }
  .btn:hover { background: #4338ca; }
</style>
</head>
<body>
  <div class="card">
    <div class="spinner" id="spinner"></div>
    <h2 id="title">Đang kết nối StudyPlan...</h2>
    <p id="desc">Hệ thống đang kết nối tới máy chủ chung để bạn học tập và nhắn tin cùng mọi người. Nếu máy chủ vừa tạm nghỉ, lần đầu có thể mất 20–45 giây.</p>
    <div class="err" id="errBox">
      <button class="btn" onclick="retryConnect()">Thử kết nối lại</button>
    </div>
  </div>
  <script>
    function showConnectError(msg) {
      document.getElementById('spinner').style.display = 'none';
      document.getElementById('title').textContent = 'Không thể kết nối tới máy chủ';
      document.getElementById('desc').textContent = msg || 'Vui lòng kiểm tra lại kết nối mạng Internet của bạn.';
      document.getElementById('errBox').style.display = 'block';
    }
    function retryConnect() {
      document.getElementById('spinner').style.display = 'block';
      document.getElementById('title').textContent = 'Đang thử kết nối lại...';
      document.getElementById('desc').textContent = 'Vui lòng chờ trong giây lát...';
      document.getElementById('errBox').style.display = 'none';
      if (window.pywebview && window.pywebview.api) {
        window.pywebview.api.retry_connect();
      }
    }
  </script>
</body>
</html>
"""


def get_application_path() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def setup_stdio_for_noconsole(app_path: str):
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


def wait_for_remote_health(base_url: str, max_wait_seconds: float = 70.0) -> tuple[bool, str]:
    health_url = base_url.rstrip("/") + "/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + max_wait_seconds
    last_err = ""
    while time.time() < deadline:
        try:
            req = urllib.request.Request(health_url, headers={"User-Agent": "StudyPlanDesktop/1.0"})
            with opener.open(req, timeout=8.0) as resp:
                if 200 <= resp.status < 400:
                    return True, ""
        except Exception as exc:
            last_err = str(exc)
        time.sleep(2.0)
    return False, last_err


class DesktopConnector:
    def __init__(self, target_url: str):
        self.target_url = target_url.rstrip("/")
        self._window = None

    def attach_window(self, window):
        self._window = window

    def start_connect(self):
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def retry_connect(self):
        self.start_connect()

    def _connect_worker(self):
        ok, err = wait_for_remote_health(self.target_url, max_wait_seconds=70.0)
        if not self._window:
            return
        if ok:
            self._window.load_url(self.target_url + "/")
        else:
            safe_msg = (err or "Mất kết nối mạng").replace("'", "\\'").replace("\n", " ")
            try:
                self._window.evaluate_js(f"showConnectError('Không kết nối được tới {self.target_url} ({safe_msg})')")
            except Exception:
                pass


def main():
    app_path = get_application_path()
    os.chdir(app_path)
    setup_stdio_for_noconsole(app_path)
    data_dir = get_data_dir(app_path)

    import webview

    storage_dir = os.path.join(data_dir, "app_cache")
    os.makedirs(storage_dir, exist_ok=True)

    connector = DesktopConnector(DEFAULT_SERVER_URL)
    window = webview.create_window(
        title="StudyPlan - Kế Hoạch Học Tập Cá Nhân",
        html=SPLASH_HTML,
        js_api=connector,
        width=1280,
        height=820,
        min_size=(860, 620),
        text_select=True,
        background_color="#F8FAFC",
    )
    connector.attach_window(window)

    webview.start(
        func=connector.start_connect,
        private_mode=False,
        storage_path=storage_dir,
    )


if __name__ == "__main__":
    main()
