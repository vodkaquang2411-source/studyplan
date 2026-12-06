import os
import shutil
import subprocess
import sys


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)

    build_dir = os.path.join(root, "build")
    dist_dir = os.path.join(root, "dist")
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir, ignore_errors=True)

    icon_path = os.path.join(root, "app", "static", "img", "logo-grad.ico")
    db_path = os.path.join(root, "studyplan.db")
    if not os.path.exists(db_path):
        raise FileNotFoundError("Khong tim thay studyplan.db de dong goi du lieu offline!")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--noconsole",
        "--onefile",
        "--distpath",
        dist_dir,
        "--name",
        "StudyPlan_Offline",
        "--add-data",
        f"app{os.pathsep}app",
        "--add-data",
        f"studyplan.db{os.pathsep}.",
    ]

    if os.path.exists(icon_path):
        cmd.extend(["--icon", icon_path])

    hidden_imports = [
        "uvicorn",
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "fastapi",
        "starlette",
        "sqlalchemy",
        "sqlalchemy.sql.default_comparator",
        "jinja2",
        "multipart",
        "python_multipart",
        "passlib.handlers.bcrypt",
        "bcrypt",
        "apscheduler",
        "apscheduler.schedulers.background",
        "apscheduler.triggers.interval",
        "jose",
        "pydantic",
        "email_validator",
        "anyio",
        "anyio._backends._asyncio",
        "webview",
        "PIL",
    ]
    for mod in hidden_imports:
        cmd.extend(["--hidden-import", mod])

    for pkg in ["app", "uvicorn", "webview", "apscheduler", "passlib", "bcrypt"]:
        cmd.extend(["--collect-submodules", pkg])

    cmd.append("run_offline.py")

    print("Dang dong goi 1 file StudyPlan_Offline.exe (khong can mang)...")
    subprocess.run(cmd, check=True)

    built_exe = os.path.join(dist_dir, "StudyPlan_Offline.exe")
    root_exe = os.path.join(root, "StudyPlan_Offline.exe")
    shutil.copy2(built_exe, root_exe)

    size_mb = os.path.getsize(root_exe) / (1024 * 1024)
    print(f"HOAN TAT: {root_exe} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
