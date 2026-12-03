@echo off
setlocal EnableExtensions DisableDelayedExpansion
title BetterInstincts Emergency Automation Stop
pushd "%~dp0" || exit /b 2
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -m scripts.activity_control stop --reason OPERATOR_REQUEST
    if not errorlevel 1 goto :success
)
where python.exe >nul 2>nul
if not errorlevel 1 (
    python -m scripts.activity_control stop --reason OPERATOR_REQUEST
    if not errorlevel 1 goto :success
)
where pwsh.exe >nul 2>nul
if not errorlevel 1 (
    pwsh -NoProfile -NonInteractive -File "%~dp0Stop-BetterInstincts-Automation.ps1"
    if not errorlevel 1 goto :success
)
where powershell.exe >nul 2>nul
if not errorlevel 1 (
    powershell -NoProfile -NonInteractive -File "%~dp0Stop-BetterInstincts-Automation.ps1"
    if not errorlevel 1 goto :success
)
echo EMERGENCY_STOP_NOT_PERSISTED 1>&2
popd
exit /b 2
:success
popd
exit /b 0
