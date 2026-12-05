import os
import shutil
import subprocess
import sys


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)

    dist_dir = os.path.join(root, "dist", "StudyPlan")
    stage_dist = os.path.join(root, "dist_stage")
    build_dir = os.path.join(root, "build")

    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
    if os.path.exists(stage_dist):
        shutil.rmtree(stage_dist)

    icon_path = os.path.join(root, "app", "static", "img", "logo-grad.ico")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--noconsole",
        "--onedir",
        "--distpath",
        stage_dist,
        "--name",
        "StudyPlan",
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

    cmd.append("run_desktop.py")

    print("Dang dong goi StudyPlan Desktop App (.exe)...")
    subprocess.run(cmd, check=True)

    staged_app_dir = os.path.join(stage_dist, "StudyPlan")

    # Populate staged folder with app/ and studyplan.db first so it is always complete
    print("Dang sao chep giao dien, hinh anh va CSDL vao ban dong goi...")
    staged_app_sub = os.path.join(staged_app_dir, "app")
    if os.path.exists(staged_app_sub):
        shutil.rmtree(staged_app_sub)
    shutil.copytree(
        os.path.join(root, "app"),
        staged_app_sub,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    if os.path.exists(os.path.join(root, "studyplan.db")):
        shutil.copy2(os.path.join(root, "studyplan.db"), staged_app_dir)

    os.makedirs(dist_dir, exist_ok=True)
    final_dir = dist_dir
    try:
        # Sync StudyPlan.exe and _internal cleanly without touching user DB or app_cache
        shutil.copy2(os.path.join(staged_app_dir, "StudyPlan.exe"), os.path.join(dist_dir, "StudyPlan.exe"))
        internal_dest = os.path.join(dist_dir, "_internal")
        if os.path.exists(internal_dest):
            shutil.rmtree(internal_dest)
        shutil.copytree(os.path.join(staged_app_dir, "_internal"), internal_dest)
        app_dest = os.path.join(dist_dir, "app")
        if os.path.exists(app_dest):
            shutil.rmtree(app_dest)
        shutil.copytree(staged_app_sub, app_dest)
        if os.path.exists(os.path.join(root, "studyplan.db")):
            shutil.copy2(os.path.join(root, "studyplan.db"), dist_dir)
        shutil.rmtree(stage_dist, ignore_errors=True)
    except PermissionError:
        alt_dir = os.path.join(root, "dist", "StudyPlan_CapNhat")
        if os.path.exists(alt_dir):
            shutil.rmtree(alt_dir, ignore_errors=True)
        shutil.move(staged_app_dir, alt_dir)
        shutil.rmtree(stage_dist, ignore_errors=True)
        final_dir = alt_dir
        print("Luu y: StudyPlan.exe cu dang mo nen ban moi duoc luu tai dist/StudyPlan_CapNhat.")

    print("\n=========================================")
    print("HOAN TAT TAO UNG DUNG DESKTOP!")
    print("=========================================")
    print(f'File chay chinh: {os.path.join(final_dir, "StudyPlan.exe")}')


if __name__ == "__main__":
    main()
