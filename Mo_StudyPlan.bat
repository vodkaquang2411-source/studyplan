@echo off
cd /d "%~dp0"
if exist "dist\StudyPlan\StudyPlan.exe" (
    start "" "dist\StudyPlan\StudyPlan.exe"
) else if exist "dist\StudyPlan_CapNhat\StudyPlan.exe" (
    start "" "dist\StudyPlan_CapNhat\StudyPlan.exe"
) else (
    start "" pythonw run_desktop.py
)
