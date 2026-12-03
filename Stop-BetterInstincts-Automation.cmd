@echo off
setlocal EnableExtensions DisableDelayedExpansion
title BetterInstincts Emergency Automation Stop
pushd "%~dp0" || exit /b 2
where py.exe >nul 2>nul
if errorlevel 1 (
    python -m scripts.activity_control stop --reason OPERATOR_REQUEST
) else (
    py -3 -m scripts.activity_control stop --reason OPERATOR_REQUEST
)
set "STOP_EXIT=%ERRORLEVEL%"
popd
exit /b %STOP_EXIT%
