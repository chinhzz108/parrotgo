@echo off
chcp 65001 >nul
title ParrotGo LiveKit Voice Pipeline

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_livekit.ps1"
