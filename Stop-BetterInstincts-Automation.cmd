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
rem If a SPAWN_STORM latch is already active, close only Sims game images.
rem Ordinary OPERATOR_REQUEST stops remain non-killing.
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -m scripts.storm_quiesce --execute
    if errorlevel 1 goto :quiesce_failed
    goto :done
)
where python.exe >nul 2>nul
if not errorlevel 1 (
    python -m scripts.storm_quiesce --execute
    if errorlevel 1 goto :quiesce_failed
)
:done
popd
exit /b 0
:quiesce_failed
echo STORM_QUIESCE_FAILED_OR_UNVERIFIED 1>&2
popd
exit /b 2
