@echo off
setlocal EnableExtensions DisableDelayedExpansion
title BetterInstincts - Operator Enable Automation
rem Operator-owned Windows activation, launched from Explorer (not an AI hook).
rem Enables cooperating automation only; NEVER starts Sims or an AI agent.
rem Retains the two matching game process inventories before clearing STOP.
pushd "%~dp0" || exit /b 2
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -m scripts.activity_control reset --operator-confirmed
    if not errorlevel 1 goto :enabled
)
where python.exe >nul 2>nul
if not errorlevel 1 (
    python -m scripts.activity_control reset --operator-confirmed
    if not errorlevel 1 goto :enabled
)
echo BETTERINSTINCTS_REARM_UNVERIFIED_OR_DENIED 1>&2
popd
exit /b 2
:enabled
echo BETTERINSTINCTS_AUTOMATION_ENABLED
echo No worker or game has been started by this shortcut.
popd
exit /b 0
