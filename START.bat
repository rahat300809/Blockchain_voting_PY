@echo off
REM ============================================================
REM  START.bat — National Blockchain Voting System v4.0
REM  Run this to start the web server
REM ============================================================
title NatVote 4.0 - Blockchain Voting System

echo ============================================================
echo   National Blockchain Voting System v4.0
echo   AES-256 Encrypted  ^|  SHA-256 Hashed  ^|  P2P Distributed
echo ============================================================
echo.

cd /d "%~dp0"

echo [1/2] Installing Python dependencies...
pip install -r requirements.txt --quiet
echo      Done.
echo.

echo [2/2] Starting web server...
echo       Open http://127.0.0.1:5000 in your browser
echo.
echo       Press Ctrl+C to stop the server
echo.

python app.py
pause
