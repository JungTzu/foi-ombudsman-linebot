@echo off
chcp 65001 >nul

echo ============================================
echo   Starting: LINE Bot + Ngrok
echo ============================================
echo.
echo [Info] LINE Bot now runs as a standalone Q^&A service.
echo [Info] Backend FOI Research API (port 8000) is NOT required for LINE Bot.

REM ==========================================
REM 1. Start LINE Bot (port 8001)
REM ==========================================
echo.
echo [1/2] Starting LINE Bot (port 8001)...
start "LINE Bot Frontend" /D "%~dp0" cmd /k "uvicorn main:app --reload --port 8001"

REM ==========================================
REM 2. Start Ngrok (expose port 8001)
REM    (請先在本機執行過一次: ngrok config add-authtoken <YOUR_TOKEN>)
REM ==========================================
echo [2/2] Starting Ngrok (forwarding port 8001)...
start "Ngrok Tunnel" cmd /k "ngrok http 8001"

echo.
echo ============================================
echo   All services started!
echo ============================================
echo.
echo   LINE Bot: http://127.0.0.1:8001  (window: LINE Bot Frontend)
echo   Ngrok:    Check the Ngrok window for public URL
echo.
echo   To stop: close each CMD window
echo ============================================
pause
